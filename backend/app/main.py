from fastapi import FastAPI

app = FastAPI(
    title="Grounded Answer Checker",
    description="API-first verification layer for AI-generated answers.",
    version="0.1.0",
)


@app.get("/api/v1/health", tags=["health"])
def health() -> dict[str, str]:
    """Return application alive status."""
    return {"status": "ok"}
