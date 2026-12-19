import re


def extract_claim_texts(answer: str) -> list[str]:
    """Decompose an answer into factual claim texts.

    Keeps it simple: split on sentence boundaries and treat each
    substantive sentence as a claim. Stylistic fragments are dropped.
    """
    if not answer or not answer.strip():
        return []

    raw_sentences = re.split(r"(?<=[.!?])\s+", answer.strip())

    claims: list[str] = []
    for sentence in raw_sentences:
        text = sentence.strip()
        if not text:
            continue
        if len(text) < 3:
            continue
        claims.append(text)

    return claims
