# Arquitectura y contratos

## Responsabilidad
Cifrar y descifrar bytes con AES-256-GCM, seleccionar versiones de clave mediante un puerto KMS, validar límites, producir sobres autenticados y registrar metadatos técnicos sin plaintext ni claves.

## Capas
- Domain: `KeyReference`, `CipherEnvelope`, `OperationRecord` y excepciones.
- Application: `EncryptUseCase`, `DecryptUseCase`, `KeyProvider`, `OperationRepository`.
- Infrastructure: AES-GCM, repositorio Oracle y adaptador incompleto del KMS externo.
- Presentation: FastAPI, Pydantic, headers de identidad/correlación y errores estables.

## Flujo
`POST /v1/encrypt` -> validar/Base64 -> obtener clave activa -> nonce aleatorio -> AESGCM -> guardar metadatos -> envelope.
`POST /v1/decrypt` -> reconstruir envelope -> obtener versión exacta -> verificar hash AAD/tag -> plaintext -> guardar metadatos.

## ER global
`USERS` se relaciona con `USER_ROLES`, `PARTICIPANTS`, `MESSAGES`, `FILES`; `CONVERSATIONS` con `PARTICIPANTS`, `MESSAGES`, `FILE_SHARES`; `MESSAGES` con `MESSAGE_HISTORY` y, vía `MESSAGE_FILES`, con `FILES`. `FILES` se relaciona con `FILE_SHARES` y `FILE_DOWNLOAD_LOG`. Auditoría, monitoreo y operaciones criptográficas son append-only a nivel de aplicación.

## Contrato JSON abreviado
Encrypt request: `plaintext_b64`, `aad_b64`, `purpose`; response: `ciphertext_b64`, `nonce_b64`, `tag_b64`, `key_id`, `key_version`, `algorithm`, `aad_sha256_b64`.
Decrypt recibe el envelope y `aad_b64`; devuelve `plaintext_b64`.

## Seguridad operativa
No reutilizar nonce con una misma clave; no registrar plaintext, claves, ciphertext ni AAD; usar TLS 1.2/1.3 y mTLS; rotar claves manteniendo versiones antiguas para descifrado; limitar solicitudes; ejecutar usuario Oracle con cuota cero; usar binds; deshabilitar Swagger en producción; aplicar rate limit en el gateway existente. La AAD recomendada concatena versión de contrato, tenant, conversación, mensaje y emisor en una serialización canónica.

## Archivos
El esquema impone SHA-256, 50 MiB, extensiones permitidas, claves de almacenamiento sin `..` ni ruta absoluta, shares exclusivos por usuario o conversación y log de descarga. MIME real, antivirus y canonicalización final pertenecen al File Service existente, no a este servicio.
