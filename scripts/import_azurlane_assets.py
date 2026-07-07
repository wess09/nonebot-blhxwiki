from __future__ import annotations

import argparse
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


RARITY_TO_TIER = {
    2: "T1",
    3: "T1",
    4: "T2",
    5: "T3",
    6: "T0",
}


@dataclass(frozen=True)
class ImportSummary:
    copied: int = 0
    skipped: int = 0
    missing: int = 0

    def __add__(self, other: ImportSummary) -> ImportSummary:
        return ImportSummary(
            copied=self.copied + other.copied,
            skipped=self.skipped + other.skipped,
            missing=self.missing + other.missing,
        )


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", str(name).strip())


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def equipment_targets(
    fernando_equipment: dict[str, Any],
    cn_equipment: dict[str, Any],
) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for equip_id in sorted(fernando_equipment, key=_sort_key):
        item = cn_equipment.get(str(equip_id))
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        icon = str(item.get("icon") or "").strip()
        if not name or not icon:
            continue
        for filename in _equipment_filenames(name, item):
            key = (icon, filename)
            if key in seen:
                continue
            targets.append(key)
            seen.add(key)
    return targets


def _equipment_filenames(name: str, item: dict[str, Any]) -> tuple[str, ...]:
    filenames = [safe_filename(name)]
    tier = RARITY_TO_TIER.get(item.get("rarity"))
    if tier:
        tier_name = safe_filename(f"{name}{tier}")
        if tier_name not in filenames:
            filenames.append(tier_name)
    return tuple(filenames)


def skin_targets(
    cn_skin_template: dict[str, Any],
    fernando_skins: Iterable[dict[str, Any]] | None = None,
    name_codes: dict[str, Any] | None = None,
) -> list[tuple[str, str]]:
    available_paintings = _available_painting_ids(fernando_skins)
    groups: dict[int, str] = {}
    for item in cn_skin_template.values():
        if not isinstance(item, dict):
            continue
        if item.get("group_index") == 0:
            group = _int_or_none(item.get("ship_group"))
            name = resolve_name_codes(str(item.get("name") or "").strip(), name_codes)
            if group is not None and name:
                groups[group] = name

    targets: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for skin_id, item in sorted(cn_skin_template.items(), key=lambda pair: _sort_key(pair[0])):
        if not isinstance(item, dict):
            continue
        if available_paintings is not None and str(skin_id) not in available_paintings:
            continue
        group = _int_or_none(item.get("ship_group"))
        base_name = groups.get(group) if group is not None else None
        if not base_name:
            continue
        skin_index = _skin_index(item)
        if not skin_index:
            continue
        filename = safe_filename(f"{base_name}_{skin_index}")
        key = (str(skin_id), filename)
        if key in seen:
            continue
        targets.append(key)
        seen.add(key)
    return targets


def resolve_name_codes(text: str, name_codes: dict[str, Any] | None) -> str:
    if not name_codes:
        return text

    def replace(match: re.Match[str]) -> str:
        item = name_codes.get(match.group(1))
        if not isinstance(item, dict):
            return match.group(0)
        name = str(item.get("name") or "").strip()
        return name or match.group(0)

    return re.sub(r"\{namecode[:_](\d+)\}", replace, text)


def _available_painting_ids(fernando_skins: Iterable[dict[str, Any]] | None) -> set[str] | None:
    if fernando_skins is None:
        return None
    ids: set[str] = set()
    for item in fernando_skins:
        if not isinstance(item, dict):
            continue
        if item.get("painting"):
            ids.add(str(item.get("id")))
    return ids


def _skin_index(item: dict[str, Any]) -> str:
    skin_type = item.get("skin_type")
    if skin_type == 1:
        return "W"
    group_index = _int_or_none(item.get("group_index"))
    if group_index is None:
        return ""
    if group_index == 0:
        return "0"
    return str(group_index)


