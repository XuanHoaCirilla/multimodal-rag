import json
import sqlite3
from pathlib import Path

from rag.core.schema import KnowledgeUnit
from rag.index.merge import merge_index
from rag.index.store import IndexStore, pack_vector


def _unit(course: str, unit_id: str, text: str, image_path: str | None = None) -> KnowledgeUnit:
    return KnowledgeUnit(
        unit_id=unit_id,
        course_code=course,
        source_path=f"rag-uit-cntt/{course}--demo/khac/bai.md",
        doc_kind="document",
        modality="keyframe" if image_path else "text",
        text=text,
        image_path=image_path,
    )


def _write_course(
    db: Path,
    course: str,
    unit: KnowledgeUnit,
    index_id: str,
    vector: list[float],
) -> None:
    store = IndexStore(db)
    store.mark_file(unit.source_path, "abc", "markdown", "done", 1)
    store.replace_units(unit.source_path, [unit])
    store.save_vectors(index_id, [(unit.unit_id, _hash(db, unit.unit_id), vector)])
    store.close()


def _hash(db: Path, unit_id: str) -> str:
    conn = sqlite3.connect(db)
    try:
        row = conn.execute(
            "SELECT content_hash FROM units WHERE unit_id = ?", (unit_id,)
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    return row[0]


def test_merge_replaces_selected_course_and_copies_artifacts(tmp_path: Path):
    local_root = tmp_path / "local"
    incoming_root = tmp_path / "incoming"
    local_db = local_root / "artifacts" / "index.sqlite"
    incoming_db = incoming_root / "artifacts" / "index.sqlite"
    index_id = "abc123"

    kept = _unit("IT002", "keep-1", "ngăn xếp")
    stale = _unit("IT007", "old-7", "hệ điều hành cũ")
    fresh = _unit(
        "IT007",
        "new-7",
        "tiến trình",
        image_path="artifacts/frames/demo/keep/0001.jpg",
    )
    _write_course(local_db, "IT002", kept, index_id, [0.1, 0.2])
    _write_course(local_db, "IT007", stale, index_id, [0.3, 0.4])
    _write_course(incoming_db, "IT007", fresh, index_id, [0.5, 0.6])

    frame = incoming_root / "artifacts" / "frames" / "demo" / "keep" / "0001.jpg"
    frame.parent.mkdir(parents=True)
    frame.write_bytes(b"frame")
    caption = incoming_root / "artifacts" / "captions" / "new-7.done"
    caption.parent.mkdir(parents=True)
    caption.write_text("ok", encoding="utf-8")

    summary = merge_index(
        incoming_root / "artifacts",
        index_id=index_id,
        courses=["IT007"],
        local_db=local_db,
        local_root=local_root,
        backup=True,
    )

    store = IndexStore(local_db)
    units = {unit.unit_id: unit for unit, _ in store.units()}
    store.close()
    assert summary["units"] == 1
    assert "keep-1" in units
    assert "new-7" in units
    assert "old-7" not in units
    assert (local_root / "artifacts" / "frames" / "demo" / "keep" / "0001.jpg").read_bytes() == (
        b"frame"
    )
    assert (local_root / "artifacts" / "captions" / "new-7.done").read_text(
        encoding="utf-8"
    ) == "ok"
    assert list((local_root / "artifacts" / "backups").glob("index-*.sqlite"))

    conn = sqlite3.connect(local_db)
    try:
        row = conn.execute("SELECT vector FROM vectors WHERE unit_id = ?", ("new-7",)).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row[0] == pack_vector([0.5, 0.6])


def test_merge_rejects_different_index_id(tmp_path: Path):
    local_db = tmp_path / "local" / "index.sqlite"
    incoming = tmp_path / "incoming"
    incoming_db = incoming / "index.sqlite"
    _write_course(local_db, "IT002", _unit("IT002", "keep-1", "a"), "local-id", [0.1])
    _write_course(incoming_db, "IT007", _unit("IT007", "new-7", "b"), "other-id", [0.2])

    try:
        merge_index(
            incoming,
            index_id="local-id",
            local_db=local_db,
            local_root=tmp_path / "local",
            backup=False,
        )
    except ValueError as exc:
        assert "index_id" in str(exc)
    else:
        raise AssertionError("merge phải từ chối index_id khác")

    conn = sqlite3.connect(local_db)
    try:
        payload = conn.execute("SELECT payload FROM units WHERE unit_id = 'keep-1'").fetchone()
    finally:
        conn.close()
    assert payload is not None
    assert json.loads(payload[0])["course_code"] == "IT002"
