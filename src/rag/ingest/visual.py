"""Render PDF pages and extract MP4 keyframes, with a checkpoint per source file."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pymupdf

from rag.core.config import PROJECT_ROOT
from rag.core.schema import KnowledgeUnit
from rag.index.store import IndexStore
from rag.ingest.catalog import DATA_ROOT, SourceFile, file_sha256, iter_sources
from rag.ingest.extract import unit_id
from rag.ingest.vtt import parse_vtt

Progress = Callable[[str], None]
FRAME_EVERY_S = 4.0
HASH_DISTANCE = 6


def dhash(path: Path) -> int:
    document = pymupdf.open(path)
    try:
        page = document[0]
        pix = page.get_pixmap(
            matrix=pymupdf.Matrix(9 / page.rect.width, 8 / page.rect.height),
            colorspace=pymupdf.csGRAY,
        )
        samples = pix.samples
        bits = 0
        for row in range(8):
            for col in range(8):
                left = samples[row * 9 + col]
                right = samples[row * 9 + col + 1]
                bits = (bits << 1) | int(left > right)
        return bits
    finally:
        document.close()


def hamming(left: int, right: int) -> int:
    return (left ^ right).bit_count()


def ingest_visual(
    store: IndexStore,
    *,
    course: str | list[str] | None = None,
    force: bool = False,
    progress: Progress | None = None,
) -> dict[str, int]:
    log = progress or (lambda _message: None)
    sources = [
        source
        for source in iter_sources(DATA_ROOT, course)
        if source.kind in {"pdf", "office", "video"}
    ]
    log(f"Visual ingest: {len(sources)} PDF/video")
    done = skipped = failed = 0
    for index, source in enumerate(sources, start=1):
        key = f"{source.relative}#visual"
        digest = file_sha256(source.path)
        if not force and store.file_done(key, digest):
            skipped += 1
            log(f"[{index}/{len(sources)}] bỏ qua {source.relative}")
            continue
        log(f"[{index}/{len(sources)}] đang xử lý {source.kind} {source.relative}")
        try:
            units = _pdf_pages(source) if source.kind != "video" else _keyframes(source, log)
            _merge_units(store, source.relative, units)
            store.mark_file(key, digest, f"{source.kind}-visual", "done", len(units))
            done += 1
            log(f"[{index}/{len(sources)}] xong {source.relative}: {len(units)} đơn vị thị giác")
        except Exception as exc:
            failed += 1
            store.mark_file(key, digest, f"{source.kind}-visual", "error", error=str(exc)[:500])
            log(f"[{index}/{len(sources)}] lỗi {source.relative}: {exc}")
    return {"processed": done, "skipped": skipped, "failed": failed}


def _merge_units(store: IndexStore, source_path: str, visual: list[KnowledgeUnit]) -> None:
    existing = [
        unit
        for unit, _ in store.units()
        if unit.source_path == source_path and unit.modality not in {"page_image", "keyframe"}
    ]
    store.replace_units(source_path, existing + visual)


def _pdf_pages(source: SourceFile) -> list[KnowledgeUnit]:
    pdf = source.path
    if source.kind == "office":
        from rag.ingest.extract import convert_office

        pdf = convert_office(source.path, file_sha256(source.path))
    out_dir = PROJECT_ROOT / "artifacts" / "pages" / _digest(source.relative)
    out_dir.mkdir(parents=True, exist_ok=True)
    units: list[KnowledgeUnit] = []
    with pymupdf.open(pdf) as document:
        for number, page in enumerate(document, start=1):
            image = out_dir / f"p{number:04d}.jpg"
            if not image.exists():
                page.get_pixmap(dpi=110).save(image)
            text = " ".join((page.get_text("text") or "").split())
            units.append(
                KnowledgeUnit(
                    unit_id=unit_id(source.course_code, source.relative, "page_image", number),
                    course_code=source.course_code,
                    lesson=source.lesson,
                    source_path=source.relative,
                    doc_kind="slide" if page.rect.width > page.rect.height * 1.05 else "document",
                    modality="page_image",
                    page=number,
                    text=text,
                    image_path=_relative(image),
                )
            )
    return units


def _keyframes(source: SourceFile, log: Progress) -> list[KnowledgeUnit]:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("Không tìm thấy ffmpeg")
    raw_dir = PROJECT_ROOT / "artifacts" / "frames" / _digest(source.relative) / "raw"
    keep_dir = raw_dir.parent / "keep"
    raw_dir.mkdir(parents=True, exist_ok=True)
    keep_dir.mkdir(parents=True, exist_ok=True)
    if not any(raw_dir.glob("*.jpg")):
        log(f"  ffmpeg lấy 1 khung mỗi {FRAME_EVERY_S:.0f}s: {source.path.name}")
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(source.path),
                "-vf",
                f"fps=1/{FRAME_EVERY_S:.0f}",
                "-q:v",
                "5",
                str(raw_dir / "f-%05d.jpg"),
            ],
            check=True,
            capture_output=True,
        )
    frames = sorted(raw_dir.glob("*.jpg"))
    log(f"  {len(frames)} khung, đang loại khung gần trùng")
    captions = _captions_for(source)
    kept: list[KnowledgeUnit] = []
    previous: int | None = None
    for index, frame in enumerate(frames):
        digest = dhash(frame)
        if previous is not None and hamming(previous, digest) <= HASH_DISTANCE:
            continue
        previous = digest
        timestamp = index * FRAME_EVERY_S
        target = keep_dir / frame.name
        if not target.exists():
            shutil.copy2(frame, target)
        kept.append(
            KnowledgeUnit(
                unit_id=unit_id(
                    source.course_code, source.relative, "keyframe", round(timestamp, 2)
                ),
                course_code=source.course_code,
                lesson=source.lesson,
                source_path=source.relative,
                doc_kind="video",
                modality="keyframe",
                t_start=timestamp,
                t_end=timestamp + FRAME_EVERY_S,
                text=_transcript_at(captions, timestamp),
                image_path=_relative(target),
                video_url=None,
            )
        )
    shutil.rmtree(raw_dir, ignore_errors=True)
    log(f"  giữ {len(kept)}/{len(frames)} khung sau pHash")
    return kept


def _captions_for(source: SourceFile) -> list[tuple[float, float, str]]:
    vtt = source.path.with_suffix(".vi.vtt")
    if not vtt.exists():
        vtt = source.path.parent / f"{source.path.stem}.vi.vtt"
    if not vtt.exists():
        return []
    parsed = parse_vtt(vtt.read_text(encoding="utf-8"))
    return [(item.start, item.end, item.text) for item in parsed]


def _transcript_at(captions: list[tuple[float, float, str]], timestamp: float) -> str:
    window = [
        text
        for start, end, text in captions
        if end >= timestamp and start <= timestamp + FRAME_EVERY_S
    ]
    return " ".join(window).strip()


def _digest(value: str) -> str:
    return hashlib.sha1(value.encode()).hexdigest()[:16]


def _relative(path: Path) -> str:
    return str(path.relative_to(PROJECT_ROOT))
