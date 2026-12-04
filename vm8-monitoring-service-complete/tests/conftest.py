import pytest
from monitoring.domain.entities import MonitoredService
from monitoring.domain.policy import StatusPolicy
from monitoring.infrastructure.repository import MemoryMonitoringRepository
class FakeHealth:
    def __init__(self, result=(True,20,None)): self.result=result
    async def check(self,url): return self.result
class FakeAudit:
    def __init__(self): self.events=[]
    async def publish(self,event): self.events.append(event)
@pytest.fixture
def service(): return MonitoredService(1,"message","http://vm2:8002","/health")
@pytest.fixture
def repository(service): return MemoryMonitoringRepository([service])
@pytest.fixture
def policy(): return StatusPolicy(1000,2,15)
