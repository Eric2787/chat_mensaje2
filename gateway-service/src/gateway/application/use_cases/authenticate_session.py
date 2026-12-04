import uuid

from gateway.domain.entities.session import Session
from gateway.domain.ports.authentication_service import AuthenticationService
from gateway.domain.ports.session_repository import SessionRepository


class AuthenticateSession:
    def __init__(
        self,
        auth_service: AuthenticationService,
        session_repository: SessionRepository,
    ) -> None:
        self._auth_service = auth_service
        self._session_repository = session_repository

    async def execute(self, token: str) -> Session | None:
        details_fn = getattr(self._auth_service, "validate_token_details", None)
        username: str | None = None
        if callable(details_fn):
            details = await details_fn(token)
            if details is None:
                return None
            user_id, username = details
        else:
            user_id = await self._auth_service.validate_token(token)
            if user_id is None:
                return None

        session = Session(
            user_id=user_id,
            connection_id=str(uuid.uuid4()),
            username=username or user_id,
        )
        self._session_repository.save(session)
        return session
