import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from encryption_service.application.ports import KeyProvider
from encryption_service.domain.exceptions import KeyUnavailableError
from encryption_service.domain.models import KeyReference


class LocalKeyProvider(KeyProvider):
    """Derives deterministic 256-bit AES keys per purpose and version from a master key."""

    def __init__(self, master_key_b64: str, active_version: int = 1) -> None:
        try:
            raw = base64.b64decode(master_key_b64.strip(), validate=True)
        except Exception as exc:
            raise KeyUnavailableError("Invalid ENCRYPTION_MASTER_KEY_B64") from exc
        if len(raw) < 32:
            raise KeyUnavailableError("Master key must be at least 32 bytes")
        self._master_key = raw
        self._active_version = active_version

    def _derive(self, key_id: str, version: int) -> bytes:
        info = f"{key_id}:v{version}".encode("utf-8")
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"chat-platform-encryption-v1",
            info=info,
        )
        return hkdf.derive(self._master_key)

    async def active_key(self, purpose: str) -> tuple[KeyReference, bytes]:
        key_id = f"chat-{purpose}"
        ref = KeyReference(key_id=key_id, version=self._active_version)
        return ref, self._derive(key_id, self._active_version)

    async def key_by_version(self, reference: KeyReference) -> bytes:
        if reference.version < 1:
            raise KeyUnavailableError("Invalid key version")
        return self._derive(reference.key_id, reference.version)
