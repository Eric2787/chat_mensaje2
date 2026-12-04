import uuid

import httpx
import structlog
from fastapi import WebSocket, WebSocketDisconnect

from gateway.application.use_cases.authenticate_session import AuthenticateSession
from gateway.application.use_cases.disconnect_session import DisconnectSession
from gateway.application.use_cases.send_message import SendMessage
from gateway.domain.entities.message import Message
from gateway.presentation.websocket.connection_manager import ConnectionManager
from gateway.presentation.websocket.schemas import SendMessageRequest

logger = structlog.get_logger()


class GatewayHandler:
    def __init__(
        self,
        authenticate_session: AuthenticateSession,
        disconnect_session: DisconnectSession,
        send_message: SendMessage,
        connections: ConnectionManager,
        user_http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._authenticate_session = authenticate_session
        self._disconnect_session = disconnect_session
        self._send_message = send_message
        self._connections = connections
        self._user_http_client = user_http_client

    async def _set_presence(self, user_id: str, presence: str) -> None:
        if self._user_http_client is None:
            return
        try:
            await self._user_http_client.patch(
                f"/api/v1/users/{user_id}/presence",
                json={"presence": presence},
            )
        except Exception:
            pass

    async def _resolve_target_id(self, target: str | None) -> str | None:
        if target is None:
            return None
        resolved = self._connections.resolve_recipient(target)
        if resolved != target or self._user_http_client is None:
            return resolved
        try:
            # Si parece un UUID ya existente, usarlo directo
            uuid.UUID(target)
            return target
        except ValueError:
            pass
        try:
            resp = await self._user_http_client.get(
                f"/api/v1/users/by-username/{target.strip()}"
            )
            if resp.status_code == 200:
                return resp.json().get("user_id", target)
        except Exception:
            pass
        return target

    async def handle(self, websocket: WebSocket) -> None:
        await websocket.accept()
        structlog.contextvars.bind_contextvars(correlation_id=str(uuid.uuid4()))
        logger.info("connection_opened")
        session = None
        try:
            data = await websocket.receive_json()
            token = data.get("token") if isinstance(data, dict) else None
            if not isinstance(token, str):
                logger.warning("connection_rejected", reason="invalid_auth_message")
                await websocket.close(code=1008)
                return

            session = await self._authenticate_session.execute(token)
            if session is None:
                logger.warning("connection_rejected", reason="authentication_failed")
                await websocket.close(code=1008)
                return

            structlog.contextvars.bind_contextvars(
                user_id=session.user_id, connection_id=session.connection_id
            )

            self._connections.register(
                session.user_id,
                session.connection_id,
                websocket,
                username=session.username,
            )
            await self._set_presence(session.user_id, "ONLINE")
            logger.info("session_started")
            await websocket.send_json(
                {
                    "type": "authenticated",
                    "user_id": session.user_id,
                    "username": session.username or session.user_id,
                    "connection_id": session.connection_id,
                    "online_users": self._connections.online_users(),
                }
            )
            await self._connections.broadcast_event(
                {
                    "type": "presence",
                    "online_users": self._connections.online_users(),
                }
            )

            while True:
                try:
                    data = await websocket.receive_json()
                    request = SendMessageRequest.model_validate(data)
                except ValueError:
                    logger.warning("invalid_message")
                    await websocket.send_json(
                        {"type": "error", "detail": "mensaje inválido"}
                    )
                    continue

                recipient_id = await self._resolve_target_id(request.to)
                msg = Message(
                    sender_id=session.user_id,
                    recipient_id=recipient_id,
                    content=request.content,
                    sender_username=session.username or session.user_id,
                )
                delivered_msg = await self._send_message.execute_with_result(msg)
                if delivered_msg is not None:
                    logger.info(
                        "message_sent",
                        to=recipient_id,
                        broadcast=recipient_id is None,
                        content_length=len(request.content),
                    )
                    await websocket.send_json(
                        {
                            "type": "message_sent",
                            "message_id": delivered_msg.message_id,
                            "conversation_id": delivered_msg.conversation_id,
                            "to": recipient_id,
                            "content": delivered_msg.content,
                            "created_at": delivered_msg.created_at,
                            "version": delivered_msg.version,
                            "encrypted": bool(delivered_msg.encryption_key_id),
                        }
                    )
                else:
                    logger.warning("message_not_sent", to=recipient_id)
                    await websocket.send_json(
                        {"type": "error", "detail": "no se pudo enviar el mensaje"}
                    )
        except WebSocketDisconnect:
            pass
        except ValueError:
            logger.warning("connection_rejected", reason="invalid_json")
            await websocket.close(code=1008)
        finally:
            if session is not None:
                self._connections.unregister(session.user_id, session.connection_id)
                self._disconnect_session.execute(session.connection_id)
                if not self._connections.is_connected(session.user_id):
                    await self._set_presence(session.user_id, "OFFLINE")
                await self._connections.broadcast_event(
                    {
                        "type": "presence",
                        "online_users": self._connections.online_users(),
                    }
                )
            logger.info("connection_closed")
            structlog.contextvars.clear_contextvars()
