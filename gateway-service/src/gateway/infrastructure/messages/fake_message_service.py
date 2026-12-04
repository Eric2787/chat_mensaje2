from gateway.domain.entities.message import Message
from gateway.domain.ports.message_service import MessageService


class FakeMessageService(MessageService):
    """SOLO PARA DESARROLLO. Acepta todo y no guarda nada."""

    async def send(self, message: Message) -> bool:
        return True