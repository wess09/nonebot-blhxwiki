from nonebot_plugin_blhxwiki.config import ConfigStore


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
