from dataclasses import dataclass
from datetime import datetime, UTC
from enum import StrEnum
from uuid import UUID, uuid4
class OperationType(StrEnum):
    ENCRYPT = "ENCRYPT"
    DECRYPT = "DECRYPT"
@dataclass(frozen=True, slots=True)
class KeyReference:
    key_id: str
    version: int
    algorithm: str = "AES-256-GCM"
    def __post_init__(self) -> None:
        if not self.key_id or self.version < 1: raise ValueError("Invalid key reference")
@dataclass(frozen=True, slots=True)
class CipherEnvelope:
    ciphertext: bytes
    nonce: bytes
    tag: bytes
    key: KeyReference
    aad_sha256: bytes
    algorithm: str = "AES-256-GCM"
    def __post_init__(self) -> None:
        if len(self.nonce) != 12: raise ValueError("GCM nonce must be 12 bytes")
        if len(self.tag) != 16: raise ValueError("GCM tag must be 16 bytes")
        if len(self.aad_sha256) != 32: raise ValueError("AAD hash must be 32 bytes")
@dataclass(frozen=True, slots=True)
class OperationRecord:
    operation_id: UUID
    operation_type: OperationType
    key: KeyReference
    payload_size: int
    aad_sha256: bytes
    caller_id: str
    correlation_id: str
    occurred_at: datetime
    successful: bool
    @classmethod
    def create(cls, operation_type: OperationType, key: KeyReference, payload_size: int,
               aad_sha256: bytes, caller_id: str, correlation_id: str, successful: bool=True):
        return cls(uuid4(), operation_type, key, payload_size, aad_sha256,
                   caller_id, correlation_id, datetime.now(UTC), successful)
