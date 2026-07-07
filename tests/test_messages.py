from pathlib import Path

import pytest
from PIL import Image

from nonebot_plugin_blhxwiki.http import _cached_bytes, _cached_text, clear_remote_cache
from nonebot_plugin_blhxwiki.images import image_to_bytes, load_image, random_noise
from nonebot_plugin_blhxwiki.messages import build_message, data_to_message
from nonebot_plugin_blhxwiki.models import (
    AudioData,
    AutoReplyData,
    BufferImagesData,
    DrawResultData,
    DrawResultItem,
    DropItem,
    DropLine,
    DropTable,
    EquipEfficiencyData,
    EquipAttrData,
    EquipData,
    EquipIcon,
    EquipLabelData,
    HelpData,
    ImagesData,
    SearchData,
    ShipAttrData,
    ShipData,
    ShipEquipData,
    ShipSpecialEquipData,
    SkillData,
    SpecialEquipData,
    StageData,
    TechPointTableData,
    TextData,
)
from nonebot_plugin_blhxwiki.render import (
    build_render_document,
    prepare_render_assets,
    render_to_png_bytes,
    _equip_image_url,
    _file_url,
    _find_equip_atlas_icon_url_in_html,
)
from nonebot_plugin_blhxwiki.config import CommonPaths


@pytest.mark.asyncio
async def test_render_ship_attr_to_png_bytes(monkeypatch):
    data = ShipAttrData(
        name="拉菲",
        level="稀有",
        camp="白鹰",
        type="驱逐",
        naijiu="100",
        skill=[],
    )
    async def fake_html_to_pic(html, **kwargs):
        assert "ship-card" in html
        assert kwargs["viewport"] == {"width": 1280, "height": 720}
        assert kwargs["device_scale_factor"] == 1
        return b"\x89PNG\r\n\x1a\nhtmlrender"

    monkeypatch.setattr("nonebot_plugin_blhxwiki.render._html_renderer", lambda: fake_html_to_pic)
    image = await render_to_png_bytes(data)
    assert image.startswith(b"\x89PNG")
    assert b"htmlrender" in image


@pytest.mark.asyncio
async def test_render_ship_equip_uses_high_density_png(monkeypatch):
    data = ShipEquipData(
        equip_lists=[
            [
                EquipLabelData("特殊兵装"),
                EquipLabelData("专属特殊兵装", ["勇敢的美梦之枕"]),
            ]
        ]
    )

    async def fake_html_to_pic(html, **kwargs):
        assert "ship-equip-card" in html
        assert kwargs["viewport"]["width"] == 1280
        assert kwargs["device_scale_factor"] == 2
        return b"\x89PNG\r\n\x1a\nship-equip"

    monkeypatch.setattr("nonebot_plugin_blhxwiki.render._html_renderer", lambda: fake_html_to_pic)
    image = await render_to_png_bytes(data)

    assert image.startswith(b"\x89PNG")
    assert b"ship-equip" in image


def test_render_documents_keep_legacy_dimensions_and_surfaces():
    samples = [
        (ShipAttrData(name="拉菲", level="稀有", camp="白鹰", type="驱逐", naijiu="100"), 1280, "ship-card"),
        (EquipAttrData(name="炮", type="舰炮", tag="驱逐炮", attr="伤害:10", use={"驱逐": 1}), 576, "equip-card"),
        (SpecialEquipData(name="专武", owner="拉菲", attr="属性:好", use="驱逐"), 576, "equip-card"),
        (StageData(name="1-1", level="1"), 1280, "stage-card"),
        (DrawResultData(results=[DrawResultItem("SSR", "拉菲")]), 840, "draw-card"),
        (ShipEquipData(), 1280, "ship-equip-card"),
        (HelpData(), 1280, "help-card"),
    ]
    for data, width, marker in samples:
        document = build_render_document(data)
        assert document.width == width
        assert marker in document.html
    assert build_render_document(ShipEquipData()).scale == 2
    assert build_render_document(ShipAttrData()).scale == 1


def test_local_render_assets_are_embedded_as_data_uri(tmp_path):
    asset = tmp_path / "asset.png"
    asset.write_bytes(b"png-bytes")

    url = _file_url(asset)

    assert url.startswith("data:image/png;base64,")


