"""Extraction cascade: native PDF text → vision fallback → LLM normalization → checks.

Photos and scanned PDFs go through one of two modes (`VisionMode`), so both can
be compared on the dataset:
- two_step: vision transcription, then the same text normalizer as native PDFs;
- single_call: one vision call returns the structured JSON directly.
"""

from __future__ import annotations

import time
from pathlib import Path

from app.ocr.checks import check_total, line_warnings
from app.ocr.config import OcrSettings
from app.ocr.extractors import (
    Extractor,
    PdfTextExtractor,
    UnsupportedFileError,
    UnusableTextError,
    VisionExtractor,
)
from app.ocr.extractors.vision import IMAGE_SUFFIXES
from app.ocr.llm_client import OpenAICompatClient, Usage
from app.ocr.normalizer import Normalizer, untraceable_raws
from app.ocr.schemas import (
    ExtractionMethod,
    NormalizedReceipt,
    ParsedReceipt,
    RawReceipt,
    RunStats,
    VisionMode,
)


class ReceiptPipeline:
    def __init__(
        self,
        pdf_extractor: Extractor,
        vision_extractor: VisionExtractor,
        normalizer: Normalizer,
        client: OpenAICompatClient | None = None,  # closed by aclose(), measured for stats
        default_mode: VisionMode = VisionMode.TWO_STEP,
    ):
        self._pdf = pdf_extractor
        self._vision = vision_extractor
        self._normalizer = normalizer
        self._client = client
        self.default_mode = default_mode

    @classmethod
    def from_settings(cls, settings: OcrSettings | None = None) -> ReceiptPipeline:
        s = settings or OcrSettings.from_env()
        client = OpenAICompatClient(s.llm_base_url, s.llm_api_key, s.timeout_s, s.max_retries)
        return cls(
            pdf_extractor=PdfTextExtractor(),
            vision_extractor=VisionExtractor(
                client, s.vision_model, s.max_image_side, s.pdf_render_scale
            ),
            normalizer=Normalizer(client, s.text_model, s.vision_model),
            client=client,
            default_mode=VisionMode(s.vision_mode),
        )

    @staticmethod
    def _check_type(path: Path) -> None:
        suffix = path.suffix.lower()
        if suffix != ".pdf" and suffix not in IMAGE_SUFFIXES:
            raise UnsupportedFileError(f"unsupported file type: {suffix or '(none)'}")

    async def _try_pdf_text(
        self, path: Path, force_vision: bool, warnings: list[str]
    ) -> RawReceipt | None:
        if path.suffix.lower() != ".pdf" or force_vision:
            return None
        try:
            return await self._pdf.extract(path)
        except UnusableTextError as exc:
            warnings.append(f"PDF text layer unusable ({exc}); used vision")
            return None

    async def extract_raw(
        self, path: Path, force_vision: bool = False
    ) -> tuple[RawReceipt, list[str]]:
        """Text only (native PDF or vision transcription). Returns text and warnings."""
        self._check_type(path)
        warnings: list[str] = []
        raw = await self._try_pdf_text(path, force_vision, warnings)
        return raw or await self._vision.extract(path), warnings

    async def extract(
        self, path: Path, force_vision: bool = False, mode: VisionMode | None = None
    ) -> ParsedReceipt:
        mode = mode or self.default_mode
        self._check_type(path)
        usage_before = self._usage_snapshot()
        started = time.perf_counter()
        warnings: list[str] = []

        raw = await self._try_pdf_text(path, force_vision, warnings)
        used_mode: VisionMode | None = None
        if raw is not None:
            normalized = await self._normalizer.normalize(raw)
        elif mode is VisionMode.TWO_STEP:
            used_mode = mode
            raw = await self._vision.extract(path)
            normalized = await self._normalizer.normalize(raw)
        else:
            used_mode = mode
            images = await self._vision.load_images(path)
            normalized = await self._normalizer.normalize_images(images)
            raw = RawReceipt(
                source=path.name,
                method=ExtractionMethod.VISION,
                pages=len(images),
                lines=[line.raw for line in normalized.lines],
            )

        if used_mode is not VisionMode.SINGLE_CALL:  # single call has no text to check against
            for i in untraceable_raws(normalized, raw):
                warnings.append(f"line {i} ({normalized.lines[i].raw!r}) not found in receipt text")

        return self._finish(normalized, raw, used_mode, warnings, usage_before, started)

    def _finish(
        self,
        normalized: NormalizedReceipt,
        raw: RawReceipt,
        mode: VisionMode | None,
        warnings: list[str],
        usage_before: Usage,
        started: float,
    ) -> ParsedReceipt:
        warnings.extend(line_warnings(normalized.lines))
        check = check_total(normalized.lines, normalized.total)
        if not check.ok:
            warnings.append(
                f"total check failed: lines sum to {check.computed}, receipt total "
                f"{check.declared}, {check.missing_totals} line(s) without amount"
            )
        after = self._usage_snapshot()
        stats = RunStats(
            llm_calls=after.calls - usage_before.calls,
            prompt_tokens=after.prompt_tokens - usage_before.prompt_tokens,
            completion_tokens=after.completion_tokens - usage_before.completion_tokens,
            seconds=round(time.perf_counter() - started, 2),
        )
        return ParsedReceipt(
            **normalized.model_dump(),
            source=raw.source,
            method=raw.method,
            mode=mode,
            check=check,
            stats=stats,
            warnings=warnings,
            raw_lines=raw.lines,
        )

    def _usage_snapshot(self) -> Usage:
        usage = getattr(self._client, "usage", None)
        if usage is None:
            return Usage()
        return Usage(usage.calls, usage.prompt_tokens, usage.completion_tokens)

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()
