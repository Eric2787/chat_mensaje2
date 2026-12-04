import httpx
import structlog

from gateway.domain.ports.authentication_service import AuthenticationService

logger = structlog.get_logger()


class AuthenticationClient(AuthenticationService):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._usernames: dict[str, str] = {}

    async def validate_token(self, token: str) -> str | None:
        details = await self.validate_token_details(token)
        return details[0] if details else None

    async def validate_token_details(self, token: str) -> tuple[str, str] | None:
        try:
            response = await self._client.post("/validate", json={"token": token})
        except httpx.HTTPError as error:
            logger.error("auth_service_unreachable", error=type(error).__name__)
            return None

        if response.status_code in (401, 403):
            logger.warning("auth_token_rejected", status_code=response.status_code)
            return None

        if response.status_code != 200:
            logger.error("auth_service_error", status_code=response.status_code)
            return None

        try:
            data = response.json()
        except ValueError:
            logger.error("auth_service_bad_response")
            return None

        user_id = data.get("user_id") if isinstance(data, dict) else None
        if not isinstance(user_id, str):
            logger.error("auth_service_bad_response")
            return None
        username = data.get("username") if isinstance(data, dict) else None
        uname = username if isinstance(username, str) and username else user_id
        self._usernames[user_id] = uname
        return user_id, uname

    def get_cached_username(self, user_id: str) -> str | None:
        return self._usernames.get(user_id)
