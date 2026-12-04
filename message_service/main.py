"""Composition root for Message Service (VM2)."""
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from application.use_cases.message_use_cases import (
    CreateMessage,
    DeleteMessage,
    ListConversationMessages,
    UpdateMessage,
)
from config.logging import configure_logging
from config.settings import get_settings
from infrastructure.integrations.http_adapters import (
    HttpAuditAdapter,
    HttpEncryptionAdapter,
    HttpGatewayPublisherAdapter,
    HttpHistoryAdapter,
    HttpMembershipAdapter,
)
from infrastructure.repositories.sqlite_message_repository import SqliteMessageRepository
from presentation.api.errors import install_error_handlers
from presentation.api.routes import router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None
        if settings.db_mode.lower() == "oracle":
            from infrastructure.database.oracle import OraclePool
            from infrastructure.repositories.oracle_message_repository import (
                OracleMessageRepository,
            )

            pool = OraclePool(settings)
            await pool.open()
            repo = OracleMessageRepository(pool)
        else:
            repo = SqliteMessageRepository(settings.sqlite_db_path)

        http_client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)
        encryption = HttpEncryptionAdapter(http_client, settings.encryption_base_url)
        membership = HttpMembershipAdapter(http_client, settings.user_base_url)
        history = HttpHistoryAdapter(
            http_client, settings.history_base_url, settings.service_auth_token
        )
        publisher = HttpGatewayPublisherAdapter(http_client, settings.gateway_base_url)
        audit = HttpAuditAdapter(
            http_client, settings.audit_base_url, settings.audit_api_key
        )

        app.state.create_message = CreateMessage(
            repo,
            encryption,
            membership,
            publisher,
            audit,
            settings.max_message_chars,
            history=history,
        )
        app.state.update_message = UpdateMessage(
            repo, encryption, history, publisher, audit, settings.max_message_chars
        )
        app.state.delete_message = DeleteMessage(
            repo, history, publisher, audit, encryption=encryption
        )
        app.state.list_messages = ListConversationMessages(repo, encryption)

        try:
            yield
        finally:
            await http_client.aclose()
            if pool is not None:
                await pool.close()

    app = FastAPI(title="Message Service", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    install_error_handlers(app)

    @app.get("/health", include_in_schema=False)
    async def health():
        return {"status": "UP", "service": "message-service"}

    @app.get("/health/live", include_in_schema=False)
    async def live():
        return {"status": "ok"}

    return app


app = create_app()
