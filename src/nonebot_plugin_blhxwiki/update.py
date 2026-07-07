from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from bs4 import BeautifulSoup

from . import constants, draw_data
from .config import configs, rebuild_name_list, save_runtime_name_lists
from .http import get_bytes, get_text
from .models import normalize_wiki_image_url, text_of

SHIP_LIST_URL = "https://wiki.biligame.com/blhx/%E8%88%B0%E5%A8%98%E5%9B%BE%E9%89%B4"
EQUIP_LIST_URL = "https://wiki.biligame.com/blhx/%E8%A3%85%E5%A4%87"
NORMAL_POOL_URL = "https://wiki.biligame.com/blhx/%E5%BB%BA%E9%80%A0%E6%A8%A1%E6%8B%9F%E5%99%A8"
TECH_POINTS_URL = "https://wiki.biligame.com/blhx/%E8%88%B0%E9%98%9F%E7%A7%91%E6%8A%80"


@dataclass(frozen=True)
class NameListUpdateResult:
    total_count: int
    unique_count: int
    duplicates: tuple[str, ...] = ()


async def update_all() -> str:
    ship_count = await update_ship_name_list()
    equip_result = await _update_equip_name_list_detail()
    pool_count = await update_normal_pool()
    tech_count = await update_ship_tech_points()
    return (
        "更新完毕喵\n"
        f"舰娘词条：{ship_count}\n"
        f"{_format_name_list_update('装备词条', equip_result)}\n"
        f"建造池条目：{pool_count}\n"
        f"科技点条目：{tech_count}"
    )


async def update_ship_name_list(fetch_text=get_text) -> int:
    doc = BeautifulSoup(await fetch_text(SHIP_LIST_URL, use_cache=False), "html.parser")
    raw_names = [
        str(link.get("title", "")).replace(" ", "_").lower()
        for link in doc.select('div[id="CardSelectTr"] span[class="jntj-4"] a')
        if link.get("title")
    ]
    names = _dedupe_names(raw_names)
    if names:
        constants.SHIP_LIST[:] = names
        rebuild_name_list()
        save_runtime_name_lists(configs.common)
    return len(names)


async def update_equip_name_list(fetch_text=get_text) -> int:
    return (await _update_equip_name_list_detail(fetch_text)).unique_count


async def _update_equip_name_list_detail(fetch_text=get_text) -> NameListUpdateResult:
    doc = BeautifulSoup(await fetch_text(EQUIP_LIST_URL, use_cache=False), "html.parser")
    raw_names = _extract_equip_names(doc)
    names = _dedupe_names(raw_names)
    if names:
        constants.EQUIP_LIST[:] = names
        rebuild_name_list()
        save_runtime_name_lists(configs.common)
    return NameListUpdateResult(
        total_count=len(raw_names),
        unique_count=len(names),
        duplicates=_duplicate_names(raw_names),
    )


def _extract_equip_names(doc: BeautifulSoup) -> list[str]:
    selectors = (
        "div.panel-body.tab-content a[title]",
        "#mw-content-text table a[title]",
        "div.tab-content a[title]",
    )
    for selector in selectors:
        names = _title_names(doc.select(selector))
        if names:
            return names
    return []


def _title_names(links) -> list[str]:
    return [
        str(link.get("title", "")).replace(" ", "_").lower()
        for link in links
        if link.get("title")
    ]


async def update_normal_pool(fetch_text=get_text) -> int:
    doc = BeautifulSoup(await fetch_text(NORMAL_POOL_URL, use_cache=False), "html.parser")
    pool_names = ("LIGHT", "HEAVY", "SPECIAL")
    rarity_names = ("UR", "SSR", "SR", "R", "N")
    updated: dict[tuple[str, str], list[str]] = {}
    for pool_index, pool in enumerate(doc.select("div.Root")[: len(pool_names)]):
        for rarity_index, rarity in enumerate(pool.select("td.BuildingList")[: len(rarity_names)]):
            names = [
                str(span.get("title") or text_of(span)).strip()
                for span in rarity.select("span.nowrap")
                if str(span.get("title") or text_of(span)).strip()
            ]
            updated[(pool_names[pool_index], rarity_names[rarity_index])] = names
    if updated:
        draw_data.SHIP_CONTAIN_MAP.clear()
        draw_data.SHIP_CONTAIN_MAP.update(updated)
    return sum(len(items) for items in updated.values())


