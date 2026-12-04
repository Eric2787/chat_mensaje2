from datetime import datetime, timezone
import logging
import re
import time
from uuid import uuid4

import httpx

logger = logging.getLogger(__name__)


class HttpxHealthCheckClient:
    """Adaptador HTTPX para contratos GET /health externos."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def check(self, url: str) -> tuple[bool, int | None, str | None]:
        started = time.perf_counter()
        try:
            response = await self.client.get(url)
            latency = round((time.perf_counter() - started) * 1000)
            if response.status_code == 200:
                return True, latency, None
            return False, latency, f"http_{response.status_code}"
        except httpx.TimeoutException:
            return False, None, "timeout"
        except httpx.HTTPError as exc:
            return False, None, type(exc).__name__


class HttpxAuditPublisher:
    """Publica eventos de monitoreo al Audit Service (VM7)."""

    def __init__(self, client: httpx.AsyncClient, base_url: str, token: str) -> None:
        self.client = client
        self.url = base_url.rstrip("/") + "/v1/audit/events"
        self.token = token

    async def publish(self, event: dict) -> None:
        raw_action = str(event.get("event_type", "monitoring.status.changed"))
        action = (
            re.sub(r"[^a-z0-9._-]+", ".", raw_action.lower().replace("_", ".")).strip(".")
            or "monitoring.event"
        )
        new_status = str(event.get("new_status", "INFO"))
        severity = "CRITICAL" if new_status == "DOWN" else "WARNING" if new_status == "DEGRADED" else "INFO"
        payload = {
            "event_id": str(uuid4()),
            "occurred_at": event.get("occurred_at") or datetime.now(timezone.utc).isoformat(),
            "source_service": "monitoring-service",
            "action": action,
            "outcome": "SUCCESS",
            "severity": severity,
            "actor": {"type": "SERVICE", "id": "monitoring-service"},
            "resource": {
                "type": "SERVICE",
                "id": str(event.get("service_name", "unknown")),
            },
            "correlation_id": str(uuid4()),
            "metadata": {
                k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
                for k, v in event.items()
            },
        }
        try:
            response = await self.client.post(
                self.url,
                json=payload,
                headers={"X-Audit-Api-Key": self.token},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error(
                "audit_publish_failed",
                extra={"error_type": type(exc).__name__, "event_type": event.get("event_type")},
            )
