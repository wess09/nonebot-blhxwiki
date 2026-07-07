import pytest
from bs4 import BeautifulSoup

from nonebot_plugin_blhxwiki import constants, draw_data
from nonebot_plugin_blhxwiki.config import load_runtime_name_lists
from nonebot_plugin_blhxwiki.update import (
    EQUIP_LIST_URL,
    NORMAL_POOL_URL,
    SHIP_LIST_URL,
    _extract_equip_names,
    _format_name_list_update,
    update_equip_name_list,
    _update_equip_name_list_detail,
    NameListUpdateResult,
    update_normal_pool,
    update_ship_icon,
    update_ship_name_list,
    update_ship_tech_points,
)


@pytest.mark.asyncio
async def test_update_name_lists_rebuilds_search_constants(monkeypatch, isolated_configs):
    old_ship = list(constants.SHIP_LIST)
    old_equip = list(constants.EQUIP_LIST)
    old_names = list(constants.NAME_LIST)

    async def fetch_ship(url: str, use_cache: bool = True) -> str:
        assert url == SHIP_LIST_URL
        assert use_cache is False
        return """
        <div id="CardSelectTr">
          <span class="jntj-4"><a title="测试 舰娘"></a></span>
        </div>
        """

    async def fetch_equip(url: str, use_cache: bool = True) -> str:
        assert url == EQUIP_LIST_URL
        assert use_cache is False
        return """
        <div class="panel-body tab-content">
          <a title="测试 装备"></a>
          <a title="测试 装备"></a>
        </div>
        """

    try:
        assert await update_ship_name_list(fetch_ship) == 1
        equip_result = await _update_equip_name_list_detail(fetch_equip)
        assert equip_result.unique_count == 1
        assert equip_result.total_count == 2
        assert equip_result.duplicates == ("测试_装备",)
        assert constants.SHIP_LIST == ["测试_舰娘"]
        assert constants.EQUIP_LIST == ["测试_装备"]
        assert constants.NAME_LIST[0] == "测试_舰娘"
        assert "测试_装备" in constants.NAME_LIST
        assert isolated_configs.common.runtime_name_list_path.exists()

        constants.SHIP_LIST[:] = []
        constants.EQUIP_LIST[:] = []
        constants.NAME_LIST[:] = []
        load_runtime_name_lists(isolated_configs.common)

        assert constants.SHIP_LIST[0] == "测试_舰娘"
        assert "威廉·d·波特" in constants.SHIP_LIST
        assert constants.EQUIP_LIST[0] == "测试_装备"
        assert "零号协议密钥" in constants.EQUIP_LIST
        assert constants.NAME_LIST[0] == "测试_舰娘"
        assert "测试_装备" in constants.NAME_LIST
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names


@pytest.mark.asyncio
async def test_update_ship_name_list_deduplicates_entries(isolated_configs):
    old_ship = list(constants.SHIP_LIST)
    old_equip = list(constants.EQUIP_LIST)
    old_names = list(constants.NAME_LIST)

    async def fetch(url: str, use_cache: bool = True) -> str:
        assert url == SHIP_LIST_URL
        assert use_cache is False
        return """
        <div id="CardSelectTr">
          <span class="jntj-4"><a title="威廉·D·波特"></a></span>
          <span class="jntj-4"><a title="威廉·D·波特"></a></span>
          <span class="jntj-4"><a title="拉菲 II"></a></span>
        </div>
        """

    try:
        assert await update_ship_name_list(fetch) == 2
        assert constants.SHIP_LIST == ["威廉·d·波特", "拉菲_ii"]
        assert constants.NAME_LIST[:2] == ["威廉·d·波特", "拉菲_ii"]
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names


@pytest.mark.asyncio
async def test_update_equip_name_list_returns_unique_count(isolated_configs):
    async def fetch(url: str, use_cache: bool = True) -> str:
        return """
        <div class="panel-body tab-content">
          <a title="双联装134mm高炮"></a>
          <a title="双联装134mm高炮"></a>
          <a title="零号协议密钥"></a>
        </div>
        """

    assert await update_equip_name_list(fetch) == 2


@pytest.mark.asyncio
async def test_update_equip_name_list_collects_all_tabs(isolated_configs):
    async def fetch(url: str, use_cache: bool = True) -> str:
        assert url == EQUIP_LIST_URL
        assert use_cache is False
        return """
        <div class="panel-body tab-content">
          <div class="tab-pane active">
            <a title="白鹰 装备"></a>
          </div>
          <div class="tab-pane">
            <a title="重樱 装备"></a>
          </div>
          <div class="tab-pane">
            <a title="特殊 兵装"></a>
          </div>
        </div>
        """

    assert await update_equip_name_list(fetch) == 3
    assert constants.EQUIP_LIST == ["白鹰_装备", "重樱_装备", "特殊_兵装"]


