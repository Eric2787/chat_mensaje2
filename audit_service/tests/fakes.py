from domain.repositories import AuditRepository
class MemoryAuditRepository(AuditRepository):
    def __init__(self): self.events={}; self.seq=0
    async def append(self,e):
        if e.event_id in self.events:return self.events[e.event_id],False
        self.seq+=1
        from dataclasses import replace
        saved=replace(e,sequence_no=self.seq,previous_hash="0"*64,event_hash=str(self.seq).zfill(64));self.events[e.event_id]=saved;return saved,True
    async def get(self,event_id):return self.events.get(event_id)
    async def search(self,f):
        items=list(reversed(self.events.values()));return items[f.offset:f.offset+f.limit],len(items)
    async def ping(self):return True
