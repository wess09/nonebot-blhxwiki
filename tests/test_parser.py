import pytest
from bs4 import BeautifulSoup

from nonebot_plugin_blhxwiki.models import (
    AudioData,
    EquipAttrData,
    EquipData,
    ShipEquipData,
    ImagesData,
    SearchData,
    ShipAttrData,
    ShipData,
    SpecialEquipData,
    StageData,
    TextData,
    normalize_wiki_image_url,
)
from nonebot_plugin_blhxwiki.parser import (
    build_time_key,
    normalize_build_time,
    parse_build_time,
    parse_dress_large,
    parse_pic_large,
    parse_wiki_page,
    parse_wedding_large,
    search,
)


def test_search_normalizes_mixed_keyword():
    assert "拉菲" in search(["wiki", "拉-菲"])
    assert "PVE用舰船综合性能强度榜" in search(["wiki", "pve榜"])
    assert "萌新入坑推荐榜" in search(["wiki", "萌新榜"])
    assert "兑换装备推荐榜" in search(["wiki", "兑换榜"])
    assert "井号打捞表" in search(["wiki", "打捞表"])


def test_normalize_build_time():
    assert normalize_build_time("4:00") == "0:04:00"
    assert normalize_build_time("04:00") == "0:04:00"
    assert normalize_build_time("04:00:00") == "4:00:00"
    assert build_time_key("0:27:00") == "00:27:00"
    assert build_time_key("00:27:00") == "00:27:00"


def test_normalize_wiki_image_url_strips_patchwiki_thumb_size():
    assert (
        normalize_wiki_image_url(
            "//patchwiki.biligame.com/images/blhx/thumb/a/ab/skill.png/80px-skill.png"
        )
        == "https://patchwiki.biligame.com/images/blhx/a/ab/skill.png"
    )
    assert normalize_wiki_image_url("/images/blhx/a/ab/ship.png") == (
        "https://wiki.biligame.com/images/blhx/a/ab/ship.png"
    )


def test_parse_build_time_panel():
    html = """
    <html><body>
    <div class="panel panel-info">活动池 拉菲、标枪 企业</div>
    </body></html>
    """
    data = parse_build_time(BeautifulSoup(html, "html.parser"), ["wiki", "建造时间"])
    assert isinstance(data, TextData)
    assert "活动池\n拉菲" in data.text


@pytest.mark.asyncio
async def test_parse_search_page_filters_results():
    html = """
    <h1 id="firstHeading">搜索结果</h1>
    <div class="searchresults">
      <div class="mw-search-result-heading"><a title="拉菲">拉菲</a></div>
      <div class="mw-search-result-heading"><a title="企业">企业</a></div>
    </div>
    """
    data = await parse_wiki_page(html, ["wiki", "拉菲"])
    assert isinstance(data, SearchData)
    assert data.result == ["拉菲"]


@pytest.mark.asyncio
async def test_parse_build_time_exact_and_nearby():
    html = """
    <h1 id="firstHeading">建造时间</h1>
    <table class="wikitable sortable buildingtable">
      <tr><th>时间</th><td>舰船</td></tr>
      <tr><th>00:27:00</th><td>常 轻 拉菲</td></tr>
      <tr><th>0:20:00</th><td>常 轻 拉菲 标枪</td></tr>
      <tr><th>4:00:00</th><td>限 重 企业</td></tr>
    </table>
    """
    padded = await parse_wiki_page(html, ["wiki", "建造时间", "0:27:00"])
    assert isinstance(padded, TextData)
    assert "[常驻轻型池]拉菲" in padded.text
    exact = await parse_wiki_page(html, ["wiki", "建造时间", "4:00:00"])
    assert isinstance(exact, TextData)
    assert "[限定重型池]企业" in exact.text
    nearby = await parse_wiki_page(html, ["wiki", "建造时间", "3:59:00"])
    assert isinstance(nearby, TextData)
    assert "相近的建造时间" in nearby.text


