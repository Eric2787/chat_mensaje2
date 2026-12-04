from abc import ABC, abstractmethod
from encryption_service.domain.models import KeyReference, OperationRecord
class KeyProvider(ABC):
    """Port to an existing external KMS/HSM. Implementations must not persist keys."""
    @abstractmethod
    async def active_key(self, purpose: str) -> tuple[KeyReference, bytes]: ...
    @abstractmethod
    async def key_by_version(self, reference: KeyReference) -> bytes: ...
class OperationRepository(ABC):
    @abstractmethod
    async def save(self, record: OperationRecord) -> None: ...
