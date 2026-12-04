# Chat Distribuido (`chat_mensaje`)

Plataforma de mensajería distribuida basada en microservicios FastAPI + WebSockets, con cifrado AES-256-GCM, historial de versiones, auditoría encadenada SHA-256, monitoreo de salud y cliente de escritorio con GUI (Tkinter).

## Arquitectura y Puertos

| VM | Servicio | Carpeta | Puerto |
|---|---|---|---|
| VM1 | Gateway Service (WebSocket `/ws`) | `gateway-service/` | `8000` |
| VM2 | Message Service | `message_service/` | `8002` |
| VM3 | History Service | `VM3_History_Service/` | `8003` |
| VM4 | Encryption Service (AES-256-GCM) | `encryption-service/` | `8004` |
| VM5 | Authentication Service (JWT RS256) | `authentication-service/` | `8005` |
| VM6 | User Service (Perfiles y Presencia) | `USER_SERVICE/` | `8006` |
| VM7 | Audit Service (Cadena SHA-256) | `audit_service/` | `8007` |
| VM8 | Monitoring Service | `vm8-monitoring-service-complete/` | `8008` |
| VM9 | Database Subsystem | `database/proyectodescomp2/oracle_database_19c/` | `8009` |

## Correcciones realizadas

1. **Rutas y contratos entre microservicios**:
   - `gateway-service` ahora envía mensajes a `POST /v1/messages` de `message_service` con `X-User-Id` y `conversation_id` determinístico (Sala General o DM), resuelve destinatarios por `user_id` o `username` y transmite eventos de presencia y edición/borrado en tiempo real.
   - `authentication-service` ahora expone `POST /validate`, `POST /api/v1/auth/verify`, `POST /api/v1/auth/verify-service` y `GET /api/v1/auth/conversations/{id}/access/{user_id}`, genera automáticamente llaves RSA de desarrollo si faltan, sincroniza usuarios con `USER_SERVICE` y escucha por defecto en el puerto `8005`.
   - `message_service` fue reubicado fuera de la carpeta con espacios e implementa sus 5 adaptadores HTTP (`HttpEncryptionAdapter`, `HttpHistoryAdapter`, `HttpAuditAdapter`, `HttpGatewayPublisherAdapter`, `HttpMembershipAdapter`) además de `GET /v1/messages` con descifrado automático.
   - `encryption-service` reemplaza el stub `ExternalKeyProvider` con `LocalKeyProvider` (HKDF-SHA256 + AES-256-GCM) y mueve la inicialización al `lifespan` de FastAPI.
   - `USER_SERVICE` deja de ser un placeholder y gestiona usuarios, presencia (`ONLINE`/`OFFLINE`), conversaciones y control de acceso.
   - `VM3_History_Service` y `vm8-monitoring-service-complete` corrigen sus clientes hacia `audit_service` (`POST /v1/audit/events` con `X-Audit-Api-Key` y formato `AuditEventRequest`).
2. **Modo dual de base de datos (`DB_MODE=sqlite` / `oracle`)**:
   - Por defecto usa SQLite en `data/*.db` para arrancar todo el sistema localmente sin requerir Oracle 19c.
   - Mantiene intacta la capa Oracle 19c activándola con `DB_MODE=oracle` y las variables `ORACLE_*`.
3. **Cliente con GUI (`gui_client/`)**:
   - Pantalla de login y registro con configuración de host/URLs.
   - Sala General y chats directos (DM) con lista de contactos e indicador de presencia en tiempo real.
   - Edición, eliminación y visor de historial de versiones por mensaje.
   - Pestaña de Monitoreo y Auditoría en vivo.

## Cómo ejecutar localmente

1. Inicia todos los microservicios en una terminal:
   ```powershell
   .\iniciar_servicios.ps1
   ```
2. Abre uno o varios clientes GUI en otras terminales:
   ```powershell
   .\iniciar_cliente_gui.ps1
   ```
3. Registra dos usuarios (ej. `alice` y `bob`; la contraseña debe tener al menos 12 caracteres, mayúscula, minúscula, número y símbolo como `ChatSeguro2026!`) y prueba enviando mensajes en la Sala General o por chat directo.
