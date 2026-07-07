from __future__ import annotations

import asyncio
from pathlib import Path
from typing import NamedTuple

from .config import configs

POLL_INTERVAL_SECONDS = 2.0
WATCHED_CONFIG_NAMES = (
    "AliasConfig.yml",
    "CommandConfig.yml",
    "WikiConfig.yml",
    "AutoReplyConfig.yml",
)

_reload_task: asyncio.Task[None] | None = None
_snapshots: dict[str, str] = {}


class ConfigChange(NamedTuple):
    changed: bool
    files: list[str]


def start_config_hot_reload() -> None:
    global _reload_task, _snapshots
    stop_config_hot_reload()
    config_dir = configs.common.config_path
    config_dir.mkdir(parents=True, exist_ok=True)
    _snapshots = take_config_snapshots(config_dir)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    _reload_task = loop.create_task(_poll_config_changes(config_dir))


def stop_config_hot_reload() -> None:
    global _reload_task, _snapshots
    if _reload_task is not None:
        _reload_task.cancel()
        _reload_task = None
    _snapshots = {}


async def reload_configs_if_changed(config_dir: Path | None = None) -> ConfigChange:
    global _snapshots
    target_dir = config_dir or configs.common.config_path
    latest = take_config_snapshots(target_dir)
    changed = [name for name in WATCHED_CONFIG_NAMES if _snapshots.get(name) != latest.get(name)]
    if not changed:
        _snapshots = latest
        return ConfigChange(False, [])
    configs.load_all()
    _snapshots = take_config_snapshots(target_dir)
    return ConfigChange(True, changed)


def take_config_snapshots(config_dir: Path) -> dict[str, str]:
    snapshots: dict[str, str] = {}
    for name in WATCHED_CONFIG_NAMES:
        path = config_dir / name
        if not path.exists():
            snapshots[name] = "missing"
            continue
        try:
            stat = path.stat()
            snapshots[name] = f"{stat.st_mtime_ns}:{stat.st_size}"
        except OSError:
            snapshots[name] = "unreadable"
    return snapshots


async def _poll_config_changes(config_dir: Path) -> None:
    while True:
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        try:
            await reload_configs_if_changed(config_dir)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
