import nonebot

nonebot.init(driver="~none")

import json

import pytest
from nonebot.adapters.onebot.v11 import Message, MessageSegment
from PIL import Image

from nonebot_plugin_blhxwiki import handlers
from nonebot_plugin_blhxwiki.checker import check
from nonebot_plugin_blhxwiki.config import configs
from nonebot_plugin_blhxwiki.constants import ship_tech_points_map
from nonebot_plugin_blhxwiki.draw import ACTIVE_SHIP_MAP, ActivePool, ShipRate, draw, draw_active, load_active_pools
from nonebot_plugin_blhxwiki.handlers import phrase_command
from nonebot_plugin_blhxwiki.models import (
    BufferImagesData,
    EquipAttrData,
    HelpData,
    ImagesData,
    SearchData,
    TechPointTableData,
    TextData,
)
from nonebot_plugin_blhxwiki.question import Question
from nonebot_plugin_blhxwiki.services import (
    handle_alias_text,
    handle_reply_message,
    handle_reply_text,
    handle_wikiconfig_parts_async,
    handle_wikiconfig_parts,
    parse_dynamic_wiki_command_text,
    parse_wiki_command_text,
    poke_wiki_command,
    run_tech_point_filter_query,
    run_wiki_query,
    split_command,
)


class DummyGroupEvent:
    group_id = 42
    user_id = 100

    def __init__(self, text: str = ""):
        self._text = text

    def get_plaintext(self) -> str:
        return self._text


class DummyMatcher:
    def __init__(self):
        self.sent = []
        self.finished = []

    async def send(self, message):
        self.sent.append(message)

    async def finish(self, message=None):
        self.finished.append(message)
        raise RuntimeError("finished")


class DummyWikiResult:
    def __init__(self, data, command_list):
        self.data = data
        self.command_list = command_list


class DummyBot:
    self_id = "12345"

    def __init__(self):
        self.calls = []
        self.fail = False

    async def call_api(self, api: str, **data):
        self.calls.append((api, data))
        if self.fail:
            raise RuntimeError("api failed")
        return {"message_id": 1}


def test_phrase_command_extracts_alias_and_action():
    assert phrase_command("wiki拉菲皮肤") == ["wiki", "拉菲", "皮肤"]
    assert phrase_command("wiki拉菲改造") == ["wiki", "拉菲", "改造"]


def test_draw_list_returns_text():
    data = draw("列表")
    assert isinstance(data, TextData)
    assert "轻池" in data.text


def test_checker_handles_help_and_draw():
    help_data = check(["wiki", "help"], group_id=1)
    assert isinstance(help_data, HelpData)
    draw_data = check(["wiki", "大建"], group_id=1)
    assert isinstance(draw_data, BufferImagesData)


def test_command_text_helpers():
    assert split_command(" 拉菲   皮肤 ") == ["拉菲", "皮肤"]
    assert parse_wiki_command_text("") == ["wiki", "help"]
    assert parse_wiki_command_text("拉菲 皮肤") == ["wiki", "拉菲", "皮肤"]


def test_dynamic_wiki_command_uses_runtime_prefix(isolated_configs):
    isolated_configs.command.wiki = ["AZ"]
    isolated_configs.wiki.command_parse_on = False

    assert parse_dynamic_wiki_command_text("az 拉菲 皮肤") == ["wiki", "拉菲", "皮肤"]
    assert parse_dynamic_wiki_command_text("AZ 特装型布里MKIII 原皮") == [
        "wiki",
        "特装型布里MKIII",
        "原皮",
    ]
    assert parse_dynamic_wiki_command_text("az") == ["wiki", "help"]
    assert parse_dynamic_wiki_command_text("wiki 拉菲") is None
    assert phrase_command("az拉菲皮肤") is None


def test_poke_wiki_command_respects_config(isolated_configs):
    assert poke_wiki_command() == ["wiki", "小加加", "触摸"]
    isolated_configs.command.touch_first_param = "无"
    assert poke_wiki_command() is None
    isolated_configs.command.touch_first_param = "小加加"
    isolated_configs.command.touch_second_param = "无"
    assert poke_wiki_command() is None


