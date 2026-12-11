"""OCR settings, read from the environment.

Any OpenAI-compatible endpoint works. Switching provider (Gemini for dev,
Scaleway Generative APIs later) is a config change, not a code change.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


@dataclass(frozen=True)
class OcrSettings:
    llm_base_url: str
    llm_api_key: str
    text_model: str
    vision_model: str
    timeout_s: float = 60.0
    max_retries: int = 4
    max_image_side: int = 2560
    pdf_render_scale: float = 2.5
    vision_mode: str = "two_step"  # or "single_call", see VisionMode

    @classmethod
    def from_env(cls) -> OcrSettings:
        key = os.environ.get("OCR_LLM_API_KEY", "")
        if not key:
            raise RuntimeError("OCR_LLM_API_KEY is not set")
        return cls(
            llm_base_url=os.environ.get("OCR_LLM_BASE_URL", GEMINI_BASE_URL),
            llm_api_key=key,
            text_model=os.environ.get("OCR_TEXT_MODEL", "gemini-2.5-flash"),
            vision_model=os.environ.get("OCR_VISION_MODEL", "gemini-2.5-flash"),
            timeout_s=float(os.environ.get("OCR_TIMEOUT_S", "60")),
            max_retries=int(os.environ.get("OCR_MAX_RETRIES", "4")),
            max_image_side=int(os.environ.get("OCR_MAX_IMAGE_SIDE", "2560")),
            pdf_render_scale=float(os.environ.get("OCR_PDF_RENDER_SCALE", "2.5")),
            vision_mode=os.environ.get("OCR_VISION_MODE", "two_step"),
        )
