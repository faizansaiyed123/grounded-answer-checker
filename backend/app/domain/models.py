from enum import Enum

from pydantic import BaseModel, Field


class ClaimStatus(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"


class Verdict(str, Enum):
    GROUNDED = "grounded"
    PARTIALLY_GROUNDED = "partially_grounded"
    NOT_GROUNDED = "not_grounded"
    UNABLE_TO_VERIFY = "unable_to_verify"


class Claim(BaseModel):
    id: str
    text: str = Field(min_length=1)
    status: ClaimStatus
    evidence: str | None = None


class VerificationResult(BaseModel):
    id: str
    verdict: Verdict
    score: float = Field(ge=0.0, le=1.0)
    claims: list[Claim] = []
