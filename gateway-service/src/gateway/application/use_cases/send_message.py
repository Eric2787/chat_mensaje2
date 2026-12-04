from gateway.domain.entities.message import Message
from gateway.domain.ports.message_delivery import MessageDelivery
from gateway.domain.ports.message_service import MessageService


class SendMessage:
    def __init__(
        self,
        message_service: MessageService,
        delivery: MessageDelivery,
    ) -> None:
        self._message_service = message_service
        self._delivery = delivery

    async def execute(
        self,
        sender_id: str,
        content: str,
        recipient_id: str | None,
        sender_username: str | None = None,
    ) -> bool | Message:
        message = Message(
            sender_id=sender_id,
            recipient_id=recipient_id,
            content=content,
            sender_username=sender_username,
        )
        return await self.execute_with_result(message) is not None

    async def execute_with_result(self, message: Message) -> Message | None:
        accepted = await self._message_service.send(message)
        if not accepted:
            return None

        if message.recipient_id is None:
            await self._delivery.broadcast(message)
        else:
            await self._delivery.deliver_to_user(message.recipient_id, message)
        return message
