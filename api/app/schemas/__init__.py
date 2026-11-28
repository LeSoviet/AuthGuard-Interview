"""API request/response contracts (frozen after phase 0, PLAN.md section 3).

One module per resource; the routes module imports from here. No business logic:
these are data shapes for the wire.
"""

from app.schemas.billing import CheckoutResponse, PortalResponse
from app.schemas.check import CheckRequest, CheckRowResult, CheckRun, CsvRowError, RuleReason
from app.schemas.common import CheckOutcome, Evidence, Plan, QuotaExceededDetail, RuleId
from app.schemas.extraction import (
    AuthorizationPatch,
    DraftAuthorization,
    ExtractionRequest,
    IntFieldPatch,
    LineEvidence,
    LinePatch,
    PeriodFieldPatch,
    TextFieldPatch,
)
from app.schemas.me import MeResponse
from app.schemas.samples import SampleCsv, SampleLetter, SamplesResponse

__all__ = [
    "AuthorizationPatch",
    "CheckOutcome",
    "CheckRequest",
    "CheckRowResult",
    "CheckRun",
    "CheckoutResponse",
    "CsvRowError",
    "DraftAuthorization",
    "Evidence",
    "ExtractionRequest",
    "IntFieldPatch",
    "LineEvidence",
    "LinePatch",
    "MeResponse",
    "PeriodFieldPatch",
    "Plan",
    "PortalResponse",
    "QuotaExceededDetail",
    "RuleId",
    "RuleReason",
    "SampleCsv",
    "SampleLetter",
    "SamplesResponse",
    "TextFieldPatch",
]
