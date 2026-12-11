"""Receipt → structured lines with abbreviations expanded (LLM).

Two entry points sharing one set of rules:
- `normalize(raw)`: text from the native PDF layer or a vision transcription
  (two-step mode). Every `raw` returned must be found in the text, otherwise
  the pipeline flags it.
- `normalize_images(images)`: single-call mode, the vision model reads the photo
  and returns the JSON directly. No text to check `raw` against.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from pydantic import ValidationError

from app.ocr.llm_client import ChatModel, parse_json_object
from app.ocr.schemas import NormalizedReceipt, RawReceipt

_RULES = """\
You structure shopping receipts (French or English, sometimes other languages).
{input} Return ONE JSON object:

{
  "language": ISO 639-1 code of the receipt, e.g. "fr" or "en",
  "store": store name or null,
  "purchase_date": "YYYY-MM-DD" or null,
  "currency": ISO 4217 code, e.g. "EUR", "GBP", "USD", or null,
  "total": amount due for the whole receipt (number) or null,
  "lines": [
    {
      "raw": product text copied EXACTLY from the receipt line, character for character,
      "label": readable product name with abbreviations expanded, in the receipt's language,
      "kind": "item" | "discount" | "deposit" | "other",
      "quantity": number or null,
      "unit": "unit" | "kg" | "l" | null,
      "unit_price": number or null,
      "total": line amount (number) or null
    }
  ]
}

Rules:
- Output one entry per purchased article, discount, deposit or fee, in receipt order.
- Never invent articles. If a label abbreviation is unclear, keep your best readable guess
  but never add brand, flavour or size that is not printed.
- "raw" is only the product text (without price columns), copied exactly as printed.
- Expand abbreviations: "BRIOCH.TRANCH" -> "Brioche tranchée",
  "YAOURT NAT.X4" -> "Yaourt nature x4",
  "WHL MLK 2PT" -> "Whole milk 2 pints". Keep sizes and counts that are printed.
- Items spread over several lines (e.g. "2 x 1,25" under the product, or weight lines like
  "0,532 kg x 3,99 EUR/kg") are ONE entry: take quantity, unit and unit_price from them.
- If no quantity is printed, quantity is 1 and unit_price equals total.
- kind "item": any purchased article, food or not. "discount": promotions, coupons, loyalty
  discounts — total as a NEGATIVE number. "deposit": bottle/packaging deposit.
  "other": counted in the total but not an article (bag, fee).
- Skip lines that are not part of the purchase: header, address, VAT breakdown, payment
  method, change given, loyalty points balance, card numbers, footer.
- "total" is the final amount due (TOTAL / TOTAL TTC / A PAYER / BALANCE DUE), before payment.
- Numbers use a dot as decimal separator, no currency symbol.
- Output JSON only.
"""
NORMALIZE_SYSTEM = _RULES.replace("{input}", "You receive the receipt as plain text lines.")
NORMALIZE_IMAGE_SYSTEM = _RULES.replace(
    "{input}",
    "You receive one or more photos or scans of the receipt (one per page). Read it carefully: "
    "thermal paper may be faded, creased or photographed at an angle.",
)
IMAGE_USER = "Structure this receipt."

MAX_ATTEMPTS = 2
_WS = re.compile(r"\s+")


def _squash(text: str) -> str:
    return _WS.sub(" ", text).strip().casefold()


def untraceable_raws(result: NormalizedReceipt, raw: RawReceipt) -> list[int]:
    """Indices of lines whose `raw` does not appear in the extracted text."""
    haystack = _squash(raw.text)
    return [i for i, line in enumerate(result.lines) if _squash(line.raw) not in haystack]


class Normalizer:
    def __init__(self, client: ChatModel, model: str, vision_model: str | None = None):
        self._client = client
        self._model = model
        self._vision_model = vision_model or model

    async def normalize(self, raw: RawReceipt) -> NormalizedReceipt:
        user = "Receipt text:\n<<<\n" + raw.text + "\n>>>"
        return await self._complete_json(self._model, NORMALIZE_SYSTEM, user, ())

    async def normalize_images(self, images: Sequence[str]) -> NormalizedReceipt:
        return await self._complete_json(
            self._vision_model, NORMALIZE_IMAGE_SYSTEM, IMAGE_USER, images
        )

    async def _complete_json(
        self, model: str, system: str, user: str, images: Sequence[str]
    ) -> NormalizedReceipt:
        last_error: Exception | None = None
        for _ in range(MAX_ATTEMPTS):
            output = await self._client.complete(
                model=model, system=system, user_text=user, images=images, json_mode=True
            )
            try:
                return NormalizedReceipt.model_validate(parse_json_object(output))
            except (ValueError, ValidationError, json.JSONDecodeError) as exc:
                last_error = exc
                user += (
                    "\n\nYour previous answer was invalid "
                    f"({str(exc)[:300]}). Answer again with valid JSON only."
                )
        raise ValueError(f"normalizer failed after {MAX_ATTEMPTS} attempts: {last_error}")