def import_equipment_icons(
    *,
    fernando_root: Path,
    data_root: Path,
    output_dir: Path,
    dry_run: bool = False,
) -> ImportSummary:
    fernando_equipment = load_json(fernando_root / "equipment.json")
    cn_equipment = load_json(data_root / "CN" / "sharecfgdata" / "equip_data_statistics.json")
    source_dir = fernando_root / "images" / "equipment"
    return _copy_targets(
        targets=equipment_targets(fernando_equipment, cn_equipment),
        source_dir=source_dir,
        output_dir=output_dir,
        source_name=lambda source_id: f"{source_id}.png",
        dry_run=dry_run,
    )


def import_skin_paintings(
    *,
    fernando_root: Path,
    data_root: Path,
    output_dir: Path,
    dry_run: bool = False,
) -> ImportSummary:
    cn_skin_template = load_json(data_root / "CN" / "ShareCfg" / "ship_skin_template.json")
    name_codes = load_json(data_root / "CN" / "ShareCfg" / "name_code.json")
    fernando_skins = load_json(fernando_root / "skin_list.json")
    return _copy_targets(
        targets=skin_targets(cn_skin_template, fernando_skins, name_codes),
        source_dir=fernando_root / "images" / "skin",
        output_dir=output_dir,
        source_name=lambda source_id: str(Path(str(source_id)) / "painting.png"),
        dry_run=dry_run,
    )


def _copy_targets(
    *,
    targets: Iterable[tuple[str, str]],
    source_dir: Path,
    output_dir: Path,
    source_name,
    dry_run: bool,
) -> ImportSummary:
    copied = skipped = missing = 0
    unique_targets = _dedupe_targets_by_filename(targets)
    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)
    for source_id, filename in unique_targets:
        source = source_dir / source_name(source_id)
        target = output_dir / f"{filename}.png"
        if not source.exists():
            missing += 1
            continue
        if target.exists() and target.read_bytes() == source.read_bytes():
            skipped += 1
            continue
        copied += 1
        if not dry_run:
            shutil.copy2(source, target)
    return ImportSummary(copied=copied, skipped=skipped, missing=missing)


def _dedupe_targets_by_filename(targets: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    unique: dict[str, str] = {}
    for source_id, filename in targets:
        unique.setdefault(filename, source_id)
    return [(source_id, filename) for filename, source_id in unique.items()]


def _sort_key(value: object) -> tuple[int, str]:
    text = str(value)
    return (int(text), text) if text.isdigit() else (10**18, text)


def _int_or_none(value: object) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import Fernando2603/AzurLane assets into the blhx-wiki resource pack."
    )
    parser.add_argument("--azurlane-root", type=Path, default=Path("AzurLane"))
    parser.add_argument("--data-root", type=Path, default=Path("cache") / "AzurLaneData")
    parser.add_argument("--resource-root", type=Path, default=Path("blhx-wiki"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--equipment", action="store_true", help="import equipment icons only")
    parser.add_argument("--skins", action="store_true", help="import skin painting files only")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    do_equipment = args.equipment or not args.skins
    do_skins = args.skins or not args.equipment

    summaries: list[tuple[str, ImportSummary]] = []
    if do_equipment:
        summaries.append(
            (
                "equipment",
                import_equipment_icons(
                    fernando_root=args.azurlane_root,
                    data_root=args.data_root,
                    output_dir=args.resource_root / "image" / "equip",
                    dry_run=args.dry_run,
                ),
            )
        )
    if do_skins:
        summaries.append(
            (
                "skin paintings",
                import_skin_paintings(
                    fernando_root=args.azurlane_root,
                    data_root=args.data_root,
                    output_dir=args.resource_root / "image" / "skin",
                    dry_run=args.dry_run,
                ),
            )
        )

    for label, summary in summaries:
        print(
            f"{label}: copied={summary.copied} skipped={summary.skipped} "
            f"missing={summary.missing}"
        )


if __name__ == "__main__":
    main()
