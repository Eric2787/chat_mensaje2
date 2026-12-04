from enum import StrEnum

class ServiceStatus(StrEnum):
    """Estados válidos de un servicio monitoreado."""
    UNKNOWN = "UNKNOWN"
    UP = "UP"
    DEGRADED = "DEGRADED"
    DOWN = "DOWN"

class AlertSeverity(StrEnum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

class AlertStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
