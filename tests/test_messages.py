from pathlib import Path

import pytest

from nonebot_plugin_blhxwiki.http import _cached_text
from nonebot_plugin_blhxwiki.messages import build_message
from nonebot_plugin_blhxwiki.models import ShipAttrData, TextData
from nonebot_plugin_blhxwiki.render import render_to_png_bytes
from nonebot_plugin_blhxwiki.config import CommonPaths


def test_render_ship_attr_to_png_bytes():
    data = ShipAttrData(
        name="拉菲",
        level="稀有",
        camp="白鹰",
        type="驱逐",
        naijiu="100",
        skill=[],
    )
    image = render_to_png_bytes(data)
    assert image.startswith(b"\x89PNG")
    assert len(image) > 1000


@pytest.mark.asyncio
async def test_build_text_message():
    message = await build_message(TextData(text="测试"), ["wiki", "help"], user_id=123)
    assert "测试" in str(message)


@pytest.mark.asyncio
async def test_text_cache_uses_stale_value(tmp_path, monkeypatch):
    from nonebot_plugin_blhxwiki import http

    common = CommonPaths(tmp_path / "org.iris.wiki")
    common.ensure_runtime_dirs()
    monkeypatch.setattr(http.configs, "common", common)
    file = common.network_text_cache_path / (
        http.hashlib.sha256("https://example.com".encode("utf-8")).hexdigest() + ".cache"
    )
    file.write_text("old", encoding="utf-8")
    Path(file).touch()

    async def loader() -> str:
        return ""

    assert await _cached_text("https://example.com", loader) == "old"
