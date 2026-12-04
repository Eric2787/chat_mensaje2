"""Oracle 19c connection pool."""
import asyncio
from collections.abc import Callable
from typing import TypeVar
import oracledb
from config.settings import Settings
T = TypeVar("T")

class OraclePool:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: oracledb.ConnectionPool | None = None
    async def open(self) -> None:
        s = self._settings
        self._pool = await asyncio.to_thread(oracledb.create_pool,
            user=s.oracle_user, password=s.oracle_password, dsn=s.oracle_dsn,
            min=s.oracle_pool_min, max=s.oracle_pool_max,
            increment=s.oracle_pool_increment, getmode=oracledb.POOL_GETMODE_WAIT)
    async def close(self) -> None:
        if self._pool: await asyncio.to_thread(self._pool.close)
    async def run(self, fn: Callable[[oracledb.Connection], T]) -> T:
        if not self._pool: raise RuntimeError("Oracle pool is not open")
        def work() -> T:
            with self._pool.acquire() as connection:
                return fn(connection)
        return await asyncio.to_thread(work)
