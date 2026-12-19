"""Deterministic offline models for tests and for running the pipeline without API keys."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel

from rag.core.config import ModelSpec, ProviderConfig
from rag.core.ratelimit import AsyncRateLimiter
from rag.models.base import ChatMessage, ChatResult, EmbedInput, RerankHit, TranscriptSegment
from rag.models.registry import register


class _Fake:
    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        self.calls = 0


@register("chat", "fake")
class FakeChat(_Fake):
    async def agenerate(
        self, messages: Sequence[ChatMessage], *, schema: type[BaseModel] | None = None
    ) -> ChatResult:
        self.calls += 1
        last_user = next((m.text for m in reversed(messages) if m.role == "user"), "")
        text = self.spec.params.get("reply") or f"[{self.spec.model}] {last_user[:80]}"
        parsed = None
        if schema is not None:
            parsed = schema.model_validate(self.spec.params.get("parsed", {})).model_dump()
        return ChatResult(text=text, model=self.spec.model, parsed=parsed)


def _hash_vector(payload: bytes, dim: int) -> list[float]:
    values: list[float] = []
    counter = 0
    while len(values) < dim:
        digest = hashlib.sha256(payload + counter.to_bytes(4, "big")).digest()
        values += [b / 127.5 - 1.0 for b in digest]
        counter += 1
    values = values[:dim]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


@register("embed", "fake")
class FakeEmbedder(_Fake):
    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        super().__init__(spec, provider, limiter)
        self.dim = int(spec.params.get("dim", 8))
        self.supports_images = True

    async def aembed_documents(self, items: Sequence[EmbedInput]) -> list[list[float]]:
        self.calls += 1
        return [
            _hash_vector(
                (item.text or "").encode() + (item.image.data if item.image else b""), self.dim
            )
            for item in items
        ]

    async def aembed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return [_hash_vector(t.encode(), self.dim) for t in texts]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


@register("rerank", "fake")
class FakeReranker(_Fake):
    async def arerank(
        self, query: str, documents: Sequence[str], top_n: int | None = None
    ) -> list[RerankHit]:
        self.calls += 1
        q = _tokens(query)
        hits = [
            RerankHit(index=i, score=len(q & _tokens(d)) / (len(q) or 1))
            for i, d in enumerate(documents)
        ]
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_n] if top_n else hits


@register("asr", "fake")
class FakeTranscriber(_Fake):
    async def atranscribe(
        self, audio_path: Path, language: str | None = None
    ) -> list[TranscriptSegment]:
        self.calls += 1
        return [TranscriptSegment(start=0.0, end=1.0, text=self.spec.params.get("text", ""))]
