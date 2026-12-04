"""Cliente HTTP hacia el Audit Service (VM7) existente."""

from __future__ import annotations

import re
from uuid import uuid4

import httpx

from history_service.config.logging_config import get_logger
from history_service.domain.exceptions.history_exceptions import (
    ExternalServiceUnavailableError,
)
from history_service.domain.interfaces.external_clients import (
    AuditClientInterface,
    AuditEventPayload,
)

logger = get_logger(__name__)


def _normalize_action(action: str) -> str:
    cleaned = re.sub(r"[^a-z0-9._-]+", ".", action.strip().lower().replace("_", "."))
    return cleaned.strip(".") or "history.event"


class HttpAuditClient(AuditClientInterface):
    """Envia eventos de auditoria al Audit Service externo por HTTP."""

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 3.0,
        api_key: str = "chat-audit-ingest-key-dev-2026",
    ) -> None:
        """Inicializa el cliente HTTP con URL base, API key y timeout configurado."""
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=timeout_seconds,
        )

    def close(self) -> None:
        """Cierra las conexiones HTTP abiertas del cliente."""
        self._client.close()

    def record_event(self, event: AuditEventPayload) -> None:
        """Envia un evento de auditoria en formato AuditEventRequest a VM7."""
        outcome = event.outcome.upper()
        if outcome not in {"SUCCESS", "FAILURE", "DENIED"}:
            outcome = "SUCCESS"
        resource_type = re.sub(r"[^A-Z0-9_]", "_", event.resource_type.upper()) or "RESOURCE"
        payload = {
            "event_id": str(uuid4()),
            "occurred_at": event.occurred_at.isoformat(),
            "source_service": "history-service",
            "action": _normalize_action(event.action),
            "outcome": outcome,
            "severity": "INFO" if outcome == "SUCCESS" else "WARNING",
            "actor": {
                "type": "SERVICE" if event.actor_id == "internal-service" else "USER",
                "id": event.actor_id,
            },
            "resource": {
                "type": resource_type,
                "id": event.resource_id,
            },
            "correlation_id": event.correlation_id,
            "metadata": event.metadata,
        }
        headers = {
            "X-Correlation-ID": event.correlation_id,
            "X-Audit-Api-Key": self._api_key,
        }
        try:
            response = self._client.post(
                "/v1/audit/events",
                json=payload,
                headers=headers,
            )
            if response.status_code >= 500:
                raise ExternalServiceUnavailableError(
                    "Audit Service respondio con error interno."
                )
        except httpx.HTTPError as exc:
            logger.warning(
                "Error de red al enviar evento a Audit Service",
                extra={"extra_fields": {"error": str(exc)}},
            )
            raise ExternalServiceUnavailableError(
                "Audit Service no disponible en este momento."
            ) from exc
