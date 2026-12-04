from uuid import NAMESPACE_DNS, UUID, uuid5

import httpx
import structlog

from gateway.domain.entities.message import Message
from gateway.domain.ports.message_service import MessageService

logger = structlog.get_logger()

GENERAL_CONVERSATION_ID = "00000000-0000-0000-0000-000000000001"


def compute_conversation_id(sender_id: str, recipient_id: str | None) -> str:
    if not recipient_id:
        return GENERAL_CONVERSATION_ID
    pair = ":".join(sorted([sender_id, recipient_id]))
    return str(uuid5(NAMESPACE_DNS, f"dm:{pair}"))


def _as_uuid_str(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError:
        return str(uuid5(NAMESPACE_DNS, f"user:{value}"))


class MessageClient(MessageService):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def send(self, message: Message) -> bool:
        conv_id = message.conversation_id or compute_conversation_id(
            message.sender_id, message.recipient_id
        )
        sender_uuid = _as_uuid_str(message.sender_id)
        try:
            response = await self._client.post(
                "/v1/messages",
                headers={"X-User-Id": sender_uuid},
                json={
                    "conversation_id": conv_id,
                    "content": message.content,
                },
            )
        except httpx.HTTPError as error:
            logger.error("message_service_unreachable", error=type(error).__name__)
            return False

        accepted = response.status_code in (200, 201)
        if not accepted:
            logger.error("message_service_rejected", status_code=response.status_code)
            return False

        message.conversation_id = conv_id
        try:
            data = response.json()
            if isinstance(data, dict):
                message.message_id = str(data.get("id") or "") or message.message_id
                message.conversation_id = (
                    str(data.get("conversation_id") or "") or conv_id
                )
                message.created_at = data.get("created_at") or message.created_at
                message.version = int(data.get("version") or 1)
                message.encryption_key_id = data.get("encryption_key_id")
        except Exception:
            pass
        return True
