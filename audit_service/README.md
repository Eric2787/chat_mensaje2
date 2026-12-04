# Audit Service

Servicio append-only que recibe, valida, persiste y consulta eventos de auditoría del ecosistema de chat. No autentica usuarios, no procesa mensajes y no implementa servicios externos.

## Responsabilidad
- Registra acciones de seguridad y negocio con idempotencia (`event_id`).
- Mantiene evidencia inmutable y encadenada con SHA-256 (`previous_hash`, `event_hash`).
- Consulta por actor, servicio, acción, recurso, severidad y rango temporal.
- Administra solo `AUDIT_EVENTS` y `AUDIT_CHAIN_HEAD`.

## Dependencias consumidas
- Oracle Database 19c.
- Gateway/autenticación existentes: entregan identidad vía headers firmados.
- Microservicios productores: invocan el endpoint de ingestión con API key.
- Monitoring existente: consume `/health/live` y `/health/ready`.

## Arquitectura interna
- `domain`: entidad, enums, excepciones y puerto de repositorio.
- `application`: DTOs y casos de uso.
- `infrastructure`: Oracle, configuración y logging estructurado.
- `presentation`: FastAPI, modelos HTTP, seguridad de borde y errores.

## Ejecución
```bash
cp .env.example .env
pip install -e '.[test]'
uvicorn main:app --host 0.0.0.0 --port 8080
```

Ejecute primero `sql/001_create_audit_schema.sql` con una cuenta autorizada.

## Seguridad
- Ingesta: `X-Audit-Api-Key`, comparada en tiempo constante.
- Consultas: headers preautenticados `X-Principal-Id`, `X-Roles`, `X-Request-Timestamp`, `X-Gateway-Signature`.
- Firma: HMAC-SHA256 de `principal_id + "\n" + roles + "\n" + timestamp`; tolerancia de 300 s.
- Roles: `audit_reader` o `audit_admin`.
- Payload máximo lógico: 16 KiB serializado; no se guardan secretos intencionalmente.

## Contratos de integración
Productores: Authentication, Message, History, Encryption, User, Gateway y demás servicios existentes consumen `POST /v1/audit/events`.

Ejemplo:
```json
{
  "event_id":"018fd4d8-6d3e-7cad-a69b-0242ac120002",
  "occurred_at":"2026-12-01T22:00:00Z",
  "source_service":"message-service",
  "action":"message.sent",
  "outcome":"SUCCESS",
  "severity":"INFO",
  "actor":{"type":"USER","id":"user-123"},
  "resource":{"type":"MESSAGE","id":"msg-456"},
  "correlation_id":"corr-789",
  "client_ip":"203.0.113.8",
  "metadata":{"conversation_id":"conv-1"}
}
```
Respuesta `201` al crear y `200` al repetir el mismo `event_id`.

Consumidores: personal/servicios autorizados consultan `GET /v1/audit/events` y `GET /v1/audit/events/{event_id}`. Monitoring consulta salud.

## Pruebas
```bash
pytest -q
```
Las pruebas unitarias no requieren Oracle. La integración con Oracle se activa con `RUN_ORACLE_INTEGRATION=1` y las variables de entorno.