def test_equip_atlas_icon_parser_prefers_original_image_url():
    html = """
    <a title="零号协议密钥#T0">
      <img src="//patchwiki.biligame.com/images/blhx/thumb/7/7a/icon.jpg/60px-icon.jpg"
           srcset="//patchwiki.biligame.com/images/blhx/thumb/7/7a/icon.jpg/90px-icon.jpg 1.5x, //patchwiki.biligame.com/images/blhx/7/7a/icon.jpg 2x" />
    </a>
    """

    url = _find_equip_atlas_icon_url_in_html(html, "零号协议密钥", 0)

    assert url == "https://patchwiki.biligame.com/images/blhx/7/7a/icon.jpg"


@pytest.mark.asyncio
async def test_prepare_render_assets_caches_remote_equip_icon(monkeypatch, isolated_configs):
    async def fake_get_bytes(url):
        assert url == "https://example.com/100.png"
        return b"png"

    monkeypatch.setattr("nonebot_plugin_blhxwiki.render.get_bytes", fake_get_bytes)

    await prepare_render_assets(
        EquipAttrData(name="100/150号航空燃油", tno=0, pic="https://example.com/100.png")
    )

    cached = isolated_configs.common.equip_path / "100_150号航空燃油.png"
    assert cached.read_bytes() == b"png"
    assert _equip_image_url("100/150号航空燃油", "").startswith("data:image/png;base64,")


