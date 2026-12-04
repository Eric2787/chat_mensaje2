import asyncio
import sqlite3
from pathlib import Path
from encryption_service.application.ports import OperationRepository
from encryption_service.domain.models import OperationRecord


class SqliteOperationRepository(OperationRepository):
    """SQLite implementation of encryption operation audit trail."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path, check_same_thread=False)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ENCRYPTION_OPERATIONS (
                    OPERATION_UUID TEXT PRIMARY KEY,
                    OPERATION_TYPE TEXT NOT NULL,
                    KEY_ID TEXT NOT NULL,
                    KEY_VERSION INTEGER NOT NULL,
                    ALGORITHM TEXT NOT NULL,
                    PAYLOAD_SIZE INTEGER NOT NULL,
                    AAD_SHA256 BLOB NOT NULL,
                    CALLER_ID TEXT NOT NULL,
                    CORRELATION_ID TEXT NOT NULL,
                    OCCURRED_AT TEXT NOT NULL,
                    SUCCESSFUL INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    async def save(self, r: OperationRecord) -> None:
        await asyncio.to_thread(self._save_sync, r)

    def _save_sync(self, r: OperationRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO ENCRYPTION_OPERATIONS
                (OPERATION_UUID, OPERATION_TYPE, KEY_ID, KEY_VERSION, ALGORITHM,
                 PAYLOAD_SIZE, AAD_SHA256, CALLER_ID, CORRELATION_ID, OCCURRED_AT, SUCCESSFUL)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(r.operation_id),
                    r.operation_type.value,
                    r.key.key_id,
                    r.key.version,
                    r.key.algorithm,
                    r.payload_size,
                    r.aad_sha256,
                    r.caller_id,
                    r.correlation_id,
                    r.occurred_at.isoformat(),
                    1 if r.successful else 0,
                ),
            )
            conn.commit()
