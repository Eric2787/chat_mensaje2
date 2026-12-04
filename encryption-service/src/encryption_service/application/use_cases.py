import hashlib
from encryption_service.application.dtos import EncryptCommand, DecryptCommand
from encryption_service.application.ports import KeyProvider, OperationRepository
from encryption_service.domain.exceptions import PayloadTooLargeError
from encryption_service.domain.models import CipherEnvelope, OperationRecord, OperationType
class EncryptUseCase:
    def __init__(self, keys: KeyProvider, repo: OperationRepository, crypto, max_bytes: int):
        self._keys, self._repo, self._crypto, self._max = keys, repo, crypto, max_bytes
    async def execute(self, cmd: EncryptCommand) -> CipherEnvelope:
        if len(cmd.plaintext) > self._max: raise PayloadTooLargeError()
        ref, key = await self._keys.active_key(cmd.purpose)
        envelope = self._crypto.encrypt(cmd.plaintext, cmd.aad, ref, key)
        await self._repo.save(OperationRecord.create(OperationType.ENCRYPT, ref,
            len(cmd.plaintext), hashlib.sha256(cmd.aad).digest(), cmd.caller_id, cmd.correlation_id))
        return envelope
class DecryptUseCase:
    def __init__(self, keys: KeyProvider, repo: OperationRepository, crypto, max_bytes: int):
        self._keys, self._repo, self._crypto, self._max = keys, repo, crypto, max_bytes
    async def execute(self, cmd: DecryptCommand) -> bytes:
        if len(cmd.envelope.ciphertext) > self._max + 16: raise PayloadTooLargeError()
        key = await self._keys.key_by_version(cmd.envelope.key)
        plaintext = self._crypto.decrypt(cmd.envelope, cmd.aad, key)
        await self._repo.save(OperationRecord.create(OperationType.DECRYPT, cmd.envelope.key,
            len(plaintext), hashlib.sha256(cmd.aad).digest(), cmd.caller_id, cmd.correlation_id))
        return plaintext
