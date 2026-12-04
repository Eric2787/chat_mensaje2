import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
import structlog
from application.use_cases import GetAuditEvent, RecordAuditEvent, SearchAuditEvents
from config.settings import get_settings
from infrastructure.logging import configure_logging
from infrastructure.sqlite_repository import SqliteAuditRepository
from presentation.errors import install_error_handlers
from presentation.routes import build_router
from presentation.security import Security

settings = get_settings()
configure_logging(settings.log_level)
log = structlog.get_logger()


class RepoProxy:
    def __init__(self, inner):
        self.inner = inner

    async def append(self, event):
        return await self.inner.append(event)

    async def get(self, event_id):
        return await self.inner.get(event_id)

    async def search(self, filters):
        return await self.inner.search(filters)

    async def ping(self):
        return await self.inner.ping()


pool = None
repo_proxy = RepoProxy(None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool
    if settings.db_mode.lower() == "oracle":
        from infrastructure.oracle import OraclePool
        from infrastructure.repositories import OracleAuditRepository

        pool = OraclePool(settings)
        await pool.open()

        class PoolProxy:
            def acquire(self):
                return pool.pool.acquire()

        repo_proxy.inner = OracleAuditRepository(PoolProxy())
    else:
        repo_proxy.inner = SqliteAuditRepository(settings.sqlite_db_path)

    log.info("service_started", service=settings.service_name, db_mode=settings.db_mode)
    yield
    if pool is not None:
        await pool.close()
    log.info("service_stopped", service=settings.service_name)


app = FastAPI(title="Audit Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = request.headers.get("X-Request-Id", str(uuid.uuid4()))
    structlog.contextvars.bind_contextvars(
        request_id=request.state.request_id,
        path=request.url.path,
        method=request.method,
    )
    try:
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        return response
    finally:
        structlog.contextvars.clear_contextvars()


security = Security(settings)
app.include_router(
    build_router(
        RecordAuditEvent(repo_proxy, settings.max_metadata_bytes),
        GetAuditEvent(repo_proxy),
        SearchAuditEvents(repo_proxy),
        security,
    )
)
install_error_handlers(app)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "UP", "service": "audit-service"}


@app.get("/health/live", tags=["health"])
async def live():
    return {"status": "UP"}


@app.get("/health/ready", tags=["health"])
async def ready(response: Response):
    ok = repo_proxy.inner is not None and await repo_proxy.ping()
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "UP" if ok else "DOWN"}
