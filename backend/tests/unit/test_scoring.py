from app.domain.models import Claim, ClaimStatus, Verdict, VerificationResult
from app.domain.scoring import calculate_score, calculate_verdict


def test_calculate_score_all_supported():
    claims = [
        Claim(id="c1", text="a", status=ClaimStatus.SUPPORTED),
        Claim(id="c2", text="b", status=ClaimStatus.SUPPORTED),
        Claim(id="c3", text="c", status=ClaimStatus.SUPPORTED),
    ]
    assert calculate_score(claims) == 1.0


def test_calculate_score_mixed():
    claims = [
        Claim(id="c1", text="a", status=ClaimStatus.SUPPORTED),
        Claim(id="c2", text="b", status=ClaimStatus.CONTRADICTED),
        Claim(id="c3", text="c", status=ClaimStatus.UNSUPPORTED),
    ]
    assert calculate_score(claims) == 1 / 3


def test_calculate_score_none_supported():
    claims = [
        Claim(id="c1", text="a", status=ClaimStatus.CONTRADICTED),
        Claim(id="c2", text="b", status=ClaimStatus.UNSUPPORTED),
    ]
    assert calculate_score(claims) == 0.0


def test_calculate_score_no_claims():
    assert calculate_score([]) == 0.0


def test_calculate_verdict_all_supported():
    result = VerificationResult(
        id="v1",
        verdict=Verdict.GROUNDED,
        score=1.0,
        claims=[Claim(id="c1", text="a", status=ClaimStatus.SUPPORTED)],
    )
    assert calculate_verdict(result) == Verdict.GROUNDED


def test_calculate_verdict_partially_grounded():
    result = VerificationResult(
        id="v1",
        verdict=Verdict.PARTIALLY_GROUNDED,
        score=0.5,
        claims=[
            Claim(id="c1", text="a", status=ClaimStatus.SUPPORTED),
            Claim(id="c2", text="b", status=ClaimStatus.CONTRADICTED),
        ],
    )
    assert calculate_verdict(result) == Verdict.PARTIALLY_GROUNDED


def test_calculate_verdict_not_grounded():
    result = VerificationResult(
        id="v1",
        verdict=Verdict.NOT_GROUNDED,
        score=0.0,
        claims=[Claim(id="c1", text="a", status=ClaimStatus.CONTRADICTED)],
    )
    assert calculate_verdict(result) == Verdict.NOT_GROUNDED


def test_calculate_verdict_unable_to_verify():
    result = VerificationResult(
        id="v1",
        verdict=Verdict.UNABLE_TO_VERIFY,
        score=0.0,
        claims=[],
    )
    assert calculate_verdict(result) == Verdict.UNABLE_TO_VERIFY
