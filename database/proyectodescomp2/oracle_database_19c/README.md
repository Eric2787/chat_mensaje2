# Subsistema Oracle Database 19c

Subsistema exclusivo de gobierno, despliegue y verificación del esquema corporativo compartido del chat distribuido.

## Alcance
- Esquema global Oracle 19c: seguridad, chat, auditoría, monitoreo y archivos.
- Usuarios Oracle independientes por servicio y privilegios mínimos.
- API administrativa propia del subsistema para salud, versión y migraciones.
- No contiene lógica, endpoints, repositorios ni implementaciones de los demás servicios.

## Requisitos
- Python 3.12+
- Oracle Database 19c
- Oracle Instant Client solo si se usa modo Thick; por defecto `python-oracledb` Thin.

## Inicio
1. Copie `.env.example` a `.env` y configure credenciales del propietario del esquema.
2. Como SYS ejecute `sql/security/01_roles_users.sql` sustituyendo contraseñas y tablespaces.
3. Como `CHAT_SCHEMA_OWNER`, ejecute en orden los archivos de `sql/schema` y `sql/security/02_grants.sql`.
4. Instale: `pip install -e .[dev]`.
5. Ejecute: `uvicorn main:app --host 0.0.0.0 --port 8080`.
6. Pruebas: `pytest`.

> Las contraseñas nunca están embebidas. El script de usuarios usa variables SQL*Plus y obliga a establecer secretos durante el despliegue.
