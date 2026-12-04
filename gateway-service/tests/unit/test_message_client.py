import httpx

from gateway.domain.entities.message import Message
from gateway.infrastructure.messages.message_client import MessageClient


def make_client(handler) -> MessageClient:
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://message.test",
    )
    return MessageClient(http)


MENSAJE = Message(sender_id="ana", recipient_id="luis", content="hola")


async def test_envio_exitoso_devuelve_true():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/messages"
        assert "X-User-Id" in request.headers
        return httpx.Response(
            201,
            json={
                "id": "11111111-1111-1111-1111-111111111111",
                "conversation_id": "22222222-2222-2222-2222-222222222222",
                "created_at": "2026-01-01T00:00:00Z",
                "version": 1,
                "encryption_key_id": "chat-message:v1",
            },
        )

    assert await make_client(handler).send(MENSAJE) is True


async def test_rechazo_devuelve_false():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    assert await make_client(handler).send(MENSAJE) is False


async def test_servicio_caido_devuelve_false():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("servicio caído")

    assert await make_client(handler).send(MENSAJE) is False
