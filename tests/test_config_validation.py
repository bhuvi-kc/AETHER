from pathlib import Path

import pytest

from aether.environment.config import WorldConfig
from aether.environment.space import Space


def test_default_table_and_versionable_config_mapping_match_python():
    path = Path(__file__).resolve().parents[1] / "configs" / "default.toml"
    cfg = WorldConfig()
    assert WorldConfig.from_toml(path) == cfg
    assert WorldConfig.from_mapping(cfg.to_mapping()) == cfg
    assert WorldConfig(width=1024, height=1024).space == Space()
    assert WorldConfig(width=2048, height=512).space == Space()


@pytest.mark.parametrize(("options", "message"), [
    ({"world": {}, "water": {}}, r"\[water\]"),
    ({"world": {"widht": 512}}, r"\[world\].*widht"),
    ({"world": {}, "climate": {"wind": 1}}, r"\[climate\].*wind"),
    ({"world": {}, "space": "wide"}, r"\[space\].*table"),
    ({"world": {"width": 1024, "height": 1025}}, "cells total"),
    ({"world": {"octaves": 17}}, "octaves"),
    ({"world": {}, "space": {"height": 0}}, r"\[space\].*dimensions"),
])
def test_invalid_configuration_has_table_context(options, message):
    with pytest.raises(ValueError, match=message):
        WorldConfig.from_mapping(options)
