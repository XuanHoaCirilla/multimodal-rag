from pathlib import Path

import pytest

FAKE_MODELS_YAML = """
providers:
  offline:
    kind: fake
  offline_b:
    kind: fake
  deepinfra:
    kind: deepinfra
    api_key_env: DEEPINFRA_API_KEY
    base_url: https://api.deepinfra.com/v1
    openai_base_url: https://api.deepinfra.com/v1/openai

aliases:
  generator: generators.medium

roles:
  embedding:
    provider: offline
    model: fake-embed
    params: {dim: 16}
  reranker:
    provider: offline
    model: fake-rerank
  generators:
    small: {provider: offline, model: fake-small}
    medium: {provider: offline, model: fake-medium, params: {parsed: {score: 4, verdict: pass}}}
  judge:
    provider: offline_b
    model: fake-judge
  asr:
    provider: offline
    model: fake-asr
    params: {text: "xin chào"}
"""


@pytest.fixture
def models_file(tmp_path: Path) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(FAKE_MODELS_YAML, encoding="utf-8")
    return path


@pytest.fixture
def cache_path(tmp_path: Path) -> Path:
    return tmp_path / "cache.sqlite"
