"""Rerankers over HTTP: DeepInfra's inference endpoint and Cohere/Jina/Voyage-style APIs."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import httpx

from rag.core.config import ModelSpec, ProviderConfig
from rag.core.ratelimit import AsyncRateLimiter
from rag.models.base import RerankHit
from rag.models.registry import register
from rag.providers._retry import with_retry


def _ranked(scores: Sequence[float], top_n: int | None) -> list[RerankHit]:
    hits = sorted(
        (RerankHit(index=i, score=float(s)) for i, s in enumerate(scores)),
        key=lambda h: h.score,
        reverse=True,
    )
    return hits[:top_n] if top_n else hits


class _HttpReranker:
    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter

    async def _post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.provider.require_api_key()}"}

        async def call() -> dict[str, Any]:
            async with self.limiter, httpx.AsyncClient(timeout=self.provider.timeout_s) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

        return await with_retry(call, attempts=self.provider.max_retries)


@register("rerank", "deepinfra")
class DeepInfraReranker(_HttpReranker):
    """POST {base_url}/inference/{model} with {"queries", "documents", "instruction"}."""

    async def arerank(
        self, query: str, documents: Sequence[str], top_n: int | None = None
    ) -> list[RerankHit]:
        if not documents:
            return []
        base_url = (self.provider.base_url or "https://api.deepinfra.com/v1").rstrip("/")
        payload: dict[str, Any] = {"queries": [query], "documents": list(documents)}
        if instruction := self.spec.params.get("instruction"):
            payload["instruction"] = instruction
        body = await self._post(f"{base_url}/inference/{self.spec.model}", payload)
        return _ranked(body["scores"], top_n)


@register("rerank", "rerank_api")
class RerankAPI(_HttpReranker):
    """Cohere / Jina / Voyage style: POST base_url with {"model", "query", "documents"}.

    base_url is the full rerank endpoint, e.g. https://api.voyageai.com/v1/rerank.
    """

    async def arerank(
        self, query: str, documents: Sequence[str], top_n: int | None = None
    ) -> list[RerankHit]:
        if not documents:
            return []
        if not self.provider.base_url:
            raise ValueError("Provider kind 'rerank_api' cần base_url là endpoint rerank đầy đủ")
        extra = {k: v for k, v in self.spec.params.items() if k not in {"top_n"}}
        payload = {"model": self.spec.model, "query": query, "documents": list(documents), **extra}
        body = await self._post(self.provider.base_url, payload)
        results = body.get("results") or body.get("data") or []
        scores = [0.0] * len(documents)
        for item in results:
            scores[int(item["index"])] = float(item["relevance_score"])
        return _ranked(scores, top_n)
