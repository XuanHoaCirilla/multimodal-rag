"""Chat, text embeddings and speech-to-text over any OpenAI-compatible endpoint.

Covers OpenAI, OpenRouter, DeepInfra, Groq, Gemini's OpenAI-compatible endpoint and local
llama.cpp servers: only the base URL, API key and model name differ, all from config.
"""

from __future__ import annotations

import base64
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI
from pydantic import BaseModel

from rag.core.config import ModelSpec, ProviderConfig
from rag.core.ratelimit import AsyncRateLimiter
from rag.models.base import ChatMessage, ChatResult, EmbedInput, TranscriptSegment
from rag.models.registry import register

OPENAI_KINDS = ("openai_compatible", "deepinfra", "gemini")
# Gemini embeddings go through the native API (rag.providers.gemini), which accepts images.
OPENAI_EMBED_KINDS = ("openai_compatible", "deepinfra")
OPENAI_ASR_KINDS = ("openai_compatible", "deepinfra")

# Params forwarded as ChatOpenAI fields; anything else in `params` goes to model_kwargs.
_CHAT_FIELDS = {
    "temperature",
    "max_tokens",
    "top_p",
    "seed",
    "stop",
    "frequency_penalty",
    "presence_penalty",
    "reasoning_effort",
    "reasoning",
    "service_tier",
    "extra_body",
    "use_responses_api",
}
# Params consumed by this module, never sent to the API.
_LOCAL_PARAMS = {"structured_output_method", "language"}


def _require_openai_url(provider: ProviderConfig, spec: ModelSpec) -> str:
    if not provider.openai_base_url:
        raise ValueError(f"Provider của '{spec.model}' chưa khai báo openai_base_url trong config")
    return provider.openai_base_url


def _to_langchain(message: ChatMessage) -> BaseMessage:
    if message.role == "system":
        return SystemMessage(content=message.text)
    if message.role == "assistant":
        return AIMessage(content=message.text)
    if not message.images:
        return HumanMessage(content=message.text)
    blocks: list[dict[str, Any]] = [{"type": "text", "text": message.text}]
    for image in message.images:
        encoded = base64.b64encode(image.data).decode("ascii")
        blocks.append(
            {"type": "image_url", "image_url": {"url": f"data:{image.mime_type};base64,{encoded}"}}
        )
    return HumanMessage(content=blocks)


def _text_of(message: BaseMessage) -> str:
    if isinstance(message.content, str):
        return message.content
    return "".join(
        block.get("text", "") if isinstance(block, dict) else str(block)
        for block in message.content
    )


def _usage_of(message: BaseMessage) -> dict[str, int]:
    usage = getattr(message, "usage_metadata", None) or {}
    return {
        k: int(usage[k]) for k in ("input_tokens", "output_tokens", "total_tokens") if k in usage
    }


@register("chat", *OPENAI_KINDS)
class OpenAICompatibleChat:
    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        params = {k: v for k, v in spec.params.items() if k not in _LOCAL_PARAMS}
        fields = {k: params.pop(k) for k in list(params) if k in _CHAT_FIELDS}
        self.structured_method = spec.params.get("structured_output_method", "json_schema")
        self.lc = ChatOpenAI(
            model=spec.model,
            base_url=_require_openai_url(provider, spec),
            api_key=provider.api_key() or "not-set",
            timeout=provider.timeout_s,
            max_retries=provider.max_retries,
            model_kwargs=params,
            **fields,
        )

    async def agenerate(
        self, messages: Sequence[ChatMessage], *, schema: type[BaseModel] | None = None
    ) -> ChatResult:
        self.provider.require_api_key()
        lc_messages = [_to_langchain(m) for m in messages]
        async with self.limiter:
            if schema is None:
                reply = await self.lc.ainvoke(lc_messages)
                return ChatResult(
                    text=_text_of(reply), model=self.spec.model, usage=_usage_of(reply)
                )
            structured = self.lc.with_structured_output(
                schema, method=self.structured_method, include_raw=True
            )
            out = await structured.ainvoke(lc_messages)
        if out["parsed"] is None:
            raise ValueError(
                f"{self.spec.model} trả về JSON không khớp schema: {out['parsing_error']}"
            )
        parsed = out["parsed"]
        return ChatResult(
            text=_text_of(out["raw"]),
            model=self.spec.model,
            parsed=parsed.model_dump() if isinstance(parsed, BaseModel) else parsed,
            usage=_usage_of(out["raw"]),
        )


