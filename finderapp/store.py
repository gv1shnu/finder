"""Local SQLite vector store.

Kept deliberately simple: embeddings are stored as float32 blobs and searched
with a numpy cosine similarity over the candidate set. For a personal machine
(tens of thousands of files) this is fast enough and needs zero extra services.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np

from .config import DB_PATH, HOME

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id        INTEGER PRIMARY KEY,
    path      TEXT UNIQUE NOT NULL,
    kind      TEXT NOT NULL,          -- 'image' | 'document'
    content   TEXT NOT NULL,          -- caption (image) or extracted text
    mtime     REAL NOT NULL,          -- source mtime, for incremental reindex
    size      INTEGER NOT NULL,
    embedding BLOB NOT NULL           -- float32 vector
);
CREATE INDEX IF NOT EXISTS idx_kind ON items(kind);
"""


class Store:
    def __init__(self, path: Path = DB_PATH):
        HOME.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- incremental indexing helpers ---
    def mtime_of(self, path: str) -> float | None:
        row = self.conn.execute("SELECT mtime FROM items WHERE path=?", (path,)).fetchone()
        return row[0] if row else None

    def upsert(self, path: str, kind: str, content: str, mtime: float,
               size: int, embedding: list[float]) -> None:
        blob = np.asarray(embedding, dtype=np.float32).tobytes()
        self.conn.execute(
            """INSERT INTO items(path, kind, content, mtime, size, embedding)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(path) DO UPDATE SET
                 kind=excluded.kind, content=excluded.content,
                 mtime=excluded.mtime, size=excluded.size,
                 embedding=excluded.embedding""",
            (path, kind, content, mtime, size, blob),
        )
        self.conn.commit()

    def prune_missing(self) -> int:
        """Drop rows whose source file no longer exists. Returns count removed."""
        removed = 0
        for (path,) in self.conn.execute("SELECT path FROM items").fetchall():
            if not Path(path).exists():
                self.conn.execute("DELETE FROM items WHERE path=?", (path,))
                removed += 1
        self.conn.commit()
        return removed

    def counts(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT kind, COUNT(*) FROM items GROUP BY kind").fetchall()
        return {kind: n for kind, n in rows}

    # --- search ---
    def search(self, query_vec: list[float], kind: str, top_k: int = 5,
               date_from: float | None = None, date_to: float | None = None) -> list[dict]:
        sql = "SELECT path, content, embedding FROM items WHERE kind=?"
        params: list = [kind]
        if date_from is not None:
            sql += " AND mtime >= ?"
            params.append(date_from)
        if date_to is not None:
            sql += " AND mtime <= ?"
            params.append(date_to)
        rows = self.conn.execute(sql, params).fetchall()
        if not rows:
            return []
        q = np.asarray(query_vec, dtype=np.float32)
        q /= np.linalg.norm(q) + 1e-9
        mat = np.stack([np.frombuffer(r[2], dtype=np.float32) for r in rows])
        mat /= (np.linalg.norm(mat, axis=1, keepdims=True) + 1e-9)
        scores = mat @ q
        order = np.argsort(-scores)[:top_k]
        return [
            {"path": rows[i][0], "content": rows[i][1], "score": float(scores[i])}
            for i in order
        ]
