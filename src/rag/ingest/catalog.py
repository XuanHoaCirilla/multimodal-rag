"""Walk the course folders and decide which files the ingest pipeline should read."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from rag.core.config import PROJECT_ROOT

DATA_ROOT = PROJECT_ROOT / "data" / "rag-uit-cntt"
SKIP_NAMES = {".DS_Store"}
TEXT_SUFFIXES = {".pdf", ".docx", ".pptx", ".md"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".heic"}


@dataclass(frozen=True)
class SourceFile:
    path: Path
    course_code: str
    lesson: str | None
    kind: str  # pdf, office, markdown, vtt, video, image
    relative: str

    @property
    def source_path(self) -> str:
        return self.relative


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _lesson(course_dir: Path, path: Path) -> str | None:
    parts = path.relative_to(course_dir).parts
    if len(parts) >= 2 and parts[0] in {"pdf", "pptx", "docx", "video", "image", "khac"}:
        return parts[1] if len(parts) > 2 or path.suffix.lower() != ".md" else parts[1]
    return parts[0] if len(parts) > 1 else None


def classify(path: Path) -> str | None:
    name = path.name
    suffix = path.suffix.lower()
    if name in SKIP_NAMES or name.startswith("."):
        return None
    if name.endswith(".vi.vtt"):
        return "vtt"
    if suffix == ".mp4":
        return "video"
    if suffix == ".pdf":
        return "pdf"
    if suffix in {".docx", ".pptx"}:
        return "office"
    if suffix == ".md" and "_index" not in path.parts:
        return "markdown"
    if suffix in IMAGE_SUFFIXES:
        return "image"
    return None


def _wanted(course: str | list[str] | None, code: str, folder: str) -> bool:
    if not course:
        return True
    wanted = {course} if isinstance(course, str) else set(course)
    return code in wanted or folder in wanted


def iter_sources(
    data_root: Path | None = None, course: str | list[str] | None = None
) -> list[SourceFile]:
    root = data_root or DATA_ROOT
    found: list[SourceFile] = []
    for course_dir in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "_index"):
        code = course_dir.name.split("--", 1)[0]
        if not _wanted(course, code, course_dir.name):
            continue
        for path in sorted(course_dir.rglob("*")):
            if not path.is_file():
                continue
            kind = classify(path)
            if kind is None:
                continue
            found.append(
                SourceFile(
                    path=path,
                    course_code=code,
                    lesson=_lesson(course_dir, path),
                    kind=kind,
                    relative=str(path.relative_to(root.parent)),
                )
            )
    return found


def videos_missing_captions(sources: list[SourceFile]) -> list[SourceFile]:
    captions = {
        (item.path.parent, item.path.name[: -len(".vi.vtt")])
        for item in sources
        if item.kind == "vtt"
    }
    missing = []
    for item in sources:
        if item.kind == "video" and (item.path.parent, item.path.stem) not in captions:
            missing.append(item)
    return missing
