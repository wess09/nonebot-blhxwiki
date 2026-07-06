import nonebot

nonebot.init(driver="~none")

from nonebot_plugin_blhxwiki.checker import check
from nonebot_plugin_blhxwiki.draw import draw
from nonebot_plugin_blhxwiki.handlers import phrase_command
from nonebot_plugin_blhxwiki.models import BufferImagesData, TextData


def test_phrase_command_extracts_alias_and_action():
    assert phrase_command("wiki拉菲皮肤") == ["wiki", "拉菲", "皮肤"]


def test_draw_list_returns_text():
    data = draw("列表")
    assert isinstance(data, TextData)
    assert "轻池" in data.text


def test_checker_handles_help_and_draw():
    help_data = check(["wiki", "help"], group_id=1)
    assert help_data is not None
    draw_data = check(["wiki", "大建"], group_id=1)
    assert isinstance(draw_data, BufferImagesData)
