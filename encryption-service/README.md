# Encryption Service - AES-256-GCM

Microservicio exclusivo de cifrado autenticado. No almacena claves maestras ni implementa servicios externos.

## Decisiones críticas
- AES-256-GCM con nonce aleatorio de 96 bits, tag de 128 bits y AAD canónica.
- Claves obtenidas mediante `KeyProvider` abstracto; en producción debe conectarse a un KMS/HSM existente.
- Oracle conserva metadatos/auditoría técnica, nunca claves ni plaintext.
- Límite por solicitud configurable; TLS/mTLS y autenticación se validan en el perímetro existente.

## Ejecutar
1. Copiar `.env.example` a `.env` y sustituir secretos.
2. Ejecutar `sql/00_corporate_schema.sql` como propietario del esquema.
3. Ejecutar `sql/01_security.sql` como DBA, sustituyendo contraseñas.
4. Instalar: `python -m pip install -e '.[test]'`.
5. Iniciar: `uvicorn encryption_service.main:app --host 0.0.0.0 --port 8084`.
6. Probar: `pytest`.
