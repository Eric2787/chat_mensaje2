from datetime import datetime, timedelta, timezone
from monitoring.domain.entities import ServiceSnapshot
from monitoring.domain.enums import ServiceStatus

class StatusPolicy:
    """Reglas puras para clasificar disponibilidad, latencia y pérdida de heartbeat."""
    def __init__(self, degraded_latency_ms: int, failures_before_down: int, heartbeat_ttl_seconds: int) -> None:
        self.degraded_latency_ms = degraded_latency_ms
        self.failures_before_down = failures_before_down
        self.heartbeat_ttl = timedelta(seconds=heartbeat_ttl_seconds)

    def from_check(self, snapshot: ServiceSnapshot, http_ok: bool, latency_ms: int | None) -> ServiceStatus:
        if http_ok:
            snapshot.consecutive_failures = 0
            if latency_ms is not None and latency_ms >= self.degraded_latency_ms:
                return ServiceStatus.DEGRADED
            return ServiceStatus.UP
        snapshot.consecutive_failures += 1
        return ServiceStatus.DOWN if snapshot.consecutive_failures >= self.failures_before_down else ServiceStatus.DEGRADED

    def heartbeat_expired(self, snapshot: ServiceSnapshot, now: datetime | None = None) -> bool:
        now = now or datetime.now(timezone.utc)
        return snapshot.last_heartbeat_at is not None and now - snapshot.last_heartbeat_at > self.heartbeat_ttl
