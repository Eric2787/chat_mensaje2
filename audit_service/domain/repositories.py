from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from domain.entities import AuditEvent
@dataclass(frozen=True, slots=True)
class AuditFilter:
    actor_id: str|None=None; source_service: str|None=None; action: str|None=None
    resource_type: str|None=None; resource_id: str|None=None; severity: str|None=None
    from_time: datetime|None=None; to_time: datetime|None=None; limit: int=100; offset: int=0
class AuditRepository(ABC):
    @abstractmethod
    async def append(self, event: AuditEvent) -> tuple[AuditEvent, bool]: ...
    @abstractmethod
    async def get(self, event_id: str) -> AuditEvent|None: ...
    @abstractmethod
    async def search(self, filters: AuditFilter) -> tuple[list[AuditEvent], int]: ...
    @abstractmethod
    async def ping(self) -> bool: ...
