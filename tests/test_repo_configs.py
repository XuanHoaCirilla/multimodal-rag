"""The real config files must load and every role must map to an implementation."""

import pytest
import yaml

from rag.core.config import PROJECT_ROOT, load_models_config
from rag.models import ModelHub

MODEL_FILES = ["configs/models.yaml", "configs/models.option-b.yaml", "configs/models.local.yaml"]
GRID_FILES = ["configs/experiments/grid.yaml", "configs/experiments/grid.option-b.yaml"]


@pytest.mark.parametrize("path", MODEL_FILES)
def test_every_role_builds_offline(path):
    hub = ModelHub.from_config(path, cache=False)

    for role in hub.config.role_names():
        assert hub.get(role).spec.model


@pytest.mark.parametrize("path", GRID_FILES)
def test_grid_references_existing_roles(path):
    grid = yaml.safe_load((PROJECT_ROOT / path).read_text(encoding="utf-8"))
    config = load_models_config(grid["models_file"])

    for role in [*grid["generators"], grid["judge"], grid.get("judge_reference", grid["judge"])]:
        assert config.role(role).capability == "chat"
