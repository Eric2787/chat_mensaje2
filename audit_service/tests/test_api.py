import hashlib,hmac,time
from datetime import datetime,timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient
from application.use_cases import *
from config.settings import Settings
from presentation.errors import install_error_handlers
from presentation.routes import build_router
from presentation.security import Security
from tests.fakes import MemoryAuditRepository
def app_client():
    s=Settings(ingest_api_key="k",gateway_hmac_secret="g"); r=MemoryAuditRepository(); app=FastAPI();app.include_router(build_router(RecordAuditEvent(r),GetAuditEvent(r),SearchAuditEvents(r),Security(s)));install_error_handlers(app);return TestClient(app)
def body(): return {"event_id":"evt_1234567890123456","occurred_at":datetime.now(timezone.utc).isoformat(),"source_service":"message-service","action":"message.sent","outcome":"SUCCESS","severity":"INFO","actor":{"type":"USER","id":"u1"},"metadata":{}}
def auth():
    ts=str(int(time.time()));roles="audit_reader";p=f"u1\n{roles}\n{ts}".encode();sig=hmac.new(b"g",p,hashlib.sha256).hexdigest();return {"X-Principal-Id":"u1","X-Roles":roles,"X-Request-Timestamp":ts,"X-Gateway-Signature":sig}
def test_create_and_get():
    c=app_client();res=c.post("/v1/audit/events",json=body(),headers={"X-Audit-Api-Key":"k"});assert res.status_code==201
    got=c.get("/v1/audit/events/evt_1234567890123456",headers=auth());assert got.status_code==200 and got.json()["actor"]["id"]=="u1"
def test_ingestion_rejects_bad_key(): assert app_client().post("/v1/audit/events",json=body(),headers={"X-Audit-Api-Key":"bad"}).status_code==401
