"""Merge another machine's course index and visual artifacts into the local index."""

from __future__ import annotations

import json
import shutil
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from rag.core.config import PROJECT_ROOT
from rag.core.schema import KnowledgeUnit
from rag.index.store import DEFAULT_DB, IndexStore

Progress = Callable[[str], None]


def resolve_incoming(path: Path) -> tuple[Path, Path]:
    """Return the incoming sqlite path and the artifacts directory that holds it."""
    incoming = path.expanduser().resolve()
    if incoming.is_dir():
        db = incoming / "index.sqlite"
        artifacts = incoming
    elif incoming.name == "index.sqlite":
        db = incoming
        artifacts = incoming.parent
    else:
        raise FileNotFoundError(f"Cần thư mục artifacts hoặc file index.sqlite: {path}")
    if not db.is_file():
        raise FileNotFoundError(f"Không thấy {db}")
    return db, artifacts


def course_of_path(path: str) -> str | None:
    clean = path.split("#", 1)[0]
    for part in Path(clean).parts:
        if "--" in part:
            return part.split("--", 1)[0]
    return None


def merge_index(
    incoming: Path,
    *,
    index_id: str,
    courses: list[str] | None = None,
    local_db: Path | None = None,
    local_root: Path | None = None,
    backup: bool = True,
    dry_run: bool = False,
    progress: Progress | None = None,
) -> dict[str, int]:
    log = progress or (lambda _message: None)
    incoming_db, incoming_artifacts = resolve_incoming(incoming)
    target_db = Path(local_db or DEFAULT_DB)
    root = Path(local_root or PROJECT_ROOT)
    if incoming_db.resolve() == target_db.resolve():
        raise ValueError("Không gom chỉ mục vào chính nó")

    store = IndexStore(target_db)
    store.close()

    source = sqlite3.connect(incoming_db)
    target = sqlite3.connect(target_db)
    try:
        source.row_factory = sqlite3.Row
        selected = _selected_courses(source, courses)
        _check_index_id(source, target, index_id)
        files = [
            row
            for row in source.execute("SELECT * FROM files")
            if course_of_path(row["path"]) in selected
        ]
        units = []
        for row in source.execute("SELECT unit_id, source_path, content_hash, payload FROM units"):
            unit = KnowledgeUnit.model_validate(json.loads(row["payload"]))
            if unit.course_code in selected:
                units.append(row)
        unit_ids = {row["unit_id"] for row in units}
        vectors = [
            row
            for row in source.execute(
                "SELECT index_id, unit_id, content_hash, dim, vector, updated_at FROM vectors"
            )
            if row["unit_id"] in unit_ids
        ]
        foreign = [row["index_id"] for row in vectors if row["index_id"] != index_id]
        if foreign:
            raise ValueError(
                f"Chỉ mục gửi sang dùng index_id {foreign[0]}, khác index_id đang chọn {index_id}"
            )
        missing_vectors = [
            row["unit_id"]
            for row in units
            if json.loads(row["payload"]).get("text", "").strip()
            and row["unit_id"] not in {item["unit_id"] for item in vectors}
        ]
        artifact_files = _artifact_files(units, incoming_artifacts, unit_ids)
        _check_artifact_conflicts(artifact_files, incoming_artifacts, root)

        summary = {
            "courses": len(selected),
            "files": len(files),
            "units": len(units),
            "vectors": len(vectors),
            "artifacts": len(artifact_files),
            "missing_vectors": len(missing_vectors),
        }
        log(
            "Gom "
            + ", ".join(sorted(selected))
            + f": {summary['files']} file, {summary['units']} đơn vị, "
            + f"{summary['vectors']} vector, {summary['artifacts']} file ảnh/caption"
        )
        if missing_vectors:
            log(f"Cảnh báo: {len(missing_vectors)} đơn vị có chữ nhưng chưa có vector")
        if dry_run:
            log("Dry run: chưa ghi vào chỉ mục máy này")
            return summary

        if backup and target_db.exists():
            backup_path = _backup(target_db)
            log(f"Đã sao lưu chỉ mục hiện tại vào {backup_path}")

        _replace_courses(target, selected, files, units, vectors)
        meta = source.execute(
            "SELECT value FROM meta WHERE key = ?", (f"index:{index_id}",)
        ).fetchone()
        if meta:
            target.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (f"index:{index_id}", meta[0]),
            )
            target.commit()
        copied = _copy_artifacts(artifact_files, incoming_artifacts, root)
        summary["artifacts_copied"] = copied
        log(f"Đã chép {copied} file ảnh, caption hoặc ASR")
        return summary
    finally:
        source.close()
        target.close()


def _selected_courses(source: sqlite3.Connection, courses: list[str] | None) -> set[str]:
    present = {
        KnowledgeUnit.model_validate(json.loads(payload)).course_code
        for (payload,) in source.execute("SELECT payload FROM units")
    }
    if not courses:
        if not present:
            raise ValueError("Chỉ mục gửi sang không có đơn vị nào")
        return present
    wanted = set(courses)
    missing = sorted(wanted - present)
    if missing:
        raise ValueError("Chỉ mục gửi sang không có môn: " + ", ".join(missing))
    return wanted


