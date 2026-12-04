# Message Service

Clean Architecture implementation limited to message creation, edit, soft deletion and delivery-event publication. External services are represented only by abstract ports.

## Run
1. Execute `sql/01_global_schema.sql`, `02_service_security.sql`, and `03_message_service_procedure.sql` with suitable DBA accounts.
2. Copy `.env.example` to `.env`; obtain passwords from a secret manager.
3. Install: `python -m pip install -e '.[test]'`.
4. Composition must inject concrete adapters for the already-existing Encryption, Gateway, History and Audit services into `app.state`.
5. Run: `uvicorn main:app --host 0.0.0.0 --port 8080`.

## Trust boundary
`X-User-Id` must be stripped from public traffic and injected only by the trusted Gateway. Use mTLS or a private service network. All Oracle statements use bind variables. Message content is encrypted by the existing Encryption Service before persistence.

## API contracts
- `POST /v1/messages`: `{conversation_id, content, reply_to_message_id?}`
- `PATCH /v1/messages/{id}`: `{content, expected_version}`
- `DELETE /v1/messages/{id}` with `If-Match-Version`

Events: `message.created`, `message.updated`, `message.deleted`.
