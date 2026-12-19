"""Turn one source file into knowledge units. Failures stay on that file."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from rag.core.config import PROJECT_ROOT
from rag.core.schema import DocKind, KnowledgeUnit, Modality
from rag.ingest.catalog import SourceFile
from rag.ingest.chunk import chunk_text
from rag.ingest.vtt import parse_vtt, window_captions, windows_from_segments

ARTIFACTS = PROJECT_ROOT / "artifacts"
LOW_TEXT_CHARS = 40


def unit_id(*parts: object) -> str:
    payload = "|".join(str(part) for part in parts)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _doc_kind(source: SourceFile, *, slide: bool = False) -> DocKind:
    if source.kind == "vtt" or source.kind == "video":
        return "video"
    if source.kind == "image":
        return "image"
    if source.kind == "markdown":
        return "handbook"
    if slide or source.path.suffix.lower() == ".pptx" or "/pptx/" in source.relative:
        return "slide"
    return "document"


def _lang(text: str) -> str:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return "vi"
    marks = "ăâêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵđ"
    viet = sum(ch.lower() in marks for ch in letters)
    return "vi" if viet / len(letters) >= 0.02 else "en"


def _units_from_pages(
    source: SourceFile, pages: list[tuple[int, str, bool]]
) -> tuple[list[KnowledgeUnit], list[int]]:
    units: list[KnowledgeUnit] = []
    low_text: list[int] = []
    for page_no, text, slide in pages:
        cleaned = " ".join(text.split())
        if len(cleaned) < LOW_TEXT_CHARS:
            low_text.append(page_no)
            continue
        for index, chunk in enumerate(chunk_text(cleaned)):
            units.append(
                KnowledgeUnit(
                    unit_id=unit_id(source.course_code, source.relative, page_no, "text", index),
                    course_code=source.course_code,
                    lesson=source.lesson,
                    source_path=source.relative,
                    doc_kind=_doc_kind(source, slide=slide),
                    modality="text",
                    page=page_no,
                    lang=_lang(chunk),  # type: ignore[arg-type]
                    text=chunk,
                )
            )
    return units, low_text


def extract_pdf(path: Path) -> list[tuple[int, str, bool]]:
    import pymupdf

    pages: list[tuple[int, str, bool]] = []
    with pymupdf.open(path) as document:
        for index, page in enumerate(document, start=1):
            rect = page.rect
            slide = rect.width > rect.height * 1.05
            pages.append((index, page.get_text("text") or "", slide))
    return pages


def convert_office(path: Path, digest: str) -> Path:
    """Convert DOCX/PPTX to PDF once; the PDF is reused on later runs."""
    out_dir = ARTIFACTS / "converted"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{digest}.pdf"
    if target.exists() and target.stat().st_size > 0:
        return target
    soffice = shutil.which("soffice")
    if soffice is None:
        raise RuntimeError("Không tìm thấy soffice để chuyển DOCX/PPTX")
    with tempfile.TemporaryDirectory(prefix="rag-office-") as tmp:
        profile = Path(tmp) / "profile"
        work = Path(tmp) / "out"
        work.mkdir()
        command = [
            soffice,
            "--headless",
            "--norestore",
            f"-env:UserInstallation=file://{profile}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(work),
            str(path),
        ]
        subprocess.run(command, check=True, capture_output=True, timeout=180)
        produced = list(work.glob("*.pdf"))
        if not produced:
            raise RuntimeError(f"soffice không tạo được PDF cho {path.name}")
        produced[0].replace(target)
    return target


def extract_markdown(source: SourceFile) -> list[KnowledgeUnit]:
    text = source.path.read_text(encoding="utf-8", errors="replace")
    units = []
    for index, chunk in enumerate(chunk_text(text)):
        units.append(
            KnowledgeUnit(
                unit_id=unit_id(source.course_code, source.relative, "md", index),
                course_code=source.course_code,
                lesson=source.lesson,
                source_path=source.relative,
                doc_kind="handbook",
                modality="text",
                lang=_lang(chunk),  # type: ignore[arg-type]
                text=chunk,
            )
        )
    return units


def _video_url(source: SourceFile) -> str | None:
    sidecar = source.path.with_suffix(".json")
    if source.kind == "vtt":
        sidecar = source.path.parent / f"{source.path.name[: -len('.vi.vtt')]}.json"
    if not sidecar.exists():
        return None
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    url = data.get("webpage_url") or data.get("original_url")
    return str(url) if url else None


def extract_vtt(source: SourceFile) -> list[KnowledgeUnit]:
    captions = parse_vtt(source.path.read_text(encoding="utf-8", errors="replace"))
    return _transcript_units(source, window_captions(captions), "vtt")


def extract_asr_windows(
    source: SourceFile, segments: list[tuple[float, float, str]]
) -> list[KnowledgeUnit]:
    return _transcript_units(source, windows_from_segments(segments), "asr")


def _transcript_units(source: SourceFile, windows, origin: str) -> list[KnowledgeUnit]:
    url = _video_url(source)
    units = []
    for index, window in enumerate(windows):
        units.append(
            KnowledgeUnit(
                unit_id=unit_id(
                    source.course_code, source.relative, origin, index, round(window.start, 2)
                ),
                course_code=source.course_code,
                lesson=source.lesson,
                source_path=source.relative,
                doc_kind="video",
                modality="transcript",
                t_start=window.start,
                t_end=window.end,
                lang=_lang(window.text),  # type: ignore[arg-type]
                text=window.text,
                video_url=url,
            )
        )
    return units


def extract_image(source: SourceFile) -> list[KnowledgeUnit]:
    modality: Modality = "image"
    return [
        KnowledgeUnit(
            unit_id=unit_id(source.course_code, source.relative, "image"),
            course_code=source.course_code,
            lesson=source.lesson,
            source_path=source.relative,
            doc_kind="image",
            modality=modality,
            text="",
            image_path=source.relative,
        )
    ]


def extract_audio(video: Path, digest: str) -> Path:
    audio = ARTIFACTS / "asr" / f"{digest}.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    if audio.exists() and audio.stat().st_size > 0:
        return audio
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("Không tìm thấy ffmpeg để tách audio")
    subprocess.run(
        [ffmpeg, "-y", "-i", str(video), "-ac", "1", "-ar", "16000", str(audio)],
        check=True,
        capture_output=True,
    )
    return audio
