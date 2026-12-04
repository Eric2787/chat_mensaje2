"""FastAPI composition root."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.application.services import AdminService, AuthService
from app.config.settings import Settings
from app.domain.models import (
    AccountLockedError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DatabaseUnavailableError,
    DomainError,
    NotFoundError,
    UserStatus,
    ValidationError,
)
from app.infrastructure.logging import configure_logging
from app.infrastructure.oracle import OraclePool, OracleUOW
from app.infrastructure.security import Argon2Hasher, RS256TokenService, SystemClock
from app.infrastructure.sqlite_store import SqlitePool, SqliteUOW
from app.presentation.api import build_router
from app.presentation.middleware import SecurityMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.validate()
    configure_logging()

    if settings.db_mode.lower() == "oracle":
        pool = OraclePool(settings)
        factory = lambda: OracleUOW(pool)
    else:
        pool = SqlitePool(settings)
        factory = lambda: SqliteUOW(pool)

    clock = SystemClock()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool.open()
        yield
        pool.close()

    app = FastAPI(title="Authentication Service", version="1.0.0", lifespan=lifespan)
    tokens = RS256TokenService(
        settings.jwt_private_key_path,
        settings.jwt_public_key_path,
        settings.jwt_issuer,
        settings.jwt_audience,
        settings.jwt_kid,
        settings.refresh_hmac_secret,
        settings.access_token_minutes,
    )
    app.state.settings = settings
    app.state.pool = pool
    app.state.tokens = tokens
    app.state.auth = AuthService(
        factory,
        Argon2Hasher(),
        tokens,
        clock,
        access_minutes=settings.access_token_minutes,
        refresh_days=settings.refresh_token_days,
        max_attempts=settings.max_login_attempts,
        window_minutes=settings.login_attempt_window_minutes,
        lock_minutes=settings.account_lock_minutes,
        initial_status=UserStatus(settings.initial_user_status),
    )
    app.state.admin = AdminService(factory, clock)

    app.add_middleware(SecurityMiddleware, max_bytes=settings.request_max_bytes)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=list(settings.trusted_hosts)
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
    )
    app.include_router(build_router())

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        mapping = {
            AuthenticationError: (401, "INVALID_CREDENTIALS"),
            AuthorizationError: (403, "FORBIDDEN"),
            NotFoundError: (404, "NOT_FOUND"),
            ConflictError: (409, "CONFLICT"),
            ValidationError: (422, "VALIDATION_ERROR"),
            AccountLockedError: (423, "ACCOUNT_LOCKED"),
            DatabaseUnavailableError: (503, "DATABASE_UNAVAILABLE"),
        }
        status_code, code = mapping.get(type(exc), (400, "DOMAIN_ERROR"))
        msg = (
            "Las credenciales proporcionadas no son válidas."
            if isinstance(exc, AuthenticationError)
            else str(exc)
        )
        return JSONResponse(
            {
                "error": {
                    "code": code,
                    "message": msg,
                    "correlation_id": request.state.correlation_id,
                    "details": [],
                }
            },
            status_code=status_code,
        )

    return app


app = create_app()
