from __future__ import annotations

from scripts.import_azurlane_assets import (
    _dedupe_targets_by_filename,
    equipment_targets,
    resolve_name_codes,
    safe_filename,
    skin_targets,
)


def test_equipment_targets_use_cn_names_and_tiers():
    fernando = {
        "500": {"name": "Beaver Squad Tag"},
        "1400": {"name": "Steam Catapult"},
        "90020": {"name": "Single 130mm Mle 1924 Naval Gun"},
    }
    cn = {
        "500": {"name": "小海狸中队队徽", "icon": "500", "rarity": 5},
        "1400": {"name": "液压弹射装置", "icon": "1400", "rarity": 3},
        "90020": {"name": "130mm单装炮Mle1924", "icon": "50000", "rarity": 5},
    }

    assert equipment_targets(fernando, cn) == [
        ("500", "小海狸中队队徽"),
        ("500", "小海狸中队队徽T3"),
        ("1400", "液压弹射装置"),
        ("1400", "液压弹射装置T1"),
        ("50000", "130mm单装炮Mle1924"),
        ("50000", "130mm单装炮Mle1924T3"),
    ]


def test_skin_targets_use_ship_base_name_and_painting_index():
    cn_skin_template = {
        "101170": {
            "name": "拉菲",
            "ship_group": 10117,
            "group_index": 0,
            "skin_type": -1,
        },
        "101178": {
            "name": "白兔与誓约",
            "ship_group": 10117,
            "group_index": 8,
            "skin_type": 1,
        },
        "101179": {
            "name": "拉菲.改",
            "ship_group": 10117,
            "group_index": 9,
            "skin_type": 2,
        },
    }

    assert skin_targets(cn_skin_template) == [
        ("101170", "拉菲_0"),
        ("101178", "拉菲_W"),
        ("101179", "拉菲_9"),
    ]


def test_skin_targets_skip_fernando_skins_without_painting():
    cn_skin_template = {
        "101170": {
            "name": "拉菲",
            "ship_group": 10117,
            "group_index": 0,
            "skin_type": -1,
        },
        "101172": {
            "name": "雪兔与苹果糖",
            "ship_group": 10117,
            "group_index": 2,
            "skin_type": 4,
        },
    }
    fernando_skins = [
        {"id": 101170, "painting": None},
        {"id": 101172, "painting": "https://example.com/images/skin/101172/painting.png"},
    ]

    assert skin_targets(cn_skin_template, fernando_skins) == [("101172", "拉菲_2")]


def test_skin_targets_resolve_name_code_placeholders():
    cn_skin_template = {
        "301050": {
            "name": "{namecode:6}",
            "ship_group": 30105,
            "group_index": 0,
            "skin_type": -1,
        }
    }
    fernando_skins = [{"id": 301050, "painting": "https://example.com/painting.png"}]

    assert skin_targets(
        cn_skin_template,
        fernando_skins,
        {"6": {"name": "绫波"}},
    ) == [("301050", "绫波_0")]


def test_resolve_name_codes_leaves_unknown_placeholders_visible():
    assert resolve_name_codes("{namecode_9999}", {"6": {"name": "绫波"}}) == "{namecode_9999}"


def test_safe_filename_matches_renderer_equipment_filename_rule():
    assert safe_filename("100/150号航空燃油") == "100_150号航空燃油"


def test_dedupe_targets_by_filename_keeps_first_source():
    assert _dedupe_targets_by_filename(
        [
            ("100", "企业_0"),
            ("200", "企业_0"),
            ("300", "企业_1"),
        ]
    ) == [("100", "企业_0"), ("300", "企业_1")]
