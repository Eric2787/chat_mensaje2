from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import oracledb

from monitoring.domain.entities import (
    Heartbeat,
    MonitoredService,
    MonitoringAlert,
    ServiceSnapshot,
)
from monitoring.domain.enums import AlertSeverity, AlertStatus, ServiceStatus


def _parse_dt(val: str | None) -> datetime | None:
    return datetime.fromisoformat(val) if val else None


class SqliteMonitoringRepository:
    """SQLite implementation of MonitoringRepository for local development."""

    def __init__(self, db_path: str, seed_services: dict[str, str] | None = None) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema(seed_services or {})

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path, check_same_thread=False)

    def _init_schema(self, seed_services: dict[str, str]) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS monitored_services (
                    service_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_name TEXT UNIQUE NOT NULL,
                    base_url TEXT NOT NULL,
                    health_path TEXT NOT NULL DEFAULT '/health',
                    enabled TEXT NOT NULL DEFAULT 'Y',
                    current_status TEXT NOT NULL DEFAULT 'UNKNOWN',
                    last_check_at TEXT,
                    last_heartbeat_at TEXT,
                    response_time_ms INTEGER,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    detail TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS service_heartbeats (
                    heartbeat_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_name TEXT NOT NULL,
                    instance_id TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    metadata_json TEXT
                );
                CREATE TABLE IF NOT EXISTS service_status_history (
                    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_name TEXT NOT NULL,
                    previous_status TEXT NOT NULL,
                    new_status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    changed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS monitoring_alerts (
                    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_name TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    message TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    resolved_at TEXT
                );
                """
            )
            for name, url in seed_services.items():
                conn.execute(
                    """
                    INSERT INTO monitored_services (service_name, base_url, health_path, enabled)
                    VALUES (?, ?, '/health', 'Y')
                    ON CONFLICT(service_name) DO UPDATE SET base_url=excluded.base_url
                    """,
                    (name, url),
                )
            conn.commit()

    async def list_services(self) -> list[MonitoredService]:
        return await asyncio.to_thread(self._list_services)

    def _list_services(self) -> list[MonitoredService]:
        with self._connect() as c:
            rows = c.execute(
                "SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services ORDER BY service_name"
            ).fetchall()
            return [MonitoredService(x[0], x[1], x[2], x[3], x[4] == "Y") for x in rows]

    async def get_service(self, name: str) -> MonitoredService | None:
        return await asyncio.to_thread(self._get_service, name)

    def _get_service(self, name: str) -> MonitoredService | None:
        with self._connect() as c:
            x = c.execute(
                "SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services WHERE service_name=?",
                (name,),
            ).fetchone()
            return None if not x else MonitoredService(x[0], x[1], x[2], x[3], x[4] == "Y")

    async def get_snapshot(self, name: str) -> ServiceSnapshot | None:
        return await asyncio.to_thread(self._get_snapshot, name)

    def _get_snapshot(self, name: str) -> ServiceSnapshot | None:
        with self._connect() as c:
            x = c.execute(
                "SELECT service_name,current_status,last_check_at,last_heartbeat_at,response_time_ms,consecutive_failures,detail FROM monitored_services WHERE service_name=?",
                (name,),
            ).fetchone()
            return (
                None
                if not x
                else ServiceSnapshot(
                    x[0],
                    ServiceStatus(x[1]),
                    _parse_dt(x[2]),
                    _parse_dt(x[3]),
                    x[4],
                    x[5],
                    x[6],
                )
            )

    async def save_snapshot(self, s: ServiceSnapshot) -> None:
        await asyncio.to_thread(self._save_snapshot, s)

    def _save_snapshot(self, s: ServiceSnapshot) -> None:
        with self._connect() as c:
            c.execute(
                """
                UPDATE monitored_services
                SET current_status=?, last_check_at=?, last_heartbeat_at=?,
                    response_time_ms=?, consecutive_failures=?, detail=?,
                    updated_at=CURRENT_TIMESTAMP
                WHERE service_name=?
                """,
                (
                    s.status.value,
                    s.last_check_at.isoformat() if s.last_check_at else None,
                    s.last_heartbeat_at.isoformat() if s.last_heartbeat_at else None,
                    s.response_time_ms,
                    s.consecutive_failures,
                    s.detail,
                    s.service_name,
                ),
            )
            c.commit()

    async def save_heartbeat(self, h: Heartbeat) -> None:
        await asyncio.to_thread(self._save_heartbeat, h)

    def _save_heartbeat(self, h: Heartbeat) -> None:
        with self._connect() as c:
            c.execute(
                "INSERT INTO service_heartbeats(service_name,instance_id,occurred_at,metadata_json) VALUES (?,?,?,?)",
                (h.service_name, h.instance_id, h.occurred_at.isoformat(), h.metadata_json),
            )
            c.commit()

    async def record_transition(
        self, name: str, old: ServiceStatus, new: ServiceStatus, reason: str
    ) -> int:
        return await asyncio.to_thread(self._record_transition, name, old, new, reason)

    def _record_transition(
        self, name: str, old: ServiceStatus, new: ServiceStatus, reason: str
    ) -> int:
        with self._connect() as c:
            cur = c.execute(
                "INSERT INTO service_status_history(service_name,previous_status,new_status,reason,changed_at) VALUES (?,?,?,?,CURRENT_TIMESTAMP)",
                (name, old.value, new.value, reason[:500]),
            )
            c.commit()
            return int(cur.lastrowid or 0)

    async def open_alert(self, name: str, message: str, critical: bool) -> int:
        return await asyncio.to_thread(self._open_alert, name, message, critical)

    def _open_alert(self, name: str, message: str, critical: bool) -> int:
        with self._connect() as c:
            cur = c.execute(
                "INSERT INTO monitoring_alerts(service_name,severity,status,message,opened_at) VALUES (?,?,'OPEN',?,CURRENT_TIMESTAMP)",
                (name, "CRITICAL" if critical else "WARNING", message[:500]),
            )
            c.commit()
            return int(cur.lastrowid or 0)

    async def resolve_open_alerts(self, name: str) -> None:
        await asyncio.to_thread(self._resolve, name)

    def _resolve(self, name: str) -> None:
        with self._connect() as c:
            c.execute(
                "UPDATE monitoring_alerts SET status='RESOLVED', resolved_at=CURRENT_TIMESTAMP WHERE status='OPEN' AND service_name=?",
                (name,),
            )
            c.commit()

    async def list_alerts(
        self, only_open: bool, limit: int, offset: int
    ) -> list[MonitoringAlert]:
        return await asyncio.to_thread(self._list_alerts, only_open, limit, offset)

    def _list_alerts(
        self, only_open: bool, limit: int, offset: int
    ) -> list[MonitoringAlert]:
        clause = "WHERE status='OPEN'" if only_open else ""
        with self._connect() as c:
            rows = c.execute(
                f"SELECT alert_id,service_name,severity,status,message,opened_at,resolved_at FROM monitoring_alerts {clause} ORDER BY alert_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [
                MonitoringAlert(
                    x[0],
                    x[1],
                    AlertSeverity(x[2]),
                    AlertStatus(x[3]),
                    x[4],
                    datetime.fromisoformat(x[5]),
                    _parse_dt(x[6]),
                )
                for x in rows
            ]

    async def list_history(
        self, name: str | None, limit: int, offset: int
    ) -> list[dict]:
        return await asyncio.to_thread(self._list_history, name, limit, offset)

    def _list_history(
        self, name: str | None, limit: int, offset: int
    ) -> list[dict]:
        with self._connect() as c:
            if name:
                rows = c.execute(
                    "SELECT history_id,service_name,previous_status,new_status,reason,changed_at FROM service_status_history WHERE service_name=? ORDER BY history_id DESC LIMIT ? OFFSET ?",
                    (name, limit, offset),
                ).fetchall()
            else:
                rows = c.execute(
                    "SELECT history_id,service_name,previous_status,new_status,reason,changed_at FROM service_status_history ORDER BY history_id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            return [
                dict(
                    history_id=x[0],
                    service_name=x[1],
                    previous_status=x[2],
                    new_status=x[3],
                    reason=x[4],
                    changed_at=x[5],
                )
                for x in rows
            ]


class OracleMonitoringRepository:
    """Repository Pattern; operaciones bloqueantes se envían a un thread."""

    def __init__(self, pool: oracledb.ConnectionPool) -> None:
        self.pool = pool

    async def list_services(self):
        return await asyncio.to_thread(self._list_services)

    def _list_services(self):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services ORDER BY service_name"
            )
            return [MonitoredService(x[0], x[1], x[2], x[3], x[4] == "Y") for x in q]

    async def get_service(self, name):
        return await asyncio.to_thread(self._get_service, name)

    def _get_service(self, name):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services WHERE service_name=:name",
                name=name,
            )
            x = q.fetchone()
            return (
                None
                if not x
                else MonitoredService(x[0], x[1], x[2], x[3], x[4] == "Y")
            )

    async def get_snapshot(self, name):
        return await asyncio.to_thread(self._get_snapshot, name)

    def _get_snapshot(self, name):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "SELECT service_name,current_status,last_check_at,last_heartbeat_at,response_time_ms,consecutive_failures,detail FROM monitored_services WHERE service_name=:name",
                name=name,
            )
            x = q.fetchone()
            return (
                None
                if not x
                else ServiceSnapshot(
                    x[0], ServiceStatus(x[1]), x[2], x[3], x[4], x[5], x[6]
                )
            )

    async def save_snapshot(self, s):
        await asyncio.to_thread(self._save_snapshot, s)

    def _save_snapshot(self, s):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "UPDATE monitored_services SET current_status=:status,last_check_at=:checked,last_heartbeat_at=:heartbeat,response_time_ms=:latency,consecutive_failures=:failures,detail=:detail,updated_at=SYSTIMESTAMP WHERE service_name=:name",
                status=s.status.value,
                checked=s.last_check_at,
                heartbeat=s.last_heartbeat_at,
                latency=s.response_time_ms,
                failures=s.consecutive_failures,
                detail=s.detail,
                name=s.service_name,
            )
            c.commit()

    async def save_heartbeat(self, h):
        await asyncio.to_thread(self._save_heartbeat, h)

    def _save_heartbeat(self, h):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "INSERT INTO service_heartbeats(service_id,instance_id,occurred_at,metadata_json) SELECT service_id,:instance,:occurred,:metadata FROM monitored_services WHERE service_name=:name",
                instance=h.instance_id,
                occurred=h.occurred_at,
                metadata=h.metadata_json,
                name=h.service_name,
            )
            c.commit()

    async def record_transition(self, name, old, new, reason):
        return await asyncio.to_thread(self._record_transition, name, old, new, reason)

    def _record_transition(self, name, old, new, reason):
        with self.pool.acquire() as c, c.cursor() as q:
            out = q.var(int)
            q.execute(
                "INSERT INTO service_status_history(service_id,previous_status,new_status,reason) SELECT service_id,:old,:new,:reason FROM monitored_services WHERE service_name=:name RETURNING history_id INTO :out",
                old=old.value,
                new=new.value,
                reason=reason[:500],
                name=name,
                out=out,
            )
            c.commit()
            return int(out.getvalue()[0])

    async def open_alert(self, name, message, critical):
        return await asyncio.to_thread(self._open_alert, name, message, critical)

    def _open_alert(self, name, message, critical):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "INSERT INTO monitoring_alerts(service_id,severity,status,message) SELECT service_id,:severity,'OPEN',:message FROM monitored_services WHERE service_name=:name",
                severity="CRITICAL" if critical else "WARNING",
                message=message[:500],
                name=name,
            )
            c.commit()
            return 0

    async def resolve_open_alerts(self, name):
        await asyncio.to_thread(self._resolve, name)

    def _resolve(self, name):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                "UPDATE monitoring_alerts SET status='RESOLVED',resolved_at=SYSTIMESTAMP WHERE status='OPEN' AND service_id=(SELECT service_id FROM monitored_services WHERE service_name=:name)",
                name=name,
            )
            c.commit()

    async def list_alerts(self, only_open, limit, offset):
        return await asyncio.to_thread(self._list_alerts, only_open, limit, offset)

    def _list_alerts(self, only_open, limit, offset):
        sql = "SELECT alert_id,s.service_name,a.severity,a.status,a.message,a.opened_at,a.resolved_at FROM monitoring_alerts a JOIN monitored_services s ON s.service_id=a.service_id WHERE (:only_open=0 OR a.status='OPEN') ORDER BY a.opened_at DESC OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY"
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(
                sql, only_open=1 if only_open else 0, offset=offset, limit=limit
            )
            return [
                MonitoringAlert(
                    x[0],
                    x[1],
                    AlertSeverity(x[2]),
                    AlertStatus(x[3]),
                    x[4],
                    x[5],
                    x[6],
                )
                for x in q
            ]

    async def list_history(self, name, limit, offset):
        return await asyncio.to_thread(self._list_history, name, limit, offset)

    def _list_history(self, name, limit, offset):
        sql = "SELECT h.history_id,s.service_name,h.previous_status,h.new_status,h.reason,h.changed_at FROM service_status_history h JOIN monitored_services s ON s.service_id=h.service_id WHERE (:name IS NULL OR s.service_name=:name) ORDER BY h.changed_at DESC OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY"
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute(sql, name=name, offset=offset, limit=limit)
            return [
                dict(
                    history_id=x[0],
                    service_name=x[1],
                    previous_status=x[2],
                    new_status=x[3],
                    reason=x[4],
                    changed_at=x[5],
                )
                for x in q
            ]


class MemoryMonitoringRepository:
    def __init__(self, services):
        self.services = {s.service_name: s for s in services}
        self.snapshots = {}
        self.heartbeats = []
        self.transitions = []
        self.alerts = []

    async def list_services(self):
        return list(self.services.values())

    async def get_service(self, n):
        return self.services.get(n)

    async def get_snapshot(self, n):
        return self.snapshots.get(n)

    async def save_snapshot(self, s):
        self.snapshots[s.service_name] = s

    async def save_heartbeat(self, h):
        self.heartbeats.append(h)

    async def record_transition(self, *x):
        self.transitions.append(x)
        return len(self.transitions)

    async def open_alert(self, *x):
        self.alerts.append(x)
        return len(self.alerts)

    async def resolve_open_alerts(self, n):
        pass

    async def list_alerts(self, only_open: bool = True, limit: int = 50, offset: int = 0):
        return []

    async def list_history(self, name: str | None = None, limit: int = 50, offset: int = 0):
        return []
