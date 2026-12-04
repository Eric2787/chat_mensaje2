import json
from datetime import datetime, timezone
from application.dtos import CreateAuditEvent
from domain.entities import AuditEvent
from domain.exceptions import AuditEventNotFound, InvalidAuditEvent
from domain.repositories import AuditFilter, AuditRepository
class RecordAuditEvent:
    def __init__(self, repository: AuditRepository, max_metadata_bytes: int=16384):
        self._repository=repository; self._max=max_metadata_bytes
    async def execute(self, dto: CreateAuditEvent) -> tuple[AuditEvent,bool]:
        if len(json.dumps(dto.metadata, separators=(",",":"), ensure_ascii=False).encode()) > self._max:
            raise InvalidAuditEvent("metadata exceeds configured size limit")
        received=datetime.now(timezone.utc)
        occurred=dto.occurred_at if dto.occurred_at.tzinfo else dto.occurred_at.replace(tzinfo=timezone.utc)
        event=AuditEvent(dto.event_id,occurred,received,dto.source_service,dto.action,dto.outcome,dto.severity,
            dto.actor_type,dto.actor_id,dto.resource_type,dto.resource_id,dto.correlation_id,dto.client_ip,dto.metadata)
        return await self._repository.append(event)
class GetAuditEvent:
    def __init__(self, repository: AuditRepository): self._repository=repository
    async def execute(self,event_id:str)->AuditEvent:
        event=await self._repository.get(event_id)
        if not event: raise AuditEventNotFound(event_id)
        return event
class SearchAuditEvents:
    def __init__(self, repository: AuditRepository): self._repository=repository
    async def execute(self,filters:AuditFilter): return await self._repository.search(filters)
