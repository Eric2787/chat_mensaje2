"""Oracle implementation with bind variables and optimistic locking."""
from datetime import UTC
from uuid import UUID
import oracledb
from domain.entities.message import Message, MessageStatus
from domain.exceptions import ConflictError
from domain.repositories.message_repository import MessageRepository
from infrastructure.database.oracle import OraclePool

class OracleMessageRepository(MessageRepository):
    def __init__(self, pool: OraclePool) -> None: self._pool = pool
    async def add(self, m: Message) -> None:
        def op(c: oracledb.Connection) -> None:
            with c.cursor() as cur:
                cur.execute("""INSERT INTO CHAT_OWNER.MESSAGES
                (MESSAGE_ID, CONVERSATION_ID, SENDER_ID, ENCRYPTED_CONTENT,
                 ENCRYPTION_KEY_ID, STATUS, CREATED_AT, REPLY_TO_MESSAGE_ID, VERSION_NO)
                VALUES (:id,:cid,:sid,:body,:kid,:status,:created,:reply,:version)""",
                id=m.id.bytes, cid=m.conversation_id.bytes, sid=m.sender_id.bytes,
                body=m.encrypted_content, kid=m.encryption_key_id,
                status=m.status.value, created=m.created_at,
                reply=m.reply_to_message_id.bytes if m.reply_to_message_id else None,
                version=m.version)
            c.commit()
        await self._pool.run(op)
    async def get_by_id(self, message_id: UUID) -> Message | None:
        def op(c: oracledb.Connection) -> Message | None:
            with c.cursor() as cur:
                cur.execute("""SELECT MESSAGE_ID,CONVERSATION_ID,SENDER_ID,
                ENCRYPTED_CONTENT,ENCRYPTION_KEY_ID,STATUS,CREATED_AT,UPDATED_AT,
                REPLY_TO_MESSAGE_ID,VERSION_NO FROM CHAT_OWNER.MESSAGES
                WHERE MESSAGE_ID=:id""", id=message_id.bytes)
                r=cur.fetchone()
                if not r: return None
                return Message(UUID(bytes=r[0]),UUID(bytes=r[1]),UUID(bytes=r[2]),
                    r[3] or "",r[4],MessageStatus(r[5]),r[6].replace(tzinfo=UTC),
                    r[7].replace(tzinfo=UTC) if r[7] else None,
                    UUID(bytes=r[8]) if r[8] else None,r[9])
        return await self._pool.run(op)
    async def update(self, m: Message, expected_version: int) -> None:
        def op(c: oracledb.Connection) -> None:
            with c.cursor() as cur:
                cur.execute("""UPDATE CHAT_OWNER.MESSAGES SET ENCRYPTED_CONTENT=:body,
                ENCRYPTION_KEY_ID=:kid,STATUS=:status,UPDATED_AT=:updated,
                VERSION_NO=:new_version WHERE MESSAGE_ID=:id AND VERSION_NO=:expected""",
                body=m.encrypted_content,kid=m.encryption_key_id,status=m.status.value,
                updated=m.updated_at,new_version=m.version,id=m.id.bytes,
                expected=expected_version)
                if cur.rowcount != 1: c.rollback(); raise ConflictError("Concurrent update")
            c.commit()
        await self._pool.run(op)
    async def list_by_conversation(self, conversation_id: UUID, limit: int,
                                   before_id: UUID | None) -> list[Message]:
        def op(c: oracledb.Connection) -> list[Message]:
            with c.cursor() as cur:
                cur.execute("""SELECT MESSAGE_ID,CONVERSATION_ID,SENDER_ID,
                ENCRYPTED_CONTENT,ENCRYPTION_KEY_ID,STATUS,CREATED_AT,UPDATED_AT,
                REPLY_TO_MESSAGE_ID,VERSION_NO FROM CHAT_OWNER.MESSAGES
                WHERE CONVERSATION_ID=:cid ORDER BY CREATED_AT DESC
                FETCH NEXT :lim ROWS ONLY""", cid=conversation_id.bytes, lim=limit)
                rows = cur.fetchall()
                result = [
                    Message(UUID(bytes=r[0]),UUID(bytes=r[1]),UUID(bytes=r[2]),
                        r[3] or "",r[4],MessageStatus(r[5]),r[6].replace(tzinfo=UTC),
                        r[7].replace(tzinfo=UTC) if r[7] else None,
                        UUID(bytes=r[8]) if r[8] else None,r[9])
                    for r in reversed(rows)
                ]
                return result
        return await self._pool.run(op)
