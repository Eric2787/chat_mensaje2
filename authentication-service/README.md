# Authentication Service

Servicio académico de autenticación para Oracle Database 19c, FastAPI y Python 3.12. Escucha en `0.0.0.0:8001`, pero los clientes usan **http://192.168.0.92:8001**. Para credenciales reales en LAN, coloque TLS delante del servicio con Caddy, Nginx o HAProxy.

## Arch Linux

```bash
sudo pacman -S --needed python python-pip openssl nftables
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
cp .env.example .env
python scripts/generate_dev_keys.py
set -a; source .env; set +a
uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8001
```

Configure los datos Oracle en `.env`; no confirme ese archivo. `python-oracledb` funciona en modo Thin con Oracle 19c sin Instant Client para este uso.

## Oracle 19c

1. Un administrador reemplaza `<AUTH_OWNER_PASSWORD>`, `<AUTH_SERVICE_PASSWORD>` y `<AUTH_TABLESPACE>` en `database/admin/001_create_users_and_role.sql` mediante un canal seguro.
2. Conectado como `AUTH_OWNER`, ejecuta `database/migrations/V001__authentication_schema.sql` y `database/seeds/001_roles.sql`.
3. Ejecuta `database/admin/002_grants.sql` como `AUTH_OWNER`.
4. Configura `ORACLE_USER=AUTH_SERVICE_USER` y su contraseña solo en `.env` o un secreto del sistema.
5. Comprueba con `python scripts/check_oracle.py`.

El runtime no recibe privilegios DBA, `ANY TABLE`, creación de usuarios ni concesión de privilegios.

## Pruebas

```bash
pytest -m 'not oracle'
pytest --cov=app --cov-report=term-missing -m 'not oracle'
RUN_ORACLE_TESTS=1 pytest -m oracle
```

Las pruebas Oracle requieren una base 19c ya preparada. Las unitarias usan repositorios simulados.

## Curl desde la LAN

```bash
curl http://192.168.0.92:8001/health/live
curl http://192.168.0.92:8001/.well-known/jwks.json
curl -X POST http://192.168.0.92:8001/api/v1/auth/register -H 'Content-Type: application/json' -d '{"username":"alumno","email":"alumno@example.test","password":"Clave-Segura-2026!","password_confirmation":"Clave-Segura-2026!"}'
curl -X POST http://192.168.0.92:8001/api/v1/auth/login -H 'Content-Type: application/json' -d '{"identifier":"alumno","password":"Clave-Segura-2026!"}'
```

No capture ni publique los tokens devueltos.

## Firewall con nftables

Permita 8001/TCP solo desde la subred LAN y conserve SSH antes de activar reglas:

```bash
sudo nft add table inet auth_filter
sudo nft 'add chain inet auth_filter input { type filter hook input priority 0; policy accept; }'
sudo nft add rule inet auth_filter input ip saddr 192.168.0.0/24 tcp dport 8005 accept
sudo nft add rule inet auth_filter input tcp dport 8005 drop
sudo nft list ruleset
```

Para persistencia en Arch Linux, revise las reglas antes de guardar en `/etc/nftables.conf` y habilite `nftables.service`. En producción, exponga preferentemente 443/TCP con TLS y mantenga 8001 accesible solo desde el proxy.

## Limitaciones

- Una instancia de API y una instancia Oracle no son alta disponibilidad.
- La recuperación de contraseña devuelve una respuesta uniforme, pero el canal de entrega está deliberadamente sin configurar. No se inventa un servicio de correo.
- Los access tokens revocados localmente pueden conservar validez hasta 15 minutos.
- El rate limiting distribuido requiere Redis/Valkey o un gateway; el bloqueo persistente por cuenta sí se guarda en Oracle.
