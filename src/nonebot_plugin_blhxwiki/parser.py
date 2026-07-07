from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from urllib.parse import quote

from bs4 import BeautifulSoup

from .config import configs
from .constants import (
    BOAT_NO_UPDATE,
    BOAT_UPDATE,
    MESSAGE_ERROR,
    NAME_LIST,
    SEARCH_URL,
)
from .models import (
    AudioData,
    Data,
    EquipAttrData,
    EquipData,
    ImagesData,
    SearchData,
    ShipAttrData,
    ShipData,
    ShipEquipData,
    SpecialEquipData,
    StageData,
    TextData,
    normalize_visible,
    text_of,
)

FetchText = Callable[[str], Awaitable[str]]


async def parse_wiki_page(
    html: str, command_list: Sequence[str], fetch_text: FetchText | None = None
) -> Data | None:
    commands = list(command_list)
    if not html:
        return TextData(text="网络连接错误，请重试喵")
    doc = BeautifulSoup(html, "html.parser")
    try:
        if text_of(doc.select_one("h1[id='firstHeading']")) == "搜索结果":
            wiki_search_result = SearchData().parse(doc, commands)
            direct_title = pick_direct_search_result(wiki_search_result.result, commands[1])
            if direct_title and fetch_text is not None:
                new_commands = list(commands)
                new_commands[1] = direct_title
                return await parse_wiki_page(
                    await fetch_text(build_wiki_page_url(direct_title)), new_commands, fetch_text
                )
            if direct_title:
                wiki_search_result.result = [direct_title]
                return wiki_search_result
            candidates = search(commands)
            if candidates:
                local_result = await search_result_to_data(candidates, commands, fetch_text)
                if fetch_text is None and isinstance(local_result, SearchData):
                    for item in local_result.result:
                        if item not in wiki_search_result.result:
                            wiki_search_result.result.append(item)
                    wiki_search_result.extra_messages.extend(local_result.extra_messages)
                    return wiki_search_result
                return local_result
            return wiki_search_result

        home = doc.select_one("a[title='首页']")
        next_link = home.find_next("a") if home else None
        page_type = str(next_link.get("title", "")) if next_link else ""
        if page_type == "舰娘图鉴":
            return parse_ship(doc, commands)
        if page_type in {"鱼雷", "防空炮", "舰炮", "设备", "舰载机", "导弹"}:
            return parse_equip(doc, commands)
        if page_type == "特殊兵装":
            return parse_special_equip(doc, commands)

        heading = text_of(doc.select_one("h1[id='firstHeading']"))
        if re.search("[榜表]", heading):
            return parse_table(doc, commands)
        if heading == "建造时间":
            return parse_build_time(doc, commands)
        if "关卡图鉴" in text_of(doc.select_one("div[id='mw-normal-catlinks']")):
            return StageData().parse(doc, commands)
        return None
    except Exception as exc:
        return TextData(text=f"解析发生错误\n{exc}\n可以点击查看原网页\n{SEARCH_URL + quote(commands[1])}")


def parse_ship(doc: BeautifulSoup, command_list: list[str]) -> Data:
    for bold in doc.select("big b"):
        if "这是某人挖的一个坑" in text_of(bold):
            return TextData(text="是还没有实装的舰娘呢")

    new_commands = list(command_list)
    try:
        ship_data = ShipAttrData().parse(doc, command_list)
        if isinstance(ship_data, ShipAttrData) and ship_data.name:
            new_commands[1] = re.split(r"[（.]", ship_data.name)[0]
    except Exception:
        pass

    if len(command_list) == 2:
        return ShipAttrData().parse(doc, command_list)
    action = command_list[2]
    if action in configs.command.attribute:
        return ShipAttrData().parse(doc, command_list)
    if action in configs.command.from_:
        return ShipData().parse(doc, command_list)
    if action in configs.command.update:
        return TextData(text=parse_ship_update(doc))
    if action in configs.command.dress:
        return ImagesData().parse(doc, command_list)
    if action in configs.command.dress_large:
        return parse_dress_large(new_commands)
    if action in configs.command.wedding:
        return parse_wedding_large(new_commands)
    if action in configs.command.pic_large:
        return parse_pic_large(new_commands)
    if action in configs.command.voice_map:
        return AudioData().parse(doc, command_list)
    if action in configs.command.tech:
        return parse_ship_tech(doc, command_list)
    if action in configs.command.evaluate:
        return parse_ship_evaluate(doc)
    if action in configs.command.equip:
        return ShipEquipData().parse(doc, command_list)
    return TextData(text=MESSAGE_ERROR)


def parse_ship_update(doc: BeautifulSoup) -> str:
    span = doc.select_one("span[id='改造详情']")
    if not span:
        return BOAT_NO_UPDATE
    parent = span.parent
    sibling = parent.find_next_sibling() if parent else None
    tables = sibling.select("table") if sibling else []
    return BOAT_UPDATE + (text_of(tables[1].select("tr")[-1]) if len(tables) > 1 else "")


