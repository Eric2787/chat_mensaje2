# Arquitectura interna

## Responsabilidad
Gobernar el esquema Oracle 19c compartido, aplicar migraciones inmutables, comprobar disponibilidad y exponer observabilidad administrativa. No procesa mensajes, autentica usuarios, cifra contenido ni almacena bytes de archivos.

## Capas
- **Domain**: `SchemaVersion`, identificadores/checksums e interfaces de salud y migraciones.
- **Application**: salud, consulta de versiones y aplicación idempotente de migraciones.
- **Infrastructure**: pool `python-oracledb`, SQL enlazado, logging JSON.
- **Presentation**: FastAPI administrativo bajo `/v1/database`.

## Flujo
`HTTP -> FastAPI -> caso de uso -> puerto de repositorio -> adaptador python-oracledb -> Oracle 19c`.

## Modelo ER
```mermaid
 erDiagram
 USERS ||--o{ USER_ROLES : has
 ROLES ||--o{ USER_ROLES : assigned
 ROLES ||--o{ ROLE_PERMISSIONS : has
 PERMISSIONS ||--o{ ROLE_PERMISSIONS : grants
 USERS ||--o{ CONVERSATIONS : creates
 CONVERSATIONS ||--o{ PARTICIPANTS : contains
 USERS ||--o{ PARTICIPANTS : joins
 CONVERSATIONS ||--o{ MESSAGES : contains
 USERS ||--o{ MESSAGES : sends
 MESSAGES ||--o{ MESSAGE_HISTORY : versions
 USERS ||--o{ CHAT_SESSIONS : opens
 USERS ||--o{ FILES : owns
 FILES ||--o{ FILE_SHARES : shared
 FILES ||--o{ FILE_DOWNLOAD_LOG : downloaded
 MESSAGES ||--o{ MESSAGE_FILES : attaches
 FILES ||--o| MESSAGE_FILES : linked
 USERS ||--o{ AUDIT_LOG : acts
```

## Decisiones
- IDs numéricos con secuencias y triggers, compatibles con Oracle 19c.
- Fechas con `TIMESTAMP WITH TIME ZONE`; contenido sensible cifrado fuera de Oracle y persistido como CLOB cifrado.
- Hashes SHA-256 en hexadecimal minúscula con constraint de 64 caracteres.
- `storage_object_key` es una clave opaca, no una ruta; constraints bloquean `..`, `/../` y barras invertidas.
- Los bytes de archivo permanecen en almacenamiento externo ya existente; Oracle conserva metadatos, integridad, autorizaciones y trazabilidad.
- DDL Oracle hace commit implícito. Una migración puede quedar parcialmente aplicada; por eso cada archivo debe ser pequeño, probado y nunca editarse tras aplicarse.
