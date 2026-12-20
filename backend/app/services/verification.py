import uuid
from datetime import datetime, timezone

from app.db.models.verification import VerificationClaim, VerificationRequest
from app.db.session import async_session
from app.domain.models import Claim, ClaimStatus, Verdict, VerificationResult
from app.domain.scoring import calculate_score, calculate_verdict
from app.providers.interfaces import AIProvider, ProviderError
from app.schemas.check import CheckRequest, CheckResponse, ClaimOut
from app.services.extraction import extract_claim_texts
from app.services.retrieval import retrieve_evidence


def _build_prompt(claim: str, evidence: str) -> str:
    return (
        "You are a verification classifier. Given the evidence and the claim, "
        "classify the claim as exactly one of: supported, contradicted, unsupported.\n\n"
        f"Evidence: {evidence}\n"
        f"Claim: {claim}\n\n"
        "Respond with only one word: supported, contradicted, or unsupported."
    )


def _parse_status(text: str) -> ClaimStatus:
    normalized = text.strip().lower()
    for status in ClaimStatus:
        if status.value == normalized:
            return status
    raise ValueError(f"unparseable claim status: {text!r}")


class VerificationService:
    def __init__(self, provider: AIProvider) -> None:
        self.provider = provider

    async def verify(
        self, request: CheckRequest, user_id: uuid.UUID | None = None
    ) -> CheckResponse:
        claim_texts = extract_claim_texts(request.answer)

        # No verifiable claims -> cannot verify meaningfully.
        if not claim_texts:
            return CheckResponse(
                id=str(uuid.uuid4()),
                verdict=Verdict.UNABLE_TO_VERIFY,
                score=0.0,
                claims=[],
                created_at=datetime.now(timezone.utc).isoformat(),
            )

        domain_claims: list[Claim] = []
        for index, claim_text in enumerate(claim_texts):
            evidence = retrieve_evidence(request.context, claim_text)
            try:
                raw = await self.provider.generate(
                    prompt=_build_prompt(claim_text, evidence), temperature=0.0
                )
                status = _parse_status(raw)
            except ProviderError:
                # Provider failures are never reported as a successful verdict.
                return CheckResponse(
                    id=str(uuid.uuid4()),
                    verdict=Verdict.UNABLE_TO_VERIFY,
                    score=0.0,
                    claims=[],
                    created_at=datetime.now(timezone.utc).isoformat(),
                )
            domain_claims.append(
                Claim(
                    id=f"claim-{index + 1}",
                    text=claim_text,
                    status=status,
                    evidence=evidence,
                )
            )

        score = calculate_score(domain_claims)
        result = VerificationResult(
            id=str(uuid.uuid4()),
            verdict=Verdict.PARTIALLY_GROUNDED,  # placeholder; calculate_verdict overrides
            score=score,
            claims=domain_claims,
        )
        verdict = calculate_verdict(result)

        await self._persist(verdict, score, domain_claims, user_id=user_id)

        return CheckResponse(
            id=str(uuid.uuid4()),
            verdict=verdict,
            score=score,
            claims=[
                ClaimOut(
                    id=c.id,
                    text=c.text,
                    status=c.status.value,
                    evidence=c.evidence,
                )
                for c in domain_claims
            ],
            created_at=datetime.now(timezone.utc).isoformat(),
        )

    async def _persist(
        self,
        verdict: Verdict,
        score: float,
        claims: list[Claim],
        user_id: uuid.UUID | None = None,
    ) -> None:
        async with async_session() as session:
            request_row = VerificationRequest(user_id=user_id, verdict=verdict.value, score=score)
            session.add(request_row)
            await session.flush()
            for claim in claims:
                session.add(
                    VerificationClaim(
                        verification_request_id=request_row.id,
                        claim_text=claim.text,
                        status=claim.status.value,
                        evidence=claim.evidence,
                    )
                )
            await session.commit()
