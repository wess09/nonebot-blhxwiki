from __future__ import annotations

import asyncio
import hashlib
import random
import shutil
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx

from .config import configs

CACHE_TTL_SECONDS = 30 * 60

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

_locks: dict[str, asyncio.Lock] = {}


def _cache_file(directory: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return directory / f"{digest}.cache"


def _is_cache_valid(file: Path) -> bool:
    return file.exists() and time.time() - file.stat().st_mtime <= CACHE_TTL_SECONDS


async def _cached_text(url: str, loader: Callable[[], Awaitable[str]]) -> str:
    file = _cache_file(configs.common.network_text_cache_path, url)
    stale = file.read_text("utf-8") if file.exists() else ""
    if _is_cache_valid(file):
        return stale
    lock = _locks.setdefault(url, asyncio.Lock())
    async with lock:
        stale = file.read_text("utf-8") if file.exists() else ""
        if _is_cache_valid(file):
            return stale
        latest = await loader()
        if latest:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(latest, "utf-8")
            return latest
        return stale


async def _cached_bytes(url: str, loader: Callable[[], Awaitable[bytes | None]]) -> bytes | None:
    file = _cache_file(configs.common.network_binary_cache_path, url)
    stale = file.read_bytes() if file.exists() else None
    if _is_cache_valid(file):
        return stale
    lock = _locks.setdefault(url, asyncio.Lock())
    async with lock:
        stale = file.read_bytes() if file.exists() else None
        if _is_cache_valid(file):
            return stale
        latest = await loader()
        if latest:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(latest)
            return latest
        return stale


def _headers() -> dict[str, str]:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Referer": "https://wiki.biligame.com/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cache-Control": "max-age=0",
        "Upgrade-Insecure-Requests": "1",
    }


async def get_text(url: str, use_cache: bool = True) -> str:
    async def loader() -> str:
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=_headers()) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.text
        except Exception:
            return ""

    return await _cached_text(url, loader) if use_cache else await loader()


async def get_bytes(url: str, use_cache: bool = True) -> bytes | None:
    async def loader() -> bytes | None:
        try:
            async with httpx.AsyncClient(timeout=60, follow_redirects=True, headers=_headers()) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.content
        except Exception:
            return None

    return await _cached_bytes(url, loader) if use_cache else await loader()


def clear_remote_cache() -> None:
    for path in (configs.common.network_text_cache_path, configs.common.network_binary_cache_path):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)
