from datetime import datetime,timezone
import pytest
from application.dtos import CreateAuditEvent
from application.use_cases import RecordAuditEvent,GetAuditEvent
from domain.enums import *
from domain.exceptions import AuditEventNotFound,InvalidAuditEvent
from tests.fakes import MemoryAuditRepository
def dto(metadata=None): return CreateAuditEvent("evt_1234567890123456",datetime.now(timezone.utc),"message-service","message.sent",AuditOutcome.SUCCESS,AuditSeverity.INFO,ActorType.USER,"u1",metadata=metadata or {})
async def test_record_is_idempotent():
    r=MemoryAuditRepository();uc=RecordAuditEvent(r);a,c1=await uc.execute(dto());b,c2=await uc.execute(dto());assert c1 and not c2 and a.event_id==b.event_id
async def test_rejects_large_metadata():
    with pytest.raises(InvalidAuditEvent): await RecordAuditEvent(MemoryAuditRepository(),10).execute(dto({"x":"12345678901"}))
async def test_not_found():
    with pytest.raises(AuditEventNotFound): await GetAuditEvent(MemoryAuditRepository()).execute("missing")
