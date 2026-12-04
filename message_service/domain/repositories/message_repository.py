"""Message repository port."""
from abc import ABC, abstractmethod
from uuid import UUID
from domain.entities.message import Message

class MessageRepository(ABC):
    @abstractmethod
    async def add(self, message: Message) -> None: ...
    @abstractmethod
    async def get_by_id(self, message_id: UUID) -> Message | None: ...
    @abstractmethod
    async def update(self, message: Message, expected_version: int) -> None: ...
    @abstractmethod
    async def list_by_conversation(self, conversation_id: UUID, limit: int,
                                   before_id: UUID | None) -> list[Message]: ...
