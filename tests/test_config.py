from nonebot_plugin_blhxwiki import constants
from nonebot_plugin_blhxwiki.config import ConfigStore, _first_existing_data_root, save_yaml_map


def test_config_store_creates_default_yaml(tmp_path):
    store = ConfigStore()
    store.common = store.common.__class__(tmp_path / "org.iris.wiki")
    store.load_all()

    assert (tmp_path / "org.iris.wiki" / "config" / "CommandConfig.yml").exists()
    assert "wiki" in store.command.wiki
    assert store.command.table_list.startswith("目前支持查询的榜单有")


def test_alias_map_contains_builtin_and_user_alias(tmp_path):
    store = ConfigStore()
    store.common = store.common.__class__(tmp_path / "org.iris.wiki")
    store.load_all()
    store.alias.add_user_alias("狗群主老婆", "天后", store.common)

    assert store.alias.alias_map["小加加"] == "萨拉托加"
    assert store.alias.alias_map["狗群主老婆"] == "天后"


def test_data_root_detects_cloned_resource_pack(tmp_path):
    resource = tmp_path / "blhx-wiki"
    (resource / "image").mkdir(parents=True)
    (resource / "config").mkdir()

    assert _first_existing_data_root(tmp_path) == resource


def test_config_store_loads_runtime_name_lists(tmp_path):
    old_ship = list(constants.SHIP_LIST)
    old_equip = list(constants.EQUIP_LIST)
    old_names = list(constants.NAME_LIST)
    store = ConfigStore()
    store.common = store.common.__class__(tmp_path / "org.iris.wiki")
    store.common.ensure_runtime_dirs()
    save_yaml_map(
        store.common.runtime_name_list_path,
        {
            "ship_list": ["运行时舰娘"],
            "equip_list": ["运行时装备"],
        },
    )

    try:
        store.load_all()

        assert constants.SHIP_LIST == ["运行时舰娘"]
        assert constants.EQUIP_LIST == ["运行时装备"]
        assert constants.NAME_LIST[:2] == ["运行时舰娘", "运行时装备"]
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names
