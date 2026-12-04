import base64
from fastapi import APIRouter, Header, Request
from encryption_service.application.dtos import EncryptCommand, DecryptCommand
from encryption_service.domain.models import CipherEnvelope, KeyReference
from encryption_service.presentation.schemas import *
router=APIRouter(prefix="/v1", tags=["encryption"])
def b64(v: bytes) -> str: return base64.b64encode(v).decode("ascii")
@router.post("/encrypt", response_model=EncryptResponse)
async def encrypt(body: EncryptRequest, request: Request,
                  x_caller_id: str=Header(..., min_length=1,max_length=128),
                  x_correlation_id: str=Header(..., min_length=1,max_length=128)):
    e=await request.app.state.encrypt.execute(EncryptCommand(decode_b64(body.plaintext_b64),
      decode_b64(body.aad_b64), body.purpose, x_caller_id, x_correlation_id))
    return EncryptResponse(ciphertext_b64=b64(e.ciphertext), nonce_b64=b64(e.nonce),
      tag_b64=b64(e.tag), key_id=e.key.key_id, key_version=e.key.version,
      algorithm=e.algorithm, aad_sha256_b64=b64(e.aad_sha256))
@router.post("/decrypt", response_model=DecryptResponse)
async def decrypt(body: DecryptRequest, request: Request,
                  x_caller_id: str=Header(..., min_length=1,max_length=128),
                  x_correlation_id: str=Header(..., min_length=1,max_length=128)):
    env=CipherEnvelope(decode_b64(body.ciphertext_b64),decode_b64(body.nonce_b64),
      decode_b64(body.tag_b64),KeyReference(body.key_id,body.key_version),
      decode_b64(body.aad_sha256_b64),body.algorithm)
    p=await request.app.state.decrypt.execute(DecryptCommand(env,decode_b64(body.aad_b64),x_caller_id,x_correlation_id))
    return DecryptResponse(plaintext_b64=b64(p))
@router.get("/health/live")
async def live(): return {"status":"UP"}
