import pytest

from rag.core.config import load_models_config


def test_roles_aliases_and_capabilities(models_file):
    config = load_models_config(models_file)

    assert config.role("generators.small").model == "fake-small"
    assert config.role("generator").model == "fake-medium"
    assert config.role("embedding").capability == "embed"
    assert config.role("reranker").capability == "rerank"
    assert config.role("asr").capability == "asr"
    assert config.role("judge").capability == "chat"
    assert "generators.medium" in config.role_names()


def test_override_swaps_model_without_editing_file(models_file):
    config = load_models_config(
        models_file,
        overrides=[
            "roles.judge.model=other-judge",
            "roles.judge.provider=offline",
            "aliases.generator=generators.small",
        ],
    )

    assert config.role("judge").model == "other-judge"
    assert config.role("judge").provider == "offline"
    assert config.role("generator").model == "fake-small"


def test_unknown_provider_is_rejected(models_file):
    with pytest.raises(ValueError, match="provider chưa khai báo"):
        load_models_config(models_file, overrides=["roles.judge.provider=nowhere"])


def test_unknown_role_lists_available_roles(models_file):
    config = load_models_config(models_file)
    with pytest.raises(KeyError, match="generators.small"):
        config.role("generators.huge")


def test_env_references_are_expanded(models_file, monkeypatch):
    monkeypatch.setenv("JUDGE_MODEL", "judge-from-env")
    config = load_models_config(
        models_file,
        overrides=["roles.judge.model=${JUDGE_MODEL}", "roles.asr.model=${MISSING_VAR:-fallback}"],
    )

    assert config.role("judge").model == "judge-from-env"
    assert config.role("asr").model == "fallback"
