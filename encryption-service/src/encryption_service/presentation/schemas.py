from pydantic import BaseModel, Field, field_validator
import base64
class EncryptRequest(BaseModel):
    plaintext_b64: str; aad_b64: str; purpose: str = Field(min_length=1,max_length=64)
class EncryptResponse(BaseModel):
    ciphertext_b64: str; nonce_b64: str; tag_b64: str; key_id: str; key_version: int
    algorithm: str; aad_sha256_b64: str
class DecryptRequest(EncryptResponse):
    aad_b64: str
class DecryptResponse(BaseModel): plaintext_b64: str
class ErrorResponse(BaseModel): code: str; message: str; correlation_id: str

def decode_b64(value: str) -> bytes:
    try: return base64.b64decode(value, validate=True)
    except Exception as exc: raise ValueError("Invalid Base64") from exc
