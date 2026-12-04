from dataclasses import dataclass
from encryption_service.domain.models import CipherEnvelope
@dataclass(frozen=True, slots=True)
class EncryptCommand:
    plaintext: bytes; aad: bytes; purpose: str; caller_id: str; correlation_id: str
@dataclass(frozen=True, slots=True)
class DecryptCommand:
    envelope: CipherEnvelope; aad: bytes; caller_id: str; correlation_id: str
