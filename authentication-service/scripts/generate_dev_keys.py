#!/usr/bin/env python3
"""Generate local RSA-3072 development keys; never commit them."""
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
out=Path('secrets'); out.mkdir(exist_ok=True); private=rsa.generate_private_key(public_exponent=65537,key_size=3072)
(out/'jwt_private.pem').write_bytes(private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
(out/'jwt_public.pem').write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
(out/'jwt_private.pem').chmod(0o600); (out/'jwt_public.pem').chmod(0o644); print('Development keys generated under secrets/')
