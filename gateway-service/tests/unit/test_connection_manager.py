from gateway.domain.entities.message import Message
from gateway.presentation.websocket.connection_manager import ConnectionManager


class FakeSocket:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[dict[str, str]] = []
        self._fail = fail

    async def send_json(self, data: dict[str, str]) -> None:
        if self._fail:
            raise RuntimeError("conexión rota")
        self.sent.append(data)


DIRECTO = Message(sender_id="ana", recipient_id="luis", content="hola")
DIFUSION = Message(sender_id="ana", recipient_id=None, content="hola a todos")


async def test_mensaje_directo_llega_solo_al_destinatario():
    manager = ConnectionManager()
    luis, rosa = FakeSocket(), FakeSocket()
    manager.register("luis", "c1", luis)
    manager.register("rosa", "c2", rosa)

    entregados = await manager.deliver_to_user("luis", DIRECTO)

    assert entregados == 1
    assert luis.sent == [{"type": "message", "from": "ana", "content": "hola"}]
    assert rosa.sent == []


async def test_difusion_llega_a_todos_menos_al_remitente():
    manager = ConnectionManager()
    ana, luis, rosa = FakeSocket(), FakeSocket(), FakeSocket()
    manager.register("ana", "c1", ana)
    manager.register("luis", "c2", luis)
    manager.register("rosa", "c3", rosa)

    entregados = await manager.broadcast(DIFUSION)

    assert entregados == 2
    assert ana.sent == []
    assert len(luis.sent) == 1
    assert len(rosa.sent) == 1


async def test_conexion_rota_se_elimina_sin_romper_nada():
    manager = ConnectionManager()
    manager.register("luis", "c1", FakeSocket(fail=True))

    entregados = await manager.deliver_to_user("luis", DIRECTO)

    assert entregados == 0
    assert manager.is_connected("luis") is False