"""Abstract integration ports. External services are intentionally not implemented."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True, slots=True)
class EncryptionResult:
    ciphertext: str
    key_id: str

class EncryptionPort(ABC):
    @abstractmethod
    async def encrypt(self, plaintext: str, conversation_id: UUID) -> EncryptionResult: ...

class MembershipPort(ABC):
    """Gateway/User boundary used only to confirm established authorization."""
    @abstractmethod
    async def is_participant(self, user_id: UUID, conversation_id: UUID) -> bool: ...

class HistoryPort(ABC):
    @abstractmethod
    async def record_version(self, message_id: UUID, ciphertext: str,
                             version: int) -> None: ...

class GatewayPublisherPort(ABC):
    @abstractmethod
    async def publish(self, event_type: str, payload: dict[str, object]) -> None: ...

class AuditPort(ABC):
    @abstractmethod
    async def write(self, action: str, actor_id: UUID,
                    resource_id: UUID, metadata: dict[str, object]) -> None: ...