@pytest.mark.asyncio
async def test_guess_ship_start_shared_entry(monkeypatch):
    class QuickQuestion:
        max_time = 0.001
        choices = {"A": "拉菲.png", "B": "标枪.png"}
        result = "A"

        def question_ship(self):
            return self

        async def to_message(self):
            return Message("题目")

    matcher = DummyMatcher()
    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.Question", QuickQuestion)

    await handlers._start_guess_ship(DummyGroupEvent("猜老婆"), matcher)

    assert str(matcher.sent[0]) == "题目"
    assert "回答超时" in str(matcher.sent[1])
    assert DummyGroupEvent.group_id not in handlers._question_sessions


@pytest.mark.asyncio
async def test_plain_message_guess_ship_triggers_start(monkeypatch):
    calls = []

    async def fake_start(event, matcher):
        calls.append((event.get_plaintext(), matcher))

    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers._start_guess_ship", fake_start)

    await handlers.handle_plain_parse(DummyBot(), DummyGroupEvent("猜舰娘"))

    assert calls == [("猜舰娘", handlers.plain_parse)]


@pytest.mark.asyncio
async def test_plain_message_dynamic_wiki_prefix(monkeypatch, isolated_configs):
    isolated_configs.command.wiki = ["az"]
    isolated_configs.wiki.command_parse_on = False
    calls = []

    async def fake_send(bot, event, command_list, matcher=handlers.wiki, search_again=True):
        calls.append((bot, event.get_plaintext(), command_list, matcher, search_again))

    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers._send_wiki_result", fake_send)

    await handlers.handle_plain_parse(DummyBot(), DummyGroupEvent("az 拉菲 皮肤"))

    assert len(calls) == 1
    assert isinstance(calls[0][0], DummyBot)
    assert calls[0][1:] == ("az 拉菲 皮肤", ["wiki", "拉菲", "皮肤"], handlers.plain_parse, True)


@pytest.mark.asyncio
async def test_plain_message_phrase_uses_plain_parse_matcher(monkeypatch, isolated_configs):
    isolated_configs.command.wiki = ["wiki"]
    isolated_configs.wiki.command_parse_on = True
    calls = []

    async def fake_send(bot, event, command_list, matcher=handlers.wiki, search_again=True):
        calls.append((bot, event.get_plaintext(), command_list, matcher, search_again))

    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers._send_wiki_result", fake_send)

    await handlers.handle_plain_parse(DummyBot(), DummyGroupEvent("wiki拉菲皮肤"))

    assert len(calls) == 1
    assert calls[0][1:] == ("wiki拉菲皮肤", ["wiki", "拉菲", "皮肤"], handlers.plain_parse, False)


@pytest.mark.asyncio
async def test_try_send_images_forward_uses_onebot_nodes(monkeypatch):
    async def fake_load_image_bytes(image):
        return f"image:{image}".encode()

    bot = DummyBot()
    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.load_image_bytes", fake_load_image_bytes)

    sent = await handlers._try_send_images_forward(
        bot,
        DummyGroupEvent(),
        ImagesData(images=["https://example.com/a.png", "https://example.com/b.png"]),
    )

    assert sent is True
    assert bot.calls[0][0] == "send_group_forward_msg"
    assert bot.calls[0][1]["group_id"] == DummyGroupEvent.group_id
    nodes = bot.calls[0][1]["messages"]
    assert len(nodes) == 2
    assert all(node.type == "node" for node in nodes)
    assert all(node.data["content"][0].type == "image" for node in nodes)


@pytest.mark.asyncio
async def test_try_send_images_forward_falls_back_on_api_failure(monkeypatch):
    async def fake_load_image_bytes(image):
        return b"image"

    bot = DummyBot()
    bot.fail = True
    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.load_image_bytes", fake_load_image_bytes)

    sent = await handlers._try_send_images_forward(
        bot,
        DummyGroupEvent(),
        ImagesData(images=["https://example.com/a.png", "https://example.com/b.png"]),
    )

    assert sent is False


