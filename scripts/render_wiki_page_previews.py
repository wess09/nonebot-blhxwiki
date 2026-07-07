from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
from dataclasses import dataclass
from html import escape
from pathlib import Path

import nonebot
from bs4 import BeautifulSoup

nonebot.init(driver="~none", render_backend="playwright")

from nonebot_plugin_blhxwiki.config import configs  # noqa: E402
from nonebot_plugin_blhxwiki.http import get_bytes, get_text  # noqa: E402
from nonebot_plugin_blhxwiki.models import (  # noqa: E402
    AudioData,
    BufferImagesData,
    ImagesData,
    TextData,
)
from nonebot_plugin_blhxwiki.render import render_to_png_bytes  # noqa: E402
from nonebot_plugin_blhxwiki.services import parse_wiki_command_text, run_wiki_query  # noqa: E402
from nonebot_plugin_blhxwiki.update import SHIP_LIST_URL  # noqa: E402

DEFAULT_COMMANDS = (
    "help",
    "拉菲",
    "云仙",
    "俾斯麦Zwei",
    "U-31",
    "拉菲 配装",
    "1-1",
    "五联装533mm鱼雷",
    "枕头",
)


@dataclass(frozen=True)
class PreviewResult:
    command: str
    command_list: list[str]
    kind: str
    files: list[Path]
    notes: list[str]
    skipped: bool = False


def _safe_stem(value: str, index: int, width: int = 2) -> str:
    stem = re.sub(r"[\\/:*?\"<>|]+", "_", value.strip())
    stem = re.sub(r"\s+", "_", stem).strip("._")
    return f"{index:0{width}d}_{stem or 'wiki'}"


def _dedupe_titles(titles: list[str]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for title in titles:
        normalized = title.replace(" ", "_").lower()
        if normalized in seen:
            continue
        names.append(title)
        seen.add(normalized)
    return names


async def fetch_wiki_ship_titles() -> list[str]:
    html = await get_text(SHIP_LIST_URL, use_cache=False)
    doc = BeautifulSoup(html, "html.parser")
    titles = [
        str(link.get("title", "")).strip()
        for link in doc.select('div[id="CardSelectTr"] span[class="jntj-4"] a')
        if link.get("title")
    ]
    return _dedupe_titles(titles)


def local_ship_titles() -> list[str]:
    if not configs.common.ship_path.is_dir():
        return []
    return [path.stem for path in sorted(configs.common.ship_path.glob("*.png")) if path.is_file()]


async def _save_url_or_path_image(source: str | Path, out: Path) -> Path | None:
    if isinstance(source, Path):
        if not source.exists():
            return None
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, out)
        return out

    if source.startswith("http"):
        data = await get_bytes(source)
        if data is None:
            return None
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        return out

    path = Path(source)
    if path.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out)
        return out
    return None


async def _save_buffer_image(image: object, out: Path) -> Path | None:
    if isinstance(image, bytes):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(image)
        return out
    if isinstance(image, Path) or isinstance(image, str):
        return await _save_url_or_path_image(image, out)
    save = getattr(image, "save", None)
    if callable(save):
        out.parent.mkdir(parents=True, exist_ok=True)
        save(out)
        return out
    return None


