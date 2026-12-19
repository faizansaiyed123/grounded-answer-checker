def retrieve_evidence(context: str, claim: str) -> str:
    """Retrieve relevant evidence for a claim from the context.

    For small contexts the full context is sufficient evidence.
    Larger-context chunking/retrieval is introduced in Phase 10.
    """
    return context
