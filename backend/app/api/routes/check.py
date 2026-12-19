from fastapi import APIRouter, Request

from app.api.dependencies import get_verification_service
from app.api.errors import AppError
from app.providers.interfaces import ProviderError
from app.schemas.check import CheckRequest, CheckResponse

router = APIRouter()


@router.post(
    "/check",
    response_model=CheckResponse,
    tags=["verification"],
)
async def check(request: Request, body: CheckRequest) -> CheckResponse:
    """Verify whether an AI-generated answer is grounded in the supplied context."""
    service = get_verification_service(request)
    try:
        return await service.verify(body)
    except ProviderError as exc:
        # Provider failures are never hidden as a verification result.
        raise AppError(
            status_code=502,
            code="PROVIDER_UNAVAILABLE",
            message=str(exc) or "AI provider is unavailable.",
        ) from exc
