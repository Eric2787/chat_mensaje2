# VM8 Monitoring Service

Implementación exclusiva del Monitoring Service con Python 3.12, FastAPI, Pydantic v2, HTTPX y Oracle 19c.

## Capas
- **Domain**: entidades, estados y política UP/DOWN/DEGRADED/UNKNOWN. No conoce frameworks.
- **Application**: casos de uso y puertos abstractos.
- **Infrastructure**: adaptadores Oracle, HTTPX, scheduler y logging JSON.
- **Presentation**: API FastAPI, validación Pydantic y seguridad HMAC/API key.

## Reglas
- Health check cada 5 s.
- Latencia >= 1000 ms: DEGRADED.
- Primer fallo: DEGRADED; segundo consecutivo: DOWN.
- Último heartbeat con más de 15 s: DOWN.
- Cambio a DOWN/DEGRADED abre alerta; recuperación a UP resuelve alertas.
- Ejecutar con un solo worker para no duplicar el scheduler.

## Inicio rápido Debian 12
```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[test]'
cp .env.example .env
.venv/bin/pytest -q
.venv/bin/uvicorn monitoring.main:app --host 0.0.0.0 --port 8008 --workers 1
```
Consulte `docs/IMPLEMENTACION.md` para diseño, contratos, seguridad y despliegue completo.
