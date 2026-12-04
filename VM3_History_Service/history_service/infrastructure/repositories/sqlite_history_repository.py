"""Repositorio SQLite local para History Service (desarrollo / pruebas)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from history_service.domain.entities.history_entry import HistoryEntry
from history_service.domain.interfaces.history_repository import (
    HistoryRepositoryInterface,
)
from history_service.domain.value_objects.history_value_objects import (
    ContentType,
    DateRange,
    FileAttachmentRef,
    HistoryAction,
    PaginationParams,
)


class SqliteHistoryRepository(HistoryRepositoryInterface):
    """Implementacion SQLite de persistencia sobre MESSAGE_HISTORY."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS message_history (
                    history_id TEXT PRIMARY KEY,
                    message_id TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_content TEXT,
                    new_content TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    is_encrypted INTEGER NOT NULL DEFAULT 0,
                    version_number INTEGER NOT NULL,
                    attachments_json TEXT NOT NULL DEFAULT '[]',
                    occurred_at TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    is_deleted INTEGER NOT NULL DEFAULT 0,
                    deleted_at TEXT,
                    deleted_by TEXT
                );
                CREATE INDEX IF NOT EXISTS ix_mh_msg
                    ON message_history(message_id, version_number);
                CREATE INDEX IF NOT EXISTS ix_mh_conv
                    ON message_history(conversation_id, occurred_at);
                """
            )
            conn.commit()

    @staticmethod
    def _row_to_entry(r: sqlite3.Row) -> HistoryEntry:
        raw_att = json.loads(r["attachments_json"] or "[]")
        attachments = tuple(
            FileAttachmentRef(
                file_id=a["file_id"],
                original_filename=a["original_filename"],
                mime_type=a["mime_type"],
                file_size_bytes=a["file_size_bytes"],
                sha256_hash=a["sha256_hash"],
            )
            for a in raw_att
        )
        return HistoryEntry(
            history_id=r["history_id"],
            message_id=r["message_id"],
            conversation_id=r["conversation_id"],
            actor_id=r["actor_id"],
            action=HistoryAction(r["action"]),
            previous_content=r["previous_content"],
            new_content=r["new_content"],
            content_type=ContentType(r["content_type"]),
            is_encrypted=bool(r["is_encrypted"]),
            version_number=r["version_number"],
            attachments=attachments,
            occurred_at=datetime.fromisoformat(r["occurred_at"]),
            recorded_at=datetime.fromisoformat(r["recorded_at"]),
            is_deleted=bool(r["is_deleted"]),
            deleted_at=(
                datetime.fromisoformat(r["deleted_at"]) if r["deleted_at"] else None
            ),
            deleted_by=r["deleted_by"],
        )

    def save(self, entry: HistoryEntry) -> HistoryEntry:
        att_json = json.dumps(
            [
                {
                    "file_id": a.file_id,
                    "original_filename": a.original_filename,
                    "mime_type": a.mime_type,
                    "file_size_bytes": a.file_size_bytes,
                    "sha256_hash": a.sha256_hash,
                }
                for a in entry.attachments
            ]
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO message_history(
                    history_id,message_id,conversation_id,actor_id,action,
                    previous_content,new_content,content_type,is_encrypted,
                    version_number,attachments_json,occurred_at,recorded_at,
                    is_deleted,deleted_at,deleted_by
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    entry.history_id,
                    entry.message_id,
                    entry.conversation_id,
                    entry.actor_id,
                    entry.action.value,
                    entry.previous_content,
                    entry.new_content,
                    entry.content_type.value,
                    1 if entry.is_encrypted else 0,
                    entry.version_number,
                    att_json,
                    entry.occurred_at.astimezone(timezone.utc).isoformat(),
                    entry.recorded_at.astimezone(timezone.utc).isoformat(),
                    1 if entry.is_deleted else 0,
                    entry.deleted_at.isoformat() if entry.deleted_at else None,
                    entry.deleted_by,
                ),
            )
            conn.commit()
        return entry

    def find_by_history_id(self, history_id: str) -> HistoryEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM message_history WHERE history_id=?", (history_id,)
            ).fetchone()
        return self._row_to_entry(row) if row else None

    def get_by_message_id(
        self, message_id: str, include_deleted: bool = False
    ) -> list[HistoryEntry]:
        clause = "" if include_deleted else " AND is_deleted=0"
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM message_history WHERE message_id=?{clause} ORDER BY version_number ASC",
                (message_id,),
            ).fetchall()
        return [self._row_to_entry(r) for r in rows]

    def get_latest_version_number(self, message_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version_number), 0) AS v FROM message_history WHERE message_id=?",
                (message_id,),
            ).fetchone()
        return int(row["v"]) if row else 0

    def get_by_conversation(
        self,
        conversation_id: str,
        pagination: PaginationParams,
        date_range: DateRange,
        include_deleted: bool = False,
    ) -> tuple[list[HistoryEntry], int]:
        clauses = ["conversation_id=?"]
        params: list[object] = [conversation_id]
        if not include_deleted:
            clauses.append("is_deleted=0")
        if date_range.from_date:
            clauses.append("occurred_at>=?")
            params.append(date_range.from_date.astimezone(timezone.utc).isoformat())
        if date_range.to_date:
            clauses.append("occurred_at<=?")
            params.append(date_range.to_date.astimezone(timezone.utc).isoformat())
        where = " WHERE " + " AND ".join(clauses)
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM message_history{where}", params
            ).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM message_history{where} ORDER BY occurred_at DESC, version_number DESC LIMIT ? OFFSET ?",
                [*params, pagination.limit, pagination.offset],
            ).fetchall()
        return [self._row_to_entry(r) for r in rows], int(total)

    def search_in_conversation(
        self,
        conversation_id: str,
        pagination: PaginationParams,
        date_range: DateRange,
        keyword: str | None = None,
        actor_id: str | None = None,
        action: HistoryAction | None = None,
    ) -> tuple[list[HistoryEntry], int]:
        clauses = ["conversation_id=?", "is_deleted=0"]
        params: list[object] = [conversation_id]
        if keyword:
            clauses.append("(LOWER(new_content) LIKE ? OR LOWER(COALESCE(previous_content,'')) LIKE ?)")
            like = f"%{keyword.strip().lower()}%"
            params.extend([like, like])
        if actor_id:
            clauses.append("actor_id=?")
            params.append(actor_id)
        if action:
            clauses.append("action=?")
            params.append(action.value)
        if date_range.from_date:
            clauses.append("occurred_at>=?")
            params.append(date_range.from_date.astimezone(timezone.utc).isoformat())
        if date_range.to_date:
            clauses.append("occurred_at<=?")
            params.append(date_range.to_date.astimezone(timezone.utc).isoformat())
        where = " WHERE " + " AND ".join(clauses)
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM message_history{where}", params
            ).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM message_history{where} ORDER BY occurred_at DESC LIMIT ? OFFSET ?",
                [*params, pagination.limit, pagination.offset],
            ).fetchall()
        return [self._row_to_entry(r) for r in rows], int(total)

    def soft_delete(
        self, history_id: str, deleted_by: str, deleted_at: datetime
    ) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE message_history
                SET is_deleted=1, deleted_by=?, deleted_at=?
                WHERE history_id=? AND is_deleted=0
                """,
                (
                    deleted_by,
                    deleted_at.astimezone(timezone.utc).isoformat(),
                    history_id,
                ),
            )
            conn.commit()
            return cur.rowcount == 1

    def health_check(self) -> bool:
        try:
            with self._connect() as conn:
                return conn.execute("SELECT 1").fetchone()[0] == 1
        except sqlite3.Error:
            return False