@pytest.mark.asyncio
async def test_send_wiki_result_finishes_supplied_matcher_after_forward(monkeypatch):
    matcher = DummyMatcher()

    async def fake_run(command_list, group_id, search_again=True):
        return DummyWikiResult(ImagesData(images=["a.png", "b.png"]), command_list)

    async def fake_forward(bot, event, data):
        return True

    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.run_wiki_query", fake_run)
    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers._try_send_images_forward", fake_forward)

    with pytest.raises(RuntimeError, match="finished"):
        await handlers._send_wiki_result(
            DummyBot(),
            DummyGroupEvent(),
            ["wiki", "拉菲", "皮肤"],
            matcher,
        )

    assert matcher.finished == [None]


@pytest.mark.asyncio
async def test_send_wiki_result_finishes_supplied_matcher_with_message(monkeypatch):
    matcher = DummyMatcher()

    async def fake_run(command_list, group_id, search_again=True):
        return DummyWikiResult(TextData(text="ok"), command_list)

    async def fake_build(data, command_list, user_id=None):
        return Message("ok")

    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.run_wiki_query", fake_run)
    monkeypatch.setattr("nonebot_plugin_blhxwiki.handlers.build_message", fake_build)

    with pytest.raises(RuntimeError, match="finished"):
        await handlers._send_wiki_result(None, DummyGroupEvent(), ["wiki", "help"], matcher)

    assert str(matcher.finished[0]) == "ok"


@pytest.mark.asyncio
async def test_guess_ship_start_respects_group_ban(isolated_configs):
    isolated_configs.wiki.gauss_ship_ban_list.append(str(DummyGroupEvent.group_id))
    matcher = DummyMatcher()

    with pytest.raises(RuntimeError, match="finished"):
        await handlers._start_guess_ship(DummyGroupEvent("猜老婆"), matcher)

    assert matcher.finished == ["本群未开启猜老婆功能喵"]


@pytest.mark.asyncio
async def test_tech_point_filter_query_uses_runtime_table():
    old_map = dict(ship_tech_points_map)
    try:
        ship_tech_points_map.clear()
        ship_tech_points_map["驱逐"] = {
            "炮击": [[f"船{index}", "白鹰", "稀有", "+1", "+2"] for index in range(12)]
        }
        data = await run_tech_point_filter_query(["wiki", "筛选", "驱逐", "炮击", "2"])
        assert isinstance(data, TechPointTableData)
        assert data.at is True
        assert data.page == 2
        assert data.rows[0][0] == "船10"
        out_of_index = await run_tech_point_filter_query(["wiki", "筛选", "驱逐", "炮击", "3"])
        invalid = await run_tech_point_filter_query(["wiki", "筛选", "驱逐", "雷击", "1"])
        assert out_of_index.text == "out of Index"
        assert invalid.text.startswith("输入指令")
    finally:
        ship_tech_points_map.clear()
        ship_tech_points_map.update(old_map)


def test_alias_service_success_conflict_and_noop(isolated_configs):
    assert handle_alias_text("普通聊天").handled is False
    conflict = handle_alias_text("添加别名 wiki 拉菲")
    assert conflict.message.startswith("这个别名")
    same = handle_alias_text("添加别名 拉菲 拉菲")
    assert same.message.startswith("别名和正式名一样")
    result = handle_alias_text("添加别名 小拉菲 拉菲")
    assert result.handled is True
    assert "小拉菲 -> 拉菲" in result.message
    assert isolated_configs.alias.alias_map["小拉菲"] == "拉菲"