async def render_command_preview(
    command: str,
    index: int,
    out_dir: Path,
    group_id: int,
    *,
    width: int = 2,
    skip_existing: bool = False,
    command_list: list[str] | None = None,
) -> PreviewResult:
    command_list = command_list or parse_wiki_command_text(command)
    stem = _safe_stem(" ".join(command_list), index, width)
    if skip_existing:
        existing = sorted(out_dir.glob(f"{stem}.*"))
        existing = [path for path in existing if path.suffix.lower() in {".png", ".txt"}]
        if existing:
            return PreviewResult(command, command_list, "skipped", existing, [], skipped=True)

    result = await run_wiki_query(command_list, group_id=group_id)
    data = result.data
    notes: list[str] = []

    if data is None:
        notes.append("页面解析失败，插件会返回解析错误文本。")
        text_file = out_dir / f"{stem}.txt"
        text_file.write_text("页面解析失败\n", encoding="utf-8")
        return PreviewResult(command, result.command_list, "parse-error", [text_file], notes)

    if isinstance(data, TextData):
        text_file = out_dir / f"{stem}.txt"
        text_file.write_text(data.text, encoding="utf-8")
        return PreviewResult(command, result.command_list, "text", [text_file], notes)

    if isinstance(data, AudioData):
        text_file = out_dir / f"{stem}.txt"
        text_file.write_text(data.url or "该舰娘没有此语音哦~", encoding="utf-8")
        return PreviewResult(command, result.command_list, "audio", [text_file], notes)

    if isinstance(data, ImagesData):
        files: list[Path] = []
        for image_index, image in enumerate(data.images, start=1):
            suffix = Path(str(image).split("?", 1)[0]).suffix or ".png"
            saved = await _save_url_or_path_image(image, out_dir / f"{stem}_{image_index}{suffix}")
            if saved is None:
                notes.append(f"图片保存失败：{image}")
            else:
                files.append(saved)
        return PreviewResult(
            command, result.command_list, "images", files, notes + data.extra_messages
        )

    if isinstance(data, BufferImagesData):
        files = []
        for image_index, image in enumerate(data.images, start=1):
            saved = await _save_buffer_image(image, out_dir / f"{stem}_{image_index}.png")
            if saved is None:
                notes.append(f"图片保存失败：{type(image).__name__}")
            else:
                files.append(saved)
        return PreviewResult(
            command,
            result.command_list,
            "buffer-images",
            files,
            notes + data.extra_messages,
        )

    image_file = out_dir / f"{stem}.png"
    image_file.write_bytes(await render_to_png_bytes(data))
    return PreviewResult(
        command,
        result.command_list,
        data.__class__.__name__,
        [image_file],
        data.extra_messages,
    )