def test_render_html_keeps_legacy_component_coordinates(monkeypatch):
    monkeypatch.setattr("nonebot_plugin_blhxwiki.render.configs.wiki.ship_equip_efficiency_on", True)
    ship_html = build_render_document(
        ShipAttrData(
            name="拉菲",
            level="稀有",
            camp="白鹰",
            type="驱逐",
            naijiu="5260",
            code="NO.001",
            time="00:27:00",
            skill=[SkillData("炮术指挥", "https://example.com/skill.png", "提高舰队炮击属性。")],
            equip_detail=[
                EquipEfficiencyData("槽位", "装备类型", "效率", "武器数", "预装填数"),
                EquipEfficiencyData("1", "重巡炮", "125%", "1", "0"),
            ],
        )
    ).html
    assert "left: 150px;" in ship_html
    assert "top: 5px;" in ship_html
    assert "width: 301px;" in ship_html
    assert "height: 94px;" in ship_html
    assert '<div class="skill-detail-text">炮术指挥 提高舰队炮击属性。</div>' in ship_html
    assert '<div class="skill-name">炮术指挥</div>' in ship_html
    assert "https://example.com/skill.png" in ship_html
    assert "object-fit: fill;" in ship_html
    assert '<section class="ship-side">' in ship_html
    assert '<section class="ship-panel">' in ship_html
    assert "margin-top: 10px;" in ship_html
    assert "empty-skill" not in ship_html
    assert "grid-template-columns: repeat(3, 177px);" in ship_html
    assert "grid-template-columns: 30px 147px;" in ship_html
    assert ".ship-bg::after" in ship_html
    assert "linear-gradient(90deg, rgba(255,255,255,.06)" not in ship_html
    assert "rgba(100,100,100,0.1960784314)" in ship_html
    assert "rgba(50,50,50,0.4980392157)" in ship_html
    assert "color: #ffff00;" in ship_html
    assert "font-family: 'BlhxNumber'" in ship_html
    assert "font-family: 'BlhxTitle'" in ship_html
    assert '<div class="ship-name title-font nowrap">拉菲</div>' in ship_html
    assert '<div class="ship-code number-font nowrap">NO.001</div>' in ship_html
    assert "<td><span class='number-font'>00:27:00</span></td>" in ship_html
    assert '<span class="ship-attr-value number-font nowrap">5260</span>' in ship_html
    assert "<td style='width:70px'><span class='number-font'>1</span></td>" in ship_html
    assert "<td style='width:100px'><span class='number-font'>125%</span></td>" in ship_html

    equip_html = build_render_document(
        EquipAttrData(
            name="五联装533mm鱼雷",
            type="鱼雷",
            tag="雷击",
            level=4,
            tno=3,
            attr="伤害:56x5\n标准射速:26.65s/轮\n强化:+10\n属性:80→100\n\t描述:射出5枚鱼雷",
        )
    ).html
    assert "left: 224px;" in equip_html
    assert "width: 576px;" in equip_html
    assert "border: 1px solid rgba(255,255,255,.5);" not in equip_html
    assert "repeating-linear-gradient(0deg" not in equip_html
    assert "rgba(100,100,100,0.7843137255)" in equip_html
    assert "background: #ff0000;" in equip_html
    assert "--use-x:26px;--use-y:8px" in equip_html
    assert "width: 52px;" not in equip_html
    assert "height: 40px;" not in equip_html
    assert '<div class="equip-title title-font numeric-value nowrap">五联装533mm鱼雷</div>' in equip_html
    assert ".equip-title.numeric-value" in equip_html
    assert '<span class="equip-value numeric-value">56x5</span>' in equip_html
    assert '<span class="equip-value numeric-value">26.65s/轮</span>' in equip_html
    assert '<span class="equip-value numeric-value">80→100</span>' in equip_html
    assert "<div class='equip-row equip-desc numeric-value depth-2'>射出5枚鱼雷</div>" in equip_html

    device_equip_html = build_render_document(EquipAttrData(type="设备")).html
    assert "background: #0000ff;" in device_equip_html

    special_html = build_render_document(
        SpecialEquipData(name="勇敢的美梦枕", owner="拉菲", level=4, tno=3, use="驱逐")
    ).html
    assert "special-use" in special_html
    assert "适用舰种" in special_html
    assert "--use-x:26px;--use-y:8px" in special_html
    assert "--use-x:130px;--use-y:8px" not in special_html

    draw_html = build_render_document(
        DrawResultData(results=[DrawResultItem("R", str(index)) for index in range(10)])
    ).html
    for x, y in (
        (50, 50),
        (180, 50),
        (310, 50),
        (440, 50),
        (570, 50),
        (180, 200),
        (310, 200),
        (440, 200),
        (570, 200),
        (700, 200),
    ):
        assert f"--x:{x}px;--y:{y}px" in draw_html
    assert "background-size: 100% 100%;" in draw_html
    assert "radial-gradient" not in draw_html
    assert "max-width: 150px;" not in draw_html
    assert "width: max-content;" in draw_html
    assert '<div class="draw-name numeric-value">0</div>' in draw_html

    help_html = build_render_document(HelpData()).html
    assert "quick-routes span" in help_html
    assert '<b class="numeric-value">wiki 533 出处</b>' in help_html
    assert "wiki 筛选 驱逐 炮击 1" in help_html
    assert "/reply set hello 你好" in help_html
    assert '<div class="help-title title-font">碧蓝航线 Wiki</div>' in help_html
    assert '<div class="console-title title-font">舰队资料查询终端</div>' in help_html
    assert "section-mark" in help_html
    assert "help-command numeric-value" in help_html

    stage_html = build_render_document(
        StageData(
            name="1-1",
            level="Lv.1-Lv.3",
            boss_level="Lv.5",
            drop_table=DropTable(
                [DropLine("舰船", [DropItem(name="双联装127mm主炮", color="#ffff00")])]
            ),
        )
    ).html
    assert "padding: 20px 20px 0;" in stage_html
    assert "flex: 0 0 690px;" in stage_html
    assert "flex: 0 0 530px;" in stage_html
    assert "width: 1240px;" in stage_html
    assert "width: 150px;" in stage_html
    assert "margin-left: 152px;" in stage_html
    assert "width: 100px;" in stage_html
    assert "margin-left: 100px;" in stage_html
    assert "grid-template-columns: 100px 1fr;" not in stage_html
    assert '<div class="stage-title title-font numeric-value">1-1</div>' in stage_html
    assert '<div class="stage-value numeric-value">Lv.1-Lv.3</div>' in stage_html
    assert "drop-item numeric-value" in stage_html

    ship_equip_html = build_render_document(
        ShipEquipData(
            command_list=["wiki", "拉菲", "配装"],
            equip_lists=[
                [
                    EquipLabelData("主炮"),
                    EquipLabelData(
                        "试作型三联装152mm主炮",
                        ["五联装533mm鱼雷", "维修工具", "高性能舵机"],
                    ),
                ],
                [EquipLabelData("鱼雷"), EquipLabelData("五联装533mm鱼雷", ["五联装533mm鱼雷"])],
                [EquipLabelData("防空炮"), EquipLabelData("双联装40mm博福斯STAAG")],
            ],
            special_equip_list=[
                ShipSpecialEquipData(
                    list=[EquipIcon("维修工具", "")],
                    msg="专属兵装优先。",
                    recommender="伊莉丝",
                )
            ],
        )
    ).html
    assert "width: 1280px;" in ship_equip_html
    assert "height: 648px;" in ship_equip_html
    assert "position: relative;" in ship_equip_html
    assert "试作型三联装152mm主炮" in ship_equip_html
    assert "维修工具" in ship_equip_html
    assert "高性能舵机" in ship_equip_html
    assert "recommend-icon-cell" in ship_equip_html
    assert "专属兵装优先。" in ship_equip_html
    assert "EQUIPMENT SETUP" in ship_equip_html
    assert '<div class="cn-title title-font">装备栏</div>' in ship_equip_html
    assert '<span class="title-font">推荐方案</span>' in ship_equip_html
    assert "ship-avatar" in ship_equip_html
    assert "recommend-panel" in ship_equip_html
    assert "slot-grid" in ship_equip_html
    assert "PVE RECOMMENDATION" in ship_equip_html
    assert "object-fit: contain;" in ship_equip_html
    assert "拉菲" in ship_equip_html
    assert "left: var(--x);" not in ship_equip_html
    assert "right: var(--pic-right);" not in ship_equip_html
    assert "background: white;" not in ship_equip_html
    assert "INFO" not in ship_equip_html
    assert "技能" not in ship_equip_html
    assert "max-width: 230px;" not in ship_equip_html

    tech_html = build_render_document(
        TechPointTableData(
            ship_class="驱逐",
            tech_class="炮击",
            page=1,
            rows=[["拉菲", "白鹰", "稀有", "+1", "+2"]],
        )
    ).html
    assert "舰队科技筛选" in tech_html
    assert "TechPointTableData" not in tech_html
    assert "tech-value" in tech_html
    assert "驱逐 / 炮击 / P1" in tech_html


