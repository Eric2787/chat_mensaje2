"""Capa de cliente HTTP + WebSocket para el cliente de escritorio GUI."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
import queue
import threading
from typing import Any
from uuid import NAMESPACE_DNS, uuid5

import httpx
import websockets

GENERAL_CONVERSATION_ID = "00000000-0000-0000-0000-000000000001"


def compute_conversation_id(user_a: str, user_b: str | None) -> str:
    if not user_b:
        return GENERAL_CONVERSATION_ID
    pair = ":".join(sorted([user_a, user_b]))
    return str(uuid5(NAMESPACE_DNS, f"dm:{pair}"))


@dataclass
class ServiceEndpoints:
    auth_url: str = "http://127.0.0.1:8005"
    gateway_ws_url: str = "ws://127.0.0.1:8000/ws"
    gateway_http_url: str = "http://127.0.0.1:8000"
    message_url: str = "http://127.0.0.1:8002"
    history_url: str = "http://127.0.0.1:8003"
    user_url: str = "http://127.0.0.1:8006"
    audit_url: str = "http://127.0.0.1:8007"
    monitoring_url: str = "http://127.0.0.1:8008"
    audit_api_key: str = "chat-audit-ingest-key-dev-2026"

    @classmethod
    def from_host(cls, host: str = "127.0.0.1") -> "ServiceEndpoints":
        h = host.strip() or "127.0.0.1"
        return cls(
            auth_url=f"http://{h}:8005",
            gateway_ws_url=f"ws://{h}:8000/ws",
            gateway_http_url=f"http://{h}:8000",
            message_url=f"http://{h}:8002",
            history_url=f"http://{h}:8003",
            user_url=f"http://{h}:8006",
            audit_url=f"http://{h}:8007",
            monitoring_url=f"http://{h}:8008",
        )


class ApiError(Exception):
    """Error legible devuelto por alguno de los microservicios."""


def _extract_error(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            if "error" in data and isinstance(data["error"], dict):
                return str(data["error"].get("message") or data["error"])
            if "detail" in data:
                detail = data["detail"]
                if isinstance(detail, list) and detail:
                    first = detail[0]
                    if isinstance(first, dict):
                        loc = ".".join(str(x) for x in first.get("loc", []))
                        return f"{loc}: {first.get('msg', 'dato inválido')}"
                return str(detail)
            if "message" in data:
                return str(data["message"])
    except Exception:
        pass
    return f"Error HTTP {resp.status_code}"


class ChatApiClient:
    """Cliente síncrono REST + hilo WebSocket asíncrono con cola de eventos."""

    def __init__(self, endpoints: ServiceEndpoints | None = None) -> None:
        self.endpoints = endpoints or ServiceEndpoints()
        self.http = httpx.Client(timeout=6.0)
        self.event_queue: queue.Queue[dict[str, Any]] = queue.Queue()

        self._ws_thread: threading.Thread | None = None
        self._ws_loop: asyncio.AbstractEventLoop | None = None
        self._ws_send_queue: asyncio.Queue[str] | None = None
        self._ws_stop_event: asyncio.Event | None = None
        self._connected = False

    def close(self) -> None:
        self.disconnect_ws()
        self.http.close()

    # ── Autenticación (VM5) ─────────────────────────────────────────────
    def register(
        self,
        username: str,
        email: str,
        password: str,
        password_confirmation: str,
    ) -> dict[str, Any]:
        resp = self.http.post(
            f"{self.endpoints.auth_url.rstrip('/')}/api/v1/auth/register",
            json={
                "username": username,
                "email": email,
                "password": password,
                "password_confirmation": password_confirmation,
            },
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    def login(self, identifier: str, password: str) -> dict[str, Any]:
        resp = self.http.post(
            f"{self.endpoints.auth_url.rstrip('/')}/api/v1/auth/login",
            json={"identifier": identifier, "password": password},
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    def logout(self, access_token: str) -> None:
        try:
            self.http.post(
                f"{self.endpoints.auth_url.rstrip('/')}/api/v1/auth/logout",
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError:
            pass

    # ── Usuarios y Presencia (VM6) ──────────────────────────────────────
    def list_users(self) -> list[dict[str, Any]]:
        resp = self.http.get(
            f"{self.endpoints.user_url.rstrip('/')}/api/v1/users"
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json().get("items", [])

    # ── Mensajes (VM2 + VM4 Cifrado) ────────────────────────────────────
    def get_messages(
        self, conversation_id: str, user_id: str, limit: int = 80
    ) -> list[dict[str, Any]]:
        resp = self.http.get(
            f"{self.endpoints.message_url.rstrip('/')}/v1/messages",
            params={"conversation_id": conversation_id, "limit": limit},
            headers={"X-User-Id": user_id},
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json().get("items", [])

    def edit_message(
        self,
        message_id: str,
        content: str,
        expected_version: int,
        user_id: str,
    ) -> dict[str, Any]:
        resp = self.http.patch(
            f"{self.endpoints.message_url.rstrip('/')}/v1/messages/{message_id}",
            json={"content": content, "expected_version": expected_version},
            headers={"X-User-Id": user_id},
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    def delete_message(
        self, message_id: str, expected_version: int, user_id: str
    ) -> None:
        resp = self.http.delete(
            f"{self.endpoints.message_url.rstrip('/')}/v1/messages/{message_id}",
            headers={
                "X-User-Id": user_id,
                "If-Match-Version": str(expected_version),
            },
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))

    # ── Historial de Versiones (VM3) ────────────────────────────────────
    def get_message_versions(
        self, message_id: str, access_token: str
    ) -> dict[str, Any]:
        resp = self.http.get(
            f"{self.endpoints.history_url.rstrip('/')}/api/v1/history/messages/{message_id}/versions",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    # ── Monitoreo (VM8) y Auditoría (VM7) ───────────────────────────────
    def get_monitoring_status(self) -> dict[str, Any]:
        resp = self.http.get(
            f"{self.endpoints.monitoring_url.rstrip('/')}/services"
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    def get_audit_events(self, limit: int = 40) -> dict[str, Any]:
        resp = self.http.get(
            f"{self.endpoints.audit_url.rstrip('/')}/v1/audit/events",
            params={"limit": limit, "offset": 0},
            headers={"X-Audit-Api-Key": self.endpoints.audit_api_key},
        )
        if resp.status_code >= 400:
            raise ApiError(_extract_error(resp))
        return resp.json()

    # ── WebSocket en tiempo real (VM1 Gateway) ──────────────────────────
    def connect_ws(self, token: str) -> None:
        self.disconnect_ws()
        self._ws_thread = threading.Thread(
            target=self._run_ws_loop, args=(token,), daemon=True
        )
        self._ws_thread.start()

    def send_ws_message(self, content: str, to: str | None = None) -> None:
        if not self._ws_loop or not self._ws_send_queue:
            raise ApiError("No hay conexión WebSocket activa.")
        payload: dict[str, Any] = {"type": "send_message", "content": content}
        if to:
            payload["to"] = to
        raw = json.dumps(payload)
        self._ws_loop.call_soon_threadsafe(self._ws_send_queue.put_nowait, raw)

    def disconnect_ws(self) -> None:
        if self._ws_loop and self._ws_stop_event:
            try:
                self._ws_loop.call_soon_threadsafe(self._ws_stop_event.set)
            except Exception:
                pass
        if self._ws_thread and self._ws_thread.is_alive():
            self._ws_thread.join(timeout=1.5)
        self._ws_thread = None
        self._ws_loop = None
        self._ws_send_queue = None
        self._ws_stop_event = None
        self._connected = False

    def _run_ws_loop(self, token: str) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._ws_loop = loop
        try:
            loop.run_until_complete(self._ws_session(token))
        finally:
            loop.close()

    async def _ws_session(self, token: str) -> None:
        self._ws_send_queue = asyncio.Queue()
        self._ws_stop_event = asyncio.Event()
        try:
            async with websockets.connect(self.endpoints.gateway_ws_url) as ws:
                await ws.send(json.dumps({"token": token}))
                auth_raw = await ws.recv()
                auth_msg = json.loads(auth_raw)
                self._connected = True
                self.event_queue.put(auth_msg)

                async def reader() -> None:
                    async for raw in ws:
                        try:
                            self.event_queue.put(json.loads(raw))
                        except Exception:
                            pass

                async def writer() -> None:
                    assert self._ws_send_queue is not None
                    while True:
                        raw = await self._ws_send_queue.get()
                        await ws.send(raw)

                read_task = asyncio.create_task(reader())
                write_task = asyncio.create_task(writer())
                stop_task = asyncio.create_task(self._ws_stop_event.wait())

                done, pending = await asyncio.wait(
                    {read_task, write_task, stop_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
        except Exception as exc:
            self.event_queue.put({"type": "ws_error", "detail": str(exc)})
        finally:
            self._connected = False
            self.event_queue.put({"type": "ws_disconnected"})
