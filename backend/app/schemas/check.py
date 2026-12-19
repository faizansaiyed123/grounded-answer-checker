from pydantic import BaseModel, Field


class CheckRequest(BaseModel):
    context: str = Field(
        min_length=1,
        description="Source context/evidence to verify the answer against.",
    )
    answer: str = Field(
        min_length=1,
        description="AI-generated answer to verify.",
    )


class ClaimOut(BaseModel):
    id: str
    text: str
    status: str
    evidence: str | None = None


class CheckResponse(BaseModel):
    id: str
    verdict: str
    score: float = Field(ge=0.0, le=1.0)
    claims: list[ClaimOut]
    created_at: str
