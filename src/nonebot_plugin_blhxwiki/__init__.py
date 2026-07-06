from nonebot.plugin import PluginMetadata

__plugin_meta__ = PluginMetadata(
    name="碧蓝航线 Wiki",
    description="查询碧蓝航线 Biligame Wiki 数据，支持舰船、装备、榜单、大建和猜老婆。",
    usage=(
        "wiki\n"
        "wiki 拉菲\n"
        "wiki 拉菲 皮肤\n"
        "wiki 533 出处\n"
        "wiki 大建\n"
        "猜老婆"
    ),
    type="application",
    homepage="https://github.com/wess09/blhx-wiki-mirai-plugin",
    supported_adapters={"~onebot.v11"},
)

from . import handlers as handlers
