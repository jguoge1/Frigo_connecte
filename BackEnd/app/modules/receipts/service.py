"""Receipt photo -> articles found. No FastAPI in here, so it can be tested without a server."""

from __future__ import annotations

import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.core.config import Settings, settings
from app.modules.receipts.schemas import ReceiptScanResult, ScannedItem
from app.ocr import ReceiptPipeline
from app.ocr.config import OcrSettings
from app.ocr.schemas import LineKind, ParsedReceipt

# What the phone may send. HEIC (iPhone) also needs the optional `pillow-heif` package.
IMAGE_SUFFIXES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
KNOWN_UNITS = {"unit", "kg", "l"}

ScanFn = Callable[[bytes, str], Awaitable[ParsedReceipt]]


class OcrNotConfiguredError(RuntimeError):
    """OCR_LLM_API_KEY is missing: the Gemini call cannot be made."""


def ocr_settings(app_settings: Settings) -> OcrSettings:
    if not app_settings.ocr_llm_api_key:
        raise OcrNotConfiguredError("OCR_LLM_API_KEY is not set")
    return OcrSettings(
        llm_base_url=app_settings.ocr_llm_base_url,
        llm_api_key=app_settings.ocr_llm_api_key,
        text_model=app_settings.ocr_text_model,
        vision_model=app_settings.ocr_vision_model,
        timeout_s=app_settings.ocr_timeout_s,
        vision_mode=app_settings.ocr_vision_mode,
    )


async def scan_image(data: bytes, suffix: str) -> ParsedReceipt:
    """Run the OCR cascade (Gemini) on one receipt photo. The photo is never kept."""
    pipeline = ReceiptPipeline.from_settings(ocr_settings(settings))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"receipt{suffix}"
            path.write_bytes(data)
            return await pipeline.extract(path)
    finally:
        await pipeline.aclose()


def to_scanned_items(receipt: ParsedReceipt) -> list[ScannedItem]:
    """Keep the purchased articles; drop discounts, deposits and fees."""
    items: list[ScannedItem] = []
    for line in receipt.lines:
        if line.kind is not LineKind.ITEM:
            continue
        name = (line.label or line.raw).strip()
        if not name:
            continue
        quantity = float(line.quantity) if line.quantity is not None and line.quantity > 0 else 1.0
        items.append(
            ScannedItem(
                name=name,
                quantity=quantity,
                unit=line.unit if line.unit in KNOWN_UNITS else None,
                unit_price=None if line.unit_price is None else float(line.unit_price),
                total_price=None if line.total is None else float(line.total),
                raw=line.raw,
            )
        )
    return items


def to_scan_result(
    receipt: ParsedReceipt, *, filename: str | None, content_type: str, size_bytes: int
) -> ReceiptScanResult:
    return ReceiptScanResult(
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        store=receipt.store,
        purchase_date=receipt.purchase_date,
        currency=receipt.currency,
        total=None if receipt.total is None else float(receipt.total),
        items=to_scanned_items(receipt),
        warnings=receipt.warnings,
    )
