from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from gateway.application.use_cases.authenticate_session import AuthenticateSession
from gateway.application.use_cases.disconnect_session import DisconnectSession
from gateway.application.use_cases.send_message import SendMessage
from gateway.config.logging_setup import setup_logging
from gateway.config.settings import settings
from gateway.domain.ports.authentication_service import AuthenticationService
from gateway.domain.ports.message_service import MessageService
from gateway.infrastructure.auth.authentication_client import AuthenticationClient
from gateway.infrastructure.auth.fake_authentication_service import (
    FakeAuthenticationService,
)
from gateway.infrastructure.messages.fake_message_service import FakeMessageService
from gateway.infrastructure.messages.message_client import MessageClient
from gateway.infrastructure.sessions.in_memory_session_repository import (
    InMemorySessionRepository,
)
from gateway.presentation.websocket.connection_manager import ConnectionManager
from gateway.presentation.websocket.gateway_handler import GatewayHandler

setup_logging(settings.log_level)

auth_http_client = httpx.AsyncClient(base_url=settings.auth_service_url, timeout=3.0)
message_http_client = httpx.AsyncClient(
    base_url=settings.message_service_url, timeout=5.0
)
user_http_client = httpx.AsyncClient(base_url=settings.user_service_url, timeout=3.0)

session_repository = InMemorySessionRepository()
connection_manager = ConnectionManager()

auth_service: AuthenticationService
if settings.auth_mode == "fake":
    auth_service = FakeAuthenticationService()
else:
    auth_service = AuthenticationClient(auth_http_client)

message_service: MessageService
if settings.message_mode == "fake":
    message_service = FakeMessageService()
else:
    message_service = MessageClient(message_http_client)

gateway_handler = GatewayHandler(
    authenticate_session=AuthenticateSession(auth_service, session_repository),
    disconnect_session=DisconnectSession(session_repository),
    send_message=SendMessage(message_service, connection_manager),
    connections=connection_manager,
    user_http_client=user_http_client if settings.auth_mode != "fake" else None,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await auth_http_client.aclose()
    await message_http_client.aclose()
    await user_http_client.aclose()


app = FastAPI(title="Gateway Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class InternalEventRequest(BaseModel):
    event_type: str
    payload: dict[str, Any]


@app.get("/health")
def health():
    return {"status": "UP", "service": "gateway"}


@app.get("/online-users")
def online_users():
    return {"online_users": connection_manager.online_users()}


@app.post("/internal/events")
async def internal_events(body: InternalEventRequest):
    if body.event_type in {"message.updated", "message.deleted"}:
        await connection_manager.broadcast_event(
            {"type": body.event_type, **body.payload}
        )
    return {"accepted": True}


app.websocket("/ws")(gateway_handler.handle)
