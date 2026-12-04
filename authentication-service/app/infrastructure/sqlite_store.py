"""SQLite pool, repositories and transactional Unit of Work for local mode."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sqlite3
from uuid import UUID

from app.domain.models import (
    AuthEvent,
    DatabaseUnavailableError,
    RoleName,
    Session,
    User,
    UserStatus,
)
from app.domain.repositories import (
    EventRepository,
    SessionRepository,
    UnitOfWork,
    UserRepository,
)


def _dt_to_str(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def _str_to_dt(val: str | None) -> datetime | None:
    return datetime.fromisoformat(val) if val is not None else None


class SqlitePool:
    def __init__(self, settings) -> None:
        self.db_path = settings.sqlite_db_path
        self._opened = False

    def open(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT NOT NULL,
                    username_normalized TEXT UNIQUE NOT NULL,
                    email TEXT NOT NULL,
                    email_normalized TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    failed_login_count INTEGER NOT NULL DEFAULT 0,
                    failed_window_started_at TEXT,
                    locked_until TEXT,
                    password_changed_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS user_app_roles (
                    user_id TEXT NOT NULL,
                    role_name TEXT NOT NULL,
                    assigned_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, role_name)
                );
                CREATE TABLE IF NOT EXISTS user_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    family_id TEXT NOT NULL,
                    refresh_token_hash TEXT NOT NULL,
                    refresh_jti TEXT NOT NULL,
                    replaced_by_session_id TEXT,
                    issued_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT,
                    ip_address TEXT,
                    user_agent TEXT
                );
                CREATE TABLE IF NOT EXISTS auth_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    session_id TEXT,
                    event_type TEXT NOT NULL,
                    result TEXT NOT NULL,
                    ip_address TEXT,
                    correlation_id TEXT NOT NULL,
                    failure_code TEXT,
                    occurred_at TEXT NOT NULL
                );
                """
            )
            conn.commit()
        self._opened = True

    def close(self) -> None:
        self._opened = False

    def acquire(self) -> sqlite3.Connection:
        if not self._opened:
            raise DatabaseUnavailableError("SQLite pool is not open")
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def ping(self) -> bool:
        try:
            with self.acquire() as conn:
                return conn.execute("SELECT 1").fetchone()[0] == 1
        except Exception:
            return False


def _map_user(row: tuple, roles: set[RoleName] | None = None) -> User:
    return User(
        username=row[1],
        email=row[3],
        password_hash=row[5],
        user_id=UUID(row[0]),
        status=UserStatus(row[6]),
        roles=set(roles or {RoleName.USER}),
        failed_login_count=row[7],
        failed_window_started_at=_str_to_dt(row[8]),
        locked_until=_str_to_dt(row[9]),
        password_changed_at=_str_to_dt(row[10]),
        created_at=_str_to_dt(row[11]),
        updated_at=_str_to_dt(row[12]),
    )


