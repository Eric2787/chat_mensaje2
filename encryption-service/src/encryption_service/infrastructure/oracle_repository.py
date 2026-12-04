import asyncio, oracledb
from encryption_service.application.ports import OperationRepository
from encryption_service.domain.models import OperationRecord
class OracleOperationRepository(OperationRepository):
    def __init__(self, pool: oracledb.ConnectionPool): self._pool = pool
    async def save(self, r: OperationRecord) -> None:
        await asyncio.to_thread(self._save_sync, r)
    def _save_sync(self, r: OperationRecord) -> None:
        with self._pool.acquire() as conn, conn.cursor() as cur:
            cur.execute("""INSERT INTO ENCRYPTION_OPERATIONS
            (OPERATION_UUID, OPERATION_TYPE, KEY_ID, KEY_VERSION, ALGORITHM,
             PAYLOAD_SIZE, AAD_SHA256, CALLER_ID, CORRELATION_ID, OCCURRED_AT, SUCCESSFUL)
            VALUES (:1,:2,:3,:4,:5,:6,:7,:8,:9,:10,:11)""",
            [r.operation_id.bytes, r.operation_type.value, r.key.key_id, r.key.version,
             r.key.algorithm, r.payload_size, r.aad_sha256, r.caller_id,
             r.correlation_id, r.occurred_at, 1 if r.successful else 0]); conn.commit()
