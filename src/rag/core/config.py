"""Model configuration: providers, roles and aliases loaded from YAML.

Every pipeline step asks for a model by role name ("embedding", "generators.medium",
"judge", ...). The role maps to a provider + model in YAML, so swapping a model never
requires a code change.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODELS_FILE = PROJECT_ROOT / "configs" / "models.yaml"

Capability = Literal["chat", "embed", "rerank", "asr"]

_ENV_REF = re.compile(r"\$\{([A-Za-z0-9_]+)(?::-([^}]*))?\}")
_KEY_ALIASES = {
    "OPENROUTER_API_KEY": ("OPENROUTER_API_KEY", "OPEN_ROUTER_API_KEY"),
    "OPEN_ROUTER_API_KEY": ("OPEN_ROUTER_API_KEY", "OPENROUTER_API_KEY"),
}
_CAPABILITY_BY_PREFIX: dict[str, Capability] = {
    "embedding": "embed",
    "reranker": "rerank",
    "asr": "asr",
}


class ProviderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    api_key_env: str | None = None
    base_url: str | None = None
    openai_base_url: str | None = None
    max_concurrency: int = 8
    requests_per_minute: int | None = None
    timeout_s: float = 120.0
    max_retries: int = 5

    def api_key(self) -> str | None:
        if not self.api_key_env:
            return None
        for name in _KEY_ALIASES.get(self.api_key_env, (self.api_key_env,)):
            value = os.environ.get(name)
            if value:
                return value
        return None

    def require_api_key(self) -> str:
        if not self.api_key_env:
            return "no-key"  # local servers (llama.cpp, MLX) need no authentication
        key = self.api_key()
        if not key:
            names = " hoặc ".join(_KEY_ALIASES.get(self.api_key_env, (self.api_key_env,)))
            raise RuntimeError(f"Thiếu biến môi trường {names} (xem .env.example)")
        return key


class ModelSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    capability: Capability | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    cache: bool = True


class ModelsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    providers: dict[str, ProviderConfig]
    roles: dict[str, ModelSpec | dict[str, ModelSpec]]
    aliases: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate(self) -> ModelsConfig:
        for name, spec in self.iter_roles():
            if spec.provider not in self.providers:
                raise ValueError(f"Role '{name}' dùng provider chưa khai báo: '{spec.provider}'")
            if spec.capability is None:
                spec.capability = _CAPABILITY_BY_PREFIX.get(name.split(".")[0], "chat")
        for alias, target in self.aliases.items():
            self.role(target)  # raises if the alias points nowhere
            if alias in self.role_names():
                raise ValueError(f"Alias '{alias}' trùng tên role")
        return self

    def iter_roles(self) -> Iterator[tuple[str, ModelSpec]]:
        for name, value in self.roles.items():
            if isinstance(value, ModelSpec):
                yield name, value
            else:
                for sub, spec in value.items():
                    yield f"{name}.{sub}", spec

    def role_names(self) -> list[str]:
        return [name for name, _ in self.iter_roles()]

    def role(self, name: str) -> ModelSpec:
        name = self.aliases.get(name, name)
        head, _, tail = name.partition(".")
        value = self.roles.get(head)
        if isinstance(value, ModelSpec) and not tail:
            return value
        if isinstance(value, dict) and tail in value:
            return value[tail]
        raise KeyError(f"Không có role '{name}'. Các role hiện có: {', '.join(self.role_names())}")


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_REF.sub(lambda m: os.environ.get(m.group(1), m.group(2) or ""), value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def _apply_override(data: dict[str, Any], override: str) -> None:
    """Apply one "dotted.path=value" override; the value is parsed as YAML."""
    path, sep, raw = override.partition("=")
    if not sep:
        raise ValueError(f"Override sai định dạng (cần key=value): '{override}'")
    keys = path.strip().split(".")
    node = data
    for key in keys[:-1]:
        node = node.setdefault(key, {})
    node[keys[-1]] = yaml.safe_load(raw)


def resolve_models_file(path: str | Path | None = None) -> Path:
    candidate = Path(path or os.environ.get("RAG_MODELS_FILE") or DEFAULT_MODELS_FILE)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def load_env() -> None:
    """Load repo keys. Root .env wins over docs/.env when both define the same name."""
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(PROJECT_ROOT / "docs" / ".env", override=False)


def load_models_config(
    path: str | Path | None = None, overrides: list[str] | None = None
) -> ModelsConfig:
    load_env()
    file = resolve_models_file(path)
    data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    for override in overrides or []:
        _apply_override(data, override)
    return ModelsConfig.model_validate(_expand_env(data))
