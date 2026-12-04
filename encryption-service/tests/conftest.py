import os, pytest
os.environ.update(ORACLE_DSN="x",ORACLE_USER="x",ORACLE_PASSWORD="x")
from encryption_service.application.ports import KeyProvider, OperationRepository
from encryption_service.domain.models import KeyReference
class FakeKeys(KeyProvider):
    key=b"k"*32; ref=KeyReference("chat-message",1)
    async def active_key(self,purpose): return self.ref,self.key
    async def key_by_version(self,reference): return self.key
class FakeRepo(OperationRepository):
    def __init__(self): self.records=[]
    async def save(self,r): self.records.append(r)
@pytest.fixture
def deps(): return FakeKeys(),FakeRepo()
