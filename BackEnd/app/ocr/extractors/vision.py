"""Vision fallback: photos and scanned PDFs → text through a vision LLM.

The model only transcribes. Interpretation stays in the normalizer, so both
routes (native PDF text and vision) converge on the same second step.
Gemini during dev, Pixtral 12B on Scaleway later: same code, other config.
"""

from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from app.ocr.extractors.base import ExtractionError, UnsupportedFileError
from app.ocr.llm_client import ChatModel, strip_fences
from app.ocr.schemas import ExtractionMethod, RawReceipt

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}

TRANSCRIBE_SYSTEM = (
    "You are an OCR engine for shopping receipts. Transcribe the receipt text exactly as "
    "printed, line by line, top to bottom. Keep abbreviations, typos, spacing between "
    "columns and every number exactly as they appear. Do not translate, correct, "
    "summarise or add anything. Write unreadable characters as '?'. "
    "Output plain text only, no markdown, no commentary."
)
TRANSCRIBE_USER = "Transcribe this receipt."


def _open_image(path: Path) -> Image.Image:
    if path.suffix.lower() in {".heic", ".heif"}:
        try:
            from pillow_heif import register_heif_opener
        except ImportError as exc:
            raise UnsupportedFileError("HEIC needs the optional 'pillow-heif' package") from exc
        register_heif_opener()
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:
        raise ExtractionError(f"cannot open image: {exc}") from exc
    return ImageOps.exif_transpose(img)  # phone photos are often stored rotated


def _render_pdf(path: Path, scale: float) -> list[Image.Image]:
    try:
        pdf = pdfium.PdfDocument(path)
    except Exception as exc:
        raise ExtractionError(f"cannot read PDF: {exc}") from exc
    try:
        return [pdf[i].render(scale=scale).to_pil() for i in range(len(pdf))]
    finally:
        pdf.close()


def _downscale(img: Image.Image, max_side: int) -> Image.Image:
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return img


def to_data_url(img: Image.Image, quality: int = 90) -> str:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


class VisionExtractor:
    def __init__(self, client: ChatModel, model: str, max_side: int = 2560, pdf_scale: float = 2.5):
        self._client = client
        self._model = model
        self._max_side = max_side
        self._pdf_scale = pdf_scale

    async def load_images(self, path: Path) -> list[str]:
        """Photo or PDF pages → JPEG data URLs, ready to send to a vision model."""
        return await asyncio.to_thread(self._load, path)

    def _load(self, path: Path) -> list[str]:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            images = _render_pdf(path, self._pdf_scale)
        elif suffix in IMAGE_SUFFIXES:
            images = [_open_image(path)]
        else:
            raise UnsupportedFileError(f"unsupported file type: {suffix}")
        return [to_data_url(_downscale(img, self._max_side)) for img in images]

    async def extract(self, path: Path) -> RawReceipt:
        images = await self.load_images(path)
        text = await self._client.complete(
            model=self._model, system=TRANSCRIBE_SYSTEM, user_text=TRANSCRIBE_USER, images=images
        )
        lines = [ln.rstrip() for ln in strip_fences(text).splitlines() if ln.strip()]
        if not lines:
            raise ExtractionError("vision model returned no text")
        return RawReceipt(
            source=path.name, method=ExtractionMethod.VISION, pages=len(images), lines=lines
        )
