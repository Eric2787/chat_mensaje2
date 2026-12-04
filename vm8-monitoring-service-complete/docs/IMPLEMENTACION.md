# Guía de implementación de VM8

## API
- `GET /health`: liveness.
- `GET /services`: estado agregado.
- `GET /services/{service_name}`: estado actual.
- `POST /heartbeat`: heartbeat HMAC.
- `GET /alerts`: administrativo, API key.
- `GET /status/history`: administrativo, API key.
- `POST /admin/checks/{service_name}`: check forzado.

## Contrato de health
Monitoring consume `GET {base_url}/health`; HTTP 200 es respuesta técnica satisfactoria. No implementa ese endpoint externo.

## Contrato de heartbeat
JSON: `{"service_name":"message","instance_id":"vm2-1","occurred_at":"2026-12-02T20:00:00Z","metadata":{"version":"1.0"}}`.
Cabeceras: `X-Service-Name`, `X-Timestamp` Unix y `X-Signature`. Firma: HMAC-SHA256 hexadecimal de `service_name.timestamp.raw_body`. Ventana anti-replay: 30 s.

## Evento a Audit
`{"event_type":"MONITORING_STATUS_CHANGED","source":"monitoring-service","service_name":"message","previous_status":"UP","new_status":"DOWN","reason":"timeout","occurred_at":"..."}` a `POST /api/v1/events` con Bearer token.

## Debian 12
Debian 12 incluye normalmente Python 3.11. Instale Python 3.12 en paralelo mediante el repositorio aprobado por su institución, pyenv o compilación con `make altinstall`; no reemplace `/usr/bin/python3`.
```bash
sudo apt update
sudo apt install -y build-essential libssl-dev libffi-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev libncursesw5-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev liblzma-dev curl unzip
sudo useradd --system --home /opt/monitoring-service --shell /usr/sbin/nologin monitoring
sudo mkdir -p /opt/monitoring-service /etc/monitoring-service
sudo chown -R monitoring:monitoring /opt/monitoring-service
sudo -u monitoring python3.12 -m venv /opt/monitoring-service/.venv
sudo -u monitoring /opt/monitoring-service/.venv/bin/python -m pip install -e '/opt/monitoring-service[test]'
sudo install -o root -g monitoring -m 0640 .env.example /etc/monitoring-service/monitoring.env
```
Edite el archivo de entorno, ejecute `db/001_monitoring_schema.sql` como propietario del esquema y después:
```bash
sudo cp deploy/monitoring.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now monitoring
sudo systemctl status monitoring
journalctl -u monitoring -f
curl -s http://127.0.0.1:8008/health
```
`python-oracledb` Thin mode no requiere Oracle Instant Client para conexiones ordinarias. Instale Instant Client únicamente si necesita Thick mode o funciones OCI específicas.

## Errores
- `externally-managed-environment`: use el virtualenv, nunca `sudo pip`.
- `DPY-6005`: valide `nc -vz 10.0.0.9 1521`, DSN y service name.
- Todo DOWN: pruebe `curl -v http://IP:PUERTO/health` desde VM8.
- Checks duplicados: confirme `--workers 1`.
- 401 heartbeat: compruebe secreto, bytes exactos del cuerpo, reloj NTP y timestamp Unix.

## Seguridad
Variables de entorno con 0640, usuario sin shell, HMAC anti-replay, API key comparada en tiempo constante, bind variables Oracle, Pydantic `extra=forbid`, límites de paginación, timeouts HTTP, logs JSON sin cuerpos ni secretos y hardening systemd. En producción, use TLS/mTLS y rotación de secretos.
