"""Resumable ingest: each source file is checkpointed as soon as its units are stored."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from rag.core.schema import KnowledgeUnit
from rag.index.store import IndexStore
from rag.ingest.catalog import DATA_ROOT, file_sha256, iter_sources, videos_missing_captions
from rag.ingest.extract import (
    ARTIFACTS,
    _units_from_pages,
    convert_office,
    extract_asr_windows,
    extract_audio,
    extract_image,
    extract_markdown,
    extract_pdf,
    extract_vtt,
)
from rag.models.base import run_sync
from rag.models.hub import ModelHub

Progress = Callable[[str], None]


def ingest(
    store: IndexStore,
    *,
    data_root: Path | None = None,
    course: str | list[str] | None = None,
    force: bool = False,
    asr: bool = True,
    models: str | Path | None = None,
    progress: Progress | None = None,
) -> dict[str, int]:
    root = data_root or DATA_ROOT
    sources = [source for source in iter_sources(root, course) if source.kind != "video"]
    missing = videos_missing_captions(iter_sources(root, course)) if asr else []
    log = progress or (lambda _message: None)
    done = skipped = failed = 0
    total = len(sources) + len(missing)
    seen = 0
    label = ",".join(course) if isinstance(course, list) else (course or "tất cả môn")
    log(f"Ingest {label}: {len(sources)} file, {len(missing)} video thiếu phụ đề")

    for source in sources:
        seen += 1
        digest = file_sha256(source.path)
        if not force and store.file_done(source.relative, digest):
            skipped += 1
            log(f"[{seen}/{total}] bỏ qua {source.relative}")
            continue
        log(f"[{seen}/{total}] đang đọc {source.relative}")
        try:
            units, low_text = _extract(source, digest)
            store.replace_units(source.relative, units)
            store.mark_file(source.relative, digest, source.kind, "done", len(units), low_text)
            done += 1
            log(f"[{seen}/{total}] xong {source.relative}: {len(units)} đơn vị")
        except Exception as exc:  # keep going; the file stays retryable
            failed += 1
            store.mark_file(source.relative, digest, source.kind, "error", error=str(exc)[:500])
            log(f"[{seen}/{total}] lỗi {source.relative}: {exc}")

    for source in missing:
        seen += 1
        digest = file_sha256(source.path)
        key = source.relative
        if not force and store.file_done(key, digest):
            skipped += 1
            log(f"[{seen}/{total}] bỏ qua ASR {key}")
            continue
        log(f"[{seen}/{total}] đang nhận dạng giọng nói {key} (bước này lâu, sẽ báo khi xong)")
        try:
            units = _transcribe_video(source, digest, models)
            store.replace_units(key, units)
            store.mark_file(key, digest, "asr", "done", len(units))
            done += 1
            log(f"[{seen}/{total}] ASR xong {key}: {len(units)} đơn vị")
        except Exception as exc:
            failed += 1
            store.mark_file(key, digest, "asr", "error", error=str(exc)[:500])
            log(f"[{seen}/{total}] lỗi ASR {key}: {exc}")

    live = {source.relative for source in sources if source.kind != "video"}
    live.update(source.relative for source in videos_missing_captions(sources))
    if course is None:
        store.drop_missing_sources(live)
    store.set_meta("ingest_root", str(root))
    return {"processed": done, "skipped": skipped, "failed": failed}


def _extract(source, digest: str) -> tuple[list[KnowledgeUnit], list[int]]:
    if source.kind == "pdf":
        return _units_from_pages(source, extract_pdf(source.path))
    if source.kind == "office":
        pdf = convert_office(source.path, digest)
        return _units_from_pages(source, extract_pdf(pdf))
    if source.kind == "markdown":
        return extract_markdown(source), []
    if source.kind == "vtt":
        return extract_vtt(source), []
    if source.kind == "image":
        return extract_image(source), []
    raise ValueError(f"Không xử lý được loại file {source.kind}")


def _transcribe_video(source, digest: str, models: str | Path | None) -> list[KnowledgeUnit]:
    cache = ARTIFACTS / "asr" / f"{digest}.json"
    if cache.exists():
        segments = [tuple(item) for item in json.loads(cache.read_text(encoding="utf-8"))]
        return extract_asr_windows(source, segments)  # type: ignore[arg-type]
    audio = extract_audio(source.path, digest)
    hub = ModelHub.from_config(models)
    raw = run_sync(hub.transcriber().atranscribe(audio))
    segments = [(item.start, item.end, item.text) for item in raw]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(segments, ensure_ascii=False), encoding="utf-8")
    return extract_asr_windows(source, segments)
