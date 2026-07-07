from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from scripts.import_azurex_paintings import default_ship_painting_targets
from scripts.import_azurlane_assets import load_json


def target_paintings(
    *,
    data_root: Path,
    output_dir: Path,
    names: set[str] | None = None,
    missing_only: bool = True,
) -> list[tuple[str, str]]:
    cn_skin_template = load_json(data_root / "CN" / "ShareCfg" / "ship_skin_template.json")
    name_codes = load_json(data_root / "CN" / "ShareCfg" / "name_code.json")
    targets = default_ship_painting_targets(cn_skin_template, name_codes)
    if names:
        targets = [(painting, filename) for painting, filename in targets if filename in names]
    if missing_only:
        targets = [
            (painting, filename)
            for painting, filename in targets
            if not (output_dir / f"{filename}.png").exists()
        ]
    return targets


def extract_paintings(
    *,
    azurex_root: Path,
    data_root: Path,
    output_dir: Path,
    names: set[str] | None = None,
    missing_only: bool = True,
    limit: int | None = None,
    dry_run: bool = False,
) -> tuple[int, int, int]:
    targets = target_paintings(
        data_root=data_root,
        output_dir=output_dir,
        names=names,
        missing_only=missing_only,
    )
    if limit is not None:
        targets = targets[:limit]

    if dry_run:
        for painting, filename in targets:
            safe_print(f"{painting} -> {filename}.png")
        return 0, 0, len(targets)

    modules = load_azurex_modules(azurex_root)
    config = modules["config"]
    Client = modules["Client"]
    PaintingMap = modules["PaintingMap"]
    extract_assetbundle = modules["extract_assetbundle"]

    userconfig = config.load_user_config()
    client = Client.EN
    painting_map = PaintingMap(client=client, userconfig=userconfig)
    bundle_root = Path(userconfig.asset_directory, client.name, "AssetBundles")
    extract_root = Path(userconfig.extract_directory, client.name)

    extracted = skipped = failed = 0
    for painting, filename in targets:
        filepath = f"painting/{painting}"
        expected_output = extract_root / "painting" / f"{painting}.png"
        if expected_output.exists():
            skipped += 1
            safe_print(f"skip extracted: {painting} -> {filename}.png")
            continue

        try:
            dependencies_map = painting_map.get_dependencies(filepath)
            dependencies = sorted(dependencies_map.get(filepath, set()))
            output = extract_assetbundle(
                bundle_root,
                filepath,
                extract_root,
                dependencies,
            )
            if output is None:
                failed += 1
                safe_print(f"failed: {painting} -> {filename}.png")
                continue
        except Exception as error:  # noqa: BLE001 - batch import should continue.
            failed += 1
            safe_print(f"failed: {painting} -> {filename}.png: {error}")
            continue

        extracted += 1
        safe_print(f"extracted: {painting} -> {filename}.png")

    return extracted, skipped, failed


def safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        encoded = text.encode(sys.stdout.encoding or "utf-8", errors="backslashreplace")
        print(encoded.decode(sys.stdout.encoding or "utf-8"))


def load_azurex_modules(azurex_root: Path) -> dict[str, Any]:
    azurex_root = azurex_root.resolve()
    if str(azurex_root) not in sys.path:
        sys.path.insert(0, str(azurex_root))
    os.chdir(azurex_root)

    from azlassets import config
    from azlassets.classes import Client
    from extract import extract_assetbundle
    from utility.painting_map import PaintingMap

    return {
        "config": config,
        "Client": Client,
        "PaintingMap": PaintingMap,
        "extract_assetbundle": extract_assetbundle,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and extract Azurex default ship painting bundles."
    )
    parser.add_argument("--azurex-root", type=Path, default=Path("cache") / "Azurex")
    parser.add_argument("--data-root", type=Path, default=Path("cache") / "AzurLaneData")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("blhx-wiki") / "image" / "ship",
        help="Existing ship image directory used to decide what is missing.",
    )
    parser.add_argument("--names", nargs="*", help="Only extract these CN ship names.")
    parser.add_argument("--all", action="store_true", help="Extract even if ship image exists.")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    extracted, skipped, failed = extract_paintings(
        azurex_root=args.azurex_root,
        data_root=args.data_root,
        output_dir=args.output_dir,
        names=set(args.names or []) or None,
        missing_only=not args.all,
        limit=args.limit,
        dry_run=args.dry_run,
    )
    print(f"extracted={extracted} skipped={skipped} failed={failed}")


if __name__ == "__main__":
    main()
