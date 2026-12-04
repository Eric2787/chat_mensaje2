from datetime import datetime,timezone
import pytest
from monitoring.application.use_cases import MonitoringUseCases
from monitoring.domain.enums import ServiceStatus
from tests.conftest import FakeAudit,FakeHealth
@pytest.mark.asyncio
async def test_heartbeat_is_persisted(repository,policy):
    uc=MonitoringUseCases(repository,FakeHealth(),FakeAudit(),policy);now=datetime.now(timezone.utc)
    result=await uc.register_heartbeat("message","vm2-1",now,{"version":"1"})
    assert result.status is ServiceStatus.UP
    assert repository.heartbeats[0].instance_id=="vm2-1"
