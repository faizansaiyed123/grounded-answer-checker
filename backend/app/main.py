import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.api.errors import AppError
from app.api.routes.api_keys import router as api_keys_router
from app.api.routes.auth import router as auth_router
from app.api.routes.check import router as check_router
from app.core.config import settings
from app.schemas.error import ErrorDetail, ErrorResponse

app = FastAPI(
    title="Grounded Answer Checker",
    description="API-first verification layer for AI-generated answers.",
    version="0.1.0",
)

app.state.provider = None
app.state.verification_service = None
app.state.settings = settings

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.CORS_ALLOWED_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request.state.request_id = str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=ErrorDetail(
                code=exc.code,
                message=exc.message,
                request_id=getattr(request.state, "request_id", None),
            )
        ).model_dump(),
    )


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    """Return application alive status."""
    return {"status": "ok"}


app.include_router(check_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(api_keys_router, prefix="/api")
