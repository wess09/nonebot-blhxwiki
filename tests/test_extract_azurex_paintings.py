from __future__ import annotations

import json
from pathlib import Path

from scripts.extract_azurex_paintings import target_paintings


def write_skin_data(data_root: Path) -> None:
    cn_dir = data_root / "CN" / "ShareCfg"
    cn_dir.mkdir(parents=True)
    (cn_dir / "ship_skin_template.json").write_text(
        json.dumps(
            {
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
                "301050": {
                    "group_index": 0,
                    "painting": "lingbo",
                    "name": "{namecode:6}",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (cn_dir / "name_code.json").write_text(
        json.dumps({"6": {"name": "绫波"}}, ensure_ascii=False),
        encoding="utf-8",
    )


def test_target_paintings_filters_existing_outputs(tmp_path: Path):
    data_root = tmp_path / "data"
    output_dir = tmp_path / "ship"
    output_dir.mkdir()
    write_skin_data(data_root)
    (output_dir / "拉菲.png").write_bytes(b"exists")

    assert target_paintings(data_root=data_root, output_dir=output_dir) == [
        ("lingbo", "绫波")
    ]


def test_target_paintings_can_include_all_outputs(tmp_path: Path):
    data_root = tmp_path / "data"
    output_dir = tmp_path / "ship"
    output_dir.mkdir()
    write_skin_data(data_root)
    (output_dir / "拉菲.png").write_bytes(b"exists")

    assert target_paintings(
        data_root=data_root,
        output_dir=output_dir,
        missing_only=False,
    ) == [("lafei", "拉菲"), ("lingbo", "绫波")]


def test_target_paintings_filters_names(tmp_path: Path):
    data_root = tmp_path / "data"
    output_dir = tmp_path / "ship"
    output_dir.mkdir()
    write_skin_data(data_root)

    assert target_paintings(
        data_root=data_root,
        output_dir=output_dir,
        names={"拉菲"},
    ) == [("lafei", "拉菲")]
