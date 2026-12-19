"""Caption standalone images so a text embedder can index them.

One image is checkpointed at a time.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from rag.core.config import PROJECT_ROOT
from rag.index.store import IndexStore
from rag.models.base import ChatMessage, ImageInput
from rag.models.hub import ModelHub

PROMPT = "OCR chữ trên ảnh và mô tả ngắn bằng tiếng Việt. Không bịa nội dung không thấy."


async def caption_images(
    store: IndexStore,
    hub: ModelHub,
    *,
    courses: list[str] | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict[str, int]:
    log = progress or (lambda _message: None)
    pending = [
        unit
        for unit, _ in store.units()
        if _needs_caption(unit) and (not courses or unit.course_code in courses)
    ]
    log(f"Caption thị giác: {len(pending)} ảnh/trang/keyframe chưa có mô tả")
    done = failed = 0
    captioner = hub.chat("captioner")
    gate = asyncio.Semaphore(2)
    finished = 0

    async def one(unit) -> tuple[bool, str]:
        path = resolve_image(unit.image_path or "")
        async with gate:
            result = await captioner.agenerate(
                [ChatMessage("user", PROMPT, images=[ImageInput.from_path(path)])]
            )
        text = result.text.strip()
        if not text:
            raise RuntimeError("caption rỗng")
        return True, text

    for start in range(0, len(pending), 2):
        batch = pending[start : start + 2]
        results = await asyncio.gather(*(one(unit) for unit in batch), return_exceptions=True)
        for unit, result in zip(batch, results, strict=True):
            finished += 1
            if isinstance(result, Exception):
                failed += 1
                log(f"[{finished}/{len(pending)}] lỗi caption {unit.image_path}: {result}")
                continue
            text = result[1]
            merged = f"{unit.text}\n{text}".strip() if unit.modality == "keyframe" else text
            store.update_unit(unit.model_copy(update={"text": merged}))
            _mark_captioned(unit.unit_id)
            done += 1
            log(f"[{finished}/{len(pending)}] xong {unit.modality} {unit.image_path}: {text[:80]}")
    return {"captioned": done, "failed": failed, "pending": len(pending)}


def _needs_caption(unit) -> bool:
    if not unit.image_path or _captioned(unit.unit_id):
        return False
    if unit.modality == "image":
        return not unit.text.strip()
    if unit.modality == "keyframe":
        return True
    if unit.modality == "page_image":
        return len(unit.text.strip()) < 40
    return False


def resolve_image(image_path: str):
    direct = PROJECT_ROOT / image_path
    if direct.exists():
        return direct
    return PROJECT_ROOT / "data" / image_path


def _caption_mark(unit_id: str):
    folder = PROJECT_ROOT / "artifacts" / "captions"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{unit_id}.done"


def _captioned(unit_id: str) -> bool:
    return _caption_mark(unit_id).exists()


def _mark_captioned(unit_id: str) -> None:
    _caption_mark(unit_id).write_text("ok", encoding="utf-8")