@register("embed", *OPENAI_EMBED_KINDS)
class OpenAICompatibleEmbedder:
    """Text embeddings over /v1/embeddings.

    The OpenAI embeddings API accepts text only, so image units are embedded through their
    caption/OCR text; an image without text is rejected rather than silently skipped.
    """

    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        self.base_url = _require_openai_url(provider, spec)
        params = spec.params
        self.dim = int(params.get("dim", 1024))
        self.batch_size = int(params.get("batch_size", 64))
        self.query_template: str = params.get("query_template", "{text}")
        self.document_template: str = params.get("document_template", "{text}")
        self.send_dimensions = bool(params.get("send_dimensions", False))
        self.supports_images = bool(params.get("supports_images", False))
        self.image_batch_size = int(params.get("image_batch_size", 6))

    async def aembed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        return await self._embed([self.query_template.format(text=t) for t in texts])

    async def aembed_documents(self, items: Sequence[EmbedInput]) -> list[list[float]]:
        if not self.supports_images:
            texts = []
            for item in items:
                if item.text is None:
                    raise ValueError(
                        f"{self.spec.model} chỉ nhúng được văn bản; đơn vị ảnh cần caption"
                    )
                texts.append(
                    self.document_template.format(text=item.text, title=item.title or "none")
                )
            return await self._embed(texts)

        vectors: list[list[float] | None] = [None] * len(items)
        text_only = [i for i, item in enumerate(items) if item.image is None]
        with_image = [i for i, item in enumerate(items) if item.image is not None]
        for start in range(0, len(text_only), self.batch_size):
            batch = text_only[start : start + self.batch_size]
            fresh = await self._embed([self._document_text(items[i]) for i in batch])
            for i, vector in zip(batch, fresh, strict=True):
                vectors[i] = vector
        for start in range(0, len(with_image), self.image_batch_size):
            batch = with_image[start : start + self.image_batch_size]
            fresh = await self._embed([self._multimodal_input(items[i]) for i in batch])
            for i, vector in zip(batch, fresh, strict=True):
                vectors[i] = vector
        return vectors  # type: ignore[return-value]

    def _document_text(self, item: EmbedInput) -> str:
        if item.text is None:
            raise ValueError(f"{self.spec.model} nhận đơn vị không có chữ và không có ảnh")
        return self.document_template.format(text=item.text, title=item.title or "none")

    def _multimodal_input(self, item: EmbedInput) -> dict[str, Any]:
        if item.image is None:
            raise ValueError("Đầu vào đa phương thức cần ảnh")
        encoded = base64.b64encode(item.image.data).decode("ascii")
        content: list[dict[str, Any]] = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:{item.image.mime_type};base64,{encoded}"},
            }
        ]
        if item.text:
            content.append({"type": "text", "text": self._document_text(item)})
        return {"content": content}

    async def _embed(self, inputs: list[Any]) -> list[list[float]]:
        extra = {"dimensions": self.dim} if self.send_dimensions else {}
        vectors: list[list[float]] = []
        for start in range(0, len(inputs), self.batch_size):
            batch = inputs[start : start + self.batch_size]
            vectors += await self._embed_batch(batch, extra)
        if vectors and len(vectors[0]) != self.dim:
            got, model = len(vectors[0]), self.spec.model
            raise RuntimeError(f"{model} trả về vector {got} chiều, config ghi {self.dim}")
        return vectors

    async def _embed_batch(self, batch: list[Any], extra: dict[str, Any]) -> list[list[float]]:
        if any(isinstance(item, dict) for item in batch):
            return await self._embed_batch_http(batch, extra)
        client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.provider.require_api_key(),
            timeout=self.provider.timeout_s,
            max_retries=self.provider.max_retries,
        )
        async with self.limiter:
            response = await client.embeddings.create(model=self.spec.model, input=batch, **extra)
        return [d.embedding for d in sorted(response.data, key=lambda d: d.index)]

    async def _embed_batch_http(self, batch: list[Any], extra: dict[str, Any]) -> list[list[float]]:
        import httpx

        payload = {"model": self.spec.model, "input": batch, "encoding_format": "float", **extra}
        headers = {"Authorization": f"Bearer {self.provider.require_api_key()}"}
        async with self.limiter, httpx.AsyncClient(timeout=self.provider.timeout_s) as client:
            response = await client.post(
                f"{self.base_url.rstrip('/')}/embeddings", headers=headers, json=payload
            )
            response.raise_for_status()
            body = response.json()
        rows = sorted(body["data"], key=lambda row: row["index"])
        return [list(row["embedding"]) for row in rows]


@register("asr", *OPENAI_ASR_KINDS)
class OpenAICompatibleTranscriber:
    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        self.base_url = _require_openai_url(provider, spec)

    async def atranscribe(
        self, audio_path: Path, language: str | None = None
    ) -> list[TranscriptSegment]:
        client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.provider.require_api_key(),
            timeout=self.provider.timeout_s,
            max_retries=self.provider.max_retries,
        )
        async with self.limiter:
            with open(audio_path, "rb") as audio:
                response = await client.audio.transcriptions.create(
                    model=self.spec.model,
                    file=audio,
                    response_format="verbose_json",
                    language=language or self.spec.params.get("language"),
                    timestamp_granularities=["segment"],
                )
        segments = getattr(response, "segments", None) or []
        return [
            TranscriptSegment(
                start=float(_field(s, "start")),
                end=float(_field(s, "end")),
                text=str(_field(s, "text")).strip(),
            )
            for s in segments
        ]


def _field(obj: Any, name: str) -> Any:
    return obj[name] if isinstance(obj, dict) else getattr(obj, name)
