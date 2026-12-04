from abc import ABC, abstractmethod

from gateway.domain.entities.session import Session

#Metodos del ciclo de vida de la conexion. 
class SessionRepository(ABC):
    @abstractmethod #Guarda la sesion 
    def save(self, session: Session) -> None:
        """Guarda la sesión."""

    @abstractmethod #Se consulta
    def get(self, connection_id: str) -> Session | None:
        """Busca la sesión por su connection_id."""

    @abstractmethod #Sale y elimina
    def remove(self, connection_id: str) -> None:
        """Elimina la sesión cuando el usuario se desconecta."""