def parse_ship_tech(doc: BeautifulSoup, command_list: list[str]) -> Data:
    table = doc.select_one("table[class='wikitable sv-category']")
    rows = table.select("tr") if table else []
    if len(rows) < 5:
        return TextData(text="该舰娘不提供科技点哦~")
    point_cells = rows[2].select("td")
    point = text_of(point_cells[1]) if len(point_cells) > 1 else "+"
    if point == "+":
        return TextData(text="该舰娘不提供科技点哦~")
    row3_cells = rows[3].select("td")
    row4_cells = rows[4].select("td")
    text = (
        f"{command_list[1]}\n"
        f"获取时科技点{point}\n"
        f"满星时科技点{text_of(row3_cells[1] if len(row3_cells) > 1 else None)}\n"
        f"120级时科技点{text_of(row4_cells[1] if len(row4_cells) > 1 else None)}\n"
        "属性加成:\n"
        f"获取时 {text_of(point_cells[-1] if point_cells else None)}\n"
        f"120级时 {text_of(row4_cells[-1] if row4_cells else None)}"
    )
    return TextData(text=text)


def parse_ship_evaluate(doc: BeautifulSoup) -> Data:
    table = doc.select_one("table[class='wikitable sv-remark']")
    rows = table.select("tr") if table else []
    text = ""
    if len(rows) > 1:
        html = rows[1].decode_contents().replace("<br/>", "\n").replace("<br>", "\n")
        text = re.sub(r"<[^>]+>", "", html).strip()
    return TextData(text=text or "还没有人对该舰娘评价哦~").activate_at()


def parse_equip(doc: BeautifulSoup, command_list: list[str]) -> Data:
    if len(command_list) == 2:
        return EquipAttrData().parse(doc, command_list)
    action = command_list[2]
    if action in configs.command.from_:
        return EquipData().parse(doc, command_list)
    if action in configs.command.attribute:
        return EquipAttrData().parse(doc, command_list)
    return TextData(text=MESSAGE_ERROR)


def parse_special_equip(doc: BeautifulSoup, command_list: list[str]) -> Data:
    if len(command_list) == 2:
        return SpecialEquipData().parse(doc, command_list)
    if command_list[2] in configs.command.attribute:
        return SpecialEquipData().parse(doc, command_list)
    return TextData(text=MESSAGE_ERROR)


def parse_table(doc: BeautifulSoup, command_list: list[str]) -> ImagesData | None:
    if command_list[1] == "装备一图榜":
        return ImagesData(images=[str(doc.select_one("div.noresize img").get("src", ""))])
    if command_list[1] == "PVE用舰船综合性能强度榜":
        img = doc.select_one("div[id='mc_collapse-1'] img")
        data = ImagesData(images=[str(img.get("src", ""))] if img else [])
        data.extra_messages.append("该榜已过时，可以查询 觉醒榜 代替喵")
        return data
    images = ImagesData()
    for img in doc.select("div[class='center'] img"):
        images.images.append(str(img.get("src", "")))
    if not images.images:
        span = doc.select_one(f"span[id='{command_list[1]}']")
        sibling = span.parent.find_next_sibling() if span and span.parent else None
        if sibling:
            for img in sibling.select("img"):
                images.images.append(re.split(r"/[\d]*px-", str(img.get("src", "")))[0])
    return images if images.images else None


