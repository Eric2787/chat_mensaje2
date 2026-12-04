"""Orquestador local que inicia los 8 microservicios y verifica su salud."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ServiceSpec:
    name: str
    port: int
    cwd: Path
    pythonpath: Path
    module: str


SERVICES: list[ServiceSpec] = [
    ServiceSpec(
        "audit-service",
        8007,
        ROOT / "audit_service",
        ROOT / "audit_service",
        "main:app",
    ),
    ServiceSpec(
        "user-service",
        8006,
        ROOT / "USER_SERVICE",
        ROOT / "USER_SERVICE",
        "main:app",
    ),
    ServiceSpec(
        "encryption-service",
        8004,
        ROOT / "encryption-service",
        ROOT / "encryption-service" / "src",
        "encryption_service.main:app",
    ),
    ServiceSpec(
        "authentication-service",
        8005,
        ROOT / "authentication-service",
        ROOT / "authentication-service",
        "app.main:app",
    ),
    ServiceSpec(
        "history-service",
        8003,
        ROOT / "VM3_History_Service",
        ROOT / "VM3_History_Service",
        "history_service.main:app",
    ),
    ServiceSpec(
        "message-service",
        8002,
        ROOT / "message_service",
        ROOT / "message_service",
        "main:app",
    ),
    ServiceSpec(
        "gateway-service",
        8000,
        ROOT / "gateway-service",
        ROOT / "gateway-service" / "src",
        "gateway.main:app",
    ),
    ServiceSpec(
        "monitoring-service",
        8008,
        ROOT / "vm8-monitoring-service-complete",
        ROOT / "vm8-monitoring-service-complete" / "src",
        "monitoring.main:app",
    ),
]


def start_all(extra_env: dict[str, str] | None = None) -> list[tuple[ServiceSpec, subprocess.Popen]]:
    load_dotenv(ROOT / ".env")
    procs: list[tuple[ServiceSpec, subprocess.Popen]] = []
    for spec in SERVICES:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(spec.pythonpath)
        env["PYTHONUNBUFFERED"] = "1"
        if extra_env:
            env.update(extra_env)
        cmd = [
            sys.executable,
            "-m",
            "uvicorn",
            spec.module,
            "--host",
            "127.0.0.1",
            "--port",
            str(spec.port),
            "--log-level",
            "warning",
        ]
        proc = subprocess.Popen(cmd, cwd=str(spec.cwd), env=env)
        procs.append((spec, proc))
    return procs


def wait_for_health(timeout: float = 25.0) -> dict[str, bool]:
    deadline = time.time() + timeout
    status_map: dict[str, bool] = {s.name: False for s in SERVICES}
    with httpx.Client(timeout=1.5) as client:
        while time.time() < deadline:
            all_ok = True
            for s in SERVICES:
                if status_map[s.name]:
                    continue
                try:
                    resp = client.get(f"http://127.0.0.1:{s.port}/health")
                    if resp.status_code == 200:
                        status_map[s.name] = True
                    else:
                        all_ok = False
                except Exception:
                    all_ok = False
            if all_ok:
                break
            time.sleep(0.35)
    return status_map


def stop_all(procs: list[tuple[ServiceSpec, subprocess.Popen]]) -> None:
    for _spec, proc in procs:
        if proc.poll() is None:
            proc.terminate()
    deadline = time.time() + 5.0
    for _spec, proc in procs:
        remaining = max(0.1, deadline - time.time())
        try:
            proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> None:
    print("Iniciando los 8 microservicios de chat_mensaje...")
    procs = start_all()
    try:
        health = wait_for_health(timeout=30.0)
        print("\nEstado de los servicios:")
        print("-" * 56)
        for spec in SERVICES:
            ok = health.get(spec.name, False)
            badge = "UP  " if ok else "DOWN"
            print(f"  [{badge}] {spec.name:<24} http://127.0.0.1:{spec.port}")
        print("-" * 56)
        print("Presiona Ctrl+C para detener todos los servicios.")
        while True:
            time.sleep(1.0)
            for spec, proc in procs:
                if proc.poll() is not None:
                    print(f"[ALERTA] {spec.name} terminó con código {proc.returncode}")
                    return
    except KeyboardInterrupt:
        print("\nDeteniendo microservicios...")
    finally:
        stop_all(procs)
        print("Servicios detenidos.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    main()
