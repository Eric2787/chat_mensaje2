from abc import ABC, abstractmethod

from gateway.domain.entities.message import Message


class MessageService(ABC):
    @abstractmethod
    async def send(self, message: Message) -> bool:
        """Envía el mensaje al Message Service. Devuelve True si lo aceptó."""