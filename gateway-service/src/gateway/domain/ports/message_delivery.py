from abc import ABC, abstractmethod

from gateway.domain.entities.message import Message

#Repartidor de mensajes
class MessageDelivery(ABC):
    @abstractmethod
    async def deliver_to_user(self, user_id: str, message: Message) -> int:
        """Entrega el mensaje a un usuario. Devuelve cuántas conexiones lo recibieron."""

    @abstractmethod
    async def broadcast(self, message: Message) -> int:
        """Entrega el mensaje a todos los conectados menos al remitente."""