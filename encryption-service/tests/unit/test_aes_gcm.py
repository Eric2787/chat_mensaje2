import pytest
from encryption_service.infrastructure.aes_gcm import Aes256GcmCipher
from encryption_service.domain.models import KeyReference
from encryption_service.domain.exceptions import InvalidCiphertextError
def test_round_trip_and_random_nonce():
    c=Aes256GcmCipher(); ref=KeyReference("k",1); key=b"x"*32
    a=c.encrypt(b"secret",b"context",ref,key); b=c.encrypt(b"secret",b"context",ref,key)
    assert a.nonce != b.nonce and c.decrypt(a,b"context",key)==b"secret"
def test_tampering_is_rejected():
    c=Aes256GcmCipher(); key=b"x"*32; e=c.encrypt(b"secret",b"aad",KeyReference("k",1),key)
    e=type(e)(e.ciphertext[:-1]+bytes([e.ciphertext[-1]^1]),e.nonce,e.tag,e.key,e.aad_sha256)
    with pytest.raises(InvalidCiphertextError): c.decrypt(e,b"aad",key)
