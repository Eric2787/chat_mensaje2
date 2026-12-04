"""Adaptador SQLite local para desarrollo cuando Oracle 19c no está conectado."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from domain.entities import MigrationState, SchemaVersion
from domain.interfaces import DatabaseHealthPort, MigrationRepository


class SqliteHealthAdapter(DatabaseHealthPort):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def ping(self) -> tuple[bool, str]:
        try:
            with sqlite3.connect(self._db_path) as conn:
                ver = conn.execute("SELECT sqlite_version()").fetchone()[0]
                return True, f"SQLite {ver} (dev mode)"
        except sqlite3.Error:
            return False, "unavailable"


class SqliteMigrationRepository(MigrationRepository):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    state TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def list_versions(self) -> list[SchemaVersion]:
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT version, description, checksum, state, applied_at FROM schema_migrations ORDER BY version"
            ).fetchall()
            return [
                SchemaVersion(
                    r[0],
                    r[1],
                    r[2],
                    MigrationState(r[3]),
                    datetime.fromisoformat(r[4]),
                )
                for r in rows
            ]

    def find(self, version: str) -> SchemaVersion | None:
        with sqlite3.connect(self._db_path) as conn:
            r = conn.execute(
                "SELECT version, description, checksum, state, applied_at FROM schema_migrations WHERE version=?",
                (version,),
            ).fetchone()
            if not r:
                return None
            return SchemaVersion(
                r[0], r[1], r[2], MigrationState(r[3]), datetime.fromisoformat(r[4])
            )

    def execute_script(
        self, version: str, description: str, checksum: str, script: str
    ) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "INSERT INTO schema_migrations(version,description,checksum,state,applied_at) VALUES (?,?,?,'applied',?)",
                (version, description, checksum, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
