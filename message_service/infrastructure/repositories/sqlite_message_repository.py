"""SQLite implementation of MessageRepository with optimistic locking."""
import asyncio
from datetime import UTC, datetime
from pathlib import Path
import sqlite3
from uuid import UUID

from domain.entities.message import Message, MessageStatus
from domain.exceptions import ConflictError
from domain.repositories.message_repository import MessageRepository


class SqliteMessageRepository(MessageRepository):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path, check_same_thread=False)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS MESSAGES (
                    MESSAGE_ID TEXT PRIMARY KEY,
                    CONVERSATION_ID TEXT NOT NULL,
                    SENDER_ID TEXT NOT NULL,
                    ENCRYPTED_CONTENT TEXT NOT NULL,
                    ENCRYPTION_KEY_ID TEXT NOT NULL,
                    STATUS TEXT NOT NULL,
                    CREATED_AT TEXT NOT NULL,
                    UPDATED_AT TEXT,
                    REPLY_TO_MESSAGE_ID TEXT,
                    VERSION_NO INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS IX_MSG_CONV_CREATED
                    ON MESSAGES (CONVERSATION_ID, CREATED_AT);
                """
            )
            conn.commit()

    @staticmethod
    def _map(r: tuple) -> Message:
        return Message(
            id=UUID(r[0]),
            conversation_id=UUID(r[1]),
            sender_id=UUID(r[2]),
            encrypted_content=r[3] or "",
            encryption_key_id=r[4],
            status=MessageStatus(r[5]),
            created_at=datetime.fromisoformat(r[6]).astimezone(UTC),
            updated_at=datetime.fromisoformat(r[7]).astimezone(UTC) if r[7] else None,
            reply_to_message_id=UUID(r[8]) if r[8] else None,
            version=int(r[9]),
        )

    async def add(self, m: Message) -> None:
        def op() -> None:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO MESSAGES (
                        MESSAGE_ID, CONVERSATION_ID, SENDER_ID, ENCRYPTED_CONTENT,
                        ENCRYPTION_KEY_ID, STATUS, CREATED_AT, UPDATED_AT,
                        REPLY_TO_MESSAGE_ID, VERSION_NO
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(m.id),
                        str(m.conversation_id),
                        str(m.sender_id),
                        m.encrypted_content,
                        m.encryption_key_id,
                        m.status.value,
                        m.created_at.astimezone(UTC).isoformat(),
                        m.updated_at.astimezone(UTC).isoformat() if m.updated_at else None,
                        str(m.reply_to_message_id) if m.reply_to_message_id else None,
                        m.version,
                    ),
                )
                conn.commit()

        await asyncio.to_thread(op)

    async def get_by_id(self, message_id: UUID) -> Message | None:
        def op() -> Message | None:
            with self._connect() as conn:
                r = conn.execute(
                    """
                    SELECT MESSAGE_ID, CONVERSATION_ID, SENDER_ID, ENCRYPTED_CONTENT,
                           ENCRYPTION_KEY_ID, STATUS, CREATED_AT, UPDATED_AT,
                           REPLY_TO_MESSAGE_ID, VERSION_NO
                    FROM MESSAGES WHERE MESSAGE_ID=?
                    """,
                    (str(message_id),),
                ).fetchone()
                return self._map(r) if r else None

        return await asyncio.to_thread(op)

    async def update(self, m: Message, expected_version: int) -> None:
        def op() -> None:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    UPDATE MESSAGES
                    SET ENCRYPTED_CONTENT=?, ENCRYPTION_KEY_ID=?, STATUS=?,
                        UPDATED_AT=?, VERSION_NO=?
                    WHERE MESSAGE_ID=? AND VERSION_NO=?
                    """,
                    (
                        m.encrypted_content,
                        m.encryption_key_id,
                        m.status.value,
                        m.updated_at.astimezone(UTC).isoformat() if m.updated_at else None,
                        m.version,
                        str(m.id),
                        expected_version,
                    ),
                )
                if cur.rowcount != 1:
                    conn.rollback()
                    raise ConflictError("Concurrent update")
                conn.commit()

        await asyncio.to_thread(op)

    async def list_by_conversation(
        self, conversation_id: UUID, limit: int, before_id: UUID | None
    ) -> list[Message]:
        def op() -> list[Message]:
            with self._connect() as conn:
                if before_id is not None:
                    ref = conn.execute(
                        "SELECT CREATED_AT FROM MESSAGES WHERE MESSAGE_ID=?",
                        (str(before_id),),
                    ).fetchone()
                    if ref:
                        rows = conn.execute(
                            """
                            SELECT MESSAGE_ID, CONVERSATION_ID, SENDER_ID, ENCRYPTED_CONTENT,
                                   ENCRYPTION_KEY_ID, STATUS, CREATED_AT, UPDATED_AT,
                                   REPLY_TO_MESSAGE_ID, VERSION_NO
                            FROM MESSAGES
                            WHERE CONVERSATION_ID=? AND CREATED_AT < ?
                            ORDER BY CREATED_AT DESC LIMIT ?
                            """,
                            (str(conversation_id), ref[0], limit),
                        ).fetchall()
                        return [self._map(r) for r in reversed(rows)]
                rows = conn.execute(
                    """
                    SELECT MESSAGE_ID, CONVERSATION_ID, SENDER_ID, ENCRYPTED_CONTENT,
                           ENCRYPTION_KEY_ID, STATUS, CREATED_AT, UPDATED_AT,
                           REPLY_TO_MESSAGE_ID, VERSION_NO
                    FROM MESSAGES
                    WHERE CONVERSATION_ID=?
                    ORDER BY CREATED_AT DESC LIMIT ?
                    """,
                    (str(conversation_id), limit),
                ).fetchall()
                return [self._map(r) for r in reversed(rows)]

        return await asyncio.to_thread(op)