def write_manifest(out_dir: Path, results: list[PreviewResult]) -> None:
    payload = {
        "total": len(results),
        "rendered": sum(1 for item in results if item.files and not item.skipped),
        "skipped": sum(1 for item in results if item.skipped),
        "failed": sum(1 for item in results if not item.files),
        "results": [
            {
                "command": result.command,
                "command_list": result.command_list,
                "kind": result.kind,
                "files": [str(path.relative_to(out_dir)) for path in result.files],
                "notes": result.notes,
                "skipped": result.skipped,
            }
            for result in results
        ],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_index(out_dir: Path, results: list[PreviewResult]) -> None:
    cards: list[str] = []
    for result in results:
        command = escape(" ".join(result.command_list))
        title = escape(result.command)
        media: list[str] = []
        for file in result.files:
            rel = escape(file.relative_to(out_dir).as_posix())
            if file.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                media.append(
                    f'<a href="{rel}"><img src="{rel}" alt="{command}" loading="lazy"></a>'
                )
            else:
                text = escape(file.read_text("utf-8", errors="replace"))
                media.append(f"<pre>{text}</pre>")
        notes = "".join(f"<li>{escape(note)}</li>" for note in result.notes)
        note_html = f"<ul>{notes}</ul>" if notes else ""
        cards.append(
            f"""
            <section class="card">
              <h2>{title}</h2>
              <p><code>{command}</code> <span>{escape(result.kind)}</span></p>
              {''.join(media) or '<p class="empty">没有生成预览文件</p>'}
              {note_html}
            </section>
            """
        )

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>BLHX Wiki Page Previews</title>
  <style>
    body {{
      margin: 0;
      padding: 24px;
      background: #eef3f8;
      color: #1b2c3b;
      font-family: "Source Han Sans SC", "Microsoft YaHei", sans-serif;
    }}
    h1 {{
      margin: 0 0 16px;
      font-size: 24px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 18px;
      align-items: start;
    }}
    .card {{
      background: rgba(255, 255, 255, .86);
      border: 1px solid rgba(63, 94, 125, .18);
      border-radius: 8px;
      padding: 14px;
      box-shadow: 0 10px 30px rgba(28, 54, 80, .10);
    }}
    h2 {{
      margin: 0 0 6px;
      font-size: 18px;
    }}
    p {{
      margin: 0 0 12px;
      display: flex;
      gap: 8px;
      align-items: center;
      color: #486274;
    }}
    code, span {{
      background: #dce8f2;
      border-radius: 4px;
      padding: 2px 6px;
    }}
    img {{
      display: block;
      width: 100%;
      height: auto;
      border-radius: 6px;
      background: transparent;
    }}
    pre {{
      margin: 0;
      white-space: pre-wrap;
      line-height: 1.55;
      background: #f6f9fc;
      border-radius: 6px;
      padding: 12px;
    }}
    ul {{
      margin: 10px 0 0;
      padding-left: 20px;
      color: #5a6b78;
    }}
  </style>
</head>
<body>
  <h1>BLHX Wiki Page Previews</h1>
  <main class="grid">
    {''.join(cards)}
  </main>
</body>
</html>
"""
    (out_dir / "index.html").write_text(html, encoding="utf-8")


def _clean_out_dir(out_dir: Path) -> None:
    resolved = out_dir.resolve()
    cwd = Path.cwd().resolve()
    if resolved != cwd and cwd not in resolved.parents:
        raise ValueError(f"--clean refuses to remove a path outside the workspace: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)


def _default_out_dir(all_ships: bool) -> Path:
    base = Path("docs") / "wiki-page-previews"
    return base / "ships" if all_ships else base


async def main() -> None:
    parser = argparse.ArgumentParser(description="Render final plugin Wiki message previews.")
    parser.add_argument("commands", nargs="*", help="Wiki command bodies, for example: 拉菲 配装")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--group-id", type=int, default=1)
    parser.add_argument("--all-ships", action="store_true", help="Render every ship page.")
    parser.add_argument(
        "--source",
        choices=("wiki-ship-list", "local-ship-images"),
        default="wiki-ship-list",
        help="Ship list source used with --all-ships.",
    )
    parser.add_argument("--limit", type=int, help="Render at most this many commands.")
    parser.add_argument("--start", type=int, default=1, help="Start from this 1-based item index.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing preview files.")
    parser.add_argument("--clean", action="store_true", help="Remove existing preview files first.")
    args = parser.parse_args()

    out_dir: Path = args.out or _default_out_dir(args.all_ships)
    if args.clean:
        _clean_out_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    command_pairs: list[tuple[str, list[str] | None]]
    if args.all_ships:
        if args.commands:
            raise ValueError("Do not pass positional commands together with --all-ships.")
        titles = (
            await fetch_wiki_ship_titles()
            if args.source == "wiki-ship-list"
            else local_ship_titles()
        )
        command_pairs = [(title, ["wiki", title]) for title in titles]
    else:
        commands = tuple(args.commands) if args.commands else DEFAULT_COMMANDS
        command_pairs = [(command, None) for command in commands]

    start = max(args.start, 1)
    selected = command_pairs[start - 1 :]
    if args.limit is not None:
        selected = selected[: args.limit]
    width = max(2, len(str(start + len(selected) - 1)))

    results: list[PreviewResult] = []
    total = len(selected)
    for offset, (command, command_list) in enumerate(selected, start=start):
        result = await render_command_preview(
            command,
            offset,
            out_dir,
            args.group_id,
            width=width,
            skip_existing=not args.force,
            command_list=command_list,
        )
        results.append(result)
        paths = ", ".join(str(path) for path in result.files) or "no files"
        print(f"[{len(results)}/{total}] {' '.join(result.command_list)} -> {paths}", flush=True)

    write_index(out_dir, results)
    write_manifest(out_dir, results)

    print(out_dir / "index.html")
    print(out_dir / "manifest.json")


if __name__ == "__main__":
    asyncio.run(main())