@pytest.mark.asyncio
async def test_run_wiki_query_uses_checker_alias_and_fetch(isolated_configs):
    isolated_configs.alias.add_user_alias("小拉菲", "拉菲", isolated_configs.common)
    help_result = await run_wiki_query(["wiki", "help"], group_id=1)
    assert isinstance(help_result.data, HelpData)
    assert help_result.command_list == ["wiki", "help"]

    async def fetch(url: str) -> str:
        if "%E6%8B%89%E8%8F%B2" in url:
            return """
            <a title="首页"></a><a title="舰娘图鉴"></a>
            <table class="wikitable sv-general">
              <tr><td><b>白鹰</b><b>拉菲</b><b>USS Laffey</b></td></tr>
              <tr><td></td><td></td><td></td><td></td><td>驱逐</td></tr>
              <tr><td></td><td></td><td></td><td>白鹰</td><td><span id="PNrarity">稀有</span></td></tr>
            </table>
            <div class="Contentbox2"><div><img src="ship.png"/></div></div>
            <table class="wikitable sv-performance"></table><table class="wikitable sv-performance"><tr></tr></table>
            <table class="wikitable sv-skill"><tr></tr></table><table class="wikitable sv-equipment"></table>
            """
        return """
        <h1 id="firstHeading">搜索结果</h1>
        <div class="searchresults">
          <div class="mw-search-result-heading"><a title="拉菲">拉菲</a></div>
        </div>
        """

    result = await run_wiki_query(["wiki", "小拉菲"], group_id=1, fetch_text=fetch)
    assert result.data.name == "拉菲"
    assert result.command_list[1] == "拉菲"


@pytest.mark.asyncio
async def test_run_wiki_query_resolves_renamed_fw190_aliases(isolated_configs):
    async def fetch(url: str) -> str:
        assert "试作舰载型FW-190_A-5" in url
        return """
        <a title="首页"></a><a title="舰载机"></a>
        <ul class="equip">
          <li style="text-align:center;font-size:1.2em;background:#f9f593">试作舰载型FW-190 A-5</li>
          <li><div>战斗机</div><div>铁血</div><b>T0</b><img src="fw.png"/></li>
          <li><table><tr><td>伤害</td><td>100</td></tr></table></li>
          <li><table><tr><td><div class="appShipType">航母</div></td></tr></table></li>
        </ul>
        """

    for query in ("fw", "百舌鸟", "试作型舰载fw-190_a-5"):
        result = await run_wiki_query(["wiki", query], group_id=1, fetch_text=fetch)

        assert isinstance(result.data, EquipAttrData)
        assert result.data.name == "试作舰载型FW-190 A-5"
        assert result.command_list[1].startswith("试作舰载型FW-190_A-5")


@pytest.mark.asyncio
async def test_run_wiki_query_rejects_extra_regular_arguments(isolated_configs):
    async def fetch(url: str) -> str:
        raise AssertionError("invalid command should not fetch wiki pages")

    result = await run_wiki_query(["wiki", "拉菲", "皮肤", "多余"], group_id=1, fetch_text=fetch)

    assert isinstance(result.data, TextData)
    assert result.data.text.startswith("输入指令有误")


def test_wikiconfig_service_toggles_and_clear(isolated_configs):
    group_id = 42
    (isolated_configs.common.ship_output_path / "old.txt").write_text("x")
    (isolated_configs.common.equip_output_path / "old.txt").write_text("x")
    (isolated_configs.common.stage_output_path / "old.txt").write_text("x")
    nested = isolated_configs.common.ship_output_path / "nested"
    nested.mkdir()
    (nested / "old.txt").write_text("x")
    assert handle_wikiconfig_parts([], group_id) == "请输入配置子命令喵"
    assert handle_wikiconfig_parts(["舰船装备详情", "true"], group_id) == "设置成功喵"
    assert isolated_configs.wiki.ship_equip_efficiency_on is True
    assert handle_wikiconfig_parts(["大建", "false"], group_id) == "设置成功喵"
    assert str(group_id) in isolated_configs.wiki.draw_ship_ban_list
    assert handle_wikiconfig_parts(["大建", "true"], group_id) == "设置成功喵"
    assert str(group_id) not in isolated_configs.wiki.draw_ship_ban_list
    assert handle_wikiconfig_parts(["猜老婆", "false"], group_id) == "设置成功喵"
    assert str(group_id) in isolated_configs.wiki.gauss_ship_ban_list
    assert handle_wikiconfig_parts(["涩涩", "true"], group_id) == "设置成功喵"
    assert str(group_id) in isolated_configs.wiki.setu_list
    assert handle_wikiconfig_parts(["clear"], group_id) == "缓存清除成功喵"
    assert not any(item.is_file() for item in isolated_configs.common.ship_output_path.rglob("*"))
    assert not any(item.is_file() for item in isolated_configs.common.equip_output_path.rglob("*"))
    assert not any(item.is_file() for item in isolated_configs.common.stage_output_path.rglob("*"))
    assert nested.exists()
    assert not any(nested.iterdir())
    assert handle_wikiconfig_parts(["未知"], group_id) == "未知配置子命令喵"


