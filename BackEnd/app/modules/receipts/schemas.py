"""Contract of POST /fridge/scan-receipt: a receipt photo in, the articles found out.

Nothing is written to the inventory here. The app shows the articles, the user picks
the ones to keep, and the app then creates them with POST /households/{id}/inventory.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ScannedItem(BaseModel):
    name: str = Field(description="Readable product name, abbreviations expanded")
    quantity: float = Field(default=1, gt=0, description="Number of units, or weight/volume")
    unit: str | None = Field(default=None, description="'unit', 'kg' or 'l'; null when unknown")
    unit_price: float | None = None
    total_price: float | None = None
    raw: str = Field(description="Line as printed on the receipt, to help the user recognise it")


class ReceiptScanResult(BaseModel):
    status: Literal["parsed"] = "parsed"
    filename: str | None = None
    content_type: str
    size_bytes: int
    store: str | None = None
    purchase_date: date | None = None
    currency: str | None = None
    total: float | None = None
    items: list[ScannedItem] = Field(description="Purchased articles only (no discount, deposit or fee)")
    warnings: list[str] = Field(
        default_factory=list, description="Doubts raised by the OCR checks (total, unreadable line)"
    )
