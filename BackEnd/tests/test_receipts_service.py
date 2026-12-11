"""Receipt photo -> articles found. No network: the Gemini model is replaced by a fake."""

import asyncio
import json

import pytest
from PIL import Image

from app.core.config import Settings
from app.modules.receipts.service import (
    OcrNotConfiguredError,
    ocr_settings,
    to_scan_result,
    to_scanned_items,
)
from app.ocr import ReceiptPipeline
from app.ocr.extractors import PdfTextExtractor, VisionExtractor
from app.ocr.normalizer import Normalizer

TRANSCRIPTION = """\
CARREFOUR MARKET
YAOURT NAT.X4        2,10
POMMES GALA
0,532 kg x 3,99 EUR/kg   2,12
OEUFS x6
2 x 2,55             5,10
REMISE FIDELITE     -0,02
TOTAL                9,30
"""

STRUCTURED = {
    "language": "fr",
    "store": "Carrefour Market",
    "purchase_date": "2026-11-25",
    "currency": "EUR",
    "total": 9.30,
    "lines": [
        {"raw": "YAOURT NAT.X4", "label": "Yaourt nature x4", "kind": "item",
         "quantity": 1, "unit": "unit", "unit_price": 2.10, "total": 2.10},
        {"raw": "POMMES GALA", "label": "Pommes Gala", "kind": "item",
         "quantity": 0.532, "unit": "kg", "unit_price": 3.99, "total": 2.12},
        {"raw": "OEUFS x6", "label": "Oeufs x6", "kind": "item",
         "quantity": 2, "unit": "unit", "unit_price": 2.55, "total": 5.10},
        {"raw": "REMISE FIDELITE", "label": "Remise fidélité", "kind": "discount",
         "quantity": None, "unit": None, "unit_price": None, "total": -0.02},
    ],
}


class FakeChat:
    """Stands in for Gemini: plain text for the transcription, JSON for the structuring."""

    def __init__(self, structured: dict):
        self.structured = structured
        self.calls = 0

    async def complete(self, *, model, system, user_text, images=(), json_mode=False) -> str:
        self.calls += 1
        return json.dumps(self.structured) if json_mode else TRANSCRIPTION


def make_pipeline(chat: FakeChat) -> ReceiptPipeline:
    return ReceiptPipeline(
        pdf_extractor=PdfTextExtractor(),
        vision_extractor=VisionExtractor(chat, "fake"),
        normalizer=Normalizer(chat, "fake"),
        client=None,
    )


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "ticket.jpg"
    Image.new("RGB", (400, 900), "white").save(path, "JPEG")
    return path


def test_photo_gives_the_purchased_articles_only(photo):
    chat = FakeChat(STRUCTURED)
    receipt = asyncio.run(make_pipeline(chat).extract(photo))

    result = to_scan_result(receipt, filename="ticket.jpg", content_type="image/jpeg", size_bytes=1234)

    assert chat.calls == 2  # transcription, then structuring
    assert [i.name for i in result.items] == ["Yaourt nature x4", "Pommes Gala", "Oeufs x6"]
    assert [i.quantity for i in result.items] == [1.0, 0.532, 2.0]
    assert [i.unit for i in result.items] == ["unit", "kg", "unit"]
    assert result.items[1].unit_price == 3.99
    assert result.items[0].raw == "YAOURT NAT.X4"
    assert result.store == "Carrefour Market"
    assert str(result.purchase_date) == "2026-11-25"
    assert result.total == 9.30
    assert result.warnings == []
    assert result.size_bytes == 1234


def test_a_wrong_total_is_reported_but_the_articles_are_kept(photo):
    wrong = {**STRUCTURED, "total": 20.0}
    receipt = asyncio.run(make_pipeline(FakeChat(wrong)).extract(photo))

    result = to_scan_result(receipt, filename=None, content_type="image/jpeg", size_bytes=1)

    assert len(result.items) == 3
    assert any("total check failed" in w for w in result.warnings)


def test_missing_or_invalid_quantity_becomes_one(photo):
    messy = {
        **STRUCTURED,
        "lines": [
            {"raw": "LAIT", "label": "Lait", "kind": "item", "quantity": None, "unit": "bottle"},
            {"raw": "PAIN", "label": "", "kind": "item", "quantity": 0, "unit": None},
            {"raw": "SAC", "label": "Sac", "kind": "other", "quantity": 1},
        ],
    }
    receipt = asyncio.run(make_pipeline(FakeChat(messy)).extract(photo))

    items = to_scanned_items(receipt)

    assert [(i.name, i.quantity, i.unit) for i in items] == [("Lait", 1.0, None), ("PAIN", 1.0, None)]


def test_ocr_needs_an_api_key():
    with pytest.raises(OcrNotConfiguredError):
        ocr_settings(Settings(_env_file=None, ocr_llm_api_key=None))

    configured = ocr_settings(Settings(_env_file=None, ocr_llm_api_key="secret"))
    assert configured.llm_api_key == "secret"
    assert configured.vision_model == "gemini-2.5-flash"
