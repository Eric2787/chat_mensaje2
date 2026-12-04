from dataclasses import dataclass
from datetime import datetime
from monitoring.domain.enums import AlertSeverity, AlertStatus, ServiceStatus

@dataclass(frozen=True, slots=True)
class MonitoredService:
    """Configuración persistida de un servicio externo, sin implementar dicho servicio."""
    service_id: int | None
    service_name: str
    base_url: str
    health_path: str
    enabled: bool = True

@dataclass(slots=True)
class ServiceSnapshot:
    """Último estado conocido y métricas operativas de un servicio."""
    service_name: str
    status: ServiceStatus = ServiceStatus.UNKNOWN
    last_check_at: datetime | None = None
    last_heartbeat_at: datetime | None = None
    response_time_ms: int | None = None
    consecutive_failures: int = 0
    detail: str | None = None

@dataclass(frozen=True, slots=True)
class Heartbeat:
    service_name: str
    instance_id: str
    occurred_at: datetime
    metadata_json: str | None = None

@dataclass(slots=True)
class MonitoringAlert:
    alert_id: int | None
    service_name: str
    severity: AlertSeverity
    status: AlertStatus
    message: str
    opened_at: datetime
    resolved_at: datetime | None = None
