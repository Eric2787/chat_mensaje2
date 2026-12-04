from uuid import uuid4
import asyncio
from application.dtos.message_dto import CreateMessageCommand
from application.use_cases.message_use_cases import CreateMessage
from domain.services.external_ports import EncryptionResult
class Repo:
    def __init__(self): self.saved=None
    async def add(self,m): self.saved=m
class Encryption:
    async def encrypt(self,p,c): return EncryptionResult("cipher","key-1")
class Membership:
    async def is_participant(self,u,c): return True
class Publisher:
    async def publish(self,t,p): self.event=(t,p)
class Audit:
    async def write(self,*args): self.args=args
def test_create_message():
    async def scenario():
        repo=Repo(); uc=CreateMessage(repo,Encryption(),Membership(),Publisher(),Audit())
        dto=await uc.execute(CreateMessageCommand(uuid4(),uuid4(),"hello"))
        assert dto.encrypted_content=="cipher" and repo.saved is not None
    asyncio.run(scenario())
