import httpx
from gateway.application.use_cases.authenticate_session import AuthenticateSession
from gateway.domain.ports.authentication_service import AuthenticationService
from gateway.infrastructure.sessions.in_memory_session_repository import (
    InMemorySessionRepository,
)

from gateway.infrastructure.auth.authentication_client import AuthenticationClient

class FakeAuthService(AuthenticationService):
    async def validate_token(self, token: str) -> str | None:
        if token == "token-bueno":
            return "user-1"
        return None


async def test_token_valido_crea_sesion():
    repo = InMemorySessionRepository()
    use_case = AuthenticateSession(FakeAuthService(), repo)

    session = await use_case.execute("token-bueno")

    assert session is not None
    assert session.user_id == "user-1"
    assert repo.get(session.connection_id) == session


async def test_token_invalido_no_crea_sesion():
    repo = InMemorySessionRepository()
    use_case = AuthenticateSession(FakeAuthService(), repo)

    session = await use_case.execute("token-malo")

    assert session is None


def make_client(handler) -> AuthenticationClient:
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://auth.test",
    )
    return AuthenticationClient(http)


async def test_token_valido_devuelve_user_id():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/validate"
        return httpx.Response(200, json={"user_id": "ana"})

    client = make_client(handler)
    assert await client.validate_token("abc") == "ana"


async def test_token_invalido_devuelve_none():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    client = make_client(handler)
    assert await client.validate_token("abc") is None


async def test_servicio_caido_devuelve_none():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("servicio caído")

    client = make_client(handler)
    assert await client.validate_token("abc") is None


async def test_respuesta_sin_user_id_devuelve_none():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"otra_cosa": 1})

    client = make_client(handler)
    assert await client.validate_token("abc") is None