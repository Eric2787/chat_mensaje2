from abc import ABC, abstractmethod #Libreria para clase abstracta


class AuthenticationService(ABC):
    @abstractmethod #Solo tiene el metodo que debe existir
    async def validate_token(self, token: str) -> str | None: #Se hace una llamada de red.
        """Devuelve el user_id si el token es válido, o None si no lo es.""" #docstring para identificar el metodo 