@pytest.mark.asyncio
async def test_wikiconfig_async_update_commands(monkeypatch, isolated_configs):
    async def fake_update_all():
        return "更新完毕喵"

    async def fake_update_ship_icon():
        return 2

    monkeypatch.setattr("nonebot_plugin_blhxwiki.services.update_all", fake_update_all)
    monkeypatch.setattr("nonebot_plugin_blhxwiki.services.update_ship_icon", fake_update_ship_icon)

    assert await handle_wikiconfig_parts_async(["update"], 42) == "更新完毕喵"
    assert await handle_wikiconfig_parts_async(["updateShipIcon"], 42) == "舰娘头像更新完毕喵\n新增头像：2"


def test_reply_service_lifecycle(isolated_configs):
    assert handle_reply_text("") == "请输入 reply 子命令喵"
    assert handle_reply_text("list") == "还没有设置自动回复指令喵"
    assert handle_reply_text("set hello 你好") == "设置成功喵"
    assert isolated_configs.auto_reply.reply_command_map["hello"] == "{text:你好}"
    assert handle_reply_text("set hello 你好2").startswith("该自动回复")
    assert "hello" in handle_reply_text("list")
    assert handle_reply_text("reset hello 你好3") == "设置成功喵"
    assert isolated_configs.auto_reply.reply_command_map["hello"] == "{text:你好3}"
    assert handle_reply_text("delete hello") == "删除成功喵"
    assert "hello" not in isolated_configs.auto_reply.reply_command_map
    assert handle_reply_text("delete missing") == "还没有该指令喵"
    assert handle_reply_text("set only_command") == "参数有误喵"


def test_reply_delete_removes_multi_digit_image_files(isolated_configs):
    reply_path = isolated_configs.common.reply_image_path
    (reply_path / "hello_0.png").write_bytes(b"x")
    (reply_path / "hello_10.png").write_bytes(b"x")
    (reply_path / "hello_extra.png").write_bytes(b"x")
    (reply_path / "other_10.png").write_bytes(b"x")
    isolated_configs.auto_reply.reply_command_map["hello"] = "{text:old}"

    assert handle_reply_text("delete hello") == "删除成功喵"

    assert not (reply_path / "hello_0.png").exists()
    assert not (reply_path / "hello_10.png").exists()
    assert (reply_path / "hello_extra.png").exists()
    assert (reply_path / "other_10.png").exists()


@pytest.mark.asyncio
async def test_reply_message_saves_image_segments(isolated_configs, tmp_path):
    image_file = tmp_path / "reply.png"
    Image.new("RGBA", (2, 2), (30, 40, 50, 255)).save(image_file)

    message = Message(
        [
            MessageSegment.text("set hello 你好"),
            MessageSegment.image(str(image_file)),
        ]
    )

    assert await handle_reply_message(message) == "设置成功喵"
    stored = isolated_configs.common.reply_image_path / "hello_0.png"
    assert stored.exists()
    assert isolated_configs.auto_reply.reply_command_map["hello"] == f"{{text:你好}}{{image:{stored}}}"

    reset = Message([MessageSegment.text("reset hello 新图")])
    assert await handle_reply_message(reset) == "设置成功喵"
    assert not stored.exists()
    assert isolated_configs.auto_reply.reply_command_map["hello"] == "{text:新图}"


