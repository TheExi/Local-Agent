from __future__ import annotations

import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from local_agent.memory.base import MemoryProvider
from local_agent.models.embedding import EmbeddingProvider, NullEmbeddingProvider
from local_agent.models.memory import MemoryItem, MemoryKind


class SQLiteMemoryProvider(MemoryProvider):
    def __init__(
        self,
        database_path: Path | str,
        embedding: EmbeddingProvider | None = None,
    ):
        self.database_path = Path(database_path)
        self.embedding = embedding or NullEmbeddingProvider()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def add(self, item: MemoryItem) -> MemoryItem:
        now = datetime.now(timezone.utc)
        vector = self.embedding.embed(item.content)
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO memories (
                    kind, content, importance, metadata, embedding, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.kind.value,
                    item.content,
                    item.importance,
                    json.dumps(item.metadata, ensure_ascii=False),
                    json.dumps(vector) if vector else None,
                    item.created_at.isoformat() if item.created_at else now.isoformat(),
                    now.isoformat(),
                ),
            )
            memory_id = int(cursor.lastrowid)
            conn.execute(
                "INSERT INTO memories_fts(rowid, content) VALUES (?, ?)",
                (memory_id, item.content),
            )
        return item.model_copy(update={"id": memory_id, "updated_at": now})

    def recall(self, query: str, limit: int = 6) -> list[MemoryItem]:
        query = query.strip()
        if not query:
            return []

        try:
            lexical = self._recall_fts(query, limit)
        except sqlite3.OperationalError:
            lexical = self._recall_like(query, limit)
        semantic = self._recall_embedding(query, limit)
        return self._merge_results(semantic, lexical, limit)

    def list_recent(self, limit: int = 20) -> list[MemoryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, kind, content, importance, metadata, embedding, created_at, updated_at
                FROM memories
                ORDER BY datetime(created_at) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    importance REAL NOT NULL DEFAULT 0.5,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    embedding TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._ensure_column(conn, "memories", "embedding", "TEXT")
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
                USING fts5(content, content='memories', content_rowid='id')
                """
            )

    def _recall_fts(self, query: str, limit: int) -> list[MemoryItem]:
        fts_query = " OR ".join(token for token in query.split() if token)
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.id, m.kind, m.content, m.importance, m.metadata, m.created_at, m.updated_at
                FROM memories_fts f
                JOIN memories m ON m.id = f.rowid
                WHERE memories_fts MATCH ?
                ORDER BY bm25(memories_fts), m.importance DESC, datetime(m.updated_at) DESC
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
        if not rows:
            return self._recall_like(query, limit)
        return [self._row_to_memory(row) for row in rows]

    def _recall_like(self, query: str, limit: int) -> list[MemoryItem]:
        tokens = [token for token in query.split() if token]
        where = " OR ".join("content LIKE ?" for _ in tokens) or "content LIKE ?"
        params = [f"%{token}%" for token in tokens] or [f"%{query}%"]
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, kind, content, importance, metadata, embedding, created_at, updated_at
                FROM memories
                WHERE {where}
                ORDER BY importance DESC, datetime(updated_at) DESC
                LIMIT ?
                """,
                (*params, limit),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def _recall_embedding(self, query: str, limit: int) -> list[MemoryItem]:
        query_vector = self.embedding.embed(query)
        if not query_vector:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, kind, content, importance, metadata, embedding, created_at, updated_at
                FROM memories
                WHERE embedding IS NOT NULL
                """
            ).fetchall()

        scored: list[tuple[float, MemoryItem]] = []
        for row in rows:
            vector = json.loads(row["embedding"])
            score = self._cosine_similarity(query_vector, vector)
            if score > 0:
                scored.append((score, self._row_to_memory(row)))
        scored.sort(key=lambda pair: (pair[0], pair[1].importance), reverse=True)
        return [item for _, item in scored[:limit]]

    @staticmethod
    def _merge_results(
        semantic: list[MemoryItem],
        lexical: list[MemoryItem],
        limit: int,
    ) -> list[MemoryItem]:
        merged: list[MemoryItem] = []
        seen: set[int] = set()
        for item in [*semantic, *lexical]:
            if item.id is None or item.id in seen:
                continue
            merged.append(item)
            seen.add(item.id)
            if len(merged) >= limit:
                break
        return merged

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float]) -> float:
        if len(left) != len(right):
            return 0.0
        dot = sum(a * b for a, b in zip(left, right, strict=True))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        if not left_norm or not right_norm:
            return 0.0
        return dot / (left_norm * right_norm)

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _row_to_memory(row: sqlite3.Row) -> MemoryItem:
        return MemoryItem(
            id=int(row["id"]),
            kind=MemoryKind(row["kind"]),
            content=row["content"],
            importance=float(row["importance"]),
            metadata=json.loads(row["metadata"] or "{}"),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
