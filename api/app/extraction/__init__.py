"""Model extraction layer: protocol, fake fixtures, Groq stub and strict schema transform."""

from app.extraction.fake import FakeExtractor
from app.extraction.groq_client import GroqExtractor
from app.extraction.provider import (
    ExtractedField,
    ExtractedLine,
    ExtractedPayload,
    Extractor,
    Period,
)
from app.settings import Settings

__all__ = [
    "ExtractedField",
    "ExtractedLine",
    "ExtractedPayload",
    "Extractor",
    "FakeExtractor",
    "GroqExtractor",
    "Period",
    "build_extractor",
]


def build_extractor(settings: Settings) -> Extractor:
    """Build the extractor configured for these settings."""
    if settings.extractor == "fake":
        return FakeExtractor(app_env=settings.app_env)
    return GroqExtractor(settings)
