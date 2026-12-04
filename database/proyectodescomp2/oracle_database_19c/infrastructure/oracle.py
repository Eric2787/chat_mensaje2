"""Adaptadores python-oracledb. SQL siempre enlaza parámetros."""
from datetime import datetime
import oracledb
from domain.entities import MigrationState, SchemaVersion
from domain.exceptions import MigrationExecutionError
from domain.interfaces import DatabaseHealthPort, MigrationRepository

class OraclePool:
    def __init__(self, *, user: str, password: str, dsn: str,
                 minimum: int, maximum: int, increment: int) -> None:
        self._pool = oracledb.create_pool(user=user, password=password, dsn=dsn,
            min=minimum, max=maximum, increment=increment,
            getmode=oracledb.POOL_GETMODE_TIMEDWAIT, wait_timeout=5000)
    def acquire(self):
        return self._pool.acquire()
    def close(self) -> None:
        self._pool.close(force=True)

class OracleHealthAdapter(DatabaseHealthPort):
    def __init__(self, pool: OraclePool) -> None: self._pool = pool
    def ping(self) -> tuple[bool, str]:
        try:
            with self._pool.acquire() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT version FROM product_component_version "
                                   "WHERE product LIKE 'Oracle Database%' FETCH FIRST 1 ROW ONLY")
                    row = cursor.fetchone()
                    return True, str(row[0]) if row else "unknown"
        except oracledb.Error:
            return False, "unavailable"

class OracleMigrationRepository(MigrationRepository):
    def __init__(self, pool: OraclePool) -> None: self._pool = pool
    def list_versions(self) -> list[SchemaVersion]:
        sql = "SELECT version, description, checksum, state, applied_at FROM schema_migrations ORDER BY version"
        with self._pool.acquire() as connection, connection.cursor() as cursor:
            cursor.execute(sql)
            return [SchemaVersion(str(r[0]), str(r[1]), str(r[2]), MigrationState(str(r[3])), r[4])
                    for r in cursor]
    def find(self, version: str) -> SchemaVersion | None:
        sql = "SELECT version, description, checksum, state, applied_at FROM schema_migrations WHERE version=:version"
        with self._pool.acquire() as connection, connection.cursor() as cursor:
            try:
                cursor.execute(sql, version=version)
            except oracledb.DatabaseError as exc:
                error, = exc.args
                if error.code == 942:
                    return None
                raise
            row = cursor.fetchone()
            return None if row is None else SchemaVersion(str(row[0]), str(row[1]), str(row[2]),
                MigrationState(str(row[3])), row[4])
    def execute_script(self, version: str, description: str, checksum: str, script: str) -> None:
        # Los archivos usan '/' en línea independiente para separar unidades PL/SQL.
        statements = [part.strip() for part in script.split("\n/\n") if part.strip()]
        try:
            with self._pool.acquire() as connection:
                with connection.cursor() as cursor:
                    for statement in statements:
                        cursor.execute(statement.rstrip(";\n"))
                    cursor.execute(
                        "INSERT INTO schema_migrations(version,description,checksum,state,applied_at) "
                        "VALUES(:v,:d,:c,'applied',SYSTIMESTAMP)", v=version, d=description, c=checksum)
                connection.commit()
        except oracledb.Error as exc:
            raise MigrationExecutionError(f"Falló migración {version}") from exc
