from __future__ import annotations

import argparse
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.import_azurlane_assets import load_json, resolve_name_codes, safe_filename


@dataclass(frozen=True)
class ImportSummary:
    copied: int = 0
    skipped: int = 0
    missing: int = 0


def default_ship_painting_targets(
    cn_skin_template: dict[str, Any],
    name_codes: dict[str, Any] | None = None,
) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    seen_filenames: set[str] = set()
    for _skin_id, item in sorted(cn_skin_template.items(), key=lambda pair: _sort_key(pair[0])):
        if not isinstance(item, dict):
            continue
        if item.get("group_index") != 0:
            continue

        painting = str(item.get("painting") or "").strip()
        raw_name = str(item.get("name") or "").strip()
        name = safe_filename(resolve_name_codes(raw_name, name_codes))
        if not painting or not name or name in seen_filenames:
            continue

        targets.append((painting, name))
        seen_filenames.add(name)
    return targets


def import_extracted_paintings(
    *,
    source_dir: Path,
    data_root: Path,
    output_dir: Path,
    dry_run: bool = False,
    overwrite: bool = False,
    names: set[str] | None = None,
) -> ImportSummary:
    cn_skin_template = load_json(data_root / "CN" / "ShareCfg" / "ship_skin_template.json")
    name_codes = load_json(data_root / "CN" / "ShareCfg" / "name_code.json")
    targets = default_ship_painting_targets(cn_skin_template, name_codes)
    if names:
        targets = [(painting, filename) for painting, filename in targets if filename in names]

    copied = skipped = missing = 0
    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    for painting, filename in targets:
        source = source_dir / f"{painting}.png"
        target = output_dir / f"{filename}.png"
        if not source.exists():
            missing += 1
            continue
        if target.exists() and not overwrite:
            skipped += 1
            continue
        if target.exists() and target.read_bytes() == source.read_bytes():
            skipped += 1
            continue

        copied += 1
        if not dry_run:
            shutil.copy2(source, target)

    return ImportSummary(copied=copied, skipped=skipped, missing=missing)


def missing_sources(
    *,
    source_dir: Path,
    targets: Iterable[tuple[str, str]],
) -> list[tuple[str, str]]:
    return [
        (painting, filename)
        for painting, filename in targets
        if not (source_dir / f"{painting}.png").exists()
    ]


def _sort_key(value: object) -> tuple[int, str]:
    text = str(value)
    return (int(text), text) if text.isdigit() else (10**18, text)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import Azurex-extracted default ship paintings into blhx-wiki."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path("cache") / "Azurex" / "ClientExtract" / "EN" / "painting",
    )
    parser.add_argument("--data-root", type=Path, default=Path("cache") / "AzurLaneData")
    parser.add_argument("--resource-root", type=Path, default=Path("blhx-wiki"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--names", nargs="*", help="Only import these CN ship names.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = import_extracted_paintings(
        source_dir=args.source_dir,
        data_root=args.data_root,
        output_dir=args.resource_root / "image" / "ship",
        dry_run=args.dry_run,
        overwrite=args.overwrite,
        names=set(args.names or []) or None,
    )
    print(
        f"default ship paintings: copied={summary.copied} skipped={summary.skipped} "
        f"missing={summary.missing}"
    )


if __name__ == "__main__":
    main()
