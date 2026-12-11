"""Data contracts of the OCR pipeline.

`ParsedReceipt` is the output the DB layer will consume later. Money is Decimal,
never float. Lenient validators absorb the usual LLM / receipt formatting noise
("1,99", "2.50-", "€3.10").
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field


def to_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not a number")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        s = value.strip()
        for ch in (" ", " ", "€", "$", "£", "EUR", "eur"):
            s = s.replace(ch, "")
        if "," in s and "." in s:
            # "1.234,56" (FR) vs "1,234.56" (EN): the last separator is the decimal one
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
        if s.endswith("-"):  # receipts often print discounts as "1.50-"
            s = "-" + s[:-1]
        try:
            return Decimal(s)
        except InvalidOperation as exc:
            raise ValueError(f"not a number: {value!r}") from exc
    raise ValueError(f"not a number: {value!r}")


def to_date(value: Any) -> date | None:
    if value is None or value == "" or isinstance(value, date):
        return value or None
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None  # a bad date must not discard the whole receipt


Money = Annotated[Decimal | None, BeforeValidator(to_decimal)]
LenientDate = Annotated[date | None, BeforeValidator(to_date)]


class ExtractionMethod(StrEnum):
    PDF_TEXT = "pdf_text"
    VISION = "vision"


class VisionMode(StrEnum):
    """How photos and scanned PDFs are processed (native PDFs always use text)."""

    TWO_STEP = "two_step"  # vision transcription, then text normalization
    SINGLE_CALL = "single_call"  # one vision call returns the structured JSON


class RunStats(BaseModel):
    """Cost and latency of one extraction, for comparing modes."""

    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0


class LineKind(StrEnum):
    ITEM = "item"  # any purchased article, food or not
    DISCOUNT = "discount"  # promotion, coupon, loyalty discount
    DEPOSIT = "deposit"  # bottle / packaging deposit
    OTHER = "other"  # counted in the total but not an article (bag, fee)


def to_kind(value: Any) -> LineKind:
    try:
        return LineKind(str(value).strip().lower())
    except ValueError:
        return LineKind.OTHER


class RawReceipt(BaseModel):
    """Step 1 output: the receipt as text lines, before any interpretation."""

    source: str
    method: ExtractionMethod
    pages: int
    lines: list[str]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


class ReceiptLine(BaseModel):
    raw: str = Field(description="Product line exactly as printed on the receipt")
    label: str = Field(description="Readable name, abbreviations expanded")
    kind: Annotated[LineKind, BeforeValidator(to_kind)] = LineKind.ITEM
    quantity: Money = None
    unit: str | None = Field(default=None, description="'unit', 'kg' or 'l'")
    unit_price: Money = None
    total: Money = None


class TotalCheck(BaseModel):
    computed: Decimal
    declared: Decimal | None
    gap: Decimal | None
    missing_totals: int
    ok: bool


class NormalizedReceipt(BaseModel):
    """Step 2 output, as returned by the LLM."""

    language: str | None = None
    store: str | None = None
    purchase_date: LenientDate = None
    currency: str | None = None
    total: Money = None
    lines: list[ReceiptLine] = Field(default_factory=list)


class ParsedReceipt(NormalizedReceipt):
    """Final pipeline output — the contract for the future DB layer."""

    source: str
    method: ExtractionMethod
    mode: VisionMode | None = Field(default=None, description="None for native PDF text")
    check: TotalCheck
    stats: RunStats = Field(default_factory=RunStats)
    warnings: list[str] = Field(default_factory=list)
    raw_lines: list[str] = Field(default_factory=list)


class TruthReceipt(NormalizedReceipt):
    """Hand-checked ground truth of a dataset receipt (truth.json)."""

    verified: bool = False
