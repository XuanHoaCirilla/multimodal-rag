"""Embed knowledge units in batches and checkpoint every successful batch."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections.abc import Callable

from rag.core.config import ModelSpec
from rag.core.schema import KnowledgeUnit
from rag.index.store import IndexStore
from rag.models.base import EmbedInput, ImageInput
from rag.models.hub import ModelHub
from rag.providers._retry import is_retryable

Progress = Callable[[str], None]
RETRY_ATTEMPTS = 8


def index_id_for(spec: ModelSpec) -> str:
    payload = json.dumps(
        {"provider": spec.provider, "model": spec.model, "params": spec.params},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def embeddable(unit: KnowledgeUnit, supports_images: bool) -> bool:
    if unit.text.strip():
        return True
    return bool(supports_images and unit.image_path)


async def embed_pending(
    store: IndexStore,
    hub: ModelHub,
    *,
    force: bool = False,
    limit: int | None = None,
    courses: list[str] | None = None,
    progress: Progress | None = None,
) -> dict[str, int]:
    embedder = hub.embedder()
    spec = hub.spec("embedding")
    index_id = index_id_for(spec)
    supports_images = bool(getattr(embedder, "supports_images", False))
    log = progress or (lambda _message: None)
    if force:
        store.clear_vectors(index_id)

    pending = [
        (unit, content_hash)
        for unit, content_hash in store.pending_units(index_id, courses)
        if embeddable(unit, supports_images)
    ]
    if limit is not None:
        pending = pending[:limit]
    batch_size = int(spec.params.get("batch_size", 32))
    saved = 0
    started = time.monotonic()
    scope = ",".join(courses) if courses else "tất cả môn"
    log(f"Embedding {scope}: {len(pending)} đơn vị cần nhúng, model {spec.model}, lô {batch_size}")
    if not pending:
        log("Không còn đơn vị nào phải embedding.")
    store.set_meta(
        f"index:{index_id}",
        json.dumps(
            {"provider": spec.provider, "model": spec.model, "dim": embedder.dim},
            ensure_ascii=False,
        ),
    )

    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        inputs = [_to_input(unit) for unit, _ in batch]
        vectors = await _embed_with_retry(embedder, inputs)
        if len(vectors) != len(batch):
            raise RuntimeError("Số vector không khớp số đơn vị trong lô")
        store.save_vectors(
            index_id,
            [
                (unit.unit_id, content_hash, vector)
                for (unit, content_hash), vector in zip(batch, vectors, strict=True)
            ],
        )
        saved += len(batch)
        elapsed = max(time.monotonic() - started, 0.001)
        remain = elapsed * (len(pending) - saved) / saved
        pct = 100.0 * saved / len(pending)
        log(f"embed [{saved}/{len(pending)} {pct:.0f}%, còn khoảng {remain:.0f}s] index {index_id}")

    counts = store.counts(index_id, supports_images=supports_images)
    counts["saved_this_run"] = saved
    counts["pending_before"] = len(pending)
    counts["index_id"] = index_id  # type: ignore[assignment]
    return counts


async def _embed_with_retry(embedder, inputs: list[EmbedInput]) -> list[list[float]]:
    delay = 1.0
    last_error: Exception | None = None
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            return await embedder.aembed_documents(inputs)
        except Exception as exc:
            last_error = exc
            if attempt == RETRY_ATTEMPTS or not _worth_retry(exc):
                raise
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)
    raise last_error or RuntimeError("embedding thất bại")


def _worth_retry(exc: Exception) -> bool:
    if is_retryable(exc):
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    needles = ("timeout", "connection", "connect", "temporarily", "reset", "429", "503", "502")
    return any(item in name or item in text for item in needles)


def _to_input(unit: KnowledgeUnit) -> EmbedInput:
    image = None
    if unit.image_path:
        from rag.ingest.caption import resolve_image

        image = ImageInput.from_path(resolve_image(unit.image_path))
    return EmbedInput(
        text=unit.text or None,
        title=unit.lesson or unit.course_code,
        image=image,
    )
