from app.domain.models import Claim, ClaimStatus, Verdict, VerificationResult


def calculate_score(claims: list[Claim]) -> float:
    """Deterministic score: supported claims / total factual claims.

    Returns 0.0 when there are no verifiable claims.
    """
    total = len(claims)
    if total == 0:
        return 0.0
    supported = sum(1 for c in claims if c.status == ClaimStatus.SUPPORTED)
    return supported / total


def calculate_verdict(result: VerificationResult) -> Verdict:
    """Derive the overall verdict from claims and score.

    - All claims supported            -> grounded
    - Some supported + some not       -> partially_grounded
    - No claims supported             -> not_grounded
    - unable_to_verify forced result  -> unable_to_verify
    """
    if result.verdict == Verdict.UNABLE_TO_VERIFY:
        return Verdict.UNABLE_TO_VERIFY

    if not result.claims:
        return Verdict.UNABLE_TO_VERIFY

    supported = sum(1 for c in result.claims if c.status == ClaimStatus.SUPPORTED)
    total = len(result.claims)

    if supported == total:
        return Verdict.GROUNDED
    if supported == 0:
        return Verdict.NOT_GROUNDED
    return Verdict.PARTIALLY_GROUNDED