async def update_ship_icon(fetch_text=get_text, fetch_bytes=get_bytes) -> int:
    configs.common.head_path.mkdir(parents=True, exist_ok=True)
    doc = BeautifulSoup(await fetch_text(SHIP_LIST_URL, use_cache=False), "html.parser")
    count = 0
    for img in doc.select('div[id="CardSelectTr"] img'):
        name = str(img.get("alt", "")).replace("头像.jpg", "")
        if not name or name.startswith("舰娘头像"):
            continue
        file = configs.common.head_path / f"{name}.png"
        if file.exists():
            continue
        url = normalize_wiki_image_url(str(img.get("src", "")))
        data = await fetch_bytes(url, use_cache=False) if url else None
        if not data:
            continue
        file.write_bytes(data)
        count += 1
    return count


async def update_ship_tech_points(fetch_text=get_text) -> int:
    doc = BeautifulSoup(await fetch_text(TECH_POINTS_URL, use_cache=False), "html.parser")
    filter_rows = _ship_tech_filter_rows(doc)
    ship_rows = doc.select("#CardSelectTr > tbody > tr")
    if len(filter_rows) <= 8 or not ship_rows:
        return 0
    ship_classes = [text_of(item) for item in filter_rows[0].select("td > li")]
    tech_classes = [text_of(item) for item in filter_rows[8].select("td > li")]
    if not ship_classes or not tech_classes:
        return 0
    tech_map: dict[str | None, dict[str | None, list[list[str]]]] = {}
    for index, ship_class in enumerate(ship_classes):
        if index > 1:
            tech_map[ship_class] = {tech_class: [] for tech_class in tech_classes}
    count = 0
    for index, row in enumerate(ship_rows):
        if index <= 1:
            continue
        cells = row.select("td")
        if len(cells) <= 9:
            continue
        ship_class = row.get("data-param1", "").split(",")[0]
        rarity = str(row.get("data-param2", ""))
        obtain_class = str(row.get("data-param9", ""))
        up120_class = str(row.get("data-param10", ""))
        name_node = cells[1].select_one("a > span")
        ship_name = text_of(name_node)
        nationality = text_of(cells[2])
        obtain_tech = text_of(cells[8])
        up120_tech = text_of(cells[9])
        item = [ship_name, nationality, rarity, obtain_tech, up120_tech]
        for tech_class in (obtain_class, up120_class):
            bucket = tech_map.get(ship_class, {}).get(tech_class)
            if bucket is not None:
                bucket.append(item)
                count += 1
    if tech_map:
        constants.ship_class_list[:] = ship_classes
        constants.tech_class_list[:] = tech_classes
        constants.ship_tech_points_map.clear()
        constants.ship_tech_points_map.update(tech_map)
    return count


def _ship_tech_filter_rows(doc: BeautifulSoup):
    table = doc.select_one("table.FilterTable")
    if table:
        rows = table.select("tr")
        if rows:
            return rows
    tables = doc.select("table")
    return tables[13].select("tr") if len(tables) > 13 else []


def _dedupe_names(values) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for value in values:
        name = str(value).strip()
        if not name or name in seen:
            continue
        names.append(name)
        seen.add(name)
    return names


def _duplicate_names(values) -> tuple[str, ...]:
    counts = Counter(str(value).strip() for value in values if str(value).strip())
    return tuple(name for name, count in counts.items() if count > 1)


def _format_name_list_update(label: str, result: NameListUpdateResult) -> str:
    line = f"{label}：{result.unique_count}"
    if result.total_count == result.unique_count:
        return line
    duplicate_count = result.total_count - result.unique_count
    duplicate_names = "、".join(result.duplicates[:3])
    detail = f"页面链接{result.total_count}，重复{duplicate_count}"
    if duplicate_names:
        detail += f"：{duplicate_names}"
        if len(result.duplicates) > 3:
            detail += "等"
    return f"{line}（{detail}）"
