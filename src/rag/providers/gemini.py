"""Embeddings through the native Gemini API (text, images, or image + caption)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rag.core.config import ModelSpec, ProviderConfig
from rag.core.ratelimit import AsyncRateLimiter
from rag.models.base import EmbedInput
from rag.models.registry import register
from rag.providers._retry import with_retry

MAX_IMAGES_PER_REQUEST = 6


@register("embed", "gemini")
class GeminiEmbedder:
    """Query/document prefixes come from config, because gemini-embedding-2 takes the task
    as part of the input text instead of a task_type field."""

    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        params = spec.params
        self.dim = int(params.get("dim", 1536))
        self.batch_size = int(params.get("batch_size", 100))
        self.query_template: str = params.get("query_template", "{text}")
        self.document_template: str = params.get("document_template", "{text}")
        self.supports_images = True
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=self.provider.require_api_key(),
                http_options=types.HttpOptions(timeout=int(self.provider.timeout_s * 1000)),
            )
        return self._client

    def _format_document(self, item: EmbedInput) -> str:
        return self.document_template.format(text=item.text or "", title=item.title or "none")

    async def aembed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        formatted = [self.query_template.format(text=t) for t in texts]
        vectors: list[list[float]] = []
        for start in range(0, len(formatted), self.batch_size):
            vectors += await self._embed(formatted[start : start + self.batch_size])
        return vectors

    async def aembed_documents(self, items: Sequence[EmbedInput]) -> list[list[float]]:
        from google.genai import types

        vectors: list[list[float] | None] = [None] * len(items)
        text_only = [i for i, item in enumerate(items) if item.image is None]
        with_image = [i for i, item in enumerate(items) if item.image is not None]

        for start in range(0, len(text_only), self.batch_size):
            batch = text_only[start : start + self.batch_size]
            fresh = await self._embed([self._format_document(items[i]) for i in batch])
            for i, vector in zip(batch, fresh, strict=True):
                vectors[i] = vector

        for start in range(0, len(with_image), MAX_IMAGES_PER_REQUEST):
            batch = with_image[start : start + MAX_IMAGES_PER_REQUEST]
            contents = []
            for i in batch:
                image = items[i].image
                parts = [types.Part.from_bytes(data=image.data, mime_type=image.mime_type)]
                if items[i].text:
                    parts.append(types.Part.from_text(text=self._format_document(items[i])))
                contents.append(types.Content(role="user", parts=parts))
            fresh = await self._embed(contents)
            for i, vector in zip(batch, fresh, strict=True):
                vectors[i] = vector
        return vectors  # type: ignore[return-value]

    async def _embed(self, contents: list[Any]) -> list[list[float]]:
        from google.genai import types

        client = self._get_client()
        config = types.EmbedContentConfig(output_dimensionality=self.dim)

        async def call() -> list[list[float]]:
            async with self.limiter:
                response = await client.aio.models.embed_content(
                    model=self.spec.model, contents=contents, config=config
                )
            return [list(e.values) for e in response.embeddings]

        vectors = await with_retry(call, attempts=self.provider.max_retries)
        if len(vectors) != len(contents):
            raise RuntimeError(
                f"{self.spec.model} trả về {len(vectors)} vector cho {len(contents)} đầu vào"
            )
        return vectors
