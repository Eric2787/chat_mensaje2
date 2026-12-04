from typing import Any, Protocol

from gateway.domain.entities.message import Message
from gateway.domain.ports.message_delivery import MessageDelivery


class JsonSender(Protocol):
    async def send_json(self, data: dict[str, Any]) -> None: ...


class ConnectionManager(MessageDelivery):
    def __init__(self) -> None:
        # user_id -> {connection_id -> socket}
        self._connections: dict[str, dict[str, JsonSender]] = {}
        self._usernames: dict[str, str] = {}

    def register(
        self,
        user_id: str,
        connection_id: str,
        websocket: JsonSender,
        username: str | None = None,
    ) -> None:
        self._connections.setdefault(user_id, {})[connection_id] = websocket
        if username:
            self._usernames[user_id] = username

    def unregister(self, user_id: str, connection_id: str) -> None:
        user_connections = self._connections.get(user_id)
        if user_connections is None:
            return
        user_connections.pop(connection_id, None)
        if not user_connections:
            del self._connections[user_id]

    def is_connected(self, user_id: str) -> bool:
        return user_id in self._connections

    def resolve_recipient(self, target: str) -> str:
        if target in self._connections:
            return target
        lowered = target.strip().casefold()
        for uid, uname in self._usernames.items():
            if uname.casefold() == lowered:
                return uid
        return target

    def online_users(self) -> list[dict[str, str]]:
        return [
            {"user_id": uid, "username": self._usernames.get(uid, uid)}
            for uid in sorted(self._connections.keys())
        ]

    async def broadcast_event(self, payload: dict[str, Any]) -> int:
        delivered = 0
        for user_id in list(self._connections.keys()):
            for connection_id, websocket in list(
                self._connections.get(user_id, {}).items()
            ):
                try:
                    await websocket.send_json(payload)
                    delivered += 1
                except Exception:
                    self.unregister(user_id, connection_id)
        return delivered

    async def deliver_to_user(self, user_id: str, message: Message) -> int:
        return await self._send_to([user_id], message)

    async def broadcast(self, message: Message) -> int:
        targets = [uid for uid in self._connections if uid != message.sender_id]
        return await self._send_to(targets, message)

    async def _send_to(self, user_ids: list[str], message: Message) -> int:
        if (
            message.message_id is None
            and message.conversation_id is None
            and message.sender_username is None
        ):
            payload: dict[str, Any] = {
                "type": "message",
                "from": message.sender_id,
                "content": message.content,
            }
        else:
            payload = {
                "type": "message",
                "message_id": message.message_id,
                "conversation_id": message.conversation_id,
                "from": message.sender_id,
                "from_username": message.sender_username
                or self._usernames.get(message.sender_id, message.sender_id),
                "to": message.recipient_id,
                "content": message.content,
                "created_at": message.created_at,
                "version": message.version,
                "encrypted": bool(message.encryption_key_id),
            }

        delivered = 0
        for user_id in user_ids:
            for connection_id, websocket in list(
                self._connections.get(user_id, {}).items()
            ):
                try:
                    await websocket.send_json(payload)
                    delivered += 1
                except Exception:
                    self.unregister(user_id, connection_id)
        return delivered