def test_ship_attr_icons_keep_legacy_attribute_indexes(monkeypatch):
    def fake_asset_url(*parts: str) -> str:
        return "/".join(parts)

    monkeypatch.setattr("nonebot_plugin_blhxwiki.render._asset_url", fake_asset_url)
    html = build_render_document(ShipAttrData(name="拉菲", xiaohao="13")).html

    assert "image/icon/ship/attr_15.png" in html
    assert "image/icon/ship/attr_1.png" not in html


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


@pytest.mark.asyncio
async def test_binary_cache_and_clear(tmp_path, monkeypatch):
    from nonebot_plugin_blhxwiki import http

    common = CommonPaths(tmp_path / "org.iris.wiki")
    common.ensure_runtime_dirs()
    monkeypatch.setattr(http.configs, "common", common)

    async def loader() -> bytes:
        return b"new"

    assert await _cached_bytes("https://example.com/a.png", loader) == b"new"
    assert any(common.network_binary_cache_path.iterdir())
    clear_remote_cache()
    assert list(common.network_binary_cache_path.iterdir()) == []


@pytest.mark.asyncio
async def test_images_data_local_and_remote(monkeypatch, tmp_path):
    image_file = tmp_path / "a.png"
    Image.new("RGBA", (2, 2), (255, 0, 0, 255)).save(image_file)

    local_msg = await data_to_message(ImagesData(images=[image_file]))
    assert "image" in str(local_msg)

    async def fake_load_image_bytes(uri):
        assert uri == "https://example.com/a.png"
        return image_file.read_bytes()

    monkeypatch.setattr("nonebot_plugin_blhxwiki.messages.load_image_bytes", fake_load_image_bytes)
    remote_msg = await data_to_message(ImagesData(images=["https://example.com/a.png"]))
    assert "image" in str(remote_msg)