@pytest.mark.asyncio
async def test_parse_ship_attribute_from_minimal_html():
    html = """
    <a title="首页"></a><a title="舰娘图鉴"></a>
    <table class="wikitable sv-general">
      <tr><td><b>白鹰</b><b>拉菲</b><b>USS Laffey</b></td></tr>
      <tr><td></td><td></td><td></td><td></td><td>驱逐</td></tr>
      <tr><td></td><td></td><td></td><td>白鹰</td><td><span id="PNrarity">稀有</span></td></tr>
      <tr><td>建造时间</td><td>0:27:00</td></tr>
      <tr><td>普通掉落点</td><td>2-1</td></tr>
    </table>
    <div class="Contentbox2"><div><img src="ship.png"/></div></div>
    <table class="wikitable sv-performance"></table>
    <table class="wikitable sv-performance">
      <tr></tr>
      <tr><td><span>耐久</span></td><td>100→200</td><td><span>装甲</span></td><td>轻型</td></tr>
      <tr><td><span>炮击</span></td><td><span class="tjmode1">10→20</span></td></tr>
      <tr></tr><tr></tr><tr></tr><tr></tr><tr></tr>
    </table>
    <table class="wikitable sv-skill">
      <tr></tr><tr><td><img src="//patchwiki.biligame.com/images/blhx/thumb/a/ab/skill.png/80px-skill.png"/>所罗门战神</td><td>技能描述</td></tr>
    </table>
    <table class="wikitable sv-equipment">
      <tr></tr><tr></tr>
      <tr><td>1</td><td><span class="tjmode1">驱逐炮</span></td><td><span class="tjmode1">120%</span></td><td><span class="tjmode1">1</span></td><td><span class="tjmode1">0</span></td></tr>
      <tr><td>2</td><td><span class="tjmode1">鱼雷</span></td><td><span class="tjmode1">130%</span></td><td><span class="tjmode1">1</span></td><td><span class="tjmode1">0</span></td></tr>
      <tr><td>3</td><td><span class="tjmode1">防空炮</span></td><td><span class="tjmode1">100%</span></td><td><span class="tjmode1">1</span></td><td><span class="tjmode1">0</span></td></tr>
    </table>
    """
    data = await parse_wiki_page(html, ["wiki", "拉菲"])
    assert isinstance(data, ShipAttrData)
    assert data.name == "拉菲"
    assert data.type == "驱逐"
    assert data.naijiu == "200"
    assert data.skill[0].name.endswith("所罗门战神")
    assert data.skill[0].pic == "https://patchwiki.biligame.com/images/blhx/a/ab/skill.png"


