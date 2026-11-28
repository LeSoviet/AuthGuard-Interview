"""Groq extractor stub. Lane B (phase 1) implements the real client.

Requirements it must honor (PLAN.md, Extraction):
- Groq strict JSON schema via app/extraction/transform.py;
- every field verified: quote must exist in the letter, code/units/auth inside;
- capped input length, timeout, retry-after honored (no streaming, no tools);
- reserved usage released on any failure.
"""

from __future__ import annotations

from app.extraction.provider import ExtractedPayload
from app.settings import Settings


class GroqExtractor:
    def __init__(self, settings: Settings) -> None:
        if settings.groq_api_key is None:
            message = "GROQ_API_KEY is required when EXTRACTOR=groq."
            raise RuntimeError(message)
        self._model = settings.groq_model
        self._api_key = settings.groq_api_key

    async def extract(self, text: str) -> ExtractedPayload:  # pragma: no cover
        message = "Groq extractor implemented by lane B (phase 1)"
        raise NotImplementedError(message)