@pytest.mark.asyncio
async def test_audio_and_auto_reply_messages(monkeypatch, tmp_path):
    assert "没有此语音" in str(await data_to_message(AudioData(url=None)))

    async def fake_get_bytes(url):
        assert url == "https://example.com/a.mp3"
        return b"audio"

    monkeypatch.setattr("nonebot_plugin_blhxwiki.messages.get_bytes", fake_get_bytes)
    remote_record = await data_to_message(AudioData(url="https://example.com/a.mp3"))
    assert remote_record[0].type == "record"
    assert remote_record[0].data["file"] == "base64://YXVkaW8="

    async def fail_get_bytes(url):
        return None

    monkeypatch.setattr("nonebot_plugin_blhxwiki.messages.get_bytes", fail_get_bytes)
    assert "语音下载失败QAQ" in str(await data_to_message(AudioData(url="https://example.com/a.mp3")))

    image_file = tmp_path / "reply.png"
    Image.new("RGBA", (2, 2), (0, 255, 0, 255)).save(image_file)
    msg = await data_to_message(AutoReplyData(msg=f"{{text:你好}}{{image:{image_file}}}"))
    assert "你好" in str(msg)
    assert "image" in str(msg)
    missing = await data_to_message(AutoReplyData(msg="{image:not-exists.png}"))
    assert missing[0].data["text"] == "[图片文件丢失]"


@pytest.mark.asyncio
async def test_renderable_data_types_to_image_messages():
    async def fake_html_to_pic(html, **kwargs):
        return b"\x89PNG\r\n\x1a\nhtmlrender"

    samples = [
        ShipAttrData(name="拉菲", level="稀有", camp="白鹰", type="驱逐", naijiu="100"),
        EquipAttrData(name="炮", type="舰炮", tag="驱逐炮", attr="伤害:10", use={"驱逐": 1}),
        SpecialEquipData(name="专武", owner="拉菲", attr="属性:好", use="驱逐"),
        ShipEquipData(),
        StageData(name="1-1", level="1"),
        HelpData(),
    ]
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            "nonebot_plugin_blhxwiki.render._html_renderer", lambda: fake_html_to_pic
        )
        for data in samples:
            msg = await data_to_message(data)
            assert "image" in str(msg)


@pytest.mark.asyncio
async def test_plain_data_messages_and_none_result(monkeypatch):
    assert "没有查询到结果" in str(await data_to_message(SearchData()))
    assert "整装获取" in str(await data_to_message(EquipData(name="炮", camp="白鹰", type="舰炮")))
    assert "获得途径" in str(await data_to_message(ShipData(name="拉菲", level="稀有", camp="白鹰", type="驱逐")))
    msg = await build_message(None, ["wiki", "未知"], user_id=1)
    assert "页面解析有误" in str(msg)

    async def fail_data_to_message(data):
        raise OSError("missing head")

    monkeypatch.setattr("nonebot_plugin_blhxwiki.messages.data_to_message", fail_data_to_message)
    failed = await build_message(ImagesData(images=["missing.png"]), ["wiki", "皮肤"], user_id=1)
    assert "/wikiconfig updateShipIcon" in str(failed)


@pytest.mark.asyncio
async def test_equip_source_message_includes_route_images(monkeypatch):
    async def fake_load_image_bytes(uri):
        return f"image:{uri}".encode()

    monkeypatch.setattr("nonebot_plugin_blhxwiki.messages.load_image_bytes", fake_load_image_bytes)
    data = EquipData(
        name="炮",
        camp="白鹰",
        type="舰炮",
        pic="https://example.com/equip.png",
        from_="箱子",
        piece="1-1",
        route=["https://example.com/route1.png", "↓↓↓↓↓↓↓\n", "https://example.com/route2.png"],
    )

    msg = await data_to_message(data)

    assert [segment.type for segment in msg].count("image") == 3
    assert "研发路线" in str(msg)
    assert "↓↓↓↓↓↓↓" in str(msg)


@pytest.mark.asyncio
async def test_buffer_images_with_pillow_and_bytes_and_path(tmp_path):
    image_file = tmp_path / "x.png"
    Image.new("RGBA", (2, 2), (0, 0, 255, 255)).save(image_file)
    data = BufferImagesData(images=[Image.open(image_file), image_file, image_file.read_bytes()])
    msg = await data_to_message(data)
    assert len(msg) == 3
    assert all(segment.type == "image" for segment in msg)


@pytest.mark.asyncio
async def test_image_helpers(tmp_path, isolated_configs):
    image = Image.new("RGBA", (4, 4), (10, 20, 30, 255))
    data = image_to_bytes(image)
    assert data.startswith(b"\x89PNG")
    path = tmp_path / "img.png"
    path.write_bytes(data)
    loaded = await load_image(path)
    assert loaded.size == (4, 4)
    isolated_configs.wiki.image_noise_on = True
    noised = random_noise(loaded)
    assert noised.size == loaded.size
