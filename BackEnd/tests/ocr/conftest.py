from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.ocr.llm_client import Usage


def show(title: str, **sections: object) -> None:
    """Print a readable trace of what the test fed in and got back.

    Visible with `pytest -s` (or in the failure report when a test fails).
    """
    print(f"\n  +-- {title}")
    for name, value in sections.items():
        if isinstance(value, (list, tuple)):
            print(f"  | {name}:")
            for item in value or ["(empty)"]:
                print(f"  |     {item}")
        else:
            print(f"  | {name}: {value}")
    print("  +--")


def show_receipt(receipt) -> dict[str, object]:
    """Sections describing a ParsedReceipt, for `show(**show_receipt(r))`."""
    return {
        "method": receipt.method.value,
        "store / date": f"{receipt.store} / {receipt.purchase_date}",
        "lines (raw -> label | kind | qty x unit_price = total)": [
            f"{line.raw!r:24} -> {line.label!r:26} | {line.kind.value:8} | "
            f"{line.quantity} x {line.unit_price} = {line.total}"
            for line in receipt.lines
        ],
        "total check": (
            f"lines sum {receipt.check.computed} vs receipt {receipt.check.declared} "
            f"-> {'OK' if receipt.check.ok else 'FAILED'}"
        ),
        "warnings": receipt.warnings,
    }


RECEIPT_LINES = [
    ("CARREFOUR MARKET", None),
    ("12/10/2026 18:42", None),
    ("BRIOCH.TRANCH.500G", "1,89"),
    ("YAOURT NAT.X4", "1,25"),
    ("  2 x 0,62", None),
    ("REMISE FIDELITE", "-0,30"),
    ("TOTAL", "2,84"),
    ("CB", "2,84"),
]


def _draw_receipt(c: canvas.Canvas, height: float) -> None:
    c.setFont("Courier", 9)
    y = height - 10 * mm
    for label, price in RECEIPT_LINES:
        c.drawString(4 * mm, y, label)
        if price:
            c.drawRightString(76 * mm, y, price)
        y -= 5 * mm


@pytest.fixture
def text_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "ticket.pdf"
    height = 80 * mm
    c = canvas.Canvas(str(path), pagesize=(80 * mm, height))
    _draw_receipt(c, height)
    c.save()
    return path


@pytest.fixture
def scanned_pdf(tmp_path: Path) -> Path:
    """A PDF that is only an image: no text layer, like a scan."""
    img = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(img).text((10, 10), "BRIOCHE 1,89", fill="black")
    path = tmp_path / "scan.pdf"
    c = canvas.Canvas(str(path), pagesize=(80 * mm, 80 * mm))
    c.drawImage(ImageReader(img), 0, 0, 80 * mm, 80 * mm)
    c.save()
    return path


@pytest.fixture
def photo(tmp_path: Path) -> Path:
    path = tmp_path / "photo.jpg"
    Image.new("RGB", (3000, 6000), "white").save(path)
    return path


NORMALIZED = {
    "language": "fr",
    "store": "Carrefour Market",
    "purchase_date": "2026-10-12",
    "currency": "EUR",
    "total": 2.84,
    "lines": [
        {
            "raw": "BRIOCH.TRANCH.500G",
            "label": "Brioche tranchée 500 g",
            "kind": "item",
            "quantity": 1,
            "unit": "unit",
            "unit_price": 1.89,
            "total": 1.89,
        },
        {
            "raw": "YAOURT NAT.X4",
            "label": "Yaourt nature x4",
            "kind": "item",
            "quantity": 2,
            "unit": "unit",
            "unit_price": "0,62",
            "total": "1,25",
        },
        {
            "raw": "REMISE FIDELITE",
            "label": "Remise fidélité",
            "kind": "discount",
            "quantity": None,
            "unit": None,
            "unit_price": None,
            "total": -0.30,
        },
    ],
}


class FakeClient:
    """Records calls; returns canned transcriptions / JSON; counts fake tokens.

    Fake token counts: 1000 per image + 1 per 4 characters of text, so cost
    comparisons between modes are deterministic in tests.
    """

    def __init__(self, normalized: dict | str = NORMALIZED, transcript: str = "VISION TEXT 1,00"):
        self.normalized = normalized
        self.transcript = transcript
        self.calls: list[dict] = []
        self.usage = Usage()

    async def aclose(self) -> None:
        pass

    def _count(self, system: str, user_text: str, images: Sequence[str], output: str) -> str:
        self.usage.calls += 1
        self.usage.prompt_tokens += 1000 * len(images) + (len(system) + len(user_text)) // 4
        self.usage.completion_tokens += len(output) // 4
        return output

    async def complete(
        self,
        *,
        model: str,
        system: str,
        user_text: str,
        images: Sequence[str] = (),
        json_mode: bool = False,
    ) -> str:
        self.calls.append({"model": model, "images": len(images), "json_mode": json_mode})
        if json_mode:
            n = self.normalized
            out = n if isinstance(n, str) else "```json\n" + json.dumps(n) + "\n```"
        else:
            out = self.transcript
        return self._count(system, user_text, images, out)
