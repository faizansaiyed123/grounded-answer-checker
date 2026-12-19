from app.domain.models import Claim, ClaimStatus, Verdict, VerificationResult


def test_claim_status_values():
    assert ClaimStatus.SUPPORTED == "supported"
    assert ClaimStatus.CONTRADICTED == "contradicted"
    assert ClaimStatus.UNSUPPORTED == "unsupported"


def test_verdict_values():
    assert Verdict.GROUNDED == "grounded"
    assert Verdict.PARTIALLY_GROUNDED == "partially_grounded"
    assert Verdict.NOT_GROUNDED == "not_grounded"
    assert Verdict.UNABLE_TO_VERIFY == "unable_to_verify"


def test_claim_creation():
    claim = Claim(
        id="c1",
        text="Acme was founded in 2015.",
        status=ClaimStatus.SUPPORTED,
        evidence="Acme was founded in 2015.",
    )
    assert claim.id == "c1"
    assert claim.status == ClaimStatus.SUPPORTED
    assert claim.evidence == "Acme was founded in 2015."


def test_verification_result_defaults():
    result = VerificationResult(id="v1", verdict=Verdict.PARTIALLY_GROUNDED, score=0.5, claims=[])
    assert result.id == "v1"
    assert result.score == 0.5