def parse_build_time(doc: BeautifulSoup, command_list: list[str]) -> Data:
    if len(command_list) == 2:
        panel = doc.select_one("div[class='panel panel-info']")
        if not panel:
            return TextData(text="现在还没有活动池喵")
        return TextData(text=re.sub(r"[ 、]", "\n", text_of(panel)))

    raw_time = command_list[2]
    if not re.fullmatch(r"((0)?\d[:：])?(\d)?\d[:：]\d\d", raw_time):
        return TextData(text="格式错误，时间请使用 时:分分:秒秒 的格式喵")
    time = build_time_key(raw_time)
    table = doc.select_one("table[class='wikitable sortable buildingtable']")
    rows = table.select("tr") if table else []
    if rows:
        rows = rows[1:]
    time_rows: list[tuple[str, str, Tag]] = []
    for row in rows:
        head = row.select_one("th")
        raw = text_of(head)
        key = build_time_key(raw)
        if raw and key:
            time_rows.append((key, raw, row))
    time_map = {key: row for key, _, row in time_rows}
    if time not in time_map:
        key_order = sorted((key, raw) for key, raw, _ in time_rows)
        query_label = normalize_build_time(raw_time)
        key_order.append((time, query_label))
        key_order.sort()
        index = next(
            (idx for idx, (key, raw) in enumerate(key_order) if key == time and raw == query_label),
            0,
        )
        nearby = [raw for _, raw in key_order]
        min_index = max(index - 2, 0)
        max_index = min(index + 1, len(nearby) - 2)
        msg = "未找到此建造时间的舰娘，可以查询下面的相近的建造时间喵"
        for item in nearby[min_index : max_index + 1]:
            msg += f"\n{item}"
        return TextData(text=msg)
    cells = time_map[time].find_all(recursive=False)
    value = text_of(cells[1] if len(cells) > 1 else None)
    replacements = {
        "限 重 ": "[限定重型池]",
        "限 轻 ": "[限定轻型池]",
        "限 特 ": "[限定特型池]",
        "限 ": "[限定]",
        "常 重 ": "[常驻重型池]",
        "常 轻 ": "[常驻轻型池]",
        "常 特 ": "[常驻特型池]",
        "联 ": "[联动]",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    return TextData(text=value.replace(" ", "\n"))


def parse_dress_large(command_list: list[str]) -> Data:
    if not configs.common.ship_skin_path.exists():
        return TextData(text="还没有下载皮肤文件喵")
    data = ImagesData()
    prefix = f"{command_list[1].upper()}_"
    for file in sorted(configs.common.ship_skin_path.iterdir()):
        if file.is_file() and file.name.startswith(prefix):
            data.images.append(file)
    if not data.images:
        data.images.append(configs.common.emoji_path / "meiyinci.jpg")
        if command_list[1] == "美因茨":
            data.images.append(configs.common.emoji_path / "joker_is_me.jpeg")
    return data


def parse_pic_large(command_list: list[str]) -> Data:
    name = command_list[1].upper().split(".")[0]
    path = configs.common.ship_path / f"{name}.png"
    if path.exists():
        return ImagesData(images=[path])
    return TextData(text="未找到该舰娘的原图喵\n该舰娘不存在或者数据文件未更新喵")


def parse_wedding_large(command_list: list[str]) -> Data:
    if not configs.common.ship_skin_path.exists():
        return TextData(text="还没有下载皮肤文件喵")
    path = configs.common.ship_skin_path / f"{command_list[1]}_W.png"
    if not path.exists():
        return TextData(text="该舰娘没有婚纱或者没有下载最新完整皮肤包喵")
    return ImagesData(images=[path])


def search(command_list: Sequence[str]) -> list[str]:
    if len(command_list) < 2:
        return []
    keyword = normalize_visible(command_list[1])
    if not keyword:
        return []
    candidates = [name for name in NAME_LIST if keyword in normalize_visible(name)]
    if candidates:
        return candidates
    return [name for name in NAME_LIST if contains_ordered_chars(normalize_visible(name), keyword)]


async def search_result_to_data(
    candidates: list[str], command_list: list[str], fetch_text: FetchText | None = None
) -> Data | None:
    if not candidates:
        return None
    if len(candidates) == 1:
        commands = list(command_list)
        commands[1] = candidates[0]
        if normalize_visible(commands[1]) == normalize_visible(command_list[1]) or fetch_text is None:
            return SearchData(result=[candidates[0]])
        return await parse_wiki_page(await fetch_text(build_wiki_page_url(candidates[0])), commands, fetch_text)

    max_count = min(len(candidates), 6)
    msg = "还找到了以下相近词条喵" + "".join(f"\n{name}" for name in candidates[1:max_count])
    if len(candidates) > 6:
        msg += "\n......"
    commands = list(command_list)
    commands[1] = candidates[0]
    if normalize_visible(commands[1]) == normalize_visible(command_list[1]) or fetch_text is None:
        data: Data | None = SearchData(result=candidates[:max_count])
    else:
        data = await parse_wiki_page(await fetch_text(build_wiki_page_url(candidates[0])), commands, fetch_text)
    if data is not None:
        data.extra_messages.append(msg)
    return data


def contains_ordered_chars(source: str, target: str) -> bool:
    if not target:
        return True
    index = 0
    for ch in source:
        if index < len(target) and ch == target[index]:
            index += 1
    return index == len(target)


def pick_direct_search_result(results: Sequence[str], keyword: str) -> str | None:
    normalized = normalize_visible(keyword)
    if not normalized:
        return None
    return next((item for item in results if normalize_visible(item) == normalized), None) or next(
        (item for item in results if normalize_visible(item).startswith(normalized)), None
    )


def build_wiki_page_url(title: str) -> str:
    return "https://wiki.biligame.com/blhx/" + quote(title, safe="")


def normalize_build_time(raw_time: str) -> str:
    time = raw_time.replace("：", ":")
    if re.fullmatch(r"\d:\d\d", time):
        return f"0:0{time}"
    if re.fullmatch(r"\d\d:\d\d", time):
        return f"0:{time}"
    if re.fullmatch(r"0\d:\d\d:\d\d", time):
        return time[1:]
    return time


def build_time_key(raw_time: str) -> str:
    normalized = normalize_build_time(raw_time)
    parts = normalized.split(":")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return ""
    return ":".join(f"{int(part):02d}" for part in parts)


def local_image_exists(path: str | Path) -> bool:
    return Path(path).expanduser().exists()