@pytest.mark.asyncio
async def test_parse_ship_subcommands():
    base = """
    <a title="首页"></a><a title="舰娘图鉴"></a>
    <table class="wikitable sv-general">
      <tr><td><b>白鹰</b><b>拉菲</b><b>USS Laffey</b></td></tr>
      <tr><td></td><td></td><td></td><td></td><td>驱逐</td></tr>
      <tr><td></td><td></td><td></td><td>白鹰</td><td><span id="PNrarity">稀有</span></td></tr>
      <tr><td>建造时间</td><td>0:27:00</td></tr>
      <tr><td>普通掉落点</td><td>2-1 2-2</td></tr>
    </table>
    <div class="tab_con active"><img src="ship.png"/></div>
    <div class="Contentbox2"><div><img src="first.png"/></div><img src="skin1.png"/><img src="skin2.png"/></div>
    <div class="Contentbox2"><img src="skin3.png"/></div>
    <table class="wikitable sv-performance"></table><table class="wikitable sv-performance"><tr></tr></table>
    <table class="wikitable sv-skill"><tr></tr></table><table class="wikitable sv-equipment"></table>
    <table class="wikitable sv-category">
      <tr></tr><tr></tr><tr><td></td><td>+1</td><td>炮击+1</td></tr>
      <tr><td></td><td>+2</td><td></td></tr><tr><td></td><td>+3</td><td>炮击+2</td></tr>
    </table>
    <table class="wikitable sv-remark"><tr></tr><tr><td>评价<br>很好</td></tr></table>
    <table class="table-ShipWordsTable"><tr data-key="skill"><td><a href="voice.mp3">语音</a></td></tr></table>
    """
    from_data = await parse_wiki_page(base, ["wiki", "拉菲", "出处"])
    assert isinstance(from_data, ShipData)
    assert "2-1" in from_data.normal_from
    retrofit_html = (
        base
        + """
        <h2><span id="改造详情"></span></h2>
        <div>
          <table></table>
          <table><tr><td>最终需求 舰娘等级85</td></tr></table>
        </div>
        """
    )
    update = await parse_wiki_page(retrofit_html, ["wiki", "拉菲", "改造"])
    assert isinstance(update, TextData)
    assert update.text == "改造最终需求 舰娘等级85"
    no_update = await parse_wiki_page(base, ["wiki", "拉菲", "改"])
    assert isinstance(no_update, TextData)
    assert no_update.text == "还没有改造呢~"
    skins = await parse_wiki_page(base, ["wiki", "拉菲", "皮肤"])
    assert isinstance(skins, ImagesData)
    assert skins.images == ["skin1.png", "skin2.png", "skin3.png"]
    tech = await parse_wiki_page(base, ["wiki", "拉菲", "科技点"])
    assert isinstance(tech, TextData)
    assert "获取时科技点+1" in tech.text
    evaluate = await parse_wiki_page(base, ["wiki", "拉菲", "评价"])
    assert isinstance(evaluate, TextData)
    assert evaluate.at is True
    audio = await parse_wiki_page(base, ["wiki", "拉菲", "技能"])
    assert isinstance(audio, AudioData)
    assert audio.url == "voice.mp3"


@pytest.mark.asyncio
async def test_parse_ship_equip_keeps_multiple_icons_per_row():
    html = """
    <a title="首页"></a><a title="舰娘图鉴"></a>
    <table class="wikitable sv-general">
      <tr><td><b>白鹰</b><b>拉菲</b><b>USS Laffey</b></td></tr>
    </table>
    <div class="row"></div>
    <div class="row">
      <table><tbody>
        <tr><td style="background:#cccccc">主炮</td></tr>
        <tr><td style="background:#f9f593">萌新强力炮<img src="a.png"/><img src="b.png"/><img src="c.png"/></td></tr>
      </tbody></table>
      <table><tbody><tr><td style="background:#cccccc">鱼雷</td></tr></tbody></table>
    </div>
    """

    data = await parse_wiki_page(html, ["wiki", "拉菲", "配装"])

    assert isinstance(data, ShipEquipData)
    assert data.equip_lists[0][1].text == "萌新强力炮"
    assert data.equip_lists[0][1].pics == ["a.png", "b.png", "c.png"]


@pytest.mark.asyncio
async def test_parse_equip_attribute_and_source():
    html = """
    <a title="首页"></a><a title="舰炮"></a>
    <li class="active">白鹰</li>
    <ul class="equip">
      <li style="text-align:center;font-size:1.2em;background:#f9f593">双联装127mm</li>
      <li><div>舰炮</div><div>驱逐炮</div><b>T3</b><img src="equip.png"/></li>
      <li><table><tr><td>伤害</td><td>10x4</td></tr></table></li>
      <li><table><tr><td>描述</td><td>好用</td></tr></table></li>
      <li><td><span>驱逐<sup class="mainAppShipType">主</sup></span><span>轻巡</span></td></li>
    </ul>
    <table class="table table-bordered">
      <tr><th>整装获取</th><td>箱子</td></tr>
      <tr><th>图纸获取</th><td>1-1</td></tr>
      <tr><th>研发路线</th><td><img src="route1.png">&gt;-&gt;<img src="route2.png"></td></tr>
    </table>
    """
    attr = await parse_wiki_page(html, ["wiki", "127"])
    assert isinstance(attr, EquipAttrData)
    assert attr.name == "双联装127mm"
    assert attr.use["驱逐"] == 1
    source = await parse_wiki_page(html, ["wiki", "127", "出处"])
    assert isinstance(source, EquipData)
    assert source.from_ == "箱子"
    assert "route1.png" in source.route
    assert "route2.png" in source.route


