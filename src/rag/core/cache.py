"""Persistent key-value cache for API results (SQLite)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from rag.core.config import PROJECT_ROOT

DEFAULT_CACHE_PATH = PROJECT_ROOT / "artifacts" / "cache.sqlite"


def _default(obj: Any) -> Any:
    if isinstance(obj, bytes):
        return {"sha256": hashlib.sha256(obj).hexdigest()}
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    raise TypeError(f"Không băm được kiểu {type(obj).__name__}")


def make_key(*parts: Any) -> str:
    payload = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=_default)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Cache:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.environ.get("RAG_CACHE_PATH") or DEFAULT_CACHE_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS kv ("
            " key TEXT PRIMARY KEY, namespace TEXT, value TEXT, created_at REAL)"
        )
        self._conn.commit()

    def get(self, key: str) -> Any | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def set(self, key: str, value: Any, namespace: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO kv VALUES (?, ?, ?, ?)",
                (key, namespace, json.dumps(value, ensure_ascii=False), time.time()),
            )
            self._conn.commit()

    def count(self, namespace: str | None = None) -> int:
        with self._lock:
            if namespace is None:
                return self._conn.execute("SELECT COUNT(*) FROM kv").fetchone()[0]
            return self._conn.execute(
                "SELECT COUNT(*) FROM kv WHERE namespace = ?", (namespace,)
            ).fetchone()[0]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
