"""Minimal async client for OpenAI-compatible chat endpoints.

Kept deliberately small so it can be replaced by the project-wide LLM provider
abstraction (SCRUM-103) without touching the rest of the OCR module: anything
implementing `ChatModel` fits.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from openai import AsyncOpenAI


class ChatModel(Protocol):
    async def complete(
        self,
        *,
        model: str,
        system: str,
        user_text: str,
        images: Sequence[str] = (),
        json_mode: bool = False,
    ) -> str: ...


@dataclass
class Usage:
    """Running totals, read by the pipeline to measure each extraction."""

    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str, timeout_s: float = 60.0, max_retries: int = 4):
        # max_retries: the SDK backs off on 429 / 5xx — matters with free-tier quotas
        self._client = AsyncOpenAI(
            base_url=base_url, api_key=api_key, timeout=timeout_s, max_retries=max_retries
        )
        self.usage = Usage()

    async def complete(
        self,
        *,
        model: str,
        system: str,
        user_text: str,
        images: Sequence[str] = (),
        json_mode: bool = False,
    ) -> str:
        user_content: Any = user_text
        if images:
            user_content = [{"type": "text", "text": user_text}] + [
                {"type": "image_url", "image_url": {"url": url}} for url in images
            ]
        extra: dict[str, Any] = {}
        if json_mode:
            extra["response_format"] = {"type": "json_object"}
        response = await self._client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            temperature=0,
            **extra,
        )
        self.usage.calls += 1
        if response.usage:
            self.usage.prompt_tokens += response.usage.prompt_tokens or 0
            self.usage.completion_tokens += response.usage.completion_tokens or 0
        return response.choices[0].message.content or ""

    async def aclose(self) -> None:
        await self._client.close()


_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")


def strip_fences(text: str) -> str:
    return _FENCE.sub("", text.strip())


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object, tolerating code fences and surrounding chatter."""
    cleaned = strip_fences(text)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in model output")
    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("model output is not a JSON object")
    return data
