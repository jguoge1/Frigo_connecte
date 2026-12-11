"""Native PDF text extraction (no OCR, no LLM, no cost).

pdfplumber gives word-level coordinates, like PdfPig. Words are regrouped into
visual lines by vertical position, and horizontal gaps are kept as spaces so the
price column stays aligned for the normalizer.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import pdfplumber

from app.ocr.extractors.base import ExtractionError, UnusableTextError
from app.ocr.schemas import ExtractionMethod, RawReceipt

PRICE_RE = re.compile(r"-?\d+[.,]\d{2}(?!\d)")
MIN_CHARS = 40
MIN_PRICES = 2
MIN_PRINTABLE_RATIO = 0.95
MAX_GAP_SPACES = 30


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float


def words_to_lines(words: list[Word], y_tolerance: float | None = None) -> list[str]:
    """Group words into lines by `top`, ordered left to right, gaps kept as spaces."""
    words = [w for w in words if w.text.strip()]
    if not words:
        return []

    line_height = median(w.bottom - w.top for w in words) or 1.0
    tol = y_tolerance if y_tolerance is not None else line_height * 0.5
    char_width = median((w.x1 - w.x0) / len(w.text) for w in words) or 1.0

    rows: list[list[Word]] = []
    row_top = 0.0
    for w in sorted(words, key=lambda w: (w.top, w.x0)):
        if rows and abs(w.top - row_top) <= tol:
            rows[-1].append(w)
            row_top = sum(x.top for x in rows[-1]) / len(rows[-1])
        else:
            rows.append([w])
            row_top = w.top

    lines: list[str] = []
    for row in rows:
        row.sort(key=lambda w: w.x0)
        parts = [row[0].text]
        for prev, cur in zip(row, row[1:], strict=False):
            gap = cur.x0 - prev.x1
            spaces = 1
            if gap > char_width * 1.5:
                spaces = min(MAX_GAP_SPACES, max(2, round(gap / char_width)))
            parts.append(" " * spaces + cur.text)
        line = "".join(parts).rstrip()
        if line:
            lines.append(line)
    return lines


def check_usable(lines: list[str]) -> str | None:
    """Return None if the text layer looks like a real receipt, else the reason."""
    text = "\n".join(lines)
    body = re.sub(r"\s", "", text)
    if len(body) < MIN_CHARS:
        return f"too little text ({len(body)} chars)"
    if "(cid:" in text or "�" in text:
        return "unmapped glyphs in text layer"
    printable = sum(ch.isprintable() for ch in body) / len(body)
    if printable < MIN_PRINTABLE_RATIO:
        return f"garbled text ({printable:.0%} printable)"
    prices = len(PRICE_RE.findall(text))
    if prices < MIN_PRICES:
        return f"only {prices} price(s) found"
    return None


class PdfTextExtractor:
    async def extract(self, path: Path) -> RawReceipt:
        return await asyncio.to_thread(self._extract_sync, path)

    def _extract_sync(self, path: Path) -> RawReceipt:
        try:
            with pdfplumber.open(path) as pdf:
                lines: list[str] = []
                for page in pdf.pages:
                    words = [
                        Word(w["text"], w["x0"], w["x1"], w["top"], w["bottom"])
                        for w in page.extract_words(x_tolerance=1.5, y_tolerance=2)
                    ]
                    lines.extend(words_to_lines(words))
                pages = len(pdf.pages)
        except Exception as exc:  # pdfminer raises a zoo of exception types
            raise ExtractionError(f"cannot read PDF: {exc}") from exc

        reason = check_usable(lines)
        if reason:
            raise UnusableTextError(reason)
        return RawReceipt(
            source=path.name, method=ExtractionMethod.PDF_TEXT, pages=pages, lines=lines
        )
