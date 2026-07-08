from __future__ import annotations

import sys
from pathlib import Path

import pytest

from nonebot_plugin_blhxwiki.config import (
    AliasConfig,
    AutoReplyConfig,
    CommandConfig,
    CommonPaths,
    WikiConfig,
    configs,
)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def isolated_configs(tmp_path, monkeypatch):
    common = CommonPaths(tmp_path / "org.iris.wiki")
    common.ensure_runtime_dirs()
    monkeypatch.setattr(configs, "common", common)
    monkeypatch.setattr(configs, "command", CommandConfig())
    monkeypatch.setattr(configs, "wiki", WikiConfig())
    monkeypatch.setattr(configs, "auto_reply", AutoReplyConfig())
    monkeypatch.setattr(configs, "alias", AliasConfig())
    configs.load_all()
    return configs
