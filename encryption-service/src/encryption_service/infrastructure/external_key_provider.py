from encryption_service.application.ports import KeyProvider
from encryption_service.domain.exceptions import KeyUnavailableError
from encryption_service.domain.models import KeyReference
class ExternalKeyProvider(KeyProvider):
    """Integration boundary only. Wire this adapter to the already-existing KMS client."""
    async def active_key(self, purpose: str) -> tuple[KeyReference, bytes]:
        raise KeyUnavailableError("External KMS adapter has not been configured")
    async def key_by_version(self, reference: KeyReference) -> bytes:
        raise KeyUnavailableError("External KMS adapter has not been configured")
