from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from random import choice
import re
from typing import Any, Literal

from bs4 import BeautifulSoup, NavigableString, Tag

from .config import configs
from .constants import MESSAGE_HELP, MESSAGE_NO_RESULT, MESSAGE_SEARCH


def text_of(node: Tag | None, separator: str = " ", strip: bool = True) -> str:
    if node is None:
        return ""
    return node.get_text(separator=separator, strip=strip)


def select_text(node: Tag | BeautifulSoup, selector: str, index: int = 0) -> str:
    matches = node.select(selector)
    if len(matches) <= index:
        return ""
    return text_of(matches[index])


def abs_or_raw_url(node: Tag | None, attr: str = "src") -> str:
    if node is None:
        return ""
    value = node.get(attr, "")
    return normalize_wiki_image_url(str(value))


def normalize_wiki_image_url(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    if text.startswith("//"):
        text = "https:" + text
    elif text.startswith("/"):
        text = "https://wiki.biligame.com" + text

    marker = "/images/blhx/thumb/"
    if marker not in text:
        return text
    prefix, thumb_path = text.split(marker, 1)
    parts = thumb_path.split("/")
    if len(parts) < 4:
        return text
    return f"{prefix}/images/blhx/{parts[0]}/{parts[1]}/{parts[2]}"


@dataclass
class Data:
    command_list: list[str] = field(default_factory=list)
    at: bool = False
    extra_messages: list[str] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        self.command_list = list(command_list)
        return self

    def activate_at(self) -> Data:
        self.at = True
        return self

    def plain_text(self) -> str:
        return MESSAGE_HELP


@dataclass
class TextData(Data):
    text: str = ""

    def plain_text(self) -> str:
        return self.text


@dataclass
class HelpData(Data):
    pass


@dataclass
class ImageRef:
    source: str | Path


@dataclass
class ImagesData(Data):
    images: list[str | Path] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        table = doc.select("div[class='Contentbox2']")
        images = [img for box in table for img in box.select("img")]
        for img in images[1:]:
            self.images.append(abs_or_raw_url(img))
        if not self.images:
            self.images.append(configs.common.emoji_path / "meiyinci.jpg")
            if len(command_list) > 1 and command_list[1] == "美因茨":
                self.images.append(configs.common.emoji_path / "joker_is_me.jpeg")
        return super().parse(doc, command_list)


@dataclass
class SearchData(Data):
    result: list[str] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        super().parse(doc, command_list)
        result_boxes = doc.select("div[class='searchresults']")
        if not result_boxes:
            return self
        headings = result_boxes[0].select("div[class='mw-search-result-heading']")
        keyword = normalize_visible(command_list[1]) if len(command_list) > 1 else ""
        for div in headings:
            link = div.select_one("a")
            title = link.get("title", "") if link else ""
            if title and (not keyword or keyword in normalize_visible(str(title))):
                self.result.append(str(title))
        return self

    def plain_text(self) -> str:
        if not self.result:
            return MESSAGE_NO_RESULT
        return MESSAGE_SEARCH + "".join(f"\n{item}" for item in self.result)


@dataclass
class AutoReplyData(Data):
    msg: str = ""


@dataclass
class AudioData(Data):
    url: str | None = None

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        key = configs.command.voice_map.get(command_list[2], "") if len(command_list) > 2 else ""
        links: list[Tag] = []
        for row in doc.select("table[class='table-ShipWordsTable'] tr"):
            if row.get("data-key") == key:
                links.extend(row.select("a"))
        if links:
            self.url = str(choice(links).get("href", ""))
        return super().parse(doc, command_list)


@dataclass
class SkillData:
    name: str
    pic: str
    detail: str


@dataclass
class EquipEfficiencyData:
    index: str = ""
    name: str = ""
    efficiency: str = ""
    count: str = ""
    prefill_count: str = ""


@dataclass
class ShipAttrData(Data):
    name: str = ""
    code: str = ""
    type: str = ""
    level: str = ""
    camp: str = ""
    active: str = ""
    time: str = ""
    pic: str = ""
    can_upgrade: bool = False
    normal_from: str = ""
    active_from: str = ""
    file_from: str = ""
    other_from: str = ""
    naijiu: str = ""
    zhuangjia: str = ""
    zhuangtian: str = ""
    paoji: str = ""
    leiji: str = ""
    jidong: str = ""
    fangkong: str = ""
    hangkong: str = ""
    mingzhong: str = ""
    fanqian: str = ""
    xingyun: str = ""
    hangsu: str = ""
    yangqi: str = ""
    danyao: str = ""
    xiaohao: str = ""
    skill: list[SkillData] = field(default_factory=list)
    equip_detail: list[EquipEfficiencyData] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        table_general = doc.select("table[class='wikitable sv-general']")
        if not table_general:
            return super().parse(doc, command_list)
        rows = table_general[0].select("tr")
        name_list = rows[0].select("b") if rows else []

        if len(rows) > 1 and len(rows[1].select("td")) > 4:
            self.type = text_of(rows[1].select("td")[4])
        self.level = select_text(rows[2], "span[id='PNrarity']") if len(rows) > 2 else ""
        if len(rows) > 2 and len(rows[2].select("td")) > 3:
            self.camp = text_of(rows[2].select("td")[3])

        for row in rows[3:]:
            cells = row.select("td")
            if len(cells) < 2:
                continue
            label = text_of(cells[0])
            value = text_of(cells[1])
            if "建造时间" in label:
                self.time = value
            elif "普通掉落点" in label:
                self.normal_from = value
            elif "活动 掉落点" in label:
                self.active_from = value
            elif "档案掉落点" in label:
                self.file_from = value
            elif "相关活动" in label:
                self.active = value
            elif "其他途径" in label:
                self.other_from = value
        self.time = self.time.replace("活动", f"{self.active}活动")

        self.can_upgrade = bool(doc.select("span[id='改造详情']"))
        if self.can_upgrade:
            upgrade = doc.select("span[id='改造详情']")[0]
            table = upgrade.find_parent()
            sibling = table.find_next_sibling() if table else None
            if isinstance(sibling, Tag):
                text = text_of(sibling.select_one("*"))
                if text:
                    self.type = text.split(" ")[-1]

        index = 0
        if (
            self.camp
            in {
                "白鹰",
                "皇家",
                "重樱",
                "铁血",
                "东煌",
                "哔哩哔哩",
                "撒丁帝国",
                "北方联合",
                "自由鸢尾",
                "维希教廷",
            }
            and name_list
            and "μ" not in text_of(name_list[0])
        ):
            index += 1
        if index < len(name_list):
            self.name += text_of(name_list[index])
        if self.can_upgrade:
            self.name += ".改"
        index += 1
        if index < len(name_list) - 2:
            self.name += text_of(name_list[index]).replace("·META", "")
            index += 1
        if index < len(name_list):
            self.code = text_of(name_list[index])
        if self.name == "HMS Little Cheshire":
            self.name = "小柴郡"
            self.code = "HMS Little Cheshire"

        pic_boxes = doc.select("div[class='Contentbox2'] div")
        try:
            target = pic_boxes[-2] if self.can_upgrade else pic_boxes[0]
            self.pic = abs_or_raw_url(target.select_one("img"))
        except Exception:
            self.pic = ""

        self._parse_attrs(doc)
        self._parse_skills(doc)
        self._parse_equip_detail(doc)
        return super().parse(doc, command_list)

    def _parse_attrs(self, doc: BeautifulSoup) -> None:
        table_attr = doc.select("table[class='wikitable sv-performance']")
        if len(table_attr) < 2:
            return
        rows = table_attr[1].select("tr")
        cells: list[Tag] = []
        for row in rows[1:8]:
            cells.extend(row.find_all(recursive=False))
        attr_map = {
            "耐久": "naijiu",
            "装甲": "zhuangjia",
            "装填": "zhuangtian",
            "炮击": "paoji",
            "雷击": "leiji",
            "机动": "jidong",
            "防空": "fangkong",
            "航空": "hangkong",
            "命中": "mingzhong",
            "反潜": "fanqian",
            "幸运": "xingyun",
            "消耗": "xiaohao",
            "航速": "hangsu",
            "氧气": "yangqi",
            "弹药量": "danyao",
        }
        for index, cell in enumerate(cells[:-1]):
            if not list(cell.children):
                continue
            label = text_of(cell)
            if label in attr_map:
                setattr(self, attr_map[label], _ship_attr_text(cells[index + 1]))

    def _parse_skills(self, doc: BeautifulSoup) -> None:
        table = doc.select("table[class='wikitable sv-skill']")
        rows = table[0].select("tr") if table else []
        start = 2 if self.can_upgrade else 1
        for row in rows[start:]:
            try:
                if row.get("style") == "display:none" and not (
                    self.can_upgrade and row.get("class") == ["tjmode1"]
                ):
                    continue
                cells = row.select("td")
                if len(cells) < 2:
                    continue
                detail = text_of(cells[1])
                tab_content = cells[1].select("div[class='resp-tab-content']")
                if len(tab_content) >= 2:
                    detail = text_of(tab_content[0])
                skill_name = text_of(cells[0])
                if "（天运拟合" in detail:
                    skill_name += "+"
                    detail = detail.split("+：")[-1]
                self.skill.append(
                    SkillData(skill_name, abs_or_raw_url(cells[0].select_one("img")), detail)
                )
            except Exception:
                continue

    def _parse_equip_detail(self, doc: BeautifulSoup) -> None:
        table = doc.select("table[class='wikitable sv-equipment']")
        rows = table[0].select("tr") if table else []
        self.equip_detail.append(EquipEfficiencyData("槽位", "装备类型", "效率", "武器数", "预装填数"))
        offset = 1 if self.can_upgrade else 0
        for index in range(2, 5):
            row_index = index + offset
            if row_index >= len(rows):
                continue
            cells = rows[row_index].select("td")
            if len(cells) < 5:
                continue
            self.equip_detail.append(
                EquipEfficiencyData(
                    index=text_of(cells[0]),
                    name=text_of(cells[1].select_one('span[class="tjmode1"]')),
                    efficiency=text_of(cells[2].select_one('span[class="tjmode1"]')),
                    count=text_of(cells[3].select_one('span[class="tjmode1"]')),
                    prefill_count=text_of(cells[4].select_one('span[class="tjmode1"]')),
                )
            )


@dataclass
class ShipData(Data):
    name: str = ""
    type: str = ""
    level: str = ""
    camp: str = ""
    active: str = ""
    time: str | None = None
    normal_from: str = ""
    active_from: str = ""
    file_from: str = ""
    other_from: str = ""
    tech_gain: str = ""
    tech_full: str = ""
    pic: str = ""

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        table_general = doc.select("table[class='wikitable sv-general']")
        if not table_general:
            return super().parse(doc, command_list)
        rows = table_general[0].select("tr")
        self.name = text_of(rows[0]) if rows else ""
        if len(rows) > 1 and len(rows[1].select("td")) > 4:
            self.type = text_of(rows[1].select("td")[4])
        self.level = select_text(rows[2], "span[id='PNrarity']") if len(rows) > 2 else ""
        if len(rows) > 2 and len(rows[2].select("td")) > 3:
            self.camp = text_of(rows[2].select("td")[3])
        for row in rows[3:]:
            cells = row.select("td")
            if len(cells) < 2:
                continue
            label = text_of(cells[0])
            value = text_of(cells[1]).replace(" ", "\n  ")
            if "建造时间" in label:
                self.time = text_of(cells[1])
            elif "普通掉落点" in label:
                self.normal_from = value
            elif "活动 掉落点" in label:
                self.active_from = value
            elif "档案掉落点" in label:
                self.file_from = value
            elif "相关活动" in label:
                self.active = text_of(cells[1])
            elif "其他途径" in label:
                self.other_from = value
        if self.time:
            self.time = self.time.replace("活动", f"{self.active}活动")
        image = doc.select_one("div[class='tab_con active'] img")
        self.pic = abs_or_raw_url(image)
        return super().parse(doc, command_list)

    def plain_text(self) -> str:
        from_text = "  "
        for value in (self.normal_from, self.active_from, self.file_from, self.other_from):
            if value:
                from_text += f"{value}\n  "
        if from_text == "  ":
            from_text = "暂无获得途径"
        return (
            f"{self.name}\n"
            f"{self.level}{self.camp}{self.type}\n"
            f"建造时间：{self.time}\n"
            f"获得途径：{from_text.rstrip()}"
        )


@dataclass
class EquipAttrData(Data):
    name: str = ""
    type: str = ""
    tag: str = ""
    level: int = 0
    tno: int = -1
    unicorn: bool = False
    pic: str = ""
    attr: str = ""
    use: dict[str, int] = field(default_factory=dict)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        _parse_equip_common(doc, self)
        return super().parse(doc, command_list)


@dataclass
class SpecialEquipData(Data):
    name: str = ""
    owner: str | None = None
    level: int = 0
    tno: int = -1
    pic: str = ""
    attr: str = ""
    use: str = ""

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        _parse_equip_common(doc, self)
        owner = doc.select_one("span[class='AF']")
        self.owner = text_of(owner) if owner else None
        use_text = ""
        ul = doc.select_one("ul[class='equip']")
        if ul:
            last = ul.find_all(recursive=False)[-1]
            for td in last.select("td"):
                if td.get("class") not in (
                    ["appShipType", "notAppShipType"],
                    ["appShipType", "notAppShipType", "forbiddenShipType"],
                ):
                    use_text += text_of(td)
        self.use = use_text
        return super().parse(doc, command_list)


@dataclass
class EquipData(Data):
    name: str = ""
    type: str = ""
    camp: str = ""
    pic: str = ""
    from_: str = ""
    route: list[str] = field(default_factory=list)
    piece: str = ""

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        active = doc.select("li[class='active']")
        self.camp = text_of(active[-1]) if active else ""
        ul = doc.select_one("ul[class='equip']")
        items = ul.find_all(recursive=False) if ul else []
        if len(items) >= 2:
            self.name = text_of(items[0])
            self.type = text_of(items[1])
            self.pic = abs_or_raw_url(items[1].select_one("img"))
        table = doc.select_one("table[class='table table-bordered']")
        cells = table.select("td") if table else []
        heads = table.select("th") if table else []
        for index, head in enumerate(heads):
            if index >= len(cells):
                break
            label = text_of(head).replace("\n", "")
            value = cells[index]
            if label == "整装获取":
                self.from_ = text_of(value).replace(" ", "\n  ")
            elif label == "图纸获取":
                self.piece = text_of(value).replace(" ", "\n  ")
            elif label == "研发路线":
                self.route.extend(_parse_equip_route(value))
        return super().parse(doc, command_list)

    def plain_text(self) -> str:
        msg = (
            f"{self.name}\n{self.camp}{self.type}\n"
            f"整装获取:\n  {self.from_ or '无'}\n"
            f"设计图获取:\n  {self.piece or '无'}"
        )
        if self.route:
            text_route = [item for item in self.route if not item.startswith("http")]
            msg += "\n研发路线：\n" + "".join(text_route)
        return msg


def _parse_equip_route(cell: Tag) -> list[str]:
    route: list[str] = []
    for child in cell.contents:
        if isinstance(child, Tag):
            if child.name == "img":
                route.append(abs_or_raw_url(child))
            elif child.name in {"a", "span"}:
                img = child.select_one("img")
                if img:
                    route.append(abs_or_raw_url(img))
        elif isinstance(child, NavigableString):
            text = str(child)
            for part in text.replace(">", "\n").splitlines():
                part = part.strip()
                if not part:
                    continue
                if part.startswith("-"):
                    route.append("↓↓↓↓↓↓↓\n")
                else:
                    route.append("================\n")
    return route


@dataclass
class EquipLabelData:
    text: str = " "
    pics: list[str] = field(default_factory=list)
    bg_color: str = "#ffffff"
    font_color: str = "#000000"

    def parse(self, row: Tag) -> EquipLabelData:
        cells = row.find_all(recursive=False)
        if not cells:
            return self
        td = cells[0]
        style = str(td.get("style", ""))
        if "color:red" in style:
            self.font_color = "#ff0000"
        if "background:" in style:
            color = style.split("background:", 1)[1].split(";", 1)[0]
            if color.startswith("#"):
                self.bg_color = color
        self.text = text_of(td) or "   "
        for img in td.select("img"):
            self.pics.append(abs_or_raw_url(img).replace("30px", "60px"))
        return self


@dataclass
class EquipIcon:
    name: str
    url: str


@dataclass
class ShipSpecialEquipData:
    list: list[EquipIcon] = field(default_factory=list)
    msg: str = ""
    recommender: str = ""

    def parse(self, node: Tag) -> ShipSpecialEquipData:
        for img in node.select("img"):
            self.list.append(EquipIcon(str(img.get("alt", "")).split(".")[0], abs_or_raw_url(img)))
        cells = node.select("td")
        if cells:
            self.msg = text_of(cells[-1])
        if len(cells) >= 2:
            self.recommender = text_of(cells[-2])
        return self


@dataclass
class ShipEquipData(Data):
    equip_lists: list[list[EquipLabelData]] = field(
        default_factory=lambda: [[] for _ in range(6)]
    )
    special_equip_list: list[ShipSpecialEquipData] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        rows = doc.select("div[class='row']")
        if len(rows) > 1:
            tables = rows[1].find_all(recursive=False)
            for index, table in enumerate(tables[: len(self.equip_lists)]):
                bodies = table.select("tbody")
                if not bodies:
                    continue
                for tr in bodies[0].find_all(recursive=False):
                    self.equip_lists[index].append(EquipLabelData().parse(tr))
            tabpanel = rows[1].parent
            if isinstance(tabpanel, Tag):
                for child in tabpanel.find_all(recursive=False):
                    class_name = " ".join(child.get("class", []))
                    if "pverecommend" in class_name:
                        self.special_equip_list.append(ShipSpecialEquipData().parse(child))
        return super().parse(doc, command_list)


@dataclass
class DropItem:
    pic: str = ""
    name: str = ""
    color: str = "#ffffff"

    def parse(self, node: Tag) -> DropItem:
        self.pic = abs_or_raw_url(node.select_one("img"))
        if not node.select("span[class='nowrap']"):
            self.name = text_of(node)
            return self
        try:
            link = node.select("a")[0]
            af = node.select("span[class='AF']")[0]
            name1 = str(link.get("title", ""))
            name2 = text_of(af)
            self.color = node.select("span[class='nowrap']")[0].get("style", "").split("color:")[-1]
            self.name = name1 if name1 == name2 else f"{name2}({name1})"
        except Exception:
            self.name = " "
        return self


@dataclass
class DropLine:
    label: str = ""
    drop_item_list: list[DropItem] = field(default_factory=list)

    def parse(self, node: Tag) -> DropLine:
        self.label = text_of(node.select_one("th"))
        cells = node.select("td")
        if cells:
            for item in cells[0].select("span[class='xtb-image']"):
                self.drop_item_list.append(DropItem().parse(item))
        return self


@dataclass
class DropTable:
    drop_line_list: list[DropLine] = field(default_factory=list)

    def parse(self, doc: BeautifulSoup) -> DropTable:
        table = doc.select_one("table[class='table-DropList']")
        if table:
            for tr in table.select("tr"):
                self.drop_line_list.append(DropLine().parse(tr))
        return self


@dataclass
class StageData(Data):
    name: str = ""
    pic: str = ""
    times_min: str = ""
    cost_limit: str = "该关卡没有油耗上限喵"
    level: str = ""
    exp: str = ""
    boss: str = ""
    boss_level: str = ""
    boss_exp: str = ""
    drop_table: DropTable = field(default_factory=DropTable)

    def parse(self, doc: BeautifulSoup, command_list: list[str]) -> Data:
        tables = doc.select("table[class='wikitable']")
        if not tables:
            return super().parse(doc, command_list)
        rows = tables[0].select("tr")
        if rows:
            self.name = _clean_stage_name(text_of(rows[0]).split("：")[0])
        for row in rows:
            if "display:none" in str(row.get("style", "")):
                continue
            label = text_of(row.select_one("th"))
            if "敌舰等级" in label:
                text = text_of(row.select_one("td")).split(" ：")
                self.level = text[0] if text else ""
                for index, img in enumerate(row.select("td img"), start=1):
                    if index < len(text):
                        self.exp += f"{str(img.get('alt', '')).split('.')[0]}:{text[index]}"
            elif "BOSS位置" in label:
                td = row.select_one("td")
                pieces = _html_lines(td)
                for piece in pieces[1:-2]:
                    self.boss += piece + "|||"
                if len(pieces) >= 2:
                    self.boss_level = pieces[-2]
                    self.boss_exp = pieces[-1].split("：")[-1]
            elif "油耗上限" in label:
                self.cost_limit = text_of(row.select_one("td"))
            elif "旗舰刷新" in label:
                self.times_min = text_of(row.select_one("td"))
        if len(tables) > 1:
            self.pic = abs_or_raw_url(tables[1].select_one("img"))
        self.drop_table.parse(doc)
        return super().parse(doc, command_list)


def _clean_stage_name(value: str) -> str:
    return re.sub(r"^[^\w\u4e00-\u9fa5]+", "", value).strip()


def _html_lines(node: Tag | None) -> list[str]:
    if node is None:
        return []
    lines: list[str] = []
    current: list[str] = []
    for child in node.children:
        if isinstance(child, Tag) and child.name == "br":
            line = "".join(current).strip()
            if line:
                lines.append(line)
            current = []
            continue
        current.append(text_of(child) if isinstance(child, Tag) else str(child))
    line = "".join(current).strip()
    if line:
        lines.append(line)
    return lines


@dataclass
class BufferImagesData(Data):
    images: list[Any] = field(default_factory=list)


@dataclass
class DrawResultItem:
    rarity: Literal["UR", "SSR", "SR", "R", "N"] | str
    name: str
    pic: str = ""


@dataclass
class DrawResultData(Data):
    results: list[DrawResultItem] = field(default_factory=list)


@dataclass
class TechPointTableData(Data):
    ship_class: str = ""
    tech_class: str = ""
    page: int = 1
    rows: list[list[str]] = field(default_factory=list)


def normalize_visible(value: str) -> str:
    return "".join(ch for ch in value.lower() if code_type(ch) != 0)


def code_type(ch: str) -> int:
    if "\u4e00" <= ch <= "\u9fa5":
        return 1
    if "0" <= ch <= "9":
        return 2
    if "A" <= ch <= "Z" or "a" <= ch <= "z":
        return 3
    return 0


def _ship_attr_text(cell: Tag) -> str:
    selected = cell.select("span[class='tjmode1']")
    if selected:
        result = text_of(selected[0]).split("→")[-1]
        if result.startswith("{") or not result:
            fallback = cell.select("span[class='tjmode0']")
            result = text_of(fallback[0]).split("→")[-1] if fallback else result
        return result
    return text_of(cell).split("→")[-1]


def _attr_text(node: Tag, tab: int = 0) -> str:
    if node.name == "table":
        row = node.select_one("tr")
        if not row:
            return ""
        cells = row.find_all(recursive=False)
        if len(cells) < 2:
            return "\t" * tab + text_of(cells[0] if cells else None) + ": \n"
        return "\t" * tab + text_of(cells[0]) + ":" + text_of(cells[1]) + "\n"
    if node.name == "li" and node.find(recursive=False):
        child = node.find(recursive=False)
        return _attr_text(child, tab) if isinstance(child, Tag) else ""
    if node.name == "ul":
        return "".join(_attr_text(child, tab + 1) for child in node.find_all(recursive=False))
    return "".join(_attr_text(child, tab) for child in node.find_all(recursive=False))


def _parse_equip_common(doc: BeautifulSoup, target: EquipAttrData | SpecialEquipData) -> None:
    level_map = {
        "text-align:center;font-size:1.2em;background:#dbdcdf": 1,
        "text-align:center;font-size:1.2em;background:#1bb7eb": 2,
        "text-align:center;font-size:1.2em;background:#ae90ef": 3,
        "text-align:center;font-size:1.2em;background:#f9f593": 4,
        "text-align:center;font-size:1.2em;background:linear-gradient(135deg,#59AE6A,#48AE96,#60D9EC,#65A5D5,#9491E0,#C382A4)": 5,
    }
    ul = doc.select_one("ul[class='equip']")
    items = ul.find_all(recursive=False) if ul else []
    if len(items) < 2:
        return
    target.name = text_of(items[0])
    divs = items[1].select("div")
    if isinstance(target, EquipAttrData):
        target.type = text_of(divs[0]) if divs else ""
        target.tag = text_of(divs[1]) if len(divs) > 1 else ""
    bolds = items[1].select("b")
    if bolds:
        text = text_of(bolds[-1])
        if len(text) > 1 and text[1].isdigit():
            target.tno = int(text[1])
    target.pic = abs_or_raw_url(items[1].select_one("img"))
    target.level = level_map.get(str(items[0].get("style", "")), 0)
    for node in items[2:-1]:
        target.attr += _attr_text(node, 0)
    target.attr += "适用舰种"
    if isinstance(target, EquipAttrData) and items:
        first_td = items[-1].select_one("td")
        if first_td:
            for child in first_td.find_all(recursive=False):
                class_name = " ".join(child.get("class", []))
                if class_name in {
                    "appShipType notAppShipType",
                    "appShipType notAppShipType forbiddenShipType",
                }:
                    continue
                sup = child.select("sup")
                name = text_of(child).replace("主", "").replace("副", "").strip()
                if sup:
                    target.use[name] = 1 if "mainAppShipType" in sup[0].get("class", []) else 2
                else:
                    target.use[text_of(child)] = 0
