from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def read_box(label_path: Path) -> tuple[int, int, int, int]:
    root = ET.parse(label_path).getroot()
    box = root.find(".//bndbox")
    if box is None:
        raise ValueError(f"No bndbox found in {label_path}")
    return tuple(int(box.findtext(name, "0")) for name in ("xmin", "ymin", "xmax", "ymax"))


def find_image(image_dir: Path, stem: str) -> Path | None:
    for suffix in IMAGE_SUFFIXES:
        path = image_dir / f"{stem}{suffix}"
        if path.exists():
            return path
    return None


def render_preview(image_path: Path, label_path: Path, output_path: Path) -> None:
    xmin, ymin, xmax, ymax = read_box(label_path)
    with Image.open(image_path).convert("RGBA") as image:
        draw = ImageDraw.Draw(image)
        color = (0, 220, 255, 255)
        for offset in range(4):
            draw.rectangle(
                (xmin - offset, ymin - offset, xmax + offset, ymax + offset),
                outline=color,
            )
        draw.text((xmin + 8, max(0, ymin - 24)), "xml", fill=color)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(output_path)


def parse_names(path: Path | None, names: list[str] | None) -> set[str] | None:
    values = set(names or [])
    if path:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                values.add(line)
    return values or None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render label XML previews over ship paintings.")
    parser.add_argument("--image-dir", type=Path, default=Path("blhx-wiki") / "image" / "ship")
    parser.add_argument("--label-dir", type=Path, default=Path("blhx-wiki") / "config" / "label")
    parser.add_argument("--preview-dir", type=Path, default=Path("docs") / "label-previews")
    parser.add_argument("--names", nargs="*", help="Only render these image stems.")
    parser.add_argument("--names-file", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    names = parse_names(args.names_file, args.names)
    rendered = skipped = missing = failed = 0
    label_paths = sorted(args.label_dir.glob("*.xml"), key=lambda path: path.name.lower())
    for label_path in label_paths:
        stem = label_path.stem
        if names and stem not in names:
            continue
        output_path = args.preview_dir / f"{stem}.png"
        if output_path.exists() and not args.overwrite:
            skipped += 1
            continue
        image_path = find_image(args.image_dir, stem)
        if image_path is None:
            missing += 1
            continue
        try:
            render_preview(image_path, label_path, output_path)
        except Exception as error:  # noqa: BLE001 - preview batch should continue.
            failed += 1
            safe_print(f"failed: {stem}: {error}")
            continue
        rendered += 1
        safe_print(f"rendered: {stem}")
    safe_print(f"rendered={rendered} skipped={skipped} missing={missing} failed={failed}")


if __name__ == "__main__":
    main()
