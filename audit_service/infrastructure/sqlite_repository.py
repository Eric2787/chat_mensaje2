import asyncio
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from domain.entities import AuditEvent
from domain.enums import ActorType, AuditOutcome, AuditSeverity
from domain.repositories import AuditFilter, AuditRepository


class SqliteAuditRepository(AuditRepository):
    """Append-only SQLite audit log with SHA-256 hash chaining."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path, check_same_thread=False)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence_no INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT UNIQUE NOT NULL,
                    occurred_at TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    source_service TEXT NOT NULL,
                    action TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    actor_type TEXT NOT NULL,
                    actor_id TEXT,
                    resource_type TEXT,
                    resource_id TEXT,
                    correlation_id TEXT,
                    client_ip TEXT,
                    metadata_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _canonical(e: AuditEvent, seq: int, prev: str) -> str:
        obj = {
            "sequence_no": seq,
            "event_id": e.event_id,
            "occurred_at": e.occurred_at.astimezone(timezone.utc).isoformat(),
            "received_at": e.received_at.astimezone(timezone.utc).isoformat(),
            "source_service": e.source_service,
            "action": e.action,
            "outcome": e.outcome.value,
            "severity": e.severity.value,
            "actor_type": e.actor_type.value,
            "actor_id": e.actor_id,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "correlation_id": e.correlation_id,
            "client_ip": e.client_ip,
            "metadata": e.metadata,
            "previous_hash": prev,
        }
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def _row(r: tuple) -> AuditEvent:
        return AuditEvent(
            event_id=r[1],
            occurred_at=datetime.fromisoformat(r[2]),
            received_at=datetime.fromisoformat(r[3]),
            source_service=r[4],
            action=r[5],
            outcome=AuditOutcome(r[6]),
            severity=AuditSeverity(r[7]),
            actor_type=ActorType(r[8]),
            actor_id=r[9],
            resource_type=r[10],
            resource_id=r[11],
            correlation_id=r[12],
            client_ip=r[13],
            metadata=json.loads(r[14] or "{}"),
            sequence_no=r[0],
            previous_hash=r[15],
            event_hash=r[16],
        )

    async def append(self, event: AuditEvent) -> tuple[AuditEvent, bool]:
        async with self._lock:
            return await asyncio.to_thread(self._append_sync, event)

    def _append_sync(self, e: AuditEvent) -> tuple[AuditEvent, bool]:
        cols = (
            "sequence_no,event_id,occurred_at,received_at,source_service,action,"
            "outcome,severity,actor_type,actor_id,resource_type,resource_id,"
            "correlation_id,client_ip,metadata_json,previous_hash,event_hash"
        )
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT {cols} FROM audit_events WHERE event_id=?", (e.event_id,))
            existing = cur.fetchone()
            if existing:
                return self._row(existing), False

            cur.execute(
                "SELECT sequence_no, event_hash FROM audit_events ORDER BY sequence_no DESC LIMIT 1"
            )
            head = cur.fetchone()
            seq = (head[0] + 1) if head else 1
            prev = head[1] if head else ("0" * 64)
            digest = hashlib.sha256(self._canonical(e, seq, prev).encode()).hexdigest()

            cur.execute(
                """
                INSERT INTO audit_events(
                    sequence_no,event_id,occurred_at,received_at,source_service,action,
                    outcome,severity,actor_type,actor_id,resource_type,resource_id,
                    correlation_id,client_ip,metadata_json,previous_hash,event_hash
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    seq,
                    e.event_id,
                    e.occurred_at.astimezone(timezone.utc).isoformat(),
                    e.received_at.astimezone(timezone.utc).isoformat(),
                    e.source_service,
                    e.action,
                    e.outcome.value,
                    e.severity.value,
                    e.actor_type.value,
                    e.actor_id,
                    e.resource_type,
                    e.resource_id,
                    e.correlation_id,
                    e.client_ip,
                    json.dumps(e.metadata, ensure_ascii=False, separators=(",", ":")),
                    prev,
                    digest,
                ),
            )
            conn.commit()
            return (
                AuditEvent(
                    e.event_id,
                    e.occurred_at,
                    e.received_at,
                    e.source_service,
                    e.action,
                    e.outcome,
                    e.severity,
                    e.actor_type,
                    e.actor_id,
                    e.resource_type,
                    e.resource_id,
                    e.correlation_id,
                    e.client_ip,
                    e.metadata,
                    seq,
                    prev,
                    digest,
                ),
                True,
            )

    async def get(self, event_id: str) -> AuditEvent | None:
        return await asyncio.to_thread(self._get_sync, event_id)

    def _get_sync(self, event_id: str) -> AuditEvent | None:
        cols = (
            "sequence_no,event_id,occurred_at,received_at,source_service,action,"
            "outcome,severity,actor_type,actor_id,resource_type,resource_id,"
            "correlation_id,client_ip,metadata_json,previous_hash,event_hash"
        )
        with self._connect() as conn:
            cur = conn.execute(f"SELECT {cols} FROM audit_events WHERE event_id=?", (event_id,))
            row = cur.fetchone()
            return self._row(row) if row else None

    async def search(self, filters: AuditFilter) -> tuple[list[AuditEvent], int]:
        return await asyncio.to_thread(self._search_sync, filters)

    def _search_sync(self, f: AuditFilter) -> tuple[list[AuditEvent], int]:
        clauses: list[str] = []
        params: list[object] = []
        for field, val in (
            ("actor_id", f.actor_id),
            ("source_service", f.source_service),
            ("action", f.action),
            ("resource_type", f.resource_type),
            ("resource_id", f.resource_id),
            ("severity", f.severity),
        ):
            if val is not None:
                clauses.append(f"{field}=?")
                params.append(val)
        if f.from_time:
            clauses.append("occurred_at>=?")
            params.append(f.from_time.astimezone(timezone.utc).isoformat())
        if f.to_time:
            clauses.append("occurred_at<=?")
            params.append(f.to_time.astimezone(timezone.utc).isoformat())

        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        cols = (
            "sequence_no,event_id,occurred_at,received_at,source_service,action,"
            "outcome,severity,actor_type,actor_id,resource_type,resource_id,"
            "correlation_id,client_ip,metadata_json,previous_hash,event_hash"
        )
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM audit_events{where}", params
            ).fetchone()[0]
            rows = conn.execute(
                f"SELECT {cols} FROM audit_events{where} ORDER BY sequence_no DESC LIMIT ? OFFSET ?",
                [*params, f.limit, f.offset],
            ).fetchall()
            return [self._row(r) for r in rows], total

    async def ping(self) -> bool:
        try:
            with self._connect() as conn:
                return conn.execute("SELECT 1").fetchone()[0] == 1
        except sqlite3.Error:
            return False
