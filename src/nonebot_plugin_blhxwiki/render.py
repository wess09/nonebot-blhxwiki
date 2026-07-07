from __future__ import annotations

import base64
from dataclasses import dataclass
from html import escape
from mimetypes import guess_type
from pathlib import Path
import re
from urllib.parse import quote
import xml.etree.ElementTree as ET

from .config import configs
from .models import (
    Data,
    DrawResultData,
    DrawResultItem,
    EquipAttrData,
    EquipLabelData,
    HelpData,
    ShipAttrData,
    ShipEquipData,
    SpecialEquipData,
    StageData,
)

MAP_EQUIP_USE = [
    "驱逐",
    "轻巡",
    "重巡",
    "超巡",
    "战巡",
    "战列",
    "轻航",
    "航母",
    "航战",
    "潜母",
    "重炮",
    "潜艇",
    "维修",
    "运输",
    "风帆",
]

MAP_SHIP_RARITY = {
    "海上传奇": 5,
    "超稀有": 4,
    "精锐": 3,
    "稀有": 2,
    "普通": 1,
    "最高方案": 24,
    "决战方案": 25,
}

DRAW_RARITY_COLORS = {
    "UR": "#ff0000",
    "SSR": "#ebd07f",
    "SR": "#8307ff",
    "R": "#1bb7eb",
    "N": "#dbdcdf",
}

ALPHA_50 = "0.1960784314"
ALPHA_127 = "0.4980392157"
ALPHA_200 = "0.7843137255"


@dataclass(frozen=True)
class HtmlRenderDocument:
    html: str
    width: int
    height: int


@dataclass(frozen=True)
class ShipArtPlacement:
    url: str
    left: int
    top: int
    width: int
    height: int
    fallback: bool = False


@dataclass(frozen=True)
class ShipEquipSlot:
    index: int
    title: str
    items: tuple[EquipLabelData, ...]


def build_render_document(data: Data) -> HtmlRenderDocument:
    if isinstance(data, ShipAttrData):
        return _ship_attr_document(data)
    if isinstance(data, EquipAttrData):
        return _equip_attr_document(data)
    if isinstance(data, SpecialEquipData):
        return _special_equip_document(data)
    if isinstance(data, ShipEquipData):
        return _ship_equip_document(data)
    if isinstance(data, StageData):
        return _stage_document(data)
    if isinstance(data, DrawResultData):
        return _draw_result_document(data)
    if isinstance(data, HelpData):
        return _help_document()
    return _plain_document(data.plain_text())


async def render_to_png_bytes(data: Data) -> bytes:
    document = build_render_document(data)
    render_html = _html_renderer()
    return await render_html(
        document.html,
        wait=0,
        full_page=True,
        type="png",
        device_scale_factor=1,
        viewport={"width": document.width, "height": document.height},
    )


def _html_renderer():
    from nonebot import require

    require("nonebot_plugin_htmlrender")
    from nonebot_plugin_htmlrender import html_to_pic

    return html_to_pic


def _page(title: str, body: str, css: str, width: int, height: int | None = None) -> str:
    fixed_height = f"height: {height}px;" if height else "min-height: 1px;"
    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{escape(title)}</title>
  <style>
    {_base_css()}
    html, body {{
      margin: 0;
      width: {width}px;
      {fixed_height}
      overflow: hidden;
      background: transparent;
    }}
    {css}
  </style>
