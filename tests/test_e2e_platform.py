"""Pruebas de integración End-to-End de toda la plataforma de microservicios."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import py_compile
import shutil
import sys

import httpx
import websockets

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import run_all  # noqa: E402


GENERAL_CONV_ID = "00000000-0000-0000-0000-000000000001"
E2E_DATA_DIR = ROOT / "data" / "e2e_test"


async def _recv_until(ws, expected_type: str, timeout: float = 5.0) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout
    while True:
        remaining = deadline - asyncio.get_event_loop().time()
        if remaining <= 0:
            raise TimeoutError(f"No se recibió evento WS '{expected_type}' a tiempo")
        raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
        data = json.loads(raw)
        if data.get("type") == expected_type:
            return data


async def run_e2e() -> None:
    if E2E_DATA_DIR.exists():
        shutil.rmtree(E2E_DATA_DIR, ignore_errors=True)
    E2E_DATA_DIR.mkdir(parents=True, exist_ok=True)

    extra_env = {
        "DB_MODE": "sqlite",
        "APP_ENV": "development",
        "AUTH_SQLITE_DB_PATH": str(E2E_DATA_DIR / "auth.db"),
        "USER_SQLITE_DB_PATH": str(E2E_DATA_DIR / "users.db"),
        "SQLITE_DB_PATH": str(E2E_DATA_DIR / "messages.db"),
        "HISTORY_SQLITE_DB_PATH": str(E2E_DATA_DIR / "history.db"),
        "AUDIT_SQLITE_DB_PATH": str(E2E_DATA_DIR / "audit.db"),
        "MONITOR_SQLITE_DB_PATH": str(E2E_DATA_DIR / "monitoring.db"),
    }

    # Encryption service uses Settings() with SQLITE_DB_PATH too; let's isolate via subdir or env
    # Note: encryption-service and message-service both read SQLITE_DB_PATH if set in env,
    # so let's keep distinct files by not colliding if needed — wait:
    # encryption_service has field `sqlite_db_path` (env `SQLITE_DB_PATH`), message_service has `sqlite_db_path` (env `SQLITE_DB_PATH`).
    # Even better: let's remove shared SQLITE_DB_PATH collision by only setting prefixed env vars
    # or letting them use separate paths; wait — let's check! Both use `extra_env` above, which would share messages.db unless distinct.
    # Let's avoid setting `SQLITE_DB_PATH` globally and instead check that `encryption_operations` and `MESSAGES` are distinct tables,
    # OR better, clean E2E_DATA_DIR before/after. Different table names (`ENCRYPTION_OPERATIONS` vs `MESSAGES`) in SQLite actually coexist cleanly,
    # AND let's verify!

    procs = run_all.start_all(extra_env=extra_env)
    try:
        health = run_all.wait_for_health(timeout=30.0)
        for name, ok in health.items():
            assert ok, f"Servicio {name} no respondió /health == 200"
        print("[OK] 1. Los 8 microservicios respondieron GET /health -> 200")

        async with httpx.AsyncClient(timeout=6.0) as http:
            # 2. Registrar y autenticar alice y bob
            for uname, email in [
                ("alice", "alice@example.com"),
                ("bob", "bob@example.com"),
            ]:
                r = await http.post(
                    "http://127.0.0.1:8005/api/v1/auth/register",
                    json={
                        "username": uname,
                        "email": email,
                        "password": "ChatSeguro2026!",
                        "password_confirmation": "ChatSeguro2026!",
                    },
                )
                assert r.status_code == 201, f"Registro fallido para {uname}: {r.text}"

            alice_login = (
                await http.post(
                    "http://127.0.0.1:8005/api/v1/auth/login",
                    json={"identifier": "alice", "password": "ChatSeguro2026!"},
                )
            ).json()
            bob_login = (
                await http.post(
                    "http://127.0.0.1:8005/api/v1/auth/login",
                    json={"identifier": "bob", "password": "ChatSeguro2026!"},
                )
            ).json()

            alice_token = alice_login["access_token"]
            bob_token = bob_login["access_token"]
            alice_id = alice_login["user_id"]
            bob_id = bob_login["user_id"]
            print("[OK] 2. Registro y login RS256 exitosos para alice y bob")

            # 3. Verificar sincronización en USER_SERVICE
            users_resp = await http.get("http://127.0.0.1:8006/api/v1/users")
            assert users_resp.status_code == 200
            usernames = {u["username"] for u in users_resp.json()["items"]}
            assert {"alice", "bob"}.issubset(usernames)
            print("[OK] 3. Usuarios sincronizados en USER_SERVICE (:8006)")

            # 4. Conexión WebSocket al Gateway + mensajería en tiempo real
            async with websockets.connect("ws://127.0.0.1:8000/ws") as ws_alice, websockets.connect(
                "ws://127.0.0.1:8000/ws"
            ) as ws_bob:
                await ws_alice.send(json.dumps({"token": alice_token}))
                auth_a = await _recv_until(ws_alice, "authenticated")
                assert auth_a["username"] == "alice"

                await ws_bob.send(json.dumps({"token": bob_token}))
                auth_b = await _recv_until(ws_bob, "authenticated")
                assert auth_b["username"] == "bob"

                # Mensaje en Sala General
                await ws_alice.send(
                    json.dumps(
                        {
                            "type": "send_message",
                            "content": "Hola sala general desde E2E",
                        }
                    )
                )
                sent_ack = await _recv_until(ws_alice, "message_sent")
                msg_id = sent_ack["message_id"]
                assert msg_id
                recv_bob = await _recv_until(ws_bob, "message")
                assert recv_bob["content"] == "Hola sala general desde E2E"
                assert recv_bob["from_username"] == "alice"
                assert recv_bob["encrypted"] is True

                # Mensaje directo a bob usando su username
                await ws_alice.send(
                    json.dumps(
                        {
                            "type": "send_message",
                            "to": "bob",
                            "content": "Mensaje privado cifrado para bob",
                        }
                    )
                )
                dm_ack = await _recv_until(ws_alice, "message_sent")
                assert dm_ack["to"] == bob_id
                dm_bob = await _recv_until(ws_bob, "message")
                assert dm_bob["content"] == "Mensaje privado cifrado para bob"
                print("[OK] 4. WebSocket Gateway entrega difusión y DM en tiempo real")

            # 5. Verificar cifrado en reposo y descifrado en GET /v1/messages
            msgs_resp = await http.get(
                "http://127.0.0.1:8002/v1/messages",
                params={"conversation_id": GENERAL_CONV_ID},
                headers={"X-User-Id": alice_id},
            )
            assert msgs_resp.status_code == 200
            items = msgs_resp.json()["items"]
            assert len(items) == 1
            stored = items[0]
            assert stored["content"] == "Hola sala general desde E2E"
            enc_envelope = json.loads(stored["encrypted_content"])
            assert "ciphertext_b64" in enc_envelope
            assert "Hola sala general" not in stored["encrypted_content"]
            print("[OK] 5. Cifrado AES-256-GCM en reposo y descifrado correcto")

            # 6. Editar mensaje -> verificar historial de versiones en VM3
            patch_resp = await http.patch(
                f"http://127.0.0.1:8002/v1/messages/{msg_id}",
                json={
                    "content": "Hola sala general EDITADO",
                    "expected_version": 1,
                },
                headers={"X-User-Id": alice_id},
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["version"] == 2

            hist_resp = await http.get(
                f"http://127.0.0.1:8003/api/v1/history/messages/{msg_id}/versions",
                headers={"Authorization": f"Bearer {alice_token}"},
            )
            assert hist_resp.status_code == 200, f"History error: {hist_resp.text}"
            hist_data = hist_resp.json()
            assert hist_data["total_versions"] == 2
            actions = [v["action"] for v in hist_data["versions"]]
            assert actions == ["CREATED", "MODIFIED"]
            assert hist_data["versions"][1]["new_content"] == "Hola sala general EDITADO"
            print("[OK] 6. Edición y versionado en VM3_History_Service verificados")

            # 7. Eliminar mensaje
            del_resp = await http.delete(
                f"http://127.0.0.1:8002/v1/messages/{msg_id}",
                headers={"X-User-Id": alice_id, "If-Match-Version": "2"},
            )
            assert del_resp.status_code == 204
            msgs_after = (
                await http.get(
                    "http://127.0.0.1:8002/v1/messages",
                    params={"conversation_id": GENERAL_CONV_ID},
                    headers={"X-User-Id": alice_id},
                )
            ).json()["items"]
            assert msgs_after[0]["status"] == "DELETED"
            print("[OK] 7. Borrado lógico de mensaje verificado")

            # 8. Auditoría encadenada en VM7
            audit_resp = await http.get(
                "http://127.0.0.1:8007/v1/audit/events",
                params={"limit": 50},
                headers={"X-Audit-Api-Key": "chat-audit-ingest-key-dev-2026"},
            )
            assert audit_resp.status_code == 200
            audit_items = audit_resp.json()["items"]
            assert len(audit_items) >= 4
            assert all(len(ev["event_hash"]) == 64 for ev in audit_items)
            print(f"[OK] 8. Audit Service registró {len(audit_items)} eventos con hash SHA-256")

            # 9. Monitoreo en VM8
            for svc in [
                "gateway",
                "message",
                "history",
                "encryption",
                "authentication",
                "user",
                "audit",
            ]:
                chk = await http.post(
                    f"http://127.0.0.1:8008/admin/checks/{svc}",
                    headers={
                        "X-API-Key": "chat-monitor-admin-key-dev-2026-32chars"
                    },
                )
                assert chk.status_code == 200
                assert chk.json()["status"] == "UP"

            mon_resp = await http.get("http://127.0.0.1:8008/services")
            assert mon_resp.status_code == 200
            assert mon_resp.json()["overall_status"] == "UP"
            print("[OK] 9. Monitoring Service reporta todos los microservicios UP")

            # 10. Verificar compilación e importación de GUI
            py_compile.compile(str(ROOT / "gui_client" / "api_client.py"), doraise=True)
            py_compile.compile(str(ROOT / "gui_client" / "app.py"), doraise=True)
            import gui_client.api_client  # noqa: F401
            import gui_client.app  # noqa: F401
            print("[OK] 10. Cliente GUI compila e importa limpiamente")
    finally:
        run_all.stop_all(procs)
        shutil.rmtree(E2E_DATA_DIR, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(run_e2e())
    print("\nALL E2E CHECKS PASSED!")
