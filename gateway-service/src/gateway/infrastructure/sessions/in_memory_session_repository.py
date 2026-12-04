from gateway.domain.entities.session import Session
from gateway.domain.ports.session_repository import SessionRepository


class InMemorySessionRepository(SessionRepository): #"Yo cumplo ese contrato" si se olvida un metodo lanza un TypeError
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {} #el diccionario donde se guardan las sesiones. La llave es el connection_id. El guion bajo indica "uso interno".

    def save(self, session: Session) -> None: #guarda la sesión usando su connection_id como llave.
        self._sessions[session.connection_id] = session 

    def get(self, connection_id: str) -> Session | None: #busca por llave. .get() devuelve None si no existe, sin error.
        return self._sessions.get(connection_id)

    def remove(self, connection_id: str) -> None: #borra la sesión .pop(llave, None) no falla si la llave ya no existe.
        self._sessions.pop(connection_id, None)