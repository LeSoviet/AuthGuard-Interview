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
from app.schemas.samples import SampleCsv, SampleLetter, SamplesResponse

router = APIRouter(tags=["samples"])


@router.get("/samples")
async def get_samples() -> SamplesResponse:
    return SamplesResponse(
        letters=[
            SampleLetter(id=GOLDEN_LETTER_ID, title=GOLDEN_LETTER_TITLE, text=golden_letter())
        ],
        csvs=[SampleCsv(id=GOLDEN_CSV_ID, title=GOLDEN_CSV_TITLE, content=golden_csv())],
    )
