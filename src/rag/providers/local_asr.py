"""Whisper running in-process on Apple Silicon through MLX (no server, no API key)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rag.core.config import PROJECT_ROOT, ModelSpec, ProviderConfig
from rag.core.ratelimit import AsyncRateLimiter
from rag.models.base import TranscriptSegment
from rag.models.registry import register


@register("asr", "mlx_whisper")
class MLXWhisperTranscriber:
    """`model` is a folder relative to the project root, or a Hugging Face repo id."""

    def __init__(self, spec: ModelSpec, provider: ProviderConfig, limiter: AsyncRateLimiter):
        self.spec, self.provider, self.limiter = spec, provider, limiter
        local = PROJECT_ROOT / spec.model
        self.model_ref = str(local) if local.exists() else spec.model

    async def atranscribe(
        self, audio_path: Path, language: str | None = None
    ) -> list[TranscriptSegment]:
        import mlx_whisper

        async with self.limiter:
            result = await asyncio.to_thread(
                mlx_whisper.transcribe,
                str(audio_path),
                path_or_hf_repo=self.model_ref,
                language=language or self.spec.params.get("language"),
                verbose=True,
            )
        return [
            TranscriptSegment(start=float(s["start"]), end=float(s["end"]), text=s["text"].strip())
            for s in result.get("segments", [])
        ]
