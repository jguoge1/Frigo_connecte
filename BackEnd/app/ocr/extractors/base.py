"""Extractor contract — the equivalent of Facturia's swappable OCR backend."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.ocr.schemas import RawReceipt


class ExtractionError(Exception):
    """The extractor could not produce text from the file."""


class UnusableTextError(ExtractionError):
    """The PDF has no usable text layer; the pipeline falls back to vision."""


class UnsupportedFileError(ExtractionError):
    pass


class Extractor(Protocol):
    async def extract(self, path: Path) -> RawReceipt: ...
