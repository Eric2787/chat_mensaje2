"""HTTP integration adapters connecting Message Service to the rest of the platform."""
from __future__ import annotations

import base64
from datetime import UTC, datetime
import json
import logging
import re
from uuid import UUID, uuid4

import httpx

from domain.services.external_ports import (
    AuditPort,
    EncryptionPort,
    EncryptionResult,
    GatewayPublisherPort,
    HistoryPort,
    MembershipPort,
)

logger = logging.getLogger(__name__)
GENERAL_CONVERSATION_ID = UUID("00000000-0000-0000-0000-000000000001")


class HttpEncryptionAdapter(EncryptionPort):
    """Encrypts and decrypts message payloads via Encryption Service (VM4)."""

    def __init__(self, client: httpx.AsyncClient, base_url: str) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    @staticmethod
    def _aad_b64(conversation_id: UUID) -> str:
        raw = f"conversation:{conversation_id}".encode("utf-8")
        return base64.b64encode(raw).decode("ascii")

    async def encrypt(self, plaintext: str, conversation_id: UUID) -> EncryptionResult:
        payload = {
            "plaintext_b64": base64.b64encode(plaintext.encode("utf-8")).decode("ascii"),
            "aad_b64": self._aad_b64(conversation_id),
            "purpose": "message",
        }
        headers = {
            "X-Caller-Id": "message-service",
            "X-Correlation-ID": str(uuid4()),
        }
        resp = await self._client.post(
            f"{self._base_url}/v1/encrypt", json=payload, headers=headers
        )
        resp.raise_for_status()
        data = resp.json()
        envelope_json = json.dumps(data, separators=(",", ":"))
        key_ref = f"{data['key_id']}:v{data['key_version']}"
        return EncryptionResult(ciphertext=envelope_json, key_id=key_ref)

    async def decrypt(self, encrypted_content: str, conversation_id: UUID) -> str:
        if not encrypted_content:
            return ""
        try:
            env = json.loads(encrypted_content)
        except ValueError:
            return encrypted_content
        if not isinstance(env, dict) or "ciphertext_b64" not in env:
            return encrypted_content

        payload = {**env, "aad_b64": self._aad_b64(conversation_id)}
        headers = {
            "X-Caller-Id": "message-service",
            "X-Correlation-ID": str(uuid4()),
        }
        resp = await self._client.post(
            f"{self._base_url}/v1/decrypt", json=payload, headers=headers
        )
        resp.raise_for_status()
        b64_plain = resp.json()["plaintext_b64"]
        return base64.b64decode(b64_plain).decode("utf-8")


class HttpMembershipAdapter(MembershipPort):
    """Checks conversation access via User Service (VM6)."""

    def __init__(self, client: httpx.AsyncClient, base_url: str) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    async def is_participant(self, user_id: UUID, conversation_id: UUID) -> bool:
        if conversation_id == GENERAL_CONVERSATION_ID:
            return True
        try:
            resp = await self._client.get(
                f"{self._base_url}/api/v1/conversations/{conversation_id}/access/{user_id}"
            )
            if resp.status_code == 200:
                return bool(resp.json().get("allowed", False))
            return False
        except httpx.HTTPError as exc:
            logger.warning("user_service_membership_check_failed: %s", exc)
            return True


class HttpHistoryAdapter(HistoryPort):
    """Records message creation, modification and deletion in History Service (VM3)."""

    def __init__(
        self, client: httpx.AsyncClient, base_url: str, service_token: str
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._service_token = service_token

    async def record_version(
        self, message_id: UUID, ciphertext: str, version: int
    ) -> None:
        # Kept for interface compatibility; full events use record_event.
        return None

    async def record_event(
        self,
        *,
        message_id: UUID,
        conversation_id: UUID,
        actor_id: UUID,
        action: str,
        previous_content: str | None,
        new_content: str,
        is_encrypted: bool = False,
    ) -> None:
        payload = {
            "message_id": str(message_id),
            "conversation_id": str(conversation_id),
            "actor_id": str(actor_id),
            "action": action,
            "previous_content": previous_content,
            "new_content": new_content,
            "content_type": "TEXT",
            "is_encrypted": is_encrypted,
            "occurred_at": datetime.now(UTC).isoformat(),
            "attachments": [],
        }
        headers = {
            "X-Service-Token": self._service_token,
            "X-Correlation-ID": str(uuid4()),
        }
        try:
            resp = await self._client.post(
                f"{self._base_url}/api/v1/history/entries",
                json=payload,
                headers=headers,
            )
            if resp.status_code >= 400:
                logger.warning(
                    "history_record_rejected status=%s body=%s",
                    resp.status_code,
                    resp.text,
                )
        except httpx.HTTPError as exc:
            logger.warning("history_service_unreachable: %s", exc)


class HttpGatewayPublisherAdapter(GatewayPublisherPort):
    """Notifies Gateway Service (VM1) about message lifecycle events."""

    def __init__(self, client: httpx.AsyncClient, base_url: str) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    async def publish(self, event_type: str, payload: dict[str, object]) -> None:
        try:
            await self._client.post(
                f"{self._base_url}/internal/events",
                json={"event_type": event_type, "payload": payload},
            )
        except httpx.HTTPError as exc:
            logger.debug("gateway_publish_failed: %s", exc)


class HttpAuditAdapter(AuditPort):
    """Publishes audit events to Audit Service (VM7)."""

    def __init__(
        self, client: httpx.AsyncClient, base_url: str, api_key: str
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key

    async def write(
        self,
        action: str,
        actor_id: UUID,
        resource_id: UUID,
        metadata: dict[str, object],
    ) -> None:
        normalized_action = (
            re.sub(r"[^a-z0-9._-]+", ".", action.strip().lower().replace("_", "."))
            .strip(".")
            or "message.event"
        )
        payload = {
            "event_id": str(uuid4()),
            "occurred_at": datetime.now(UTC).isoformat(),
            "source_service": "message-service",
            "action": normalized_action,
            "outcome": "SUCCESS",
            "severity": "INFO",
            "actor": {"type": "USER", "id": str(actor_id)},
            "resource": {"type": "MESSAGE", "id": str(resource_id)},
            "correlation_id": str(uuid4()),
            "metadata": metadata,
        }
        try:
            resp = await self._client.post(
                f"{self._base_url}/v1/audit/events",
                json=payload,
                headers={"X-Audit-Api-Key": self._api_key},
            )
            if resp.status_code >= 400:
                logger.warning(
                    "audit_write_rejected status=%s body=%s",
                    resp.status_code,
                    resp.text,
                )
        except httpx.HTTPError as exc:
            logger.warning("audit_service_unreachable: %s", exc)
