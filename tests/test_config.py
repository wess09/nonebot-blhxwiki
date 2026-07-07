from nonebot_plugin_blhxwiki import constants
from nonebot_plugin_blhxwiki import config_reload
from nonebot_plugin_blhxwiki.config import (
    ConfigStore,
    _first_existing_data_root,
    load_yaml_map,
    save_yaml_map,
)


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


def test_data_root_prefers_more_complete_resource_pack(tmp_path):
    old_resource = tmp_path / "blhx-wiki"
    new_resource = tmp_path / "blhx_wiki"
    (old_resource / "image").mkdir(parents=True)
    (old_resource / "config").mkdir()
    (new_resource / "image" / "equip").mkdir(parents=True)
    (new_resource / "config").mkdir()
    for index in range(3):
        (new_resource / "image" / "equip" / f"equip{index}.png").write_bytes(b"x")

    assert _first_existing_data_root(tmp_path) == new_resource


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

        assert constants.SHIP_LIST[0] == "运行时舰娘"
        assert "威廉·d·波特" in constants.SHIP_LIST
        assert constants.EQUIP_LIST[0] == "运行时装备"
        assert "零号协议密钥" in constants.EQUIP_LIST
        assert constants.NAME_LIST[0] == "运行时舰娘"
        assert "运行时装备" in constants.NAME_LIST
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names


def test_load_yaml_map_accepts_gbk_legacy_configs(tmp_path):
    file = tmp_path / "AliasConfig.yml"
    file.write_bytes(
        "ALIAS_USER_MAP:\n  小拉菲: 拉菲\n  老舰载机: 试作舰载型FW-190_A-5\n".encode("gbk")
    )

    values = load_yaml_map(file)

    assert values["ALIAS_USER_MAP"]["小拉菲"] == "拉菲"
    assert values["ALIAS_USER_MAP"]["老舰载机"] == "试作舰载型FW-190_A-5"


def test_config_store_loads_gbk_runtime_name_lists(tmp_path):
    old_ship = list(constants.SHIP_LIST)
    old_equip = list(constants.EQUIP_LIST)
    old_names = list(constants.NAME_LIST)
    store = ConfigStore()
    store.common = store.common.__class__(tmp_path / "org.iris.wiki")
    store.common.ensure_runtime_dirs()
    store.common.runtime_name_list_path.write_bytes(
        "ship_list:\n- 旧资源舰娘\nequip_list:\n- 旧资源装备\n".encode("gbk")
    )

    try:
        store.load_all()

        assert constants.SHIP_LIST[0] == "旧资源舰娘"
        assert constants.EQUIP_LIST[0] == "旧资源装备"
        assert constants.NAME_LIST[0] == "旧资源舰娘"
        assert "旧资源装备" in constants.NAME_LIST
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names


def test_config_store_autoloads_cloned_resource_pack_runtime_names(tmp_path, monkeypatch):
    old_ship = list(constants.SHIP_LIST)
    old_equip = list(constants.EQUIP_LIST)
    old_names = list(constants.NAME_LIST)
    resource = tmp_path / "blhx-wiki"
    (resource / "image").mkdir(parents=True)
    (resource / "config").mkdir()
    save_yaml_map(
        resource / "config" / "RuntimeNameList.yml",
        {
            "ship_list": ["资源包舰娘"],
            "equip_list": ["资源包装备", "零号协议密钥"],
        },
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("BLHXWIKI_DATA_DIR", raising=False)

    try:
        store = ConfigStore()
        store.load_all()

        assert store.common.root == resource.resolve()
        assert constants.SHIP_LIST[0] == "资源包舰娘"
        assert "威廉·d·波特" in constants.SHIP_LIST
        assert constants.EQUIP_LIST[:2] == ["资源包装备", "零号协议密钥"]
        assert "鏖杀公" in constants.EQUIP_LIST
        assert constants.NAME_LIST[0] == "资源包舰娘"
        assert "威廉·d·波特" in constants.NAME_LIST
    finally:
        constants.SHIP_LIST[:] = old_ship
        constants.EQUIP_LIST[:] = old_equip
        constants.NAME_LIST[:] = old_names


def test_builtin_equip_list_tracks_current_wiki_snapshot():
    assert len(constants.EQUIP_LIST) >= 800
    assert "零号协议密钥" in constants.EQUIP_LIST
    assert "兵装补给(航空)" in constants.EQUIP_LIST
    assert "鏖杀公" in constants.EQUIP_LIST


def test_builtin_ship_list_tracks_current_wiki_snapshot():
    assert len(constants.SHIP_LIST) >= 860
    assert "威廉·d·波特" in constants.SHIP_LIST
    assert "拉菲ii" in constants.SHIP_LIST
    assert "里士满" in constants.SHIP_LIST


def test_config_hot_reload_detects_yaml_changes(isolated_configs):
    config_dir = isolated_configs.common.config_path
    config_reload._snapshots = config_reload.take_config_snapshots(config_dir)
    assert isolated_configs.wiki.command_parse_on is True

    save_yaml_map(
        isolated_configs.wiki.file_path(isolated_configs.common),
        {
            "ship_equip_efficiency_on": False,
            "image_noise_on": False,
            "command_parse_on": False,
            "gauss_ship_ban_list": [],
            "draw_ship_ban_list": [],
            "setu_list": [],
        },
    )

    change = __import__("asyncio").run(config_reload.reload_configs_if_changed(config_dir))

    assert change.changed is True
    assert "WikiConfig.yml" in change.files
    assert isolated_configs.wiki.command_parse_on is False