class SqliteUserRepo(UserRepository):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.c = conn

    def _roles(self, uid: UUID) -> set[RoleName]:
        rows = self.c.execute(
            "SELECT role_name FROM user_app_roles WHERE user_id=?", (str(uid),)
        ).fetchall()
        return {RoleName(r[0]) for r in rows} or {RoleName.USER}

    def get_by_id(self, uid: UUID) -> User | None:
        r = self.c.execute(
            """
            SELECT user_id,username,username_normalized,email,email_normalized,
                   password_hash,status,failed_login_count,failed_window_started_at,
                   locked_until,password_changed_at,created_at,updated_at
            FROM users WHERE user_id=?
            """,
            (str(uid),),
        ).fetchone()
        return _map_user(r, self._roles(uid)) if r else None

    def get_by_identifier(self, value: str) -> User | None:
        n = value.strip().casefold()
        r = self.c.execute(
            """
            SELECT user_id,username,username_normalized,email,email_normalized,
                   password_hash,status,failed_login_count,failed_window_started_at,
                   locked_until,password_changed_at,created_at,updated_at
            FROM users WHERE username_normalized=? OR email_normalized=?
            """,
            (n, n),
        ).fetchone()
        return _map_user(r, self._roles(UUID(r[0]))) if r else None

    def add(self, u: User) -> None:
        self.c.execute(
            """
            INSERT INTO users(
                user_id,username,username_normalized,email,email_normalized,
                password_hash,status,failed_login_count,failed_window_started_at,
                locked_until,password_changed_at,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(u.user_id),
                u.username,
                u.username_normalized,
                u.email,
                u.email_normalized,
                u.password_hash,
                u.status.value,
                u.failed_login_count,
                _dt_to_str(u.failed_window_started_at),
                _dt_to_str(u.locked_until),
                _dt_to_str(u.password_changed_at),
                _dt_to_str(u.created_at),
                _dt_to_str(u.updated_at),
            ),
        )
        for role in u.roles:
            self.c.execute(
                "INSERT OR IGNORE INTO user_app_roles(user_id,role_name,assigned_at) VALUES (?,?,?)",
                (str(u.user_id), role.value, _dt_to_str(u.created_at)),
            )

    def save(self, u: User) -> None:
        self.c.execute(
            """
            UPDATE users
            SET password_hash=?,status=?,failed_login_count=?,failed_window_started_at=?,
                locked_until=?,password_changed_at=?,updated_at=?
            WHERE user_id=?
            """,
            (
                u.password_hash,
                u.status.value,
                u.failed_login_count,
                _dt_to_str(u.failed_window_started_at),
                _dt_to_str(u.locked_until),
                _dt_to_str(u.password_changed_at),
                _dt_to_str(u.updated_at),
                str(u.user_id),
            ),
        )
        self.c.execute("DELETE FROM user_app_roles WHERE user_id=?", (str(u.user_id),))
        for role in u.roles:
            self.c.execute(
                "INSERT OR IGNORE INTO user_app_roles(user_id,role_name,assigned_at) VALUES (?,?,?)",
                (str(u.user_id), role.value, _dt_to_str(u.updated_at)),
            )

    def list(self, offset: int, limit: int) -> tuple[list[User], int]:
        rows = self.c.execute(
            """
            SELECT user_id,username,username_normalized,email,email_normalized,
                   password_hash,status,failed_login_count,failed_window_started_at,
                   locked_until,password_changed_at,created_at,updated_at
            FROM users ORDER BY created_at ASC LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
        total = self.c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        return [_map_user(r, self._roles(UUID(r[0]))) for r in rows], total


class SqliteSessionRepo(SessionRepository):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.c = conn

    def _map(self, r: tuple) -> Session:
        return Session(
            user_id=UUID(r[1]),
            refresh_hash=r[3],
            refresh_jti=UUID(r[4]),
            session_id=UUID(r[0]),
            family_id=UUID(r[2]),
            issued_at=_str_to_dt(r[6]),
            expires_at=_str_to_dt(r[7]),
            revoked_at=_str_to_dt(r[8]),
            replaced_by=UUID(r[5]) if r[5] else None,
            ip_address=r[9],
            user_agent=r[10],
        )

    def add(self, s: Session) -> None:
        self.c.execute(
            """
            INSERT INTO user_sessions(
                session_id,user_id,family_id,refresh_token_hash,refresh_jti,
                replaced_by_session_id,issued_at,expires_at,revoked_at,ip_address,user_agent
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(s.session_id),
                str(s.user_id),
                str(s.family_id),
                s.refresh_hash,
                str(s.refresh_jti),
                str(s.replaced_by) if s.replaced_by else None,
                _dt_to_str(s.issued_at),
                _dt_to_str(s.expires_at),
                _dt_to_str(s.revoked_at),
                s.ip_address,
                s.user_agent,
            ),
        )

    def get(self, sid: UUID) -> Session | None:
        r = self.c.execute(
            """
            SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,
                   replaced_by_session_id,issued_at,expires_at,revoked_at,ip_address,user_agent
            FROM user_sessions WHERE session_id=?
            """,
            (str(sid),),
        ).fetchone()
        return self._map(r) if r else None

    def find_by_refresh_jti(self, jti: UUID) -> Session | None:
        r = self.c.execute(
            """
            SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,
                   replaced_by_session_id,issued_at,expires_at,revoked_at,ip_address,user_agent
            FROM user_sessions WHERE refresh_jti=?
            """,
            (str(jti),),
        ).fetchone()
        return self._map(r) if r else None

    def save(self, s: Session) -> None:
        self.c.execute(
            "UPDATE user_sessions SET revoked_at=?, replaced_by_session_id=? WHERE session_id=?",
            (
                _dt_to_str(s.revoked_at),
                str(s.replaced_by) if s.replaced_by else None,
                str(s.session_id),
            ),
        )

    def list_for_user(self, uid: UUID) -> list[Session]:
        rows = self.c.execute(
            """
            SELECT session_id,user_id,family_id,refresh_token_hash,refresh_jti,
                   replaced_by_session_id,issued_at,expires_at,revoked_at,ip_address,user_agent
            FROM user_sessions WHERE user_id=? ORDER BY issued_at DESC
            """,
            (str(uid),),
        ).fetchall()
        return [self._map(r) for r in rows]

    def revoke_all(self, uid: UUID, at: datetime) -> int:
        cur = self.c.execute(
            "UPDATE user_sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
            (_dt_to_str(at), str(uid)),
        )
        return cur.rowcount

    def revoke_family(self, fid: UUID, at: datetime) -> int:
        cur = self.c.execute(
            "UPDATE user_sessions SET revoked_at=COALESCE(revoked_at, ?) WHERE family_id=?",
            (_dt_to_str(at), str(fid)),
        )
        return cur.rowcount


class SqliteEventRepo(EventRepository):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.c = conn

    def add(self, e: AuthEvent) -> None:
        self.c.execute(
            """
            INSERT INTO auth_events(
                user_id,session_id,event_type,result,ip_address,correlation_id,failure_code,occurred_at
            ) VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                str(e.user_id) if e.user_id else None,
                str(e.session_id) if e.session_id else None,
                e.event_type,
                e.result,
                e.ip_address,
                e.correlation_id,
                e.failure_code,
                _dt_to_str(e.occurred_at),
            ),
        )

    def list(self, offset: int, limit: int) -> tuple[list[AuthEvent], int]:
        rows = self.c.execute(
            """
            SELECT event_type,result,occurred_at,correlation_id,user_id,session_id,ip_address,failure_code
            FROM auth_events ORDER BY occurred_at DESC LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
        total = self.c.execute("SELECT COUNT(*) FROM auth_events").fetchone()[0]
        return [
            AuthEvent(
                event_type=r[0],
                result=r[1],
                occurred_at=_str_to_dt(r[2]),
                correlation_id=r[3],
                user_id=UUID(r[4]) if r[4] else None,
                session_id=UUID(r[5]) if r[5] else None,
                ip_address=r[6],
                failure_code=r[7],
            )
            for r in rows
        ], total


class SqliteUOW(UnitOfWork):
    def __init__(self, pool: SqlitePool) -> None:
        self.pool = pool
        self.conn: sqlite3.Connection | None = None

    def __enter__(self):
        self.conn = self.pool.acquire()
        self.users = SqliteUserRepo(self.conn)
        self.sessions = SqliteSessionRepo(self.conn)
        self.events = SqliteEventRepo(self.conn)
        return self

    def commit(self) -> None:
        if self.conn is not None:
            self.conn.commit()

    def rollback(self) -> None:
        if self.conn is not None:
            self.conn.rollback()

    def __exit__(self, typ, val, tb) -> None:
        try:
            if typ:
                self.rollback()
        finally:
            if self.conn is not None:
                self.conn.close()