@pytest.mark.asyncio
async def test_parse_special_equip():
    html = """
    <a title="首页"></a><a title="特殊兵装"></a>
    <span class="AF">拉菲</span>
    <ul class="equip">
      <li style="text-align:center;font-size:1.2em;background:#ae90ef">枕头</li>
      <li><b>T0</b><img src="sp.png"/></li>
      <li><table><tr><td>属性</td><td>炮击+10</td></tr></table></li>
      <li><td>驱逐</td></li>
    </ul>
    """
    data = await parse_wiki_page(html, ["wiki", "枕头"])
    assert isinstance(data, SpecialEquipData)
    assert data.owner == "拉菲"
    assert "炮击+10" in data.attr


@pytest.mark.asyncio
async def test_parse_table_and_stage():
    table = """
    <h1 id="firstHeading">装备一图榜</h1>
    <div class="noresize"><img src="top.png"/></div>
    """
    table_data = await parse_wiki_page(table, ["wiki", "装备一图榜"])
    assert isinstance(table_data, ImagesData)
    assert table_data.images == ["top.png"]

    stage = """
    <h1 id="firstHeading">1-1</h1><div id="mw-normal-catlinks">关卡图鉴</div>
    <table class="wikitable">
      <tr><th>▶ 1-1 ：近海演习</th></tr>
      <tr><th>敌舰等级</th><td>1 ： 2 <img alt="小型.png"/></td></tr>
      <tr><th>BOSS位置</th><td>位置<br/>A1<br/>等级：3<br/>经验：30</td></tr>
      <tr><th>油耗上限</th><td>10</td></tr>
      <tr><th>旗舰刷新</th><td>2</td></tr>
    </table>
    <table class="wikitable"><tr><td><img src="map.png"/></td></tr></table>
    <table class="table-DropList"><tr><th>舰船</th><td><span class="xtb-image"><img src="drop.png"/>装备</span></td></tr></table>
    """
    stage_data = await parse_wiki_page(stage, ["wiki", "1-1"])
    assert isinstance(stage_data, StageData)
    assert stage_data.name == "1-1"
    assert stage_data.boss == "A1|||"
    assert stage_data.boss_level == "等级：3"
    assert stage_data.boss_exp == "30"
    assert stage_data.drop_table.drop_line_list[0].label == "舰船"


def test_local_image_parsers(isolated_configs):
    skin_dir = isolated_configs.common.ship_skin_path
    ship_dir = isolated_configs.common.ship_path
    skin_dir.mkdir(parents=True, exist_ok=True)
    ship_dir.mkdir(parents=True, exist_ok=True)
    (skin_dir / "拉菲_1.png").write_bytes(b"x")
    (skin_dir / "拉菲_W.png").write_bytes(b"x")
    (ship_dir / "拉菲.png").write_bytes(b"x")

    dress = parse_dress_large(["wiki", "拉菲"])
    assert isinstance(dress, ImagesData)
    assert dress.images == [skin_dir / "拉菲_1.png", skin_dir / "拉菲_W.png"]
    wedding = parse_wedding_large(["wiki", "拉菲"])
    assert isinstance(wedding, ImagesData)
    assert wedding.images == [skin_dir / "拉菲_W.png"]
    large = parse_pic_large(["wiki", "拉菲"])
    assert isinstance(large, ImagesData)
    assert large.images == [ship_dir / "拉菲.png"]
