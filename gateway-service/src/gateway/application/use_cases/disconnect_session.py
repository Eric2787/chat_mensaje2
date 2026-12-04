from gateway.domain.ports.session_repository import SessionRepository

#Procedimiento de salida. Se borra la "tarjeta del libro de registro"  
class DisconnectSession:
    def __init__(self, session_repository: SessionRepository) -> None:
        self._session_repository = session_repository

    def execute(self, connection_id: str) -> None:
        self._session_repository.remove(connection_id)