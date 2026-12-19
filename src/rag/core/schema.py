"""Knowledge unit: the single record type every source is normalized into."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

DocKind = Literal["document", "slide", "video", "image", "handbook"]
Modality = Literal["text", "table", "page_image", "transcript", "keyframe", "image"]


class KnowledgeUnit(BaseModel):
    unit_id: str
    course_code: str
    lesson: str | None = None
    source_path: str  # relative to data/
    doc_kind: DocKind
    modality: Modality
    page: int | None = None  # PDF page or slide number
    t_start: float | None = None
    t_end: float | None = None
    lang: Literal["vi", "en"] = "vi"
    text: str = ""  # chunk text, transcript window, or OCR + caption
    image_path: str | None = None
    video_url: str | None = None
