import pytest
from encryption_service.application.dtos import EncryptCommand,DecryptCommand
from encryption_service.application.use_cases import EncryptUseCase,DecryptUseCase
from encryption_service.infrastructure.aes_gcm import Aes256GcmCipher
@pytest.mark.asyncio
async def test_use_case_round_trip(deps):
    keys,repo=deps; c=Aes256GcmCipher(); enc=EncryptUseCase(keys,repo,c,100); dec=DecryptUseCase(keys,repo,c,100)
    e=await enc.execute(EncryptCommand(b"hello",b"conversation:1","message","caller","corr"))
    p=await dec.execute(DecryptCommand(e,b"conversation:1","caller","corr"))
    assert p==b"hello" and len(repo.records)==2
