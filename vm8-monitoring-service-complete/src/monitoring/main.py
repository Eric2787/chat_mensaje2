from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from monitoring.application.use_cases import MonitoringUseCases
from monitoring.domain.policy import StatusPolicy
from monitoring.infrastructure.config import Settings
from monitoring.infrastructure.http_clients import (
    HttpxAuditPublisher,
    HttpxHealthCheckClient,
)
from monitoring.infrastructure.logging_config import configure_logging
from monitoring.infrastructure.repository import (
    SqliteMonitoringRepository,
)
from monitoring.infrastructure.scheduler import HealthCheckScheduler
from monitoring.presentation.api import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    configure_logging(settings.log_level)
    app.state.settings = settings
    pool = None

    if settings.db_mode.lower() == "oracle":
        import oracledb
        from monitoring.infrastructure.repository import OracleMonitoringRepository

        pool = oracledb.create_pool(
            user=settings.oracle_user,
            password=settings.oracle_password.get_secret_value(),
            dsn=settings.oracle_dsn,
            min=1,
            max=5,
            increment=1,
        )
        repo = OracleMonitoringRepository(pool)
    else:
        seed_services = {
            "gateway": settings.gateway_url,
            "message": settings.message_url,
            "history": settings.history_url,
            "encryption": settings.encryption_url,
            "authentication": settings.authentication_url,
            "user": settings.user_url,
            "audit": settings.audit_url,
        }
        repo = SqliteMonitoringRepository(settings.sqlite_db_path, seed_services)

    client = httpx.AsyncClient(
        timeout=httpx.Timeout(
            settings.http_timeout_seconds, connect=settings.http_timeout_seconds
        ),
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )
    use_cases = MonitoringUseCases(
        repo,
        HttpxHealthCheckClient(client),
        HttpxAuditPublisher(
            client,
            settings.audit_base_url,
            settings.audit_bearer_token.get_secret_value(),
        ),
        StatusPolicy(
            settings.degraded_latency_ms,
            settings.failures_before_down,
            settings.heartbeat_ttl_seconds,
        ),
    )
    app.state.use_cases = use_cases
    scheduler = HealthCheckScheduler(use_cases, settings.check_interval_seconds)
    scheduler.start()
    yield
    await scheduler.stop()
    await client.aclose()
    if pool is not None:
        pool.close(force=True)


app = FastAPI(
    title="VM8 Monitoring Service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def capture_raw_body(request: Request, call_next):
    request.state.raw_body = await request.body()
    return await call_next(request)


app.include_router(router)
