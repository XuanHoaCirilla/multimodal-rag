from pathlib import Path

import pytest
from langchain_core.documents import Document
from pydantic import BaseModel

from rag.core.cache import Cache
from rag.models import ChatMessage, EmbedInput, ImageInput, ModelHub
from rag.models.langchain import LCEmbeddings, LCReranker


class Verdict(BaseModel):
    score: int
    verdict: str


def make_hub(models_file, cache_path=None, overrides=None) -> ModelHub:
    cache = Cache(cache_path) if cache_path else False
    return ModelHub.from_config(models_file, overrides, cache=cache)


async def test_chat_roles_resolve_through_alias(models_file):
    hub = make_hub(models_file)

    result = await hub.chat("generator").agenerate([ChatMessage("user", "Ngăn xếp là gì?")])
    structured = await hub.chat("generator").agenerate(
        [ChatMessage("user", "chấm điểm")], schema=Verdict
    )

    assert result.model == "fake-medium"
    assert "Ngăn xếp" in result.text
    assert structured.parsed == {"score": 4, "verdict": "pass"}
    assert hub.chat("generator") is hub.chat("generators.medium")


async def test_embedder_handles_text_and_image_items(models_file):
    embedder = make_hub(models_file).embedder()

    docs = await embedder.aembed_documents(
        [EmbedInput(text="slide 1"), EmbedInput(image=ImageInput(b"\x89PNG"), text="caption")]
    )
    [query] = await embedder.aembed_queries(["slide"])

    assert embedder.dim == 16
    assert [len(v) for v in docs] == [16, 16]
    assert len(query) == 16


async def test_cache_answers_repeated_requests(models_file, cache_path):
    hub = make_hub(models_file, cache_path)
    chat = hub.chat("generators.small")
    message = [ChatMessage("user", "Đệ quy là gì?")]

    first = await chat.agenerate(message)
    second = await chat.agenerate(message)

    assert first == second
    assert chat.inner.calls == 1


async def test_embedding_cache_only_sends_new_items(models_file, cache_path):
    embedder = make_hub(models_file, cache_path).embedder()

    await embedder.aembed_documents([EmbedInput(text="a"), EmbedInput(text="b")])
    await embedder.aembed_documents([EmbedInput(text="a"), EmbedInput(text="c")])

    assert embedder.inner.calls == 2
    assert Cache(cache_path).count("embed") == 3


async def test_changing_model_in_config_bypasses_old_cache(models_file, cache_path):
    message = [ChatMessage("user", "Cây nhị phân là gì?")]
    old = await make_hub(models_file, cache_path).chat("judge").agenerate(message)
    new_hub = make_hub(models_file, cache_path, overrides=["roles.judge.model=fake-judge-v2"])

    new = await new_hub.chat("judge").agenerate(message)

    assert old.model == "fake-judge"
    assert new.model == "fake-judge-v2"
    assert new_hub.chat("judge").inner.calls == 1


def test_swapping_provider_selects_matching_implementation(models_file):
    hub = make_hub(
        models_file,
        overrides=[
            "roles.reranker.provider=deepinfra",
            "roles.reranker.model=Qwen/Qwen3-Reranker-4B",
        ],
    )

    assert type(hub.reranker()).__name__ == "DeepInfraReranker"


def test_capability_mismatch_is_reported(models_file):
    with pytest.raises(TypeError, match="capability 'embed'"):
        make_hub(models_file).chat("embedding")


async def test_transcriber(models_file):
    segments = await make_hub(models_file).transcriber().atranscribe(Path("unused.wav"))

    assert segments[0].text == "xin chào"


def test_langchain_adapters(models_file):
    hub = make_hub(models_file)
    embeddings = LCEmbeddings(hub.embedder())
    reranker = LCReranker(reranker=hub.reranker(), top_n=1)
    docs = [Document(page_content="hôm nay trời mưa"), Document(page_content="ngăn xếp LIFO")]

    ranked = reranker.compress_documents(docs, "ngăn xếp hoạt động thế nào")

    assert len(embeddings.embed_query("ngăn xếp")) == 16
    assert [d.page_content for d in ranked] == ["ngăn xếp LIFO"]
    assert ranked[0].metadata["rerank_score"] > 0
