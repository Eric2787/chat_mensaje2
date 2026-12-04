from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from monitoring.domain.enums import AlertSeverity, AlertStatus, ServiceStatus

class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    service_name: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,49}$")
    instance_id: str = Field(min_length=1, max_length=100)
    occurred_at: datetime
    metadata: dict[str, str | int | float | bool] = Field(default_factory=dict)

class ServiceResponse(BaseModel):
    service_name: str
    status: ServiceStatus
    last_check_at: datetime | None
    last_heartbeat_at: datetime | None
    response_time_ms: int | None
    consecutive_failures: int
    detail: str | None

class SystemStatusResponse(BaseModel):
    overall_status: ServiceStatus
    generated_at: datetime
    services: list[ServiceResponse]

class AlertResponse(BaseModel):
    alert_id: int
    service_name: str
    severity: AlertSeverity
    status: AlertStatus
    message: str
    opened_at: datetime
    resolved_at: datetime | None

class HistoryResponse(BaseModel):
    history_id: int
    service_name: str
    previous_status: ServiceStatus
    new_status: ServiceStatus
    reason: str
    changed_at: datetime
