import json
from datetime import datetime, timezone
from monitoring.application.ports import AuditEventPublisher, HealthCheckClient, MonitoringRepository
from monitoring.domain.entities import Heartbeat, ServiceSnapshot
from monitoring.domain.enums import ServiceStatus
from monitoring.domain.exceptions import ServiceNotFound
from monitoring.domain.policy import StatusPolicy

class MonitoringUseCases:
    """Orquesta reglas de negocio sin depender de FastAPI, HTTPX u Oracle."""
    def __init__(self, repository: MonitoringRepository, health_client: HealthCheckClient,
                 audit_publisher: AuditEventPublisher, policy: StatusPolicy) -> None:
        self.repository = repository
        self.health_client = health_client
        self.audit_publisher = audit_publisher
        self.policy = policy

    async def register_heartbeat(self, name: str, instance_id: str,
                                 occurred_at: datetime, metadata: dict) -> ServiceSnapshot:
        if not await self.repository.get_service(name):
            raise ServiceNotFound(name)
        heartbeat = Heartbeat(name, instance_id, occurred_at, json.dumps(metadata, separators=(",", ":")))
        await self.repository.save_heartbeat(heartbeat)
        snapshot = await self.repository.get_snapshot(name) or ServiceSnapshot(name)
        snapshot.last_heartbeat_at = occurred_at
        if snapshot.status is ServiceStatus.UNKNOWN:
            snapshot.status = ServiceStatus.UP
        await self.repository.save_snapshot(snapshot)
        return snapshot

    async def check_service(self, name: str) -> ServiceSnapshot:
        service = await self.repository.get_service(name)
        if not service or not service.enabled:
            raise ServiceNotFound(name)
        snapshot = await self.repository.get_snapshot(name) or ServiceSnapshot(name)
        old = snapshot.status
        ok, latency, detail = await self.health_client.check(service.base_url.rstrip("/") + service.health_path)
        snapshot.last_check_at = datetime.now(timezone.utc)
        snapshot.response_time_ms = latency
        snapshot.detail = detail
        snapshot.status = self.policy.from_check(snapshot, ok, latency)
        if self.policy.heartbeat_expired(snapshot):
            snapshot.status = ServiceStatus.DOWN
            snapshot.detail = "heartbeat_expired"
        await self.repository.save_snapshot(snapshot)
        if old != snapshot.status:
            await self._transition(name, old, snapshot.status, snapshot.detail or "health_check")
        return snapshot

    async def check_all(self) -> None:
        for service in await self.repository.list_services():
            if service.enabled:
                await self.check_service(service.service_name)

    async def _transition(self, name: str, old: ServiceStatus, new: ServiceStatus, reason: str) -> None:
        await self.repository.record_transition(name, old, new, reason)
        if new in {ServiceStatus.DOWN, ServiceStatus.DEGRADED}:
            await self.repository.open_alert(name, f"{name} cambió de {old} a {new}: {reason}", new is ServiceStatus.DOWN)
        elif new is ServiceStatus.UP:
            await self.repository.resolve_open_alerts(name)
        await self.audit_publisher.publish({
            "event_type": "MONITORING_STATUS_CHANGED", "source": "monitoring-service",
            "service_name": name, "previous_status": old, "new_status": new,
            "reason": reason, "occurred_at": datetime.now(timezone.utc).isoformat()
        })

    async def system_status(self) -> tuple[ServiceStatus, list[ServiceSnapshot]]:
        services = await self.repository.list_services()
        snapshots = [await self.repository.get_snapshot(s.service_name) or ServiceSnapshot(s.service_name) for s in services]
        priorities = {ServiceStatus.UNKNOWN: 0, ServiceStatus.UP: 1, ServiceStatus.DEGRADED: 2, ServiceStatus.DOWN: 3}
        overall = max((x.status for x in snapshots), key=priorities.get, default=ServiceStatus.UNKNOWN)
        return overall, snapshots
