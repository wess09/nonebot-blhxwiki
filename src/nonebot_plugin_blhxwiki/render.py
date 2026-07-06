from __future__ import annotations

import io
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import configs
from .models import (
    Data,
    EquipAttrData,
    ShipAttrData,
    ShipEquipData,
    SpecialEquipData,
    StageData,
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        configs.common.ttf,
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/simsun.ttc"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _wrap_text(text: str, width: int = 34) -> list[str]:
    lines: list[str] = []
    for raw_line in str(text).splitlines() or [""]:
        if not raw_line:
            lines.append("")
            continue
        lines.extend(textwrap.wrap(raw_line, width=width, replace_whitespace=False) or [raw_line])
    return lines


def _card(title: str, rows: list[tuple[str, str]], width: int = 960) -> Image.Image:
    title_font = _font(34)
    label_font = _font(22)
    value_font = _font(22)
    line_height = 34
    padding = 28
    wrapped_rows: list[tuple[str, list[str]]] = [
        (label, _wrap_text(value, 42)) for label, value in rows if value not in (None, "")
    ]
    height = padding * 2 + 52 + sum(max(1, len(lines)) * line_height + 10 for _, lines in wrapped_rows)
    image = Image.new("RGB", (width, max(height, 240)), (245, 248, 252))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 82), fill=(44, 72, 102))
    draw.text((padding, 22), title, font=title_font, fill=(255, 255, 255))
    y = 100
    for label, lines in wrapped_rows:
        draw.text((padding, y), label, font=label_font, fill=(66, 91, 118))
        x = 180
        for line in lines:
            draw.text((x, y), line, font=value_font, fill=(28, 35, 43))
            y += line_height
        y += 10
    return image


def render_to_png_bytes(data: Data) -> bytes:
    image = render_to_image(data)
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def render_to_image(data: Data) -> Image.Image:
    if isinstance(data, ShipAttrData):
        attrs = [
            ("稀有度", data.level),
            ("阵营/类型", f"{data.camp} {data.type}".strip()),
            ("代号", data.code),
            ("建造时间", data.time),
            ("耐久", data.naijiu),
            ("装甲", data.zhuangjia),
            ("装填", data.zhuangtian),
            ("炮击", data.paoji),
            ("雷击", data.leiji),
            ("机动", data.jidong),
            ("防空", data.fangkong),
            ("航空", data.hangkong),
            ("命中", data.mingzhong),
            ("反潜", data.fanqian),
            ("幸运", data.xingyun),
            ("技能", "\n".join(f"{skill.name}: {skill.detail}" for skill in data.skill)),
            ("获得途径", " / ".join(x for x in [data.normal_from, data.active_from, data.file_from, data.other_from] if x)),
        ]
        return _card(data.name or "舰船属性", attrs, 1080)
    if isinstance(data, EquipAttrData):
        rows = [
            ("类型", data.type),
            ("标签", data.tag),
            ("稀有度", f"T{data.tno} / {data.level}"),
            ("属性", data.attr),
            ("适用舰种", "、".join(data.use.keys())),
        ]
        return _card(data.name or "装备属性", rows)
    if isinstance(data, SpecialEquipData):
        rows = [
            ("所属", data.owner or ""),
            ("稀有度", f"T{data.tno} / {data.level}"),
            ("属性", data.attr),
            ("适用舰种", data.use),
        ]
        return _card(data.name or "特殊兵装", rows)
    if isinstance(data, ShipEquipData):
        rows: list[tuple[str, str]] = []
        for index, equip_list in enumerate(data.equip_lists, start=1):
            values = [item.text for item in equip_list if item.text.strip()]
            if values:
                rows.append((f"槽位 {index}", " / ".join(values)))
        for item in data.special_equip_list:
            values = "、".join(icon.name for icon in item.list)
            rows.append(("特殊配装", f"{values}\n{item.msg}".strip()))
        return _card("配装推荐", rows, 1080)
    if isinstance(data, StageData):
        rows = [
            ("敌舰等级", data.level),
            ("经验", data.exp),
            ("BOSS", data.boss.replace("|||", "\n")),
            ("BOSS等级", data.boss_level),
            ("油耗上限", data.cost_limit),
            ("旗舰刷新", data.times_min),
            ("掉落", "\n".join(f"{line.label}: " + "、".join(item.name for item in line.drop_item_list) for line in data.drop_table.drop_line_list)),
        ]
        return _card(data.name or "关卡信息", rows, 1080)
    return _card("碧蓝航线 Wiki", [("内容", data.plain_text())])
