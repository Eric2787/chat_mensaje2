"""USER_SERVICE (VM6 - puerto 8006): perfiles, presencia y acceso a conversaciones."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

GENERAL_CONVERSATION_ID = "00000000-0000-0000-0000-000000000001"
DEFAULT_DB_PATH = str(Path(__file__).resolve().parents[1] / "data" / "users.db")


class Settings:
    def __init__(self) -> None:
        self.db_mode = os.getenv("DB_MODE", "sqlite").lower()
        self.sqlite_db_path = os.getenv("USER_SQLITE_DB_PATH", DEFAULT_DB_PATH)


settings = Settings()


def _connect() -> sqlite3.Connection:
    Path(settings.sqlite_db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.sqlite_db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT NOT NULL,
                display_name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                presence TEXT NOT NULL DEFAULT 'OFFLINE',
                last_seen_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'DM',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversation_participants (
                conversation_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                joined_at TEXT NOT NULL,
                PRIMARY KEY (conversation_id, user_id)
            );
            """
        )
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT OR IGNORE INTO conversations (conversation_id, name, kind, created_at)
            VALUES (?, 'Sala General', 'GENERAL', ?)
            """,
            (GENERAL_CONVERSATION_ID, now),
        )
        conn.commit()


_init_db()


class UpsertUserRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    username: str = Field(min_length=1, max_length=64)
    email: str = Field(default="", max_length=254)
    display_name: str | None = Field(default=None, max_length=128)
    status: str = Field(default="ACTIVE", max_length=32)


class PresenceRequest(BaseModel):
    presence: Literal["ONLINE", "OFFLINE", "AWAY"]


class CreateConversationRequest(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=64)
    name: str = Field(default="Chat Directo", max_length=128)
    kind: Literal["GENERAL", "DM", "GROUP"] = "DM"
    participant_ids: list[str] = Field(default_factory=list)


app = FastAPI(title="User Service", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _row_to_user(row: sqlite3.Row) -> dict:
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "email": row["email"],
        "display_name": row["display_name"],
        "status": row["status"],
        "presence": row["presence"],
        "last_seen_at": row["last_seen_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@app.get("/")
def inicio():
    return {
        "service": "User Service",
        "vm": "VM6",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "UP", "service": "user-service"}


@app.post("/api/v1/users", status_code=201)
def upsert_user(body: UpsertUserRequest):
    now = datetime.now(timezone.utc).isoformat()
    display = body.display_name or body.username
    with _connect() as conn:
        existing = conn.execute(
            "SELECT user_id, presence, last_seen_at, created_at FROM users WHERE user_id=?",
            (body.user_id,),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE users
                SET username=?, email=?, display_name=?, status=?, updated_at=?
                WHERE user_id=?
                """,
                (body.username, body.email, display, body.status, now, body.user_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO users
                (user_id, username, email, display_name, status, presence, last_seen_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'OFFLINE', NULL, ?, ?)
                """,
                (body.user_id, body.username, body.email, display, body.status, now, now),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO conversation_participants (conversation_id, user_id, joined_at)
            VALUES (?, ?, ?)
            """,
            (GENERAL_CONVERSATION_ID, body.user_id, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM users WHERE user_id=?", (body.user_id,)
        ).fetchone()
    return _row_to_user(row)


@app.get("/api/v1/users")
def list_users(q: str | None = Query(default=None)):
    with _connect() as conn:
        if q:
            like = f"%{q.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM users
                WHERE username LIKE ? OR display_name LIKE ? OR email LIKE ?
                ORDER BY username ASC
                """,
                (like, like, like),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM users ORDER BY username ASC").fetchall()
    items = [_row_to_user(r) for r in rows]
    return {"items": items, "total": len(items)}


@app.get("/api/v1/users/by-username/{username}")
def get_by_username(username: str):
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (username.strip(),)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return _row_to_user(row)


@app.get("/api/v1/users/{user_id}")
def get_user(user_id: str):
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return _row_to_user(row)


@app.patch("/api/v1/users/{user_id}/presence")
def update_presence(user_id: str, body: PresenceRequest):
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        conn.execute(
            "UPDATE users SET presence=?, last_seen_at=?, updated_at=? WHERE user_id=?",
            (body.presence, now, now, user_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
    return _row_to_user(updated)


@app.post("/api/v1/conversations", status_code=201)
def create_conversation(body: CreateConversationRequest):
    cid = body.conversation_id or str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO conversations (conversation_id, name, kind, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (cid, body.name, body.kind, now),
        )
        for uid in body.participant_ids:
            conn.execute(
                """
                INSERT OR IGNORE INTO conversation_participants (conversation_id, user_id, joined_at)
                VALUES (?, ?, ?)
                """,
                (cid, uid, now),
            )
        conn.commit()
        participants = [
            r["user_id"]
            for r in conn.execute(
                "SELECT user_id FROM conversation_participants WHERE conversation_id=?",
                (cid,),
            ).fetchall()
        ]
    return {
        "conversation_id": cid,
        "name": body.name,
        "kind": body.kind,
        "participant_ids": participants,
    }


@app.get("/api/v1/conversations")
def list_conversations(user_id: str | None = Query(default=None)):
    with _connect() as conn:
        if user_id:
            rows = conn.execute(
                """
                SELECT DISTINCT c.* FROM conversations c
                LEFT JOIN conversation_participants cp ON cp.conversation_id = c.conversation_id
                WHERE c.conversation_id = ? OR cp.user_id = ?
                ORDER BY c.created_at ASC
                """,
                (GENERAL_CONVERSATION_ID, user_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM conversations ORDER BY created_at ASC"
            ).fetchall()
    return {
        "items": [
            {
                "conversation_id": r["conversation_id"],
                "name": r["name"],
                "kind": r["kind"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


@app.get("/api/v1/conversations/{conversation_id}/access/{user_id}")
def check_conversation_access(conversation_id: str, user_id: str):
    if conversation_id == GENERAL_CONVERSATION_ID:
        return {"allowed": True, "conversation_id": conversation_id, "user_id": user_id}
    with _connect() as conn:
        conv = conn.execute(
            "SELECT conversation_id FROM conversations WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()
        if conv is None:
            # Conversacion aun no registrada: permitir si es un usuario registrado o UUID valido
            user = conn.execute(
                "SELECT user_id FROM users WHERE user_id=?", (user_id,)
            ).fetchone()
            allowed = user is not None or len(user_id) > 0
            return {
                "allowed": bool(allowed),
                "conversation_id": conversation_id,
                "user_id": user_id,
            }
        member = conn.execute(
            """
            SELECT 1 FROM conversation_participants
            WHERE conversation_id=? AND user_id=?
            """,
            (conversation_id, user_id),
        ).fetchone()
    return {
        "allowed": member is not None,
        "conversation_id": conversation_id,
        "user_id": user_id,
    }