</head>
<body>{body}</body>
</html>"""


def _base_css() -> str:
    project_root = Path(__file__).resolve().parents[2]
    source_font = _file_url(
        _first_existing_path(
            project_root / "SourceHanSans.ttf",
            Path.cwd() / "SourceHanSans.ttf",
            configs.common.ttf,
        )
    )
    number_font = _file_url(
        _first_existing_path(project_root / "number.ttf", Path.cwd() / "number.ttf")
    )
    source_font_face = (
        "@font-face { font-family: 'SourceHan'; src: url('" + source_font + "'); }"
        if source_font
        else ""
    )
    number_font_face = (
        "@font-face { font-family: 'BlhxNumber'; src: url('" + number_font + "'); }"
        if number_font
        else ""
    )
    return f"""
    {source_font_face}
    {number_font_face}
    * {{
      box-sizing: border-box;
    }}
    body {{
      font-family: 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      color: white;
      letter-spacing: 0;
    }}
    img {{
      display: block;
      object-fit: cover;
    }}
    .fit-contain {{
      object-fit: contain;
    }}
    .empty-image {{
      display: flex;
      align-items: center;
      justify-content: center;
      color: rgba(255,255,255,.84);
      background:
        linear-gradient(135deg, rgba(255,255,255,.18), rgba(255,255,255,.02)),
        repeating-linear-gradient(45deg, rgba(0,0,0,.18) 0 8px, rgba(0,0,0,.08) 8px 16px);
      border: 1px solid rgba(255,255,255,.4);
    }}
    .nowrap {{
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .number-font {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    """


def _ship_attr_document(data: ShipAttrData) -> HtmlRenderDocument:
    width = 1280
    height = 720
    rarity = _ship_rarity_no(data)
    background = _asset_url("image", "icon", "rarity", f"bg_{rarity}.png")
    camp = data.camp or "余烬"
    camp_icon = _asset_url("image", "icon", "camp", f"{camp}.png") or _asset_url(
        "image", "icon", "camp", "其他联动.png"
    )
    title_frame = _asset_url("image", "icon", "ship", "title.png")
    type_icon = _asset_url("image", "icon", "ship", f"{data.type}.png")
    ship_art = _ship_art_placement(data)
    attrs = _ship_attrs(data)
    skills = "".join(_ship_skill(skill) for skill in data.skill)
    from_rows = _ship_from_rows(data)
    equip_table = _ship_equip_efficiency_table(data)

    attr_cells = "".join(_ship_attr_cell(index, label, value) for index, label, value in attrs)
    body = f"""
    <main class="ship-card">
      <div class="ship-bg"></div>
      <div class="ship-art">{_image_or_empty(ship_art.url, data.name or '舰船立绘')}</div>
      <div class="camp-icon">{_image_or_empty(camp_icon, camp)}</div>
      <div class="title-frame">{_image_or_empty(title_frame, '')}</div>
      <div class="type-icon">{_image_or_empty(type_icon, data.type)}</div>
      <div class="ship-name nowrap">{_e(data.name or '舰船属性')}</div>
      <div class="ship-code number-font nowrap">{_e(data.code)}</div>
      <section class="ship-side">
        <section class="ship-panel">
          <div class="attr-grid">{attr_cells}</div>
          <div class="skills">{skills}</div>
        </section>
        <table class="ship-source">
          <tr>
            <th>建造时间</th>
            <td>{_number_text(data.time or '无')}</td>
          </tr>
          <tr>
            <th>其他途径</th>
            <td>{from_rows}</td>
          </tr>
        </table>
        {equip_table}
      </section>
    </main>
    """
    css = f"""
    .ship-card {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background:
        linear-gradient(120deg, rgba(245,210,58,.92), rgba(135,152,75,.75)),
        radial-gradient(circle at 22% 46%, rgba(255,255,255,.46), transparent 42%),
        #5f703a;
    }}
    .ship-bg {{
      position: absolute;
      inset: 0;
      background-image: {_css_url(background)};
      background-size: cover;
      background-position: center;
    }}
    .ship-bg::after {{
      content: none;
    }}
    .ship-art {{
      position: absolute;
      left: {ship_art.left}px;
      top: {ship_art.top}px;
      width: {ship_art.width}px;
      height: {ship_art.height}px;
      overflow: visible;
    }}
    .ship-art img {{
      width: 100%;
      height: 100%;
      object-fit: {'cover' if ship_art.fallback else 'fill'};
      object-position: top center;
    }}
    .camp-icon {{
      position: absolute;
      left: 0;
      top: 0;
      width: 160px;
      height: 160px;
    }}
    .camp-icon img {{
      width: 160px;
      height: 160px;
      object-fit: contain;
    }}
    .title-frame {{
      position: absolute;
      left: 150px;
      top: 5px;
      width: 301px;
      height: 94px;
    }}
    .title-frame img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
    }}
    .title-frame .empty-image {{
      border: 0;
      background: rgba(0,0,0,.55);
      clip-path: polygon(0 0, 100% 0, 94% 100%, 0 100%);
    }}
    .type-icon {{
      position: absolute;
      left: 164px;
      top: 30px;
      width: 60px;
      height: 60px;
    }}
    .type-icon img, .type-icon .empty-image {{
      width: 60px;
      height: 60px;
      object-fit: contain;
      font-size: 16px;
    }}
    .ship-name {{
      position: absolute;
      left: 235px;
      top: 38px;
      width: 210px;
      text-align: center;
      font-size: 20px;
      line-height: 28px;
      text-shadow: 0 2px 2px rgba(0,0,0,.65);
    }}
    .ship-code {{
      position: absolute;
      left: 235px;
      top: 69px;
      width: 210px;
      text-align: center;
      font-size: 12px;
      line-height: 18px;
      color: rgba(255,255,255,.9);
      text-shadow: 0 1px 2px rgba(0,0,0,.7);
    }}
    .ship-side {{
      position: absolute;
      left: 680px;
      top: 20px;
      width: 570px;
      max-height: 690px;
      overflow: hidden;
    }}
    .ship-panel {{
      width: 570px;
      min-height: 190px;
      padding: 10px;
      padding-bottom: 0;
      overflow: hidden;
      background: rgba(100,100,100,{ALPHA_50});
      border: 1px solid white;
    }}
    .attr-grid {{
      display: grid;
      grid-template-columns: repeat(3, 177px);
      gap: 5px 10px;
    }}
    .ship-attr {{
      display: grid;
      grid-template-columns: 30px 147px;
      height: 30px;
      min-width: 0;
    }}
    .ship-attr-icon {{
      width: 30px;
      height: 30px;
      background: rgba(0,0,0,{ALPHA_127});
    }}
    .ship-attr-icon img {{
      width: 30px;
      height: 30px;
      object-fit: contain;
    }}
    .ship-attr-body {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-width: 0;
      padding: 2px;
      background: rgba(50,50,50,{ALPHA_127});
      font-size: 20px;
      line-height: 26px;
    }}
    .ship-attr-label {{
      color: #fff;
    }}
    .ship-attr-value {{
      color: #ffff00;
      margin-left: 5px;
    }}
    .skills {{
      margin-top: 10px;
    }}
    .skill {{
      display: grid;
      grid-template-columns: 80px 1fr;
      width: 570px;
      min-height: 80px;
      margin-left: -10px;
      margin-bottom: 0;
      padding: 3px;
      background: rgba(50,50,50,{ALPHA_127});
      border: 1px solid white;
    }}
    .skill-icon {{
      width: 80px;
      height: 80px;
    }}
    .skill-icon img, .skill-icon .empty-image {{
      width: 80px;
      height: 80px;
      object-fit: fill;
      font-size: 13px;
    }}
    .skill-detail {{
      align-self: center;
      position: relative;
      padding: 0 10px;
      font-size: 16px;
      line-height: 22px;
      color: white;
      white-space: normal;
    }}
    .skill-detail-text {{
      color: white;
    }}
    .skill-name {{
      position: absolute;
      left: 10px;
      top: 0;
      color: #ffff00;
    }}
    .ship-source, .equip-efficiency {{
      width: 570px;
      border-collapse: collapse;
      table-layout: fixed;
      background: rgba(50,50,50,{ALPHA_127});
      font-size: 20px;
      line-height: 26px;
    }}
    .ship-source th {{
      width: 100px;
      font-weight: normal;
      color: white;
    }}
    .ship-source th, .ship-source td, .equip-efficiency td {{
      border: 1px solid white;
      text-align: center;
      padding: 0 4px;
      min-height: 26px;
    }}
    .ship-source td {{
      color: white;
    }}
    .equip-efficiency {{
      margin-top: 6px;
      font-size: 18px;
    }}
    .equip-efficiency td {{
      height: 30px;
    }}
    """
    return HtmlRenderDocument(_page(data.name or "舰船属性", body, css, width, height), width, height)


def _equip_attr_document(data: EquipAttrData) -> HtmlRenderDocument:
    return _equip_common_document(
        title=data.name or "装备属性",
        level=data.level,
        tno=data.tno,
        pic=data.pic,
        attr=data.attr,
        type_text=data.type,
        tag_text=data.tag,
        use=data.use,
        owner_text=None,
    )


def _special_equip_document(data: SpecialEquipData) -> HtmlRenderDocument:
    use_map = {name: 0 for name in MAP_EQUIP_USE if name and name in data.use}
    return _equip_common_document(
        title=data.name or "特殊兵装",
        level=data.level,
        tno=data.tno,
        pic=data.pic,
        attr=data.attr,
        type_text=data.owner or "",
        tag_text="专属兵装" if data.owner else "",
        use=use_map,
        owner_text=data.owner,
    )


def _equip_common_document(
    *,
    title: str,
    level: int,
    tno: int,
    pic: str,
    attr: str,
    type_text: str,
    tag_text: str,
    use: dict[str, int],
    owner_text: str | None,
) -> HtmlRenderDocument:
    width = 576
    attr_rows = _equip_attr_rows(attr)
    level_bg_height = _image_height(configs.common.root / "image" / "icon" / "equip" / f"level_{level}.png", 180)
    title_height = 43
    level_bottom = title_height + level_bg_height + 5
    height = max(360, level_bottom + len(attr_rows) * 43 + 175 + 15)
    level_bg = _asset_url("image", "icon", "equip", f"level_{level}.png")
    t_icon = _asset_url("image", "icon", "equip", f"T{tno}.png")
    use_banner = _asset_url("image", "icon", "equip", "use.png")
    resolved_pic = _equip_image_url(title, pic)
    attrs = "".join(_equip_attr_row(label, value, depth, is_desc) for label, value, depth, is_desc in attr_rows)
    special_use = owner_text is not None
    use_grid = "".join(
        _equip_use_item(index, name, use.get(name), special=special_use)
        for index, name in enumerate(MAP_EQUIP_USE, start=1)
        if not special_use or name in use
    )
    type_color = (
        f"rgba(100,100,100,{ALPHA_200})"
        if owner_text
        else ("#0000ff" if type_text in {"设备", "货物", "唯一设备"} else "#ff0000")
    )
    tag_color = "#ff0000" if owner_text else f"rgba(100,100,100,{ALPHA_200})"
    body = f"""
    <main class="equip-card">
      <div class="equip-title{_number_class(title)} nowrap">{_e(title)}</div>
      <div class="level-bg">{_image_or_empty(level_bg, f'Lv{level}')}</div>
      <div class="equip-icon">{_image_or_empty(resolved_pic, title)}</div>
      <div class="t-icon">{_image_or_empty(t_icon, f'T{tno}')}</div>
      <div class="equip-badge equip-type nowrap">{_e(type_text)}</div>
      <div class="equip-badge equip-tag nowrap">{_e(tag_text)}</div>
      <section class="equip-attrs">{attrs}</section>
      <section class="use-grid {'special-use' if special_use else ''}">
        {_image_or_empty(use_banner, '适用舰种') if special_use else ''}
        {use_grid}
      </section>
    </main>
    """
    css = f"""
    .equip-card {{
      position: relative;
      width: {width}px;
      min-height: {height}px;
      padding-top: 0;
      overflow: hidden;
      background: rgba(100,100,100,{ALPHA_200});
    }}
    .equip-card::before {{
      content: none;
    }}
    .equip-title {{
      position: relative;
      height: 43px;
      padding: 3px 12px;
      text-align: center;
      font-size: 30px;
      line-height: 37px;
      background: rgba(0,0,0,{ALPHA_127});
    }}
    .equip-title.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .level-bg {{
      position: relative;
      margin: 0 auto 5px;
      width: 576px;
      height: {level_bg_height}px;
    }}
    .level-bg img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
    }}
    .level-bg .empty-image {{
      width: 100%;
      height: 100%;
      border: 0;
      background:
        linear-gradient(135deg, rgba(255,226,64,.75), rgba(146,93,16,.9)),
        repeating-linear-gradient(135deg, rgba(255,255,255,.2) 0 1px, transparent 1px 36px);
      font-size: 36px;
      text-shadow: 0 2px 2px rgba(0,0,0,.5);
    }}
    .equip-icon {{
      position: absolute;
      left: 224px;
      top: {level_bottom - 180}px;
      width: 128px;
      height: 128px;
      z-index: 2;
    }}
    .equip-icon img, .equip-icon .empty-image {{
      width: 128px;
      height: 128px;
      object-fit: contain;
      font-size: 18px;
    }}
    .t-icon {{
      position: absolute;
      left: 512px;
      top: {level_bottom - 201}px;
      width: 32px;
      height: 45px;
      z-index: 3;
    }}
    .t-icon img, .t-icon .empty-image {{
      width: 32px;
      height: 45px;
      object-fit: contain;
      font-size: 12px;
    }}
    .equip-badge {{
      position: absolute;
      left: 20px;
      z-index: 3;
      width: 100px;
      height: 30px;
      padding: 3px 5px;
      text-align: center;
      font-size: 20px;
      line-height: 24px;
      color: white;
    }}
    .equip-type {{
      top: {level_bottom - 80}px;
      background: {type_color};
    }}
    .equip-tag {{
      top: {level_bottom - 40}px;
      background: {tag_color};
    }}
    .equip-attrs {{
      position: relative;
      z-index: 2;
      padding-top: 0;
    }}
    .equip-row {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 4px;
      min-height: 35px;
      padding: 3px 15px;
      background: rgba(0,0,0,{ALPHA_127});
      font-size: 24px;
      line-height: 29px;
    }}
    .equip-row.depth-1 {{
      margin-left: 15px;
      width: 546px;
    }}
    .equip-row.depth-2 {{
      margin-left: 30px;
      width: 531px;
    }}
    .equip-row.depth-3 {{
      margin-left: 45px;
      width: 516px;
    }}
    .equip-label {{
      color: white;
    }}
    .equip-value {{
      color: #ffff00;
      text-align: right;
      min-width: 80px;
    }}
    .equip-value.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .equip-desc {{
      display: block;
      margin-left: 15px;
      width: 546px;
      padding: 3px 20px;
      color: #00ff00;
      text-align: left;
      white-space: normal;
    }}
    .equip-desc.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .use-grid {{
      position: relative;
      z-index: 2;
      margin: 0 15px 15px;
      padding: 8px 0 0;
      min-height: 152px;
      background: rgba(0,0,0,{ALPHA_127});
    }}
    .use-grid.special-use {{
      display: block;
      padding: 0;
      min-height: 152px;
      background: transparent;
    }}
    .use-grid.special-use > img,
    .use-grid.special-use > .empty-image {{
      width: 546px;
      height: 152px;
      object-fit: fill;
    }}
    .use-item {{
      position: absolute;
      left: var(--use-x);
      top: var(--use-y);
      color: #151515;
      text-align: center;
      font-size: 14px;
      line-height: 18px;
    }}
    .use-item.disabled {{
      opacity: .5;
      color: #333;
    }}
    .use-item img {{
      width: auto;
      height: auto;
    }}
    .use-item.disabled img {{
      opacity: .5;
    }}
    .use-grid.special-use .use-item {{
      border: 0;
      background: transparent;
    }}
    .slot-tag {{
      position: absolute;
      left: -6px;
      top: -6px;
      width: 18px;
      height: 14px;
      color: #fff;
      font-size: 10px;
      font-weight: 700;
      line-height: 14px;
      text-align: center;
      z-index: 2;
      background-size: 100% 100%;
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .slot-main {{
      background: #d64141;
      background-image: {_css_url(_asset_url('image', 'icon', 'equip', 'main.png'))};
    }}
    .slot-sub {{
      background: #4472c4;
      background-image: {_css_url(_asset_url('image', 'icon', 'equip', 'sub.png'))};
    }}
    """
    return HtmlRenderDocument(_page(title, body, css, width, height), width, height)


def _draw_result_document(data: DrawResultData) -> HtmlRenderDocument:
    width = 840
    height = 380
    background = _asset_url("image", "icon", "ship", "draw_bg.png")
    results = (data.results + [DrawResultItem("N", "其他N") for _ in range(10)])[:10]
    items = "".join(_draw_item(index, item) for index, item in enumerate(results))
    body = f"""
    <main class="draw-card">
      <div class="draw-bg"></div>
      <section class="draw-grid">{items}</section>
    </main>
    """
    css = f"""
    .draw-card {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: #202020;
    }}
    .draw-bg {{
      position: absolute;
      inset: 0;
      background-image: {_css_url(background)};
      background-size: 100% 100%;
    }}
    .draw-grid {{
      position: absolute;
      inset: 0;
    }}
    .draw-item {{
      position: absolute;
      left: var(--x);
      top: var(--y);
      width: 90px;
      height: 130px;
    }}
    .draw-icon {{
      width: 96px;
      height: 96px;
      margin: -3px 0 0 -3px;
      padding: 3px;
      background: var(--rarity);
    }}
    .draw-icon img, .draw-icon .empty-image {{
      width: 90px;
      height: 90px;
      object-fit: cover;
      font-size: 46px;
      font-weight: 700;
      background: #333333;
      color: white;
      border: 0;
    }}
    .draw-name {{
      position: absolute;
      left: 45px;
      top: 95px;
      transform: translateX(-50%);
      display: inline-block;
      width: max-content;
      background: rgba(0,0,0,{ALPHA_127});
      color: var(--rarity);
      font-size: 20px;
      line-height: 23px;
      text-align: center;
      white-space: nowrap;
    }}
    .draw-name.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    """
    return HtmlRenderDocument(_page("模拟建造结果", body, css, width, height), width, height)


def _help_document() -> HtmlRenderDocument:
    width = 1280
    height = 720
    background = _asset_url("image", "icon", "ship", "draw_bg.png")
    rarity_sheen = _asset_url("image", "icon", "rarity", "bg_24.png")
    eagle = _asset_url("image", "icon", "camp", "白鹰.png")
    royal = _asset_url("image", "icon", "camp", "皇家.png")
    sakura = _asset_url("image", "icon", "camp", "重樱.png")
    sections = [
        (
            "基础查询",
            [
                ("wiki 拉菲", "舰船属性卡"),
                ("wiki 533mm鱼雷", "装备属性卡"),
                ("wiki 1-1", "关卡掉落"),
                ("wiki 装备一图榜", "榜单图片"),
            ],
        ),
        (
            "舰船扩展",
            [
                ("wiki 拉菲 皮肤", "皮肤列表"),
                ("wiki 拉菲 大图", "本地原图"),
                ("wiki 拉菲 配装", "推荐配装"),
                ("wiki 拉菲 出处", "获得途径"),
                ("wiki 拉菲 评价", "玩家评价"),
                ("wiki 拉菲 科技点", "阵营科技"),
                ("wiki 拉菲 技能", "语音记录"),
            ],
        ),
        (
            "装备与建造",
            [
                ("wiki 五联装533mm鱼雷 出处", "装备来源"),
                ("wiki 大建", "模拟十连"),
                ("wiki 大建 轻池", "指定池建造"),
                ("wiki 建造时间 0:27:00", "按时间查船"),
            ],
        ),
        (
            "群功能",
            [
                ("添加别名 小拉菲 拉菲", "自定义别名"),
                ("猜老婆 / 猜舰娘", "头像猜船"),
                ("/wikiconfig 舰船装备详情 true", "开关装备效率"),
                ("/wikiconfig clear", "清理运行缓存"),
            ],
        ),
    ]
    cards = "".join(
        _help_section(index + 1, title, rows)
        for index, (title, rows) in enumerate(sections)
    )
    body = f"""
    <main class="help-card">
      <div class="help-bg"></div>
      <div class="rarity-sheen"></div>
      <div class="help-grid-lines"></div>
      <div class="camp-watermark">{_image_or_empty(eagle, '白鹰')}</div>
      <header class="help-header">
        <div class="header-emblem">{_image_or_empty(eagle, '碧蓝航线')}</div>
        <div class="help-title">碧蓝航线 Wiki</div>
        <div class="help-subtitle">NoneBot2 指令速查</div>
        <div class="help-badge">COMMAND</div>
      </header>
      <aside class="help-console">
        <div class="console-label">COMMAND DECK</div>
        <div class="console-title">舰队资料查询终端</div>
        <div class="console-main">wiki</div>
        <div class="console-copy">舰船 / 装备 / 关卡 / 建造 / 榜单</div>
        <div class="quick-routes">
          <div><span>01</span><b>wiki 拉菲</b><em>舰船属性</em></div>
          <div><span>02</span><b class="numeric-value">wiki 533 出处</b><em>装备来源</em></div>
          <div><span>03</span><b>wiki 大建 轻池</b><em>模拟建造</em></div>
        </div>
        <div class="camp-strip">
          {_image_or_empty(eagle, '白鹰')}
          {_image_or_empty(royal, '皇家')}
          {_image_or_empty(sakura, '重樱')}
        </div>
      </aside>
      <section class="command-grid">{cards}</section>
      <div class="help-footer"><span>装备名中的空格可以用 _ 代替</span><span>发送 wiki / 帮助 / 指令 可再次打开此页</span></div>
    </main>
    """
    css = f"""
    .help-card {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: #071729;
      color: #fff;
    }}
    .help-bg {{
      position: absolute;
      inset: 0;
      background-image: {_css_url(background)};
      background-size: cover;
      background-position: center;
      opacity: .98;
    }}
    .help-bg::after {{
      content: "";
      position: absolute;
      inset: 0;
      background:
        linear-gradient(90deg, rgba(7,17,34,.92) 0%, rgba(7,20,38,.66) 35%, rgba(8,20,36,.86) 100%),
        linear-gradient(160deg, rgba(47,175,216,.22), transparent 46%),
        linear-gradient(22deg, transparent 0 55%, rgba(218,181,78,.28) 55% 61%, transparent 61%);
    }}
    .rarity-sheen {{
      position: absolute;
      inset: 0;
      background-image: {_css_url(rarity_sheen)};
      background-size: cover;
      background-position: center;
      opacity: .16;
      mix-blend-mode: screen;
    }}
    .help-grid-lines {{
      position: absolute;
      inset: 0;
      background:
        linear-gradient(rgba(118,202,232,.08) 1px, transparent 1px),
        linear-gradient(90deg, rgba(118,202,232,.08) 1px, transparent 1px);
      background-size: 80px 80px;
      opacity: .72;
      mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent);
    }}
    .camp-mark {{
      position: absolute;
      left: 0;
      top: 0;
      width: 170px;
      height: 170px;
      opacity: .9;
    }}
    .camp-mark img {{
      width: 170px;
      height: 170px;
      object-fit: contain;
    }}
    .camp-watermark {{
      position: absolute;
      left: -78px;
      top: -82px;
      width: 370px;
      height: 358px;
      opacity: .16;
      filter: drop-shadow(0 8px 20px rgba(0,0,0,.45));
    }}
    .camp-watermark img {{
      width: 370px;
      height: 358px;
      object-fit: contain;
    }}
    .help-header {{
      position: absolute;
      left: 42px;
      top: 26px;
      width: 1196px;
      height: 88px;
      border-top: 2px solid rgba(240,248,255,.92);
      border-bottom: 1px solid rgba(240,248,255,.7);
      background:
        linear-gradient(90deg, rgba(5,13,25,.76), rgba(25,61,82,.35) 46%, rgba(218,181,78,.13)),
        linear-gradient(180deg, rgba(255,255,255,.11), transparent);
      box-shadow: 0 16px 38px rgba(0,0,0,.24);
    }}
    .header-emblem {{
      position: absolute;
      left: 22px;
      top: 10px;
      width: 70px;
      height: 68px;
      opacity: .94;
      filter: drop-shadow(0 4px 10px rgba(0,0,0,.45));
    }}
    .header-emblem img, .header-emblem .empty-image {{
      width: 70px;
      height: 68px;
      object-fit: contain;
      font-size: 12px;
    }}
    .help-title {{
      position: absolute;
      left: 108px;
      top: 18px;
      width: 360px;
      font-size: 34px;
      line-height: 38px;
      font-weight: 700;
      text-shadow: 0 3px 0 rgba(0,0,0,.55), 0 0 16px rgba(90,210,255,.28);
    }}
    .help-subtitle {{
      position: absolute;
      left: 111px;
      top: 57px;
      width: 360px;
      font-size: 16px;
      line-height: 20px;
      color: rgba(220,245,255,.92);
      text-shadow: 0 1px 2px rgba(0,0,0,.7);
    }}
    .help-badge {{
      position: absolute;
      right: 26px;
      top: 22px;
      width: 160px;
      height: 40px;
      border: 1px solid rgba(255,255,255,.74);
      background: rgba(5,13,25,.45);
      color: #f6d36c;
      font-size: 22px;
      line-height: 38px;
      text-align: center;
      font-weight: 700;
      box-shadow: inset 0 0 20px rgba(93,211,255,.12);
    }}
    .help-console {{
      position: absolute;
      left: 50px;
      top: 142px;
      width: 328px;
      height: 486px;
      padding: 24px 22px 20px;
      border: 1px solid rgba(240,248,255,.72);
      background:
        linear-gradient(180deg, rgba(255,255,255,.13), rgba(255,255,255,.04)),
        linear-gradient(135deg, rgba(29,102,132,.72), rgba(10,20,36,.78));
      box-shadow: 0 18px 42px rgba(0,0,0,.32), inset 0 0 0 1px rgba(92,210,255,.12);
    }}
    .help-console::before {{
      content: "";
      position: absolute;
      left: 16px;
      top: 16px;
      right: 16px;
      height: 4px;
      background: linear-gradient(90deg, #53d7ff, #f1cf67 54%, transparent);
    }}
    .console-label {{
      margin-top: 8px;
      color: #67dfff;
      font-size: 15px;
      line-height: 20px;
      font-weight: 700;
    }}
    .console-title {{
      margin-top: 2px;
      color: rgba(255,255,255,.92);
      font-size: 25px;
      line-height: 34px;
      font-weight: 700;
    }}
    .console-main {{
      margin-top: 18px;
      height: 104px;
      border-top: 1px solid rgba(255,255,255,.65);
      border-bottom: 1px solid rgba(255,255,255,.48);
      color: #fff;
      font-size: 76px;
      line-height: 100px;
      font-weight: 700;
      text-shadow: 0 5px 0 rgba(0,0,0,.42), 0 0 28px rgba(83,215,255,.34);
    }}
    .console-copy {{
      padding: 12px 0 16px;
      color: rgba(226,246,255,.88);
      font-size: 18px;
      line-height: 26px;
    }}
    .quick-routes {{
      border-top: 1px solid rgba(255,255,255,.36);
    }}
    .quick-routes div {{
      display: grid;
      grid-template-columns: 38px 1fr;
      grid-template-rows: 24px 19px;
      min-height: 48px;
      padding: 8px 0 5px;
      border-bottom: 1px solid rgba(255,255,255,.18);
    }}
    .quick-routes span {{
      grid-row: 1 / 3;
      color: #f5d777;
      font-size: 18px;
      line-height: 38px;
      font-weight: 700;
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .quick-routes b {{
      min-width: 0;
      color: #fff;
      font-size: 20px;
      line-height: 24px;
      font-weight: 700;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .quick-routes b.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .quick-routes em {{
      color: rgba(207,238,250,.78);
      font-size: 15px;
      line-height: 19px;
      font-style: normal;
    }}
    .camp-strip {{
      position: absolute;
      left: 20px;
      right: 20px;
      bottom: 18px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      height: 54px;
      border-top: 1px solid rgba(255,255,255,.28);
    }}
    .camp-strip img, .camp-strip .empty-image {{
      width: 52px;
      height: 50px;
      object-fit: contain;
      opacity: .88;
    }}
    .command-grid {{
      position: absolute;
      left: 410px;
      top: 142px;
      width: 818px;
      display: grid;
      grid-template-columns: repeat(2, 400px);
      gap: 18px 18px;
      align-items: start;
    }}
    .help-section {{
      position: relative;
      overflow: hidden;
      min-height: 176px;
      border: 1px solid rgba(232,246,255,.76);
      background:
        linear-gradient(180deg, rgba(255,255,255,.12), rgba(255,255,255,.03)),
        rgba(9,22,38,.72);
      box-shadow: 0 14px 32px rgba(0,0,0,.28), inset 0 0 0 1px rgba(88,202,235,.12);
    }}
    .help-section::before {{
      content: "";
      position: absolute;
      left: 0;
      top: 0;
      width: 6px;
      height: 100%;
      background: linear-gradient(#55d9ff, #f4d36f);
    }}
    .help-section::after {{
      content: "";
      position: absolute;
      right: -46px;
      top: -50px;
      width: 160px;
      height: 160px;
      border: 1px solid rgba(255,255,255,.14);
      transform: rotate(45deg);
    }}
    .help-section-title {{
      position: relative;
      display: flex;
      align-items: center;
      height: 54px;
      padding: 8px 14px 8px 66px;
      background:
        linear-gradient(90deg, rgba(0,0,0,.48), rgba(20,72,98,.28), transparent),
        rgba(0,0,0,{ALPHA_127});
      color: #ffffff;
      font-size: 24px;
      line-height: 32px;
      font-weight: 700;
      text-shadow: 0 2px 2px rgba(0,0,0,.6);
    }}
    .section-mark {{
      position: absolute;
      left: 16px;
      top: 11px;
      width: 34px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      border: 1px solid rgba(246,212,111,.62);
      background: rgba(246,212,111,.14);
      color: #f8dc77;
      font-size: 18px;
      line-height: 30px;
      font-weight: 700;
      box-shadow: inset 0 0 12px rgba(246,212,111,.08);
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .help-row {{
      position: relative;
      z-index: 1;
      display: flex;
      align-items: center;
      min-height: 34px;
      padding: 0 12px 0 16px;
      border-top: 1px solid rgba(255,255,255,.18);
      background: rgba(8,18,31,.42);
      font-size: 18px;
      line-height: 28px;
    }}
    .help-row:nth-child(odd) {{
      background: rgba(34,78,101,.24);
    }}
    .help-command {{
      min-width: 0;
      flex: 1 1 auto;
      padding-right: 12px;
      color: #fff;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      font-weight: 700;
      text-shadow: 0 1px 2px rgba(0,0,0,.58);
    }}
    .help-command.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .help-desc {{
      flex: 0 0 108px;
      min-width: 108px;
      height: 24px;
      padding: 0 8px;
      border: 1px solid rgba(246,212,111,.5);
      background: rgba(246,212,111,.12);
      color: #f8dc77;
      text-align: right;
      white-space: nowrap;
      font-size: 16px;
      line-height: 22px;
      font-weight: 700;
    }}
    .help-footer {{
      position: absolute;
      left: 50px;
      bottom: 30px;
      width: 1178px;
      height: 42px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 0 22px;
      background:
        linear-gradient(90deg, rgba(85,217,255,.18), rgba(0,0,0,.46), rgba(246,212,111,.18)),
        rgba(0,0,0,{ALPHA_127});
      border: 1px solid rgba(255,255,255,.72);
      color: #fff;
      font-size: 20px;
      line-height: 40px;
      box-shadow: 0 10px 24px rgba(0,0,0,.22);
    }}
    """
    return HtmlRenderDocument(_page("碧蓝航线 Wiki 帮助", body, css, width, height), width, height)


def _help_section(index: int, title: str, rows: list[tuple[str, str]]) -> str:
    rendered_rows = "".join(
        "<div class='help-row'>"
        f"<div class='help-command{_number_class(command)}'>{_e(command)}</div>"
        f"<div class='help-desc'>{_e(desc)}</div>"
        "</div>"
        for command, desc in rows
    )
    return f"""
    <section class="help-section">
      <div class="help-section-title">
        <div class="section-mark">0{index}</div>
        <span>{_e(title)}</span>
      </div>
      {rendered_rows}
    </section>
    """


def _stage_document(data: StageData) -> HtmlRenderDocument:
    width = 1280
    drops = sum(max(1, len(line.drop_item_list) // 6 + 1) * 52 for line in data.drop_table.drop_line_list)
    height = max(560, 360 + drops)
    map_image = _image_url(data.pic)
    boss_text = "\n".join(piece for piece in data.boss.split("|||") if piece)
    drop_rows = "".join(_drop_line(line.label, line.drop_item_list) for line in data.drop_table.drop_line_list)
    stage_background = _asset_url('image', 'icon', 'others', 'stage_bg.png')
    body = f"""
    <main class="stage-card">
      <div class="stage-top">
        <section class="stage-table">
          <div class="stage-title{_number_class(data.name)}">{_e(data.name or '关卡信息')}</div>
          {_stage_label_value('旗舰刷新', data.times_min)}
          {_stage_label_value('敌舰等级', data.level)}
          {_stage_label_value('敌舰经验', data.exp)}
          {_stage_label_value('BOSS', boss_text)}
          {_stage_label_value('BOSS等级', data.boss_level)}
          {_stage_label_value('BOSS经验', data.boss_exp)}
          {_stage_label_value('油耗上限', data.cost_limit)}
          <div class="stage-note">*彩蛋掉落暂时不显示</div>
        </section>
        <aside class="stage-map">{_image_or_empty(map_image, '关卡地图')}</aside>
      </div>
      <section class="drops">
        {drop_rows or '<div class="drop-empty">暂无掉落数据</div>'}
      </section>
    </main>
    """
    css = f"""
    .stage-card {{
      position: relative;
      width: {width}px;
      min-height: {height}px;
      padding: 0;
      background: #404040;
      {f"background-image: {_css_url(stage_background)};" if stage_background else ""}
      background-size: 100% 100%;
      overflow: hidden;
    }}
    .stage-top {{
      display: flex;
      align-items: flex-start;
      gap: 20px;
      padding: 20px 20px 0;
      width: {width}px;
    }}
    .stage-table {{
      width: 690px;
      flex: 0 0 690px;
      color: white;
      font-size: 24px;
      line-height: 29px;
    }}
    .stage-title {{
      height: 52px;
      border-top: 1px solid white;
      border-bottom: 1px solid white;
      text-align: center;
      font-size: 40px;
      line-height: 50px;
      font-weight: 400;
    }}
    .stage-title.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .stage-row {{
      position: relative;
      min-height: 40px;
      border-bottom: 1px solid white;
      background: rgba(100,100,100,{ALPHA_50});
    }}
    .stage-label {{
      position: absolute;
      left: 0;
      top: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 150px;
      height: 100%;
    }}
    .stage-value {{
      min-height: 39px;
      margin-left: 152px;
      padding: 5px 0;
      white-space: pre-wrap;
    }}
    .stage-value.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .stage-note {{
      margin-top: 2px;
      font-size: 16px;
      line-height: 20px;
    }}
    .stage-map {{
      width: 530px;
      flex: 0 0 530px;
    }}
    .stage-map img, .stage-map .empty-image {{
      width: 530px;
      height: auto;
      object-fit: fill;
    }}
    .drops {{
      margin: 20px 0 0 20px;
      width: 1240px;
      border-top: 1px solid white;
      color: white;
      font-size: 20px;
    }}
    .drop-line {{
      position: relative;
      min-height: 51px;
      border-bottom: 1px solid white;
      background: rgba(100,100,100,{ALPHA_50});
    }}
    .drop-label {{
      position: absolute;
      left: 0;
      top: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 100px;
      height: 100%;
      min-height: 50px;
    }}
    .drop-items {{
      margin-left: 100px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 5px 2px;
      padding: 5px 0;
      min-height: 50px;
    }}
    .drop-item {{
      display: inline-flex;
      align-items: center;
      height: 40px;
      margin-right: 4px;
      white-space: nowrap;
    }}
    .drop-item.numeric-value {{
      font-family: 'BlhxNumber', 'SourceHan', 'Microsoft YaHei', 'SimHei', sans-serif;
      font-variant-numeric: tabular-nums;
    }}
    .drop-item img, .drop-icon-empty {{
      width: 40px;
      height: 40px;
      object-fit: contain;
      margin-right: 2px;
    }}
    .drop-icon-empty {{
      display: inline-block;
      background: rgba(255,255,255,.18);
      border: 1px solid rgba(255,255,255,.35);
    }}
    .drop-empty {{
      padding: 15px;
      background: rgba(100,100,100,{ALPHA_50});
      border-bottom: 1px solid white;
    }}
    """
    return HtmlRenderDocument(_page(data.name or "关卡信息", body, css, width, height), width, height)


def _ship_equip_document(data: ShipEquipData) -> HtmlRenderDocument:
    width = 1280
    slots = _ship_equip_slots(data)
    recommendations = _ship_equip_recommendations(data, slots)
    height = _ship_equip_document_height(recommendations, data.special_equip_list)
    avatar = _ship_equip_avatar_url(data)
    background = _asset_url("image", "icon", "ship", "draw_bg.png")
    camp_mark = _asset_url("image", "icon", "camp", "白鹰.png")
    level_2 = _asset_url("image", "icon", "equip", "level_2.png")
    level_3 = _asset_url("image", "icon", "equip", "level_3.png")
    level_4 = _asset_url("image", "icon", "equip", "level_4.png")
    level_5 = _asset_url("image", "icon", "equip", "level_5.png")
    slots_html = "".join(_ship_equip_slot(slot) for slot in slots)
    recommendations_html = "".join(
        _ship_equip_recommendation_column(title, items) for title, items in recommendations
    )
    notes = "".join(_ship_equip_special_note(item) for item in data.special_equip_list)
    body = f"""
    <main class="ship-equip-card" style="height:{height}px">
      <div class="scene-bg"></div>
      <div class="scene-light scene-light-a"></div>
      <div class="scene-light scene-light-b"></div>
      <div class="dock-diagonal"></div>
      <div class="camp-watermark">{_image_or_empty(camp_mark, '阵营')}</div>
      <aside class="ship-sidebar">
        <div class="sidebar-rail"></div>
        <div class="ship-avatar-frame">
          <div class="ship-avatar">{_image_or_empty(avatar, _ship_equip_ship_name(data))}</div>
        </div>
        <div class="side-callout">EQUIP</div>
        <div class="side-tab active"><span></span>装备</div>
      </aside>
      <section class="equip-content">
        <header class="equip-header">
          <div class="header-title">
            <div class="english-title">EQUIPMENT SETUP</div>
            <div class="cn-title">装备栏</div>
          </div>
          <div class="ship-name"><span>SELECTED</span>{_e(_ship_equip_ship_name(data))}</div>
        </header>
        <section class="slot-panel">
          <div class="panel-edge">LOADOUT</div>
          <div class="slot-grid">{slots_html}</div>
        </section>
        <section class="recommend-panel">
          <div class="panel-title">
            <span>推荐方案</span>
            <span>PVE RECOMMENDATION</span>
          </div>
          <div class="recommend-grid">{recommendations_html}</div>
          <div class="special-notes">{notes}</div>
        </section>
      </section>
    </main>
    """
    css = f"""
    .ship-equip-card {{
      position: relative;
      width: {width}px;
      height: {height}px;
      padding: 0;
      --equip-level-2: {_css_url(level_2)};
      --equip-level-3: {_css_url(level_3)};
      --equip-level-4: {_css_url(level_4)};
      --equip-level-5: {_css_url(level_5)};
      color: #f5fbff;
      overflow: hidden;
      background: #061724;
      isolation: isolate;
    }}
    .rarity-gold {{
      --slot-accent: #f7d85a;
      --slot-rarity: var(--equip-level-5);
      --item-accent: #f2d34a;
      --item-rarity: var(--equip-level-5);
    }}
    .rarity-purple {{
      --slot-accent: #b99bff;
      --slot-rarity: var(--equip-level-4);
      --item-accent: #a987ff;
      --item-rarity: var(--equip-level-4);
    }}
    .rarity-blue {{
      --slot-accent: #58d6ff;
      --slot-rarity: var(--equip-level-3);
      --item-accent: #58d6ff;
      --item-rarity: var(--equip-level-3);
    }}
    .rarity-gray {{
      --slot-accent: #b7d7e6;
      --slot-rarity: var(--equip-level-2);
      --item-accent: #b7d7e6;
      --item-rarity: var(--equip-level-2);
    }}
    .rarity-red {{
      --slot-accent: #ff6d65;
      --slot-rarity: var(--equip-level-5);
      --item-accent: #ff6d65;
      --item-rarity: var(--equip-level-5);
    }}
    .scene-bg {{
      position: absolute;
      inset: 0;
      background-image:
        linear-gradient(90deg, rgba(3,13,23,.98) 0 178px, rgba(7,31,49,.68) 179px 42%, rgba(126,210,231,.28) 72%, rgba(236,250,255,.46) 100%),
        linear-gradient(180deg, rgba(2,20,34,.34), rgba(2,17,30,.62)),
        linear-gradient(125deg, rgba(44,218,255,.32) 0 11%, transparent 11.4% 74%, rgba(255,255,255,.24) 74.3% 78%, transparent 78.4%),
        {_css_url(background)};
      background-size: cover;
      background-position: center;
    }}
    .scene-bg::before {{
      content: "";
      position: absolute;
      inset: 0;
      background:
        repeating-linear-gradient(0deg, rgba(122,224,255,.13) 0 1px, transparent 1px 54px),
        repeating-linear-gradient(90deg, rgba(122,224,255,.11) 0 1px, transparent 1px 54px);
      opacity: .42;
      mask-image: linear-gradient(90deg, transparent 0, #000 13%, #000 94%, transparent 100%);
    }}
    .scene-bg::after {{
      content: "";
      position: absolute;
      inset: 0;
      background:
        linear-gradient(115deg, transparent 0 47%, rgba(255,255,255,.22) 47.3% 49%, transparent 49.4%),
        linear-gradient(115deg, transparent 0 72%, rgba(42,209,246,.30) 72.2% 76%, transparent 76.3%);
      opacity: .78;
    }}
    .scene-light {{
      position: absolute;
      top: -80px;
      bottom: -120px;
      width: 210px;
      background: linear-gradient(90deg, transparent, rgba(255,255,255,.72), transparent);
      transform: skewX(-32deg);
      opacity: .58;
    }}
    .scene-light-a {{
      left: 690px;
    }}
    .scene-light-b {{
      left: 920px;
      opacity: .28;
    }}
    .dock-diagonal {{
      position: absolute;
      z-index: 0;
      right: -86px;
      top: 0;
      width: 520px;
      height: 190px;
      background:
        linear-gradient(113deg, transparent 0 45%, rgba(31,181,216,.74) 45.4% 64%, rgba(255,255,255,.76) 64.4% 65.3%, transparent 65.7%),
        linear-gradient(113deg, transparent 0 72%, rgba(25,111,145,.34) 72.4% 100%);
      opacity: .9;
    }}
    .camp-watermark {{
      position: absolute;
      right: 58px;
      top: 102px;
      width: 330px;
      height: 330px;
      opacity: .13;
      filter: drop-shadow(0 10px 24px rgba(0,0,0,.28));
    }}
    .camp-watermark img, .camp-watermark .empty-image {{
      width: 330px;
      height: 330px;
      object-fit: contain;
    }}
    .ship-sidebar {{
      position: relative;
      z-index: 1;
      float: left;
      width: 176px;
      min-height: {height}px;
      padding: 32px 18px 0 24px;
      background:
        linear-gradient(180deg, rgba(2,13,24,.98), rgba(4,28,47,.95)),
        linear-gradient(115deg, rgba(62,207,246,.20) 0 38%, transparent 38.5%);
      border-right: 2px solid rgba(96,223,255,.82);
      box-shadow: inset -22px 0 38px rgba(0,0,0,.36), 10px 0 28px rgba(3,24,40,.24);
    }}
    .sidebar-rail {{
      position: absolute;
      left: 0;
      top: 0;
      width: 9px;
      height: 100%;
      background: linear-gradient(180deg, #53dfff, rgba(83,223,255,.08));
      box-shadow: 0 0 18px rgba(83,223,255,.5);
    }}
    .ship-avatar-frame {{
      width: 114px;
      height: 114px;
      margin: 0 auto 42px;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      transform: rotate(45deg);
      background: linear-gradient(135deg, #ffffff, #7ee0ff);
      border: 4px solid rgba(239,253,255,.95);
      box-shadow:
        0 0 0 5px rgba(50,190,235,.58),
        0 0 0 10px rgba(7,74,102,.68),
        0 13px 30px rgba(0,0,0,.42);
    }}
    .ship-avatar {{
      width: 160px;
      height: 160px;
      transform: rotate(-45deg);
    }}
    .ship-avatar img, .ship-avatar .empty-image {{
      width: 160px;
      height: 160px;
      object-fit: contain;
      background: rgba(255,255,255,.12);
    }}
    .side-callout {{
      height: 22px;
      margin: -16px 0 14px;
      color: rgba(145,230,255,.72);
      font-size: 13px;
      line-height: 22px;
      font-weight: 800;
      text-align: center;
    }}
    .side-tab {{
      height: 58px;
      margin: 0 0 14px;
      padding-left: 20px;
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 25px;
      font-weight: 900;
      color: #053246;
      background:
        linear-gradient(135deg, #f8fdff 0 74%, #9be4fb 74.4%),
        #c6effc;
      border-left: 6px solid #40d8ff;
      box-shadow: 8px 8px 0 rgba(0,0,0,.34), inset 0 -3px 0 rgba(28,168,205,.36);
      clip-path: polygon(0 0, 100% 0, calc(100% - 26px) 100%, 0 100%);
    }}
    .side-tab span {{
      width: 12px;
      height: 12px;
      transform: rotate(45deg);
      background: #27bde8;
      box-shadow: 0 0 0 2px rgba(255,255,255,.9);
    }}
    .equip-content {{
      position: relative;
      z-index: 1;
      margin-left: 176px;
      min-height: {height}px;
      padding: 28px 28px 30px 26px;
    }}
    .equip-header {{
      position: relative;
      height: 74px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 22px 0 26px;
      background:
        linear-gradient(112deg, rgba(4,34,54,.98) 0 72%, rgba(52,185,216,.86) 72.3%),
        rgba(12,72,98,.92);
      border-left: 7px solid #74dfff;
      border-bottom: 3px solid rgba(244,253,255,.9);
      box-shadow: 0 14px 24px rgba(0,0,0,.26);
      clip-path: polygon(0 0, 100% 0, calc(100% - 24px) 100%, 0 100%);
    }}
    .equip-header::before {{
      content: "";
      position: absolute;
      left: 0;
      right: 24px;
      top: 0;
      height: 4px;
      background: linear-gradient(90deg, #76e6ff, transparent 74%);
    }}
    .header-title {{
      transform: skewX(-8deg);
    }}
    .english-title {{
      color: rgba(205,240,255,.66);
      font-size: 15px;
      line-height: 17px;
      font-weight: 900;
    }}
    .cn-title {{
      color: #ffffff;
      font-size: 34px;
      line-height: 38px;
      font-weight: 900;
      text-shadow: 0 3px 0 rgba(0,0,0,.35);
    }}
    .ship-name {{
      min-width: 160px;
      height: 54px;
      padding: 5px 24px 0;
      color: #06384d;
      text-align: center;
      font-size: 26px;
      line-height: 26px;
      font-weight: 900;
      background: linear-gradient(180deg, #f9feff, #bceafa);
      border: 2px solid rgba(255,255,255,.92);
      box-shadow: 6px 6px 0 rgba(0,0,0,.22);
      clip-path: polygon(12px 0, 100% 0, 100% 100%, 0 100%, 0 12px);
    }}
    .ship-name span {{
      display: block;
      color: rgba(6,56,77,.58);
      font-size: 11px;
      line-height: 14px;
      font-weight: 900;
    }}
    .slot-panel, .recommend-panel {{
      margin-top: 18px;
      background:
        linear-gradient(180deg, rgba(10,54,76,.78), rgba(5,35,56,.68)),
        linear-gradient(135deg, rgba(255,255,255,.16), rgba(255,255,255,.04));
      border: 1px solid rgba(149,235,255,.85);
      box-shadow:
        0 14px 30px rgba(0,0,0,.28),
        inset 0 0 0 1px rgba(255,255,255,.34),
        inset 0 0 28px rgba(55,190,225,.18);
      clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 0 100%);
    }}
    .slot-panel {{
      position: relative;
      padding: 19px 18px 17px;
    }}
    .panel-edge {{
      position: absolute;
      right: 22px;
      top: -1px;
      height: 22px;
      padding: 0 12px;
      color: rgba(230,250,255,.76);
      font-size: 12px;
      line-height: 22px;
      font-weight: 900;
      background: rgba(13,83,112,.72);
      border-left: 1px solid rgba(141,231,255,.68);
    }}
    .slot-grid {{
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      gap: 10px;
    }}
    .equip-slot {{
      position: relative;
      min-height: 166px;
      background:
        linear-gradient(180deg, rgba(232,250,255,.18), rgba(4,31,48,.86)),
        linear-gradient(135deg, rgba(63,205,239,.22), rgba(255,255,255,.05));
      border: 1px solid rgba(149,235,255,.72);
      color: #eefcff;
      box-shadow:
        inset 0 0 0 1px rgba(255,255,255,.28),
        inset 0 -18px 28px rgba(0,0,0,.18),
        0 5px 0 rgba(2,20,32,.32);
      clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
    }}
    .equip-slot::after {{
      content: "";
      position: absolute;
      left: 8px;
      right: 8px;
      bottom: 7px;
      height: 2px;
      background: linear-gradient(90deg, transparent, var(--slot-accent), transparent);
      opacity: .72;
    }}
    .slot-head {{
      height: 38px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-size: 20px;
      font-weight: 900;
      background:
        linear-gradient(90deg, rgba(7,70,98,.95), rgba(41,181,215,.92)),
        #269cc3;
      border-bottom: 2px solid rgba(140,232,255,.84);
      text-shadow: 0 2px 0 rgba(0,0,0,.24);
    }}
    .slot-body {{
      min-height: 128px;
      padding: 10px 8px 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 7px;
    }}
    .slot-icon-strip {{
      min-height: 64px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 5px;
    }}
    .slot-icon {{
      width: 68px;
      height: 68px;
      display: flex;
      align-items: center;
      justify-content: center;
      background-image:
        linear-gradient(180deg, rgba(255,255,255,.15), rgba(3,26,43,.08)),
        var(--slot-rarity);
      background-size: cover;
      background-position: center;
      border: 2px solid rgba(255,255,255,.92);
      box-shadow:
        0 0 0 2px var(--slot-accent),
        0 6px 12px rgba(0,0,0,.24),
        inset 0 0 0 1px rgba(255,255,255,.38);
      clip-path: polygon(0 0, calc(100% - 8px) 0, 100% 8px, 100% 100%, 0 100%);
    }}
    .slot-icon img, .slot-icon .empty-image {{
      width: 58px;
      height: 58px;
      object-fit: contain;
      color: #174159;
      font-size: 12px;
      line-height: 14px;
      text-align: center;
    }}
    .slot-empty {{
      color: rgba(216,245,255,.62);
      font-size: 16px;
    }}
    .slot-caption {{
      width: 100%;
      min-height: 38px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: #f3fdff;
      font-size: 17px;
      line-height: 19px;
      font-weight: 900;
      text-align: center;
      white-space: normal;
      overflow-wrap: anywhere;
      text-shadow: 0 2px 0 rgba(0,0,0,.34);
    }}
    .recommend-panel {{
      position: relative;
      padding: 0 16px 16px;
      color: #eefcff;
    }}
    .panel-title {{
      height: 54px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      color: #ffffff;
      margin: 0 -16px 14px;
      padding: 0 18px 0 22px;
      background:
        linear-gradient(105deg, rgba(5,38,59,.98) 0 70%, rgba(48,180,214,.92) 70.5%),
        #164765;
      border-bottom: 3px solid rgba(151,235,255,.95);
      font-size: 18px;
      font-weight: 900;
      text-shadow: 0 2px 0 rgba(0,0,0,.25);
      clip-path: polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 0 100%);
    }}
    .panel-title span:first-child {{
      font-size: 28px;
      font-weight: 900;
    }}
    .recommend-grid {{
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 10px;
      align-items: stretch;
    }}
    .recommend-column {{
      min-height: 100%;
      background:
        linear-gradient(180deg, rgba(10,62,87,.82), rgba(4,38,60,.58)),
        linear-gradient(135deg, rgba(255,255,255,.12), rgba(255,255,255,.02));
      border: 1px solid rgba(133,225,249,.72);
      box-shadow:
        inset 0 0 0 1px rgba(255,255,255,.26),
        inset 0 -18px 24px rgba(0,0,0,.14),
        0 6px 0 rgba(2,20,34,.24);
      clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
    }}
    .recommend-title {{
      min-height: 34px;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 5px 6px;
      color: #ffffff;
      font-size: 17px;
      line-height: 20px;
      font-weight: 900;
      text-align: center;
      background:
        linear-gradient(90deg, rgba(8,82,114,.96), rgba(43,189,223,.90)),
        #1a6f91;
      border-bottom: 2px solid rgba(147,235,255,.82);
      text-shadow: 0 2px 0 rgba(0,0,0,.28);
    }}
    .recommend-list {{
      padding: 8px 6px 10px;
      display: flex;
      flex-direction: column;
      gap: 7px;
    }}
    .recommend-item {{
      position: relative;
      min-height: 132px;
      display: flex;
      flex-direction: column;
      gap: 7px;
      padding: 8px 7px 9px;
      background:
        linear-gradient(180deg, rgba(255,255,255,.12), rgba(2,24,39,.24)),
        var(--item-bg);
      border: 1px solid var(--item-accent);
      color: var(--item-font);
      box-shadow:
        inset 0 0 0 1px rgba(255,255,255,.22),
        inset 0 -16px 24px rgba(0,0,0,.15),
        0 4px 0 rgba(0,0,0,.24);
      clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 0 100%);
    }}
    .recommend-item::before {{
      content: "";
      position: absolute;
      inset: 3px;
      border: 1px solid rgba(255,255,255,.20);
      pointer-events: none;
      clip-path: polygon(0 0, calc(100% - 8px) 0, 100% 8px, 100% 100%, 0 100%);
    }}
    .recommend-icon {{
      position: relative;
      z-index: 1;
      width: 76px;
      height: 76px;
      min-height: 76px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: center;
      background-image:
        linear-gradient(180deg, rgba(255,255,255,.08), rgba(3,22,36,.06)),
        var(--item-rarity);
      background-size: cover;
      background-position: center;
      border: 2px solid rgba(255,255,255,.92);
      box-shadow:
        0 0 0 2px var(--item-accent),
        0 6px 14px rgba(0,0,0,.28),
        inset 0 0 0 1px rgba(255,255,255,.36);
      clip-path: polygon(0 0, calc(100% - 9px) 0, 100% 9px, 100% 100%, 0 100%);
    }}
    .recommend-icon img, .recommend-icon .empty-image {{
      width: 66px;
      height: 66px;
      object-fit: contain;
      color: #1e4b60;
      font-size: 9px;
      line-height: 11px;
      text-align: center;
    }}
    .recommend-copy {{
      position: relative;
      z-index: 1;
      min-width: 0;
    }}
    .recommend-text {{
      min-width: 0;
      min-height: 37px;
      padding: 5px 6px 4px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: rgba(241,251,255,.90);
      border-left: 4px solid var(--item-accent);
      box-shadow: inset 0 -2px 0 rgba(45,116,142,.16);
      color: var(--item-font);
      font-size: 14px;
      line-height: 17px;
      font-weight: 900;
      text-align: center;
      white-space: normal;
      overflow-wrap: anywhere;
    }}
    .recommend-name {{
      margin-top: 4px;
      color: rgba(229,249,255,.78);
      font-size: 11px;
      line-height: 13px;
      font-weight: 700;
      text-align: center;
      overflow-wrap: anywhere;
      text-shadow: 0 2px 0 rgba(0,0,0,.26);
    }}
    .recommend-empty {{
      min-height: 132px;
      background:
        linear-gradient(180deg, rgba(255,255,255,.08), rgba(2,24,39,.22)),
        rgba(4,37,58,.45);
      border: 1px solid rgba(132,224,249,.36);
    }}
    .special-notes {{
      margin-top: 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}
    .special-note {{
      display: grid;
      grid-template-columns: 126px minmax(0, 1fr);
      gap: 10px;
      padding: 10px 12px;
      background:
        linear-gradient(90deg, rgba(10,75,103,.94), rgba(222,248,255,.88)),
        rgba(7,55,80,.84);
      border: 1px solid rgba(139,229,255,.82);
      color: #12384d;
      font-size: 18px;
      line-height: 24px;
      clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
    }}
    .special-note-label {{
      color: #dffaff;
      font-weight: 900;
      text-align: right;
      text-shadow: 0 2px 0 rgba(0,0,0,.26);
    }}
    .special-note-text {{
      white-space: normal;
      overflow-wrap: anywhere;
    }}
    """
    return HtmlRenderDocument(_page("配装推荐", body, css, width, height), width, height)


def _plain_document(text: str) -> HtmlRenderDocument:
    width = 760
    height = 240
    body = f"<main class='plain-card'>{_e(text)}</main>"
    css = """
    .plain-card {
      width: 760px;
      min-height: 240px;
      padding: 28px;
      background: #f5f8fc;
      color: #1c232b;
      font-size: 24px;
      white-space: pre-wrap;
    }
    """
    return HtmlRenderDocument(_page("碧蓝航线 Wiki", body, css, width, height), width, height)


def _ship_rarity_no(data: ShipAttrData) -> int:
    rarity = MAP_SHIP_RARITY.get(data.level, 1)
    camp = data.camp or "余烬"
    if camp in {"余烬", "META-???"}:
        rarity += 10
    if data.can_upgrade:
        rarity += 1
    return rarity


def _ship_art_placement(data: ShipAttrData) -> ShipArtPlacement:
    name = data.name.split("（")[0] if data.name else ""
    local = configs.common.ship_path / f"{name}.png"
    label = configs.common.ship_label_path / f"{name}.xml"
    if name and local.exists() and label.exists():
        box = _read_ship_label_box(label)
        image_size = _read_image_size(local)
        if box is not None and image_size is not None:
            xmin, ymin, xmax, ymax = box
            image_width, image_height = image_size
            scale = (720 - 87) / (ymax - ymin)
            xmid = int(((xmin + xmax) / 2) * scale)
            scaled_ymin = int(ymin * scale)
            return ShipArtPlacement(
                url=_file_url(local),
                left=350 - xmid,
                top=87 - scaled_ymin,
                width=int(image_width * scale),
                height=int(image_height * scale),
            )
        return ShipArtPlacement(_file_url(local), 50, 0, 525, 788, fallback=True)
    return ShipArtPlacement(_image_url(data.pic), 50, 0, 525, 788, fallback=True)


def _read_ship_label_box(path: Path) -> tuple[int, int, int, int] | None:
    try:
        root = ET.parse(path).getroot()
        return (
            int(root.findtext(".//xmin", "0")),
            int(root.findtext(".//ymin", "0")),
            int(root.findtext(".//xmax", "0")),
            int(root.findtext(".//ymax", "0")),
        )
    except Exception:
        return None


def _read_image_size(path: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image

        with Image.open(path) as image:
            return image.size
    except Exception:
        return None


def _image_height(path: Path, default: int) -> int:
    size = _read_image_size(path)
    return size[1] if size is not None else default


def _ship_attrs(data: ShipAttrData) -> list[tuple[int, str, str]]:
    values = [
        (1, "耐久", data.naijiu),
        (2, "装甲", data.zhuangjia + "装甲" if data.zhuangjia else ""),
        (3, "装填", data.zhuangtian),
        (4, "炮击", data.paoji),
        (5, "雷击", data.leiji),
        (6, "机动", data.jidong),
        (7, "防空", data.fangkong),
        (8, "航空", data.hangkong),
        (9, "命中", data.mingzhong),
        (10, "反潜", data.fanqian),
        (11, "氧气", data.yangqi),
        (12, "弹药量", data.danyao),
        (13, "航速", data.hangsu),
        (14, "幸运", data.xingyun),
        (15, "消耗", data.xiaohao),
    ]
    return [(index, label, value.split("→")[-1]) for index, label, value in values if value]


def _ship_attr_cell(index: int, label: str, value: str) -> str:
    icon = _asset_url("image", "icon", "ship", f"attr_{index}.png")
    return f"""
    <div class="ship-attr">
      <div class="ship-attr-icon">{_image_or_empty(icon, '')}</div>
      <div class="ship-attr-body">
        <span class="ship-attr-label nowrap">{_e(label)}</span>
        <span class="ship-attr-value number-font nowrap">{_e(value)}</span>
      </div>
    </div>
    """


def _ship_skill(skill) -> str:
    icon = _skill_icon_url(skill)
    return f"""
    <div class="skill">
      <div class="skill-icon">{_image_or_empty(icon, skill.name)}</div>
      <div class="skill-detail">
        <div class="skill-detail-text">{_e(skill.name + ' ' + skill.detail)}</div>
        <div class="skill-name">{_e(skill.name)}</div>
      </div>
    </div>
    """


def _skill_icon_url(skill) -> str:
    direct = _image_url(skill.pic)
    if direct:
        return direct
    return ""


def _ship_from_rows(data: ShipAttrData) -> str:
    rows: list[str] = []
    if data.normal_from:
        parts = [part for part in data.normal_from.split("、") if part]
        rows.append(",".join(parts[:4]) + ("等" if len(parts) > 4 else ""))
    if data.active_from and not data.file_from:
        rows.append(data.active_from.split(" ")[-1])
    if data.file_from:
        rows.append(data.file_from.split(" ")[-1])
    if data.other_from:
        for part in data.other_from.replace(" ", "、").split("、"):
            if any(key in part for key in ("兑换", "科研", "奖励", "META", "彩蛋", "开发船坞")):
                rows.append(part)
    if not rows:
        rows.append("无")
    return "<br>".join(_number_text(row) for row in rows)


def _ship_equip_efficiency_table(data: ShipAttrData) -> str:
    if not configs.wiki.ship_equip_efficiency_on or not data.equip_detail:
        return ""
    rows = []
    for item in data.equip_detail[:4]:
        rows.append(
            "<tr>"
            f"<td style='width:70px'>{_number_text(item.index)}</td>"
            f"<td style='width:200px'>{_number_text(item.name)}</td>"
            f"<td style='width:100px'>{_number_text(item.efficiency)}</td>"
            f"<td style='width:100px'>{_number_text(item.count)}</td>"
            f"<td style='width:100px'>{_number_text(item.prefill_count)}</td>"
            "</tr>"
        )
    return "<table class='equip-efficiency'>" + "".join(rows) + "</table>"


def _ship_equip_slots(data: ShipEquipData) -> list[ShipEquipSlot]:
    slots: list[ShipEquipSlot] = []
    fallback_titles = ("主炮", "鱼雷", "防空炮", "设备", "设备", "特殊兵装")
    for index in range(6):
        rows = data.equip_lists[index] if index < len(data.equip_lists) else []
        title = rows[0].text.strip() if rows else fallback_titles[index]
        items = tuple(rows[1:])
        if index == 5 and not items and data.special_equip_list:
            items = tuple(_ship_equip_special_label(item) for item in data.special_equip_list)
        slots.append(ShipEquipSlot(index + 1, title or fallback_titles[index], items))
    return slots


def _ship_equip_document_height(
    recommendations: list[tuple[str, list[EquipLabelData]]], special_items: list
) -> int:
    row_heights = [0, 0]
    for index, (_, items) in enumerate(recommendations):
        column_height = 34 + 17
        for item in items:
            text_units = len(_ship_equip_clean_text(item.text))
            name_units = len(_ship_equip_pic_label(item.pics[0])) if item.pics else 0
            column_height += max(94, 38 + ((text_units + 14) // 15) * 19 + ((name_units + 18) // 19) * 15)
            column_height += 8
        row_heights[index // 3] = max(row_heights[index // 3], column_height)
    notes_height = 0
    for item in special_items:
        text_units = len(_ship_equip_special_text(item))
        notes_height += 22 + max(28, ((text_units + 62) // 63) * 24) + 8
    return max(720, 500 + sum(row_heights) + notes_height)


def _ship_equip_ship_name(data: ShipEquipData) -> str:
    if len(data.command_list) > 1 and data.command_list[1].strip():
        return data.command_list[1].strip()
    return "拉菲"


def _ship_equip_avatar_url(data: ShipEquipData) -> str:
    for name in (_ship_equip_ship_name(data), "拉菲", "其他R"):
        head = configs.common.head_path / f"{name}.png"
        if head.exists():
            return _file_url(head)
        ship = configs.common.ship_path / f"{name}.png"
        if ship.exists():
            return _file_url(ship)
    return ""


def _ship_equip_slot(slot: ShipEquipSlot) -> str:
    first = slot.items[0] if slot.items else None
    rarity_class = _ship_equip_rarity_class(first.bg_color if first else "")
    icons = _ship_equip_icons(first.pics if first else [], rarity_class)
    if not icons:
        icons = "<div class='slot-empty'>未配置</div>"
    caption = _number_text(first.text) if first else " "
    return f"""
    <article class="equip-slot {rarity_class}">
      <div class="slot-head">{_e(slot.title)}</div>
      <div class="slot-body">
        <div class="slot-icon-strip">{icons}</div>
        <div class="slot-caption">{caption}</div>
      </div>
    </article>
    """


def _ship_equip_icons(pics: list[str] | tuple[str, ...], rarity_class: str) -> str:
    return "".join(
        f"<div class='slot-icon {rarity_class}'>{_image_or_empty(_ship_equip_pic_url(pic), _ship_equip_pic_label(pic))}</div>"
        for pic in pics
    )


def _ship_equip_recommendations(
    data: ShipEquipData, slots: list[ShipEquipSlot]
) -> list[tuple[str, list[EquipLabelData]]]:
    recommendations: list[tuple[str, list[EquipLabelData]]] = []
    for slot in slots:
        recommendations.append((slot.title, list(slot.items)))
    return recommendations[:6]


def _ship_equip_recommendation_column(title: str, items: list[EquipLabelData]) -> str:
    rendered = "".join(_ship_equip_recommendation_item(item) for item in items)
    if not rendered:
        rendered = "<div class='recommend-empty'> </div>"
    return f"""
    <article class="recommend-column">
      <div class="recommend-title">{_e(title)}</div>
      <div class="recommend-list">{rendered}</div>
    </article>
    """


def _ship_equip_recommendation_item(item: EquipLabelData) -> str:
    icon_ref = item.pics[0] if item.pics else ""
    icon = _ship_equip_pic_url(icon_ref)
    icon_label = _ship_equip_pic_label(icon_ref)
    item_bg = _ship_equip_item_bg(item.bg_color)
    rarity_class = _ship_equip_rarity_class(item.bg_color)
    item_accent = item.bg_color if str(item.bg_color).startswith("#") else "#64c4de"
    item_font = item.font_color if str(item.font_color).startswith("#") else "#163f55"
    name = icon_label if icon_label and icon_label != item.text else ""
    name_html = f"<div class='recommend-name'>{_number_text(name)}</div>" if name else ""
    return f"""
    <div class="recommend-item {rarity_class}" style="--item-bg:{_e(item_bg)};--item-accent:{_e(item_accent)};--item-font:{_e(item_font)}">
      <div class="recommend-icon">{_image_or_empty(icon, icon_label)}</div>
      <div class="recommend-copy">
        <div class="recommend-text">{_number_text(_ship_equip_clean_text(item.text))}</div>
        {name_html}
      </div>
    </div>
    """


def _ship_equip_item_bg(color: str) -> str:
    normalized = color.strip().lower()
    if normalized in {"#f9f593", "#ffff00", "yellow"}:
        return "linear-gradient(180deg, rgba(255,244,128,.95), rgba(222,163,37,.72))"
    if normalized in {"#ae90ef", "#8307ff"}:
        return "linear-gradient(180deg, rgba(204,182,255,.94), rgba(129,88,214,.72))"
    if normalized in {"#dddddd", "#cccccc", "#ffffff", "white"}:
        return "linear-gradient(180deg, rgba(242,250,255,.90), rgba(159,190,205,.62))"
    if normalized in {"#ff0000", "red"}:
        return "linear-gradient(180deg, rgba(255,184,174,.94), rgba(205,48,42,.68))"
    return "linear-gradient(180deg, rgba(229,250,255,.90), rgba(87,183,213,.58))"


def _ship_equip_rarity_class(color: str) -> str:
    normalized = str(color).strip().lower()
    if normalized in {"#f9f593", "#ffff00", "yellow"}:
        return "rarity-gold"
    if normalized in {"#ae90ef", "#8307ff"}:
        return "rarity-purple"
    if normalized in {"#dddddd", "#cccccc", "#ffffff", "white"}:
        return "rarity-gray"
    if normalized in {"#ff0000", "red"}:
        return "rarity-red"
    return "rarity-blue"


def _ship_equip_pic_label(pic: str) -> str:
    text = str(pic).strip()
    if not text:
        return ""
    name = text.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    name = name.split("?", 1)[0]
    if name.lower().endswith(".png"):
        name = name[:-4]
    if "/images/blhx/" in text and name.startswith(("0", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
        return ""
    return name


def _ship_equip_clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip() or " "


def _ship_equip_special_text(item) -> str:
    names = [icon.name for icon in item.list if icon.name and icon.name != "红叉叉图标"]
    prefix = "、".join(names)
    reason = _ship_equip_clean_text(item.msg)
    if prefix and reason:
        return f"{prefix}：{reason}"
    return reason or prefix or " "


def _ship_equip_special_label(item) -> EquipLabelData:
    names = [icon.name for icon in item.list if icon.name and icon.name != "红叉叉图标"]
    return EquipLabelData(
        text="、".join(names) or _ship_equip_clean_text(item.msg),
        pics=[icon.url if icon.url else icon.name for icon in item.list if icon.name != "红叉叉图标"],
        bg_color="#d8f3ff",
        font_color="#12394e",
    )


def _ship_equip_special_note(item) -> str:
    text = _ship_equip_special_text(item)
    if not text.strip():
        return ""
    label = f"{item.recommender}推荐" if item.recommender else "补充说明"
    return f"""
    <div class="special-note">
      <div class="special-note-label">{_e(label)}</div>
      <div class="special-note-text">{_number_text(text)}</div>
    </div>
    """


def _equip_attr_rows(attr: str) -> list[tuple[str, str, int, bool]]:
    rows: list[tuple[str, str, int, bool]] = []
    for raw in attr.splitlines():
        if raw == "适用舰种":
            continue
        if not raw:
            continue
        depth = len(raw) - len(raw.lstrip("\t")) + 1
        text = raw.lstrip("\t")
        label, _, value = text.partition(":")
        rows.append((label, value or " ", min(depth, 3), text.startswith("描述")))
    return rows


def _equip_image_url(name: str, pic: str) -> str:
    direct = _image_url(pic)
    if direct:
        return direct
    for candidate in _equip_name_candidates(name):
        path = configs.common.equip_path / f"{candidate}.png"
        if path.exists():
            return _file_url(path)
    return ""


def _equip_name_candidates(name: str) -> list[str]:
    normalized = name.strip()
    candidates = [normalized]
    if normalized.endswith("T0") or normalized.endswith("T1") or normalized.endswith("T2") or normalized.endswith("T3"):
        candidates.append(normalized[:-2])
    return [candidate for candidate in candidates if candidate]


def _equip_attr_row(label: str, value: str, depth: int, is_desc: bool) -> str:
    if is_desc:
        return f"<div class='equip-row equip-desc{_number_class(value)} depth-{depth}'>{_e(value)}</div>"
    return f"""
    <div class="equip-row depth-{depth}">
      <span class="equip-label">{_e(label)}</span>
      <span class="equip-value numeric-value">{_e(value)}</span>
    </div>
    """


def _equip_use_item(index: int, name: str, slot: int | None, *, special: bool = False) -> str:
    icon = _asset_url("image", "icon", "equip", f"use_{index}.png")
    disabled = slot is None
    tag = ""
    if slot == 1:
        tag = "<span class='slot-tag slot-main'>主</span>"
    elif slot == 2:
        tag = "<span class='slot-tag slot-sub'>副</span>"
    text = name if len(name) <= 2 else "<br>".join([name[:2], name[2:4]])
    content = _image_or_empty(icon, text)
    count = (index - 1) % 5
    row = (index - 1) // 5
    style = f"--use-x:{26 + count * 104}px;--use-y:{8 + row * 48}px"
    return f"<div class='use-item {'disabled' if disabled else ''}' style='{style}'>{tag}{content}</div>"


def _draw_item(index: int, item: DrawResultItem) -> str:
    color = DRAW_RARITY_COLORS.get(item.rarity, "#dbdcdf")
    pic = _draw_pic(item)
    x = 50 + 130 * index if index < 5 else 180 + 130 * (index - 5)
    y = 50 if index < 5 else 200
    name_class = "draw-name numeric-value" if _has_number(item.name) else "draw-name"
    return f"""
    <div class="draw-item" style="--rarity:{color};--x:{x}px;--y:{y}px">
      <div class="draw-icon">{_image_or_empty(pic, '?')}</div>
      <div class="{name_class}">{_e(item.name)}</div>
    </div>
    """


def _draw_pic(item: DrawResultItem) -> str:
    if item.pic:
        return _image_url(item.pic)
    local = configs.common.head_path / f"{item.name}.png"
    if local.exists():
        return _file_url(local)
    fallback = configs.common.head_path / "其他R.png"
    if fallback.exists():
        return _file_url(fallback)
    return ""


def _stage_label_value(label: str, value: str) -> str:
    value_class = "stage-value numeric-value" if _has_number(value) else "stage-value"
    return f"""
    <div class="stage-row">
      <div class="stage-label">{_e(label)}</div>
      <div class="{value_class}">{_e(value or ' ')}</div>
    </div>
    """


def _drop_line(label: str, items) -> str:
    rendered = "".join(_drop_item(item) for item in items if item.name)
    return f"""
    <div class="drop-line">
      <div class="drop-label">{_e(label or ' ')}</div>
      <div class="drop-items">{rendered}</div>
    </div>
    """


def _drop_item(item) -> str:
    image = _image_url(item.pic)
    icon = f"<img src='{image}' alt=''>" if image else "<span class='drop-icon-empty'></span>"
    color = item.color if str(item.color).startswith("#") else "#ffffff"
    value_class = "drop-item numeric-value" if _has_number(item.name) else "drop-item"
    return f"<span class='{value_class}'>{icon}<span style='color:{color}'>{_e(item.name)}</span></span>"


def _ship_equip_column(x: int, items: list[EquipLabelData]) -> str:
    labels = []
    for index, item in enumerate(items):
        labels.append(_ship_equip_label(item, header=index == 0))
    return f"<section class='equip-column' style='--x:{x}px'>" + "".join(labels) + "</section>"


def _ship_equip_label(item: EquipLabelData, *, header: bool) -> str:
    pics = "".join(
        f"<img src='{_ship_equip_pic_url(pic)}' alt='' style='--pic-right:{3 + index * 43}px'>"
        for index, pic in enumerate(item.pics)
        if _ship_equip_pic_url(pic)
    )
    text = _number_text(item.text)
    return (
        f"<div class='equip-label {'header' if header else ''}' "
        f"style='--bg:{_e(item.bg_color)};--font:{_e(item.font_color)}'>"
        f"<span>{text}</span>{pics}</div>"
    )


def _ship_equip_pic_url(pic: str) -> str:
    direct = _image_url(pic)
    if direct and (
        direct != pic
        or pic.startswith(("http://", "https://", "data:", "file://", "/", "//"))
        or Path(pic).exists()
    ):
        return direct
    return _equip_image_url(pic, "")


def _ship_special_equip_height(item) -> int:
    icon_text_len = sum(len(icon.name) * 20 + 46 for icon in item.list if icon.name != "红叉叉图标")
    icon_rows = max(1, icon_text_len // 1770 + 1)
    reason_rows = max(1, len(item.msg) * 20 // 1970 + 1)
    return 8 + 2 + icon_rows * 42 + reason_rows * 24 + 10


def _ship_special_equip(item) -> str:
    icons = "".join(
        "<span class='special-icon'>"
        f"{_image_or_empty(_ship_equip_pic_url(icon.url) or _equip_image_url(icon.name, icon.url), icon.name)}"
        f"<span>{_number_text(icon.name)}</span>"
        "</span>"
        for icon in item.list
    )
    return f"""
    <div class="special-row">
      <div class="special-head">
        <div>特殊配装</div>
        <div class="special-icons">{icons}</div>
        <div>推荐人：{_e(item.recommender)}</div>
      </div>
      <div class="special-reason">
        <div>推荐理由</div>
        <div class="reason-text">{_number_text(item.msg)}</div>
      </div>
    </div>
    """


def _asset_url(*parts: str) -> str:
    path = configs.common.root.joinpath(*parts)
    return _file_url(path) if path.exists() else ""


def _image_url(value: str | Path | None) -> str:
    if not value:
        return ""
    text = str(value)
    if text.startswith(("http://", "https://", "data:", "file://")):
        return text
    path = Path(text)
    if path.exists():
        return _file_url(path)
    if not path.is_absolute():
        local = configs.common.root / path
        if local.exists():
            return _file_url(local)
    if text.startswith("//"):
        return "https:" + text
    if text.startswith("/"):
        return "https://wiki.biligame.com" + quote(text)
    return text


def _file_url(path: Path) -> str:
    if not path.exists():
        return ""
    return _file_data_url(path)


def _file_data_url(path: Path) -> str:
    try:
        mime = guess_type(path.name)[0] or "application/octet-stream"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    except Exception:
        return ""


def _first_existing_path(*paths: Path) -> Path:
    for path in paths:
        if path.exists():
            return path
    return paths[-1]


def _has_number(value: object) -> bool:
    return bool(re.search(r"\d", str(value)))


def _number_class(value: object) -> str:
    return " numeric-value" if _has_number(value) else ""


def _number_text(value: object) -> str:
    text = _e(value)
    if not _has_number(value):
        return text
    return f"<span class='number-font'>{text}</span>"


def _css_url(url: str) -> str:
    return f"url('{url}')" if url else "none"


def _image_or_empty(url: str, label: str) -> str:
    if url:
        return f"<img src='{url}' alt='{_e(label)}'>"
    return f"<div class='empty-image'>{_e(label)}</div>"


def _e(value: object) -> str:
    return escape(str(value), quote=True)