def test_extract_equip_names_falls_back_to_content_tables():
    doc = BeautifulSoup(
        """
        <div id="mw-content-text">
          <a title="首页"></a>
          <p><a title="装备考究舰炮篇"></a></p>
          <table>
            <tr>
              <td><a title="白鹰 装备"></a></td>
              <td><a title="试作舰载型FW-190 A-5"></a></td>
            </tr>
          </table>
        </div>
        """,
        "html.parser",
    )

    assert _extract_equip_names(doc) == ["白鹰_装备", "试作舰载型fw-190_a-5"]


def test_format_name_list_update_mentions_page_duplicates():
    msg = _format_name_list_update(
        "装备词条",
        NameListUpdateResult(total_count=805, unique_count=804, duplicates=("双联装134mm高炮",)),
    )

    assert msg == "装备词条：804（页面链接805，重复1：双联装134mm高炮）"


@pytest.mark.asyncio
async def test_update_normal_pool_mutates_draw_map():
    old_map = dict(draw_data.SHIP_CONTAIN_MAP)

    async def fetch(url: str, use_cache: bool = True) -> str:
        assert url == NORMAL_POOL_URL
        return """
        <div class="Root">
          <td class="BuildingList"><span class="nowrap" title="彩船"></span></td>
          <td class="BuildingList"><span class="nowrap" title="金船"></span></td>
          <td class="BuildingList"><span class="nowrap" title="紫船"></span></td>
          <td class="BuildingList"><span class="nowrap" title="蓝船"></span></td>
          <td class="BuildingList"><span class="nowrap" title="白船"></span></td>
        </div>
        """

    try:
        assert await update_normal_pool(fetch) == 5
        assert draw_data.SHIP_CONTAIN_MAP[("LIGHT", "SSR")] == ["金船"]
        assert draw_data.SHIP_CONTAIN_MAP[("LIGHT", "UR")] == ["彩船"]
    finally:
        draw_data.SHIP_CONTAIN_MAP.clear()
        draw_data.SHIP_CONTAIN_MAP.update(old_map)


@pytest.mark.asyncio
async def test_update_ship_icon_downloads_missing_heads(isolated_configs):
    async def fetch_text(url: str, use_cache: bool = True) -> str:
        assert url == SHIP_LIST_URL
        return """
        <div id="CardSelectTr">
          <img alt="拉菲头像.jpg" src="//patchwiki.biligame.com/images/blhx/thumb/a/ab/head.png/60px-head.png" />
          <img alt="舰娘头像背景.jpg" src="//example.invalid/skip.png" />
        </div>
        """

    async def fetch_bytes(url: str, use_cache: bool = True) -> bytes:
        assert url == "https://patchwiki.biligame.com/images/blhx/a/ab/head.png"
        return b"head"

    assert await update_ship_icon(fetch_text, fetch_bytes) == 1
    assert (isolated_configs.common.head_path / "拉菲.png").read_bytes() == b"head"


@pytest.mark.asyncio
async def test_update_ship_tech_points_rebuilds_runtime_table():
    old_ship_classes = list(constants.ship_class_list)
    old_tech_classes = list(constants.tech_class_list)
    old_map = dict(constants.ship_tech_points_map)
    empty_tables = "<table></table>" * 12

    async def fetch(url: str, use_cache: bool = True) -> str:
        return f"""
        {empty_tables}
        <table class="FilterTable">
          <tr><td><li>全部</li><li>先锋</li><li>驱逐</li></td></tr>
          <tr></tr><tr></tr><tr></tr><tr></tr><tr></tr><tr></tr><tr></tr>
          <tr><td><li>炮击</li><li>雷击</li></td></tr>
        </table>
        <table class="fleetTechBonusTable"></table>
        <table id="CardSelectTr"><tbody>
          <tr></tr><tr></tr>
          <tr data-param1="驱逐,白鹰" data-param2="稀有" data-param9="炮击" data-param10="雷击">
            <td></td>
            <td><a><span>拉菲</span></a></td>
            <td>白鹰</td>
            <td></td><td></td><td></td><td></td><td></td>
            <td>+1</td>
            <td>+2</td>
          </tr>
        </tbody></table>
        """

    try:
        assert await update_ship_tech_points(fetch) == 2
        assert constants.ship_class_list == ["全部", "先锋", "驱逐"]
        assert constants.tech_class_list == ["炮击", "雷击"]
        assert constants.ship_tech_points_map["驱逐"]["炮击"][0] == ["拉菲", "白鹰", "稀有", "+1", "+2"]
        assert constants.ship_tech_points_map["驱逐"]["雷击"][0] == ["拉菲", "白鹰", "稀有", "+1", "+2"]
    finally:
        constants.ship_class_list[:] = old_ship_classes
        constants.tech_class_list[:] = old_tech_classes
        constants.ship_tech_points_map.clear()
        constants.ship_tech_points_map.update(old_map)
