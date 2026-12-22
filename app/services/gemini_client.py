"""A small shared Gemini caller for questions and photos. Backend only.

Callers own consent, caching and budgets. Errors are raised as GeminiError with a safe message: the API
key and the raw provider response are never included.
"""
import asyncio
from datetime import date

import httpx

from app.core.config import settings

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Temporary overload or rate limiting: worth a short retry. Anything else (a bad request, a bad key) is not.
RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 3


class GeminiError(Exception):
    """A safe, presentable reason why Gemini could not answer."""


class DailyBudget:
    """A per-server daily counter protecting the free tier."""

    def __init__(self, limit) -> None:
        self._limit = limit            # a callable, so settings changes (and tests) take effect
        self._day, self._used = "", 0

    def spend(self) -> None:
        today = date.today().isoformat()
        if self._day != today:
            self._day, self._used = today, 0
        if self._used >= self._limit():
            raise GeminiError("Today's free AI allowance for this feature is used up.")
        self._used += 1

    def reset(self) -> None:
        self._day, self._used = "", 0


def configured() -> bool:
    return bool(settings.GEMINI_API_KEY)


async def generate(parts: list[dict], max_tokens: int = 700, json_output: bool = False) -> str:
    """One request. `parts` are Gemini content parts: {"text": ...} or {"inline_data": {...}}."""
    if not configured():
        raise GeminiError("AI answering is not set up on this server.")
    config: dict = {"temperature": 0, "maxOutputTokens": max_tokens}
    if json_output:
        config["responseMimeType"] = "application/json"
    try:
        for attempt in range(ATTEMPTS):
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
                response = await client.post(URL.format(model=settings.GEMINI_MODEL),
                                             json={"contents": [{"parts": parts}], "generationConfig": config},
                                             headers={"x-goog-api-key": settings.GEMINI_API_KEY})
            if response.status_code in RETRY_STATUS and attempt < ATTEMPTS - 1:
                await asyncio.sleep(1.5 * (attempt + 1))      # brief, bounded: the caller is a waiting visitor
                continue
            break
        response.raise_for_status()
        reply = response.json()["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in reply).replace("\x00", "").strip()
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise GeminiError("The AI could not answer right now.") from None
    if not text:
        raise GeminiError("The AI returned no answer.")
    return text
