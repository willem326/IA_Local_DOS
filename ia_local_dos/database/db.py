from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import now_iso


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    system_prompt TEXT NOT NULL DEFAULT '',
                    previous_response_id TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL DEFAULT '',
                    provider TEXT,
                    model TEXT,
                    status TEXT NOT NULL DEFAULT 'complete',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id, id);

                CREATE INDEX IF NOT EXISTS idx_conversations_updated
                ON conversations(updated_at DESC);
                """
            )
            columns = {
                row["name"]
                for row in db.execute("PRAGMA table_info(conversations)").fetchall()
            }
            if "previous_response_id" not in columns:
                db.execute(
                    "ALTER TABLE conversations "
                    "ADD COLUMN previous_response_id TEXT NOT NULL DEFAULT ''"
                )

    def list_conversations(self) -> List[sqlite3.Row]:
        with self._connect() as db:
            return db.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC, id DESC"
            ).fetchall()

    def create_conversation(
        self, title: str, provider: str, model: str, system_prompt: str = ""
    ) -> int:
        timestamp = now_iso()
        with self._connect() as db:
            cursor = db.execute(
                """
                INSERT INTO conversations
                    (title, provider, model, system_prompt, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, provider, model, system_prompt, timestamp, timestamp),
            )
            return int(cursor.lastrowid)

    def get_conversation(self, conversation_id: int) -> Optional[sqlite3.Row]:
        with self._connect() as db:
            return db.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()

    def update_conversation(
        self,
        conversation_id: int,
        *,
        title: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        previous_response_id: Optional[str] = None,
    ) -> None:
        fields: List[str] = []
        values: List[Any] = []
        for field, value in (
            ("title", title),
            ("provider", provider),
            ("model", model),
            ("system_prompt", system_prompt),
            ("previous_response_id", previous_response_id),
        ):
            if value is not None:
                fields.append(f"{field} = ?")
                values.append(value)
        fields.append("updated_at = ?")
        values.append(now_iso())
        values.append(conversation_id)
        with self._connect() as db:
            db.execute(
                f"UPDATE conversations SET {', '.join(fields)} WHERE id = ?", values
            )

    def delete_conversation(self, conversation_id: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))

    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        status: str = "complete",
    ) -> int:
        timestamp = now_iso()
        with self._connect() as db:
            cursor = db.execute(
                """
                INSERT INTO messages
                    (conversation_id, role, content, provider, model, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    content,
                    provider,
                    model,
                    status,
                    timestamp,
                ),
            )
            db.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (timestamp, conversation_id),
            )
            return int(cursor.lastrowid)

    def update_message(self, message_id: int, content: str, status: str) -> None:
        timestamp = now_iso()
        with self._connect() as db:
            row = db.execute(
                "SELECT conversation_id FROM messages WHERE id = ?", (message_id,)
            ).fetchone()
            db.execute(
                "UPDATE messages SET content = ?, status = ? WHERE id = ?",
                (content, status, message_id),
            )
            if row:
                db.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (timestamp, row["conversation_id"]),
                )

    def get_messages(self, conversation_id: int) -> List[sqlite3.Row]:
        with self._connect() as db:
            return db.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()

    def get_context_messages(
        self, conversation_id: int, limit: int
    ) -> List[Dict[str, str]]:
        with self._connect() as db:
            rows = db.execute(
                """
                SELECT role, content FROM messages
                WHERE conversation_id = ?
                  AND status = 'complete'
                  AND content <> ''
                ORDER BY id DESC
                LIMIT ?
                """,
                (conversation_id, max(1, limit)),
            ).fetchall()
        rows = list(reversed(rows))
        return [{"role": row["role"], "content": row["content"]} for row in rows]

    def last_assistant_message(self, conversation_id: int) -> Optional[str]:
        with self._connect() as db:
            row = db.execute(
                """
                SELECT content FROM messages
                WHERE conversation_id = ?
                  AND role = 'assistant'
                  AND content <> ''
                  AND status IN ('complete', 'cancelled', 'incomplete')
                ORDER BY id DESC LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()
        return str(row["content"]) if row else None