def _check_index_id(source: sqlite3.Connection, target: sqlite3.Connection, index_id: str) -> None:
    for label, conn in (("gửi sang", source), ("máy này", target)):
        ids = {row[0] for row in conn.execute("SELECT DISTINCT index_id FROM vectors")}
        unexpected = sorted(ids - {index_id})
        if unexpected:
            raise ValueError(
                f"Chỉ mục {label} có index_id {', '.join(unexpected)}, "
                f"khác index_id đang chọn {index_id}"
            )


def _artifact_files(
    units: list[sqlite3.Row], incoming_artifacts: Path, unit_ids: set[str]
) -> list[str]:
    found: list[str] = []
    for row in units:
        image_path = json.loads(row["payload"]).get("image_path")
        if isinstance(image_path, str) and image_path.startswith("artifacts/"):
            found.append(image_path)
    captions = incoming_artifacts / "captions"
    if captions.is_dir():
        for unit_id in sorted(unit_ids):
            mark = captions / f"{unit_id}.done"
            if mark.is_file():
                found.append(f"artifacts/captions/{unit_id}.done")
    asr = incoming_artifacts / "asr"
    if asr.is_dir():
        for path in sorted(asr.glob("*.json")):
            found.append(f"artifacts/asr/{path.name}")
    return list(dict.fromkeys(found))


def _check_artifact_conflicts(
    relative_paths: list[str], incoming_artifacts: Path, root: Path
) -> None:
    for relative in relative_paths:
        source = _incoming_file(relative, incoming_artifacts)
        if not source.is_file():
            raise FileNotFoundError(f"Thiếu file đi kèm: {source}")
        destination = root / relative
        if destination.exists() and destination.read_bytes() != source.read_bytes():
            raise ValueError(f"File đã có trên máy này nhưng nội dung khác: {relative}")


def _incoming_file(relative: str, incoming_artifacts: Path) -> Path:
    prefix = "artifacts/"
    if not relative.startswith(prefix):
        raise ValueError(f"Đường dẫn ảnh không nằm trong artifacts: {relative}")
    return incoming_artifacts / relative[len(prefix) :]


def _copy_artifacts(relative_paths: list[str], incoming_artifacts: Path, root: Path) -> int:
    copied = 0
    for relative in relative_paths:
        source = _incoming_file(relative, incoming_artifacts)
        destination = root / relative
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied += 1
    return copied


def _replace_courses(
    target: sqlite3.Connection,
    courses: set[str],
    files: list[sqlite3.Row],
    units: list[sqlite3.Row],
    vectors: list[sqlite3.Row],
) -> None:
    local_unit_ids = [
        unit_id
        for unit_id, payload in target.execute("SELECT unit_id, payload FROM units")
        if KnowledgeUnit.model_validate(json.loads(payload)).course_code in courses
    ]
    local_paths = [
        path
        for (path,) in target.execute("SELECT path FROM files")
        if course_of_path(path) in courses
    ]
    target.execute("BEGIN")
    try:
        if local_unit_ids:
            target.executemany(
                "DELETE FROM vectors WHERE unit_id = ?",
                [(unit_id,) for unit_id in local_unit_ids],
            )
            target.executemany(
                "DELETE FROM units WHERE unit_id = ?",
                [(unit_id,) for unit_id in local_unit_ids],
            )
        if local_paths:
            target.executemany(
                "DELETE FROM files WHERE path = ?",
                [(path,) for path in local_paths],
            )
        target.executemany(
            """
            INSERT INTO files
            (path, sha256, kind, status, unit_count, low_text_pages, error, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["path"],
                    row["sha256"],
                    row["kind"],
                    row["status"],
                    row["unit_count"],
                    row["low_text_pages"],
                    row["error"],
                    row["updated_at"],
                )
                for row in files
            ],
        )
        target.executemany(
            "INSERT INTO units (unit_id, source_path, content_hash, payload) VALUES (?, ?, ?, ?)",
            [
                (row["unit_id"], row["source_path"], row["content_hash"], row["payload"])
                for row in units
            ],
        )
        target.executemany(
            """
            INSERT INTO vectors
            (index_id, unit_id, content_hash, dim, vector, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["index_id"],
                    row["unit_id"],
                    row["content_hash"],
                    row["dim"],
                    row["vector"],
                    row["updated_at"],
                )
                for row in vectors
            ],
        )
        target.commit()
    except Exception:
        target.rollback()
        raise


def _backup(db: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_path = db.parent / "backups" / f"index-{stamp}.sqlite"
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(db)
    destination = sqlite3.connect(backup_path)
    try:
        source.backup(destination)
    finally:
        source.close()
        destination.close()
    return backup_path
