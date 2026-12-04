"""Argon2id (with scrypt fallback), RS256 JWT, JWKS and opaque refresh tokens."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.application.ports import Clock, PasswordHasher, TokenService
from app.domain.models import AuthenticationError


class SystemClock(Clock):
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class Argon2Hasher(PasswordHasher):
    def __init__(self) -> None:
        self._inner = None
        try:
            from argon2 import PasswordHasher as PH, Type

            self._inner = PH(
                time_cost=3,
                memory_cost=65536,
                parallelism=4,
                hash_len=32,
                salt_len=16,
                type=Type.ID,
            )
        except ImportError:
            self._inner = None

    def hash(self, password: str) -> str:
        if self._inner is not None:
            return self._inner.hash(password)
        salt = secrets.token_hex(16)
        dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=16384,
            r=8,
            p=1,
            dklen=32,
        )
        return f"$scrypt${salt}${base64.b64encode(dk).decode('ascii')}"

    def verify(self, hashed: str, password: str) -> bool:
        if hashed.startswith("$scrypt$"):
            try:
                _, _, salt, expected_b64 = hashed.split("$", 3)
                dk = hashlib.scrypt(
                    password.encode("utf-8"),
                    salt=salt.encode("utf-8"),
                    n=16384,
                    r=8,
                    p=1,
                    dklen=32,
                )
                actual_b64 = base64.b64encode(dk).decode("ascii")
                return hmac.compare_digest(actual_b64, expected_b64)
            except Exception:
                return False
        if self._inner is not None:
            from argon2.exceptions import VerificationError

            try:
                return self._inner.verify(hashed, password)
            except VerificationError:
                return False
        return False

    def needs_rehash(self, hashed: str) -> bool:
        if self._inner is not None and not hashed.startswith("$scrypt$"):
            return self._inner.check_needs_rehash(hashed)
        return False


def _ensure_rsa_keys(private_path: Path, public_path: Path) -> None:
    if private_path.exists() and public_path.exists():
        return
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    private_path.write_bytes(priv_pem)
    public_path.write_bytes(pub_pem)


class RS256TokenService(TokenService):
    def __init__(
        self,
        private_path,
        public_path,
        issuer: str,
        audience: str,
        kid: str,
        hmac_secret: str,
        access_minutes: int = 15,
    ) -> None:
        priv = Path(private_path)
        pub = Path(public_path)
        _ensure_rsa_keys(priv, pub)
        self.private = priv.read_text(encoding="utf-8")
        self.public = pub.read_text(encoding="utf-8")
        self.issuer = issuer
        self.audience = audience
        self.kid = kid
        self.secret = hmac_secret.encode("utf-8")
        self.minutes = access_minutes

    def issue_access(self, user_id, session_id, roles, now):
        import jwt

        ttl = self.minutes * 60
        payload = {
            "sub": str(user_id),
            "jti": str(uuid4()),
            "sid": str(session_id),
            "roles": roles,
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(seconds=ttl),
            "iss": self.issuer,
            "aud": self.audience,
        }
        return (
            jwt.encode(
                payload,
                self.private,
                algorithm="RS256",
                headers={"kid": self.kid, "typ": "JWT"},
            ),
            ttl,
        )

    def decode_access(self, token: str):
        import jwt

        try:
            return jwt.decode(
                token,
                self.public,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                options={
                    "require": [
                        "sub",
                        "jti",
                        "sid",
                        "roles",
                        "iat",
                        "nbf",
                        "exp",
                        "iss",
                        "aud",
                    ]
                },
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired access token") from exc

    def new_refresh(self, session_id):
        raw = f"{session_id}.{secrets.token_urlsafe(48)}"
        return raw, self.hash_refresh(raw), uuid4()

    def hash_refresh(self, token: str) -> str:
        return hmac.new(self.secret, token.encode("utf-8"), hashlib.sha256).hexdigest()

    def jwks(self):
        key = serialization.load_pem_public_key(self.public.encode("utf-8"))
        nums = key.public_numbers()
        enc = lambda n: (
            base64.urlsafe_b64encode(n.to_bytes((n.bit_length() + 7) // 8, "big"))
            .rstrip(b"=")
            .decode("ascii")
        )
        return {
            "keys": [
                {
                    "kty": "RSA",
                    "use": "sig",
                    "alg": "RS256",
                    "kid": self.kid,
                    "n": enc(nums.n),
                    "e": enc(nums.e),
                }
            ]
        }
