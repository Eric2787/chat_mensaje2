import hashlib, os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from encryption_service.domain.exceptions import InvalidCiphertextError
from encryption_service.domain.models import CipherEnvelope, KeyReference
class Aes256GcmCipher:
    """Stateless authenticated cipher. A unique 96-bit nonce is generated per encryption."""
    def encrypt(self, plaintext: bytes, aad: bytes, ref: KeyReference, key: bytes) -> CipherEnvelope:
        self._validate_key(key); nonce = os.urandom(12)
        combined = AESGCM(key).encrypt(nonce, plaintext, aad)
        return CipherEnvelope(combined[:-16], nonce, combined[-16:], ref, hashlib.sha256(aad).digest())
    def decrypt(self, envelope: CipherEnvelope, aad: bytes, key: bytes) -> bytes:
        self._validate_key(key)
        if not hashlib.sha256(aad).digest() == envelope.aad_sha256:
            raise InvalidCiphertextError("AAD mismatch")
        try: return AESGCM(key).decrypt(envelope.nonce, envelope.ciphertext + envelope.tag, aad)
        except InvalidTag as exc: raise InvalidCiphertextError("Authentication failed") from exc
    @staticmethod
    def _validate_key(key: bytes) -> None:
        if len(key) != 32: raise ValueError("AES-256 requires exactly 32 key bytes")
