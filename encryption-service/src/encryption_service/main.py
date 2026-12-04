from contextlib import asynccontextmanager
import logging
import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from encryption_service.application.use_cases import DecryptUseCase, EncryptUseCase
from encryption_service.config import Settings
from encryption_service.domain.exceptions import (
    EncryptionError,
    InvalidCiphertextError,
    PayloadTooLargeError,
)
from encryption_service.infrastructure.aes_gcm import Aes256GcmCipher
from encryption_service.infrastructure.local_key_provider import LocalKeyProvider
from encryption_service.infrastructure.sqlite_repository import SqliteOperationRepository
from encryption_service.presentation.api import router


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    logging.basicConfig(level=cfg.log_level)
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ]
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None
        if cfg.db_mode.lower() == "oracle":
            import oracledb
            from encryption_service.infrastructure.oracle_repository import (
                OracleOperationRepository,
            )

            pool = oracledb.create_pool(
                user=cfg.oracle_user,
                password=cfg.oracle_password,
                dsn=cfg.oracle_dsn,
                min=1,
                max=8,
                increment=1,
            )
            repo = OracleOperationRepository(pool)
        else:
            repo = SqliteOperationRepository(cfg.sqlite_db_path)

        keys = LocalKeyProvider(cfg.encryption_master_key_b64)
        cipher = Aes256GcmCipher()
        app.state.encrypt = EncryptUseCase(keys, repo, cipher, cfg.max_payload_bytes)
        app.state.decrypt = DecryptUseCase(keys, repo, cipher, cfg.max_payload_bytes)
        try:
            yield
        finally:
            if pool is not None:
                pool.close(force=True)

    app = FastAPI(
        title="Encryption Service",
        version="1.0.0",
        docs_url=None if cfg.app_env == "production" else "/docs",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.get("/health")
    async def health():
        return {"status": "UP", "service": "encryption-service"}

    @app.exception_handler(EncryptionError)
    async def encryption_error(request: Request, exc: EncryptionError):
        correlation = request.headers.get("x-correlation-id", "unknown")
        status_code = (
            413
            if isinstance(exc, PayloadTooLargeError)
            else 422
            if isinstance(exc, InvalidCiphertextError)
            else 503
        )
        structlog.get_logger().warning(
            "encryption_request_failed",
            code=type(exc).__name__,
            correlation_id=correlation,
        )
        return JSONResponse(
            status_code=status_code,
            content={
                "code": type(exc).__name__,
                "message": str(exc),
                "correlation_id": correlation,
            },
        )

    return app


app = create_app()
