from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_current_user, get_verification_service
from app.api.errors import AppError
from app.db.models.user import User
from app.providers.interfaces import ProviderError
from app.schemas.check import CheckRequest, CheckResponse

router = APIRouter()


@router.post(
    "/check",
    response_model=CheckResponse,
    tags=["verification"],
)
async def check(
    request: Request,
    body: CheckRequest,
    current_user: User = Depends(get_current_user),
) -> CheckResponse:
    """Verify whether an AI-generated answer is grounded in the supplied context."""
    service = get_verification_service(request)
    try:
        return await service.verify(body, user_id=current_user.id)
    except ProviderError as exc:
        # Provider failures are never hidden as a verification result.
        raise AppError(
            status_code=502,
            code="PROVIDER_UNAVAILABLE",
            message=str(exc) or "AI provider is unavailable.",
        ) from exc
