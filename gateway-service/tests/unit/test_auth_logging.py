import httpx
from structlog.testing import capture_logs

from gateway.infrastructure.auth.authentication_client import AuthenticationClient

TOKEN = "token-secreto"


def make_client(handler) -> AuthenticationClient:
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://auth.test",
    )
    return AuthenticationClient(http)


async def test_servicio_caido_se_registra_como_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("caído")

    with capture_logs() as logs:
        resultado = await make_client(handler).validate_token(TOKEN)

    assert resultado is None
    assert logs[0]["event"] == "auth_service_unreachable"
    assert logs[0]["log_level"] == "error"
    assert TOKEN not in str(logs)


async def test_token_rechazado_se_registra_como_advertencia():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    with capture_logs() as logs:
        resultado = await make_client(handler).validate_token(TOKEN)

    assert resultado is None
    assert logs[0]["event"] == "auth_token_rejected"
    assert logs[0]["log_level"] == "warning"
    assert TOKEN not in str(logs)


async def test_error_del_servicio_no_se_confunde_con_token_invalido():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with capture_logs() as logs:
        resultado = await make_client(handler).validate_token(TOKEN)

    assert resultado is None
    assert logs[0]["event"] == "auth_service_error"
    assert TOKEN not in str(logs)