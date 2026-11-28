"""GET /api/samples: synthetic letters and CSVs; one click loads each in the UI."""

from fastapi import APIRouter

from app.samples.golden import (
    GOLDEN_CSV_ID,
    GOLDEN_CSV_TITLE,
    GOLDEN_LETTER_ID,
    GOLDEN_LETTER_TITLE,
    golden_csv,
    golden_letter,
)
from app.samples.library import library_cases
from app.schemas.samples import SampleCsv, SampleLetter, SamplesResponse

router = APIRouter(tags=["samples"])


@router.get("/samples")
async def get_samples() -> SamplesResponse:
    letters = [SampleLetter(id=GOLDEN_LETTER_ID, title=GOLDEN_LETTER_TITLE, text=golden_letter())]
    letters.extend(
        SampleLetter(id=case.id, title=f"{case.title} ({case.category})", text=case.text)
        for case in library_cases()
    )
    return SamplesResponse(
        letters=letters,
        csvs=[SampleCsv(id=GOLDEN_CSV_ID, title=GOLDEN_CSV_TITLE, content=golden_csv())],
    )
