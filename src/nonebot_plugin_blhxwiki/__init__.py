from nonebot.plugin import PluginMetadata

__plugin_meta__ = PluginMetadata(
    name="碧蓝航线 Wiki",
    description="查询碧蓝航线 Biligame Wiki 数据，支持舰船、装备、榜单、大建、猜老婆和自动回复。",
    usage=(
        "wiki\n"
        "wiki 拉菲\n"
        "wiki 拉菲 皮肤\n"
        "wiki 拉菲 配装\n"
        "wiki 533 出处\n"
        "wiki 大建\n"
        "wiki 筛选 驱逐 炮击 1\n"
        "猜老婆\n"
        "/reply set test 测试\n"
        "/wikiconfig update"
    ),
    type="application",
    homepage="https://github.com/wess09/blhx-wiki-mirai-plugin",
    supported_adapters={"~onebot.v11"},
)


def _nonebot_initialized() -> bool:
    try:
        from nonebot import get_driver

        get_driver()
    except ValueError:
        return False
    return True


if _nonebot_initialized():
    from nonebot import get_driver

    from .config_reload import start_config_hot_reload, stop_config_hot_reload

    driver = get_driver()
    driver.on_startup(start_config_hot_reload)
    driver.on_shutdown(stop_config_hot_reload)

    from . import handlers as handlers