@pytest.mark.asyncio
async def test_reply_message_keeps_images_after_short_text_args(isolated_configs, tmp_path):
    image_file = tmp_path / "reply.png"
    Image.new("RGBA", (2, 2), (80, 40, 20, 255)).save(image_file)

    image_only = Message(
        [
            MessageSegment.text("set pic "),
            MessageSegment.image(str(image_file)),
        ]
    )

    assert await handle_reply_message(image_only) == "设置成功喵"
    pic_file = isolated_configs.common.reply_image_path / "pic_0.png"
    assert pic_file.exists()
    assert isolated_configs.auto_reply.reply_command_map["pic"] == f"{{image:{pic_file}}}"

    text_and_image = Message(
        [
            MessageSegment.text("set mixed 你好 "),
            MessageSegment.image(str(image_file)),
        ]
    )

    assert await handle_reply_message(text_and_image) == "设置成功喵"
    mixed_file = isolated_configs.common.reply_image_path / "mixed_0.png"
    assert mixed_file.exists()
    assert isolated_configs.auto_reply.reply_command_map["mixed"] == (
        f"{{text:你好}}{{image:{mixed_file}}}"
    )


@pytest.mark.asyncio
async def test_reply_reset_keeps_old_images_when_new_content_invalid(isolated_configs):
    reply_path = isolated_configs.common.reply_image_path
    old_file = reply_path / "hello_0.png"
    old_file.write_bytes(b"old")
    isolated_configs.auto_reply.reply_command_map["hello"] = f"{{image:{old_file}}}"

    invalid_reset = Message(
        [
            MessageSegment.text("reset hello "),
            MessageSegment.image("missing.png"),
        ]
    )

    assert await handle_reply_message(invalid_reset) == "参数有误喵"
    assert old_file.exists()
    assert isolated_configs.auto_reply.reply_command_map["hello"] == f"{{image:{old_file}}}"


def test_active_pool_loading_and_draw(isolated_configs):
    pool_file = isolated_configs.common.json_string / "active_pool.json"
    pool_file.write_text(
        json.dumps(
            [
                {
                    "name": "活动",
                    "ur": [{"name": "彩船", "probability": 12}],
                    "ssr": [{"name": "金船", "probability": 20}],
                    "sr": [{"name": "紫船", "probability": 20}],
                    "r": [{"name": "蓝船", "probability": 10}],
                }
            ],
            ensure_ascii=False,
        ),
        encoding="gbk",
    )
    load_active_pools()
    assert "活动" in ACTIVE_SHIP_MAP
    assert "活动" in draw("列表").text
    result = draw("活动")
    assert isinstance(result, BufferImagesData)


def test_draw_active_probability_validation():
    bad_ssr = ActivePool(name="bad", ssr=[ShipRate("a", 80)])
    assert "SSR概率错误" in draw_active(bad_ssr).text
    bad_ur = ActivePool(name="bad", ur=[ShipRate("a", 80)])
    assert "UR概率错误" in draw_active(bad_ur).text


@pytest.mark.asyncio
async def test_question_generation_and_message(isolated_configs):
    isolated_configs.common.ship_path.mkdir(parents=True, exist_ok=True)
    for index in range(6):
        Image.new("RGBA", (260, 260), (index * 30, 10, 10, 255)).save(
            isolated_configs.common.ship_path / f"ship{index}.png"
        )
    question = Question(size=6).question_ship()
    assert len(question.choices) == 6
    assert question.result in question.choices
    message = await question.to_message()
    assert "image" in str(message)
    assert "A." in str(message)


def test_checker_respects_group_bans_and_specials(isolated_configs):
    isolated_configs.wiki.draw_ship_ban_list.append("1")
    assert "未开启大建" in check(["wiki", "大建"], group_id=1).text
    isolated_configs.auto_reply.reply_command_map["hello"] = "{text:world}"
    assert check(["wiki", "hello"], group_id=1).msg == "{text:world}"
    assert "语音" in check(["wiki", "拉菲", "语音"], group_id=1).text
    isolated_configs.command.setu_path = str(isolated_configs.common.root / "setu")
    assert "不许涩涩" in check(["wiki", "涩图"], group_id=1).text
