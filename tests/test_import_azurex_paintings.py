from __future__ import annotations

import json
from pathlib import Path

from scripts.import_azurex_paintings import (
    default_ship_painting_targets,
    import_extracted_paintings,
)


def test_default_ship_painting_targets_use_cn_ship_names():
    cn_skin_template = {
        "101170": {
            "group_index": 0,
            "painting": "lafei",
            "name": "拉菲",
        },
        "101171": {
            "group_index": 1,
            "painting": "lafei_2",
            "name": "雪兔与苹果糖",
        },
        "101179": {
            "group_index": 9,
            "painting": "lafei_g",
            "name": "拉菲.改",
            "ship_group": 10117,
        },
        "301050": {
            "group_index": 0,
            "painting": "lingbo",
            "name": "{namecode:6}",
        },
    }

    assert default_ship_painting_targets(
        cn_skin_template,
        {"6": {"name": "绫波"}},
    ) == [("lafei_g", "拉菲.改"), ("lafei", "拉菲"), ("lingbo", "绫波")]


def test_default_ship_painting_targets_prefer_playable_ship_over_npc_duplicate():
    cn_skin_template = {
        "900444": {
            "group_index": 0,
            "ship_group": 900444,
            "painting": "npcmojiaduoer_2",
            "name": "莫加多尔",
        },
        "901070": {
            "group_index": 0,
            "ship_group": 90107,
            "painting": "mojiaduoer",
            "name": "莫加多尔",
        },
    }

    assert default_ship_painting_targets(cn_skin_template) == [("mojiaduoer", "莫加多尔")]


def test_default_ship_painting_targets_skip_known_bad_raw_compositions():
    cn_skin_template = {
        "101100": {
            "group_index": 0,
            "ship_group": 10110,
            "painting": "bote",
            "name": "威廉·D·波特",
        }
    }

    assert default_ship_painting_targets(cn_skin_template) == []


def test_import_extracted_paintings_skips_existing_without_overwrite(tmp_path: Path):
    source_dir = tmp_path / "source"
    data_root = tmp_path / "data"
    output_dir = tmp_path / "ship"
    source_dir.mkdir()
    (source_dir / "lafei.png").write_bytes(b"new")

    cn_dir = data_root / "CN" / "ShareCfg"
    cn_dir.mkdir(parents=True)
    (cn_dir / "ship_skin_template.json").write_text(
        json.dumps(
            {
                "101170": {
                    "group_index": 0,
                    "painting": "lafei",
                    "name": "拉菲",
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (cn_dir / "name_code.json").write_text("{}", encoding="utf-8")

    output_dir.mkdir()
    (output_dir / "拉菲.png").write_bytes(b"old")

    summary = import_extracted_paintings(
        source_dir=source_dir,
        data_root=data_root,
        output_dir=output_dir,
    )

    assert summary.copied == 0
    assert summary.skipped == 1
    assert summary.missing == 0
    assert (output_dir / "拉菲.png").read_bytes() == b"old"


def test_import_extracted_paintings_reports_missing_sources(tmp_path: Path):
    data_root = tmp_path / "data"
    cn_dir = data_root / "CN" / "ShareCfg"
    cn_dir.mkdir(parents=True)
    (cn_dir / "ship_skin_template.json").write_text(
        json.dumps(
            {
                "101170": {
                    "group_index": 0,
                    "painting": "lafei",
                    "name": "拉菲",
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (cn_dir / "name_code.json").write_text("{}", encoding="utf-8")

    summary = import_extracted_paintings(
        source_dir=tmp_path / "source",
        data_root=data_root,
        output_dir=tmp_path / "ship",
        dry_run=True,
    )

    assert summary.copied == 0
    assert summary.skipped == 0
    assert summary.missing == 1
