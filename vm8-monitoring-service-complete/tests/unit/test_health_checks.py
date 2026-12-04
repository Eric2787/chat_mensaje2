import pytest
from monitoring.application.use_cases import MonitoringUseCases
from monitoring.domain.enums import ServiceStatus
from tests.conftest import FakeAudit,FakeHealth
@pytest.mark.asyncio
async def test_successful_check_is_up(repository,policy):
    audit=FakeAudit();uc=MonitoringUseCases(repository,FakeHealth(),audit,policy);result=await uc.check_service("message")
    assert result.status is ServiceStatus.UP
    assert len(audit.events)==1
@pytest.mark.asyncio
async def test_slow_check_is_degraded(repository,policy):
    uc=MonitoringUseCases(repository,FakeHealth((True,1500,None)),FakeAudit(),policy);result=await uc.check_service("message")
    assert result.status is ServiceStatus.DEGRADED
@pytest.mark.asyncio
async def test_two_failures_are_down(repository,policy):
    uc=MonitoringUseCases(repository,FakeHealth((False,None,"timeout")),FakeAudit(),policy)
    assert (await uc.check_service("message")).status is ServiceStatus.DEGRADED
    assert (await uc.check_service("message")).status is ServiceStatus.DOWN
