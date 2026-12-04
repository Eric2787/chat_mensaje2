from gateway.application.use_cases.send_message import SendMessage
from gateway.domain.entities.message import Message
from gateway.domain.ports.message_delivery import MessageDelivery
from gateway.domain.ports.message_service import MessageService


class RecordingMessageService(MessageService):
    def __init__(self, accept: bool) -> None:
        self._accept = accept
        self.received: list[Message] = []

    async def send(self, message: Message) -> bool:
        self.received.append(message)
        return self._accept


class RecordingDelivery(MessageDelivery):
    def __init__(self) -> None:
        self.direct: list[tuple[str, Message]] = []
        self.broadcasts: list[Message] = []

    async def deliver_to_user(self, user_id: str, message: Message) -> int:
        self.direct.append((user_id, message))
        return 1

    async def broadcast(self, message: Message) -> int:
        self.broadcasts.append(message)
        return 1


async def test_mensaje_directo_se_guarda_y_se_entrega():
    service, delivery = RecordingMessageService(accept=True), RecordingDelivery()

    ok = await SendMessage(service, delivery).execute("ana", "hola", "luis")

    assert ok is True
    assert service.received[0].recipient_id == "luis"
    assert [user for user, _ in delivery.direct] == ["luis"]
    assert delivery.broadcasts == []


async def test_difusion_se_guarda_y_se_difunde():
    service, delivery = RecordingMessageService(accept=True), RecordingDelivery()

    ok = await SendMessage(service, delivery).execute("ana", "hola a todos", None)

    assert ok is True
    assert len(delivery.broadcasts) == 1
    assert delivery.direct == []


async def test_si_el_message_service_rechaza_no_se_entrega():
    service, delivery = RecordingMessageService(accept=False), RecordingDelivery()

    ok = await SendMessage(service, delivery).execute("ana", "hola", "luis")

    assert ok is False
    assert delivery.direct == []
    assert delivery.broadcasts == []