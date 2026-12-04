from gateway.domain.ports.authentication_service import AuthenticationService


class FakeAuthenticationService(AuthenticationService):
    """SOLO PARA DESARROLLO. Se reemplaza en la Fase 9."""

    async def validate_token(self, token: str) -> str | None:
        
        #El token dev-ana entra como usuario ana. Cualquier otro se rechaza.
        if token.startswith("dev-"):
            return token.removeprefix("dev-")
        return None