from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from domain.enums import ActorType, AuditOutcome, AuditSeverity
@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_id: str
    occurred_at: datetime
    received_at: datetime
    source_service: str
    action: str
    outcome: AuditOutcome
    severity: AuditSeverity
    actor_type: ActorType
    actor_id: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    correlation_id: str | None = None
    client_ip: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    sequence_no: int | None = None
    previous_hash: str | None = None
    event_hash: str | None = None
