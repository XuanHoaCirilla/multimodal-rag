"""SQLite checkpoint for ingest and embeddings.

A finished file or a finished embedding batch is committed immediately, so a dropped
Wi-Fi connection or a killed process can resume by running the same command again.
"""

from __future__ import annotations

import json
import sqlite3
import struct
import time
from pathlib import Path

from rag.core.config import PROJECT_ROOT
from rag.core.schema import KnowledgeUnit

DEFAULT_DB = PROJECT_ROOT / "artifacts" / "index.sqlite"


def pack_vector(vector: list[float]) -> bytes:
    return struct.pack(f"{len(vector)}f", *vector)


def unpack_vector(blob: bytes) -> list[float]:
    count = len(blob) // 4
    return list(struct.unpack(f"{count}f", blob))


class IndexStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or DEFAULT_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS files (
                path TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                unit_count INTEGER NOT NULL DEFAULT 0,
                low_text_pages TEXT NOT NULL DEFAULT '[]',
                error TEXT,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS units (
                unit_id TEXT PRIMARY KEY,
                source_path TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS units_source ON units(source_path);
            CREATE TABLE IF NOT EXISTS vectors (
                index_id TEXT NOT NULL,
                unit_id TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                dim INTEGER NOT NULL,
                vector BLOB NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (index_id, unit_id)
            );
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def file_done(self, path: str, sha256: str) -> bool:
        row = self._conn.execute(
            "SELECT sha256, status FROM files WHERE path = ?", (path,)
        ).fetchone()
        return bool(row and row[0] == sha256 and row[1] == "done")

    def mark_file(
        self,
        path: str,
        sha256: str,
        kind: str,
        status: str,
        unit_count: int = 0,
        low_text_pages: list[int] | None = None,
        error: str | None = None,
    ) -> None:
        self._conn.execute(
            """
            INSERT OR REPLACE INTO files
            (path, sha256, kind, status, unit_count, low_text_pages, error, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                path,
                sha256,
                kind,
                status,
                unit_count,
                json.dumps(low_text_pages or []),
                error,
                time.time(),
            ),
        )
        self._conn.commit()

    def replace_units(self, source_path: str, units: list[KnowledgeUnit]) -> None:
        self._conn.execute("DELETE FROM units WHERE source_path = ?", (source_path,))
        rows = []
        for unit in units:
            payload = unit.model_dump()
            content_hash = _content_hash(unit)
            rows.append(
                (
                    unit.unit_id,
                    source_path,
                    content_hash,
                    json.dumps(payload, ensure_ascii=False),
                )
            )
        self._conn.executemany(
            "INSERT OR REPLACE INTO units "
            "(unit_id, source_path, content_hash, payload) VALUES (?, ?, ?, ?)",
            rows,
        )
        self._conn.commit()

    def drop_missing_sources(self, live_paths: set[str]) -> int:
        rows = self._conn.execute("SELECT path FROM files").fetchall()
        stale = [path for (path,) in rows if path not in live_paths]
        for path in stale:
            self._conn.execute("DELETE FROM units WHERE source_path = ?", (path,))
            self._conn.execute("DELETE FROM files WHERE path = ?", (path,))
        if stale:
            self._conn.commit()
        return len(stale)

    def units(self) -> list[tuple[KnowledgeUnit, str]]:
        rows = self._conn.execute("SELECT payload, content_hash FROM units").fetchall()
        return [
            (KnowledgeUnit.model_validate(json.loads(payload)), content_hash)
            for payload, content_hash in rows
        ]

    def pending_units(
        self, index_id: str, courses: list[str] | None = None
    ) -> list[tuple[KnowledgeUnit, str]]:
        rows = self._conn.execute(
            """
            SELECT u.payload, u.content_hash
            FROM units u
            LEFT JOIN vectors v
              ON v.unit_id = u.unit_id AND v.index_id = ?
            WHERE v.unit_id IS NULL OR v.content_hash != u.content_hash
            """,
            (index_id,),
        ).fetchall()
        found = [
            (KnowledgeUnit.model_validate(json.loads(payload)), content_hash)
            for payload, content_hash in rows
        ]
        if courses:
            wanted = set(courses)
            found = [item for item in found if item[0].course_code in wanted]
        return found

    def update_unit(self, unit: KnowledgeUnit) -> None:
        self._conn.execute(
            "UPDATE units SET content_hash = ?, payload = ? WHERE unit_id = ?",
            (_content_hash(unit), json.dumps(unit.model_dump(), ensure_ascii=False), unit.unit_id),
        )
        self._conn.commit()

    def vectors_for(
        self, index_id: str, courses: list[str] | None = None
    ) -> list[tuple[KnowledgeUnit, list[float]]]:
        rows = self._conn.execute(
            """
            SELECT u.payload, v.vector
            FROM vectors v
            JOIN units u ON u.unit_id = v.unit_id
            WHERE v.index_id = ? AND v.content_hash = u.content_hash
            """,
            (index_id,),
        ).fetchall()
        found = [
            (KnowledgeUnit.model_validate(json.loads(payload)), unpack_vector(blob))
            for payload, blob in rows
        ]
        if courses:
            wanted = set(courses)
            found = [item for item in found if item[0].course_code in wanted]
        return found

    def save_vectors(self, index_id: str, items: list[tuple[str, str, list[float]]]) -> None:
        now = time.time()
        self._conn.executemany(
            """
            INSERT OR REPLACE INTO vectors
            (index_id, unit_id, content_hash, dim, vector, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (index_id, unit_id, content_hash, len(vector), pack_vector(vector), now)
                for unit_id, content_hash, vector in items
            ],
        )
        self._conn.commit()

    def clear_vectors(self, index_id: str) -> None:
        self._conn.execute("DELETE FROM vectors WHERE index_id = ?", (index_id,))
        self._conn.commit()

    def set_meta(self, key: str, value: str) -> None:
        self._conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
        self._conn.commit()

    def counts(self, index_id: str | None = None, supports_images: bool = False) -> dict[str, int]:
        files = self._conn.execute("SELECT status, COUNT(*) FROM files GROUP BY status").fetchall()
        by_status = {status: count for status, count in files}
        units = self._conn.execute("SELECT COUNT(*) FROM units").fetchone()[0]
        with_text = self._conn.execute(
            "SELECT COUNT(*) FROM units WHERE json_extract(payload, '$.text') != ''"
        ).fetchone()[0]
        if supports_images:
            embeddable = self._conn.execute(
                """
                SELECT COUNT(*) FROM units
                WHERE json_extract(payload, '$.text') != ''
                   OR (
                        json_extract(payload, '$.image_path') IS NOT NULL
                        AND json_extract(payload, '$.image_path') != ''
                   )
                """
            ).fetchone()[0]
        else:
            embeddable = with_text
        images = self._conn.execute(
            "SELECT COUNT(*) FROM units WHERE json_extract(payload, '$.modality') = 'image' "
            "AND json_extract(payload, '$.text') = ''"
        ).fetchone()[0]
        low_text = 0
        for (raw,) in self._conn.execute("SELECT low_text_pages FROM files"):
            low_text += len(json.loads(raw))
        embedded = 0
        if index_id:
            embedded = self._conn.execute(
                """
                SELECT COUNT(*) FROM vectors v
                JOIN units u ON u.unit_id = v.unit_id
                WHERE v.index_id = ? AND v.content_hash = u.content_hash
                """,
                (index_id,),
            ).fetchone()[0]
        return {
            "files_done": by_status.get("done", 0),
            "files_error": by_status.get("error", 0),
            "files_total": sum(by_status.values()),
            "units": units,
            "units_with_text": with_text,
            "embeddable": embeddable,
            "image_units": images,
            "low_text_pages": low_text,
            "embedded": embedded,
        }

    def errors(self) -> list[tuple[str, str]]:
        return self._conn.execute(
            "SELECT path, error FROM files WHERE status = 'error' ORDER BY path"
        ).fetchall()


def _content_hash(unit: KnowledgeUnit) -> str:
    import hashlib

    payload = f"{unit.text}\n{unit.image_path or ''}".encode()
    return hashlib.sha256(payload).hexdigest()
