from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from nonebot.adapters.onebot.v11 import Message, MessageSegment

from .checker import check
from .config import configs
from .constants import MESSAGE_ERROR, NAME_LIST, SEARCH_URL, ship_tech_points_map
from .http import clear_remote_cache, get_bytes, get_text
from .models import Data, SearchData, TechPointTableData, TextData
from .parser import FetchText, parse_wiki_page
from .update import update_all, update_ship_icon, update_ship_tech_points


class AliasResult(NamedTuple):
    handled: bool
    message: str = ""


class WikiResult(NamedTuple):
    data: Data | None
    command_list: list[str]


def split_command(text: str) -> list[str]:
    return [part for part in re.split(r"[ ]+", text.strip()) if part]


def parse_wiki_command_text(text: str) -> list[str]:
    command_list = ["wiki"] + split_command(text)
    if len(command_list) == 1:
        command_list.append("help")
    return command_list


def parse_dynamic_wiki_command_text(text: str) -> list[str] | None:
    parts = split_command(text)
    prefixes = {command.lower() for command in configs.command.wiki}
    if not parts or parts[0].lower() not in prefixes:
        return None
    if len(parts) == 1:
        return ["wiki", "help"]
    return ["wiki", *parts[1:]]


def handle_alias_text(message: str) -> AliasResult:
    match = re.fullmatch(r"添加别名\s+(.+?)\s+(.+?)\s*", message.strip())
    if not match:
        return AliasResult(False)
    alias = match.group(1).lower()
    target_input = match.group(2)
    target = configs.alias.alias_map.get(target_input.lower(), target_input)
    if alias in configs.command.wiki:
        return AliasResult(True, "这个别名和插件指令头冲突了喵，换一个吧")
    if alias == target.lower():
        return AliasResult(True, "别名和正式名一样，就不用单独添加啦")
    configs.alias.add_user_alias(alias, target, configs.common)
    return AliasResult(True, f"添加别名成功喵\n{alias} -> {target}")


def poke_wiki_command() -> list[str] | None:
    first = configs.command.touch_first_param
    second = configs.command.touch_second_param
    if first == "无" or second == "无":
        return None
    return ["wiki", first, second]


async def run_wiki_query(
    command_list: list[str],
    group_id: int | None = None,
    *,
    search_again: bool = True,
    fetch_text: FetchText = get_text,
) -> WikiResult:
    if len(command_list) < 2:
        return WikiResult(None, command_list)
    if command_list[1] == "筛选":
        return WikiResult(await run_tech_point_filter_query(command_list), command_list)
    if len(command_list) not in {2, 3}:
        return WikiResult(TextData(text=MESSAGE_ERROR), command_list)
    resolved = [item.lower() if index == 0 else item for index, item in enumerate(command_list)]
    lookup = resolved[1].lower()
    if lookup in configs.alias.alias_map:
        resolved[1] = configs.alias.alias_map[lookup]

    result = check(resolved, group_id)
    if result is None:
        result = await parse_wiki_page(
            await fetch_text(SEARCH_URL + resolved[1]),
            resolved,
            fetch_text,
        )
    if (
        search_again
        and configs.wiki.command_parse_on
        and isinstance(result, SearchData)
        and not result.result
    ):
        guessed = phrase_command("".join(resolved))
        if guessed is not None:
            return await run_wiki_query(
                guessed, group_id, search_again=False, fetch_text=fetch_text
            )
    return WikiResult(result, resolved)


async def run_tech_point_filter_query(command_list: list[str]) -> Data:
    if len(command_list) < 5:
        return TextData(text=MESSAGE_ERROR)
    ship_class = command_list[2]
    tech_class = command_list[3]
    try:
        page = int(command_list[4])
    except ValueError:
        return TextData(text=MESSAGE_ERROR)
    if page < 1:
        return TextData(text="out of Index")
    if not ship_tech_points_map:
        await update_ship_tech_points()
    rows = ship_tech_points_map.get(ship_class, {}).get(tech_class)
    if rows is None:
        return TextData(text=MESSAGE_ERROR)
    start = (page - 1) * 10
    if start >= len(rows):
        return TextData(text="out of Index")
    return TechPointTableData(
        command_list=list(command_list),
        ship_class=ship_class,
        tech_class=tech_class,
        page=page,
        rows=rows[start : start + 10],
    ).activate_at()


def phrase_command(msg: str) -> list[str] | None:
    if not configs.wiki.command_parse_on:
        return None
    text = re.sub(r"[ ]+", "", msg.lower())
    command_list = ["", "", configs.command.attribute[0]]
    for command in configs.command.wiki:
        if text.startswith(command):
            text = text[len(command) :]
            command_list[0] = command
            break
    if command_list[0] not in configs.command.wiki:
        return None
    if text in configs.alias.alias_map or text in NAME_LIST:
        command_list[1] = text
    else:
        for command in configs.command.all_command:
            if text.endswith(command):
                text = text[: -len(command)]
                command_list[2] = command
                break
            if text.startswith(command):
                text = text[len(command) :]
                command_list[2] = command
                break
        command_list[1] = text
    return command_list


def handle_wikiconfig_parts(parts: list[str], group_id: int) -> str:
    if parts and parts[0] in {"update", "更新", "updateShipIcon", "更新头像"}:
        return "该配置子命令需要异步执行喵"
    return handle_wikiconfig_parts_sync(parts, group_id)


async def handle_wikiconfig_parts_async(parts: list[str], group_id: int) -> str:
    if not parts:
        return "请输入配置子命令喵"
    sub = parts[0]
    if sub in {"update", "更新"}:
        return await update_all()
    if sub in {"updateShipIcon", "更新头像"}:
        count = await update_ship_icon()
        return f"舰娘头像更新完毕喵\n新增头像：{count}"
    return handle_wikiconfig_parts_sync(parts, group_id)


def handle_wikiconfig_parts_sync(parts: list[str], group_id: int) -> str:
    if not parts:
        return "请输入配置子命令喵"
    sub = parts[0]
    if sub == "clear":
        clear_directory(configs.common.ship_output_path)
        clear_directory(configs.common.equip_output_path)
        clear_directory(configs.common.stage_output_path)
        clear_remote_cache()
        return "缓存清除成功喵"
    if sub in {"舰船装备详情", "equipdetailon"}:
        configs.wiki.ship_equip_efficiency_on = read_bool(parts, True)
        configs.wiki.save(configs.common)
        return "设置成功喵"
    if sub == "大建":
        enabled = read_bool(parts, True)
        set_group_ban(configs.wiki.draw_ship_ban_list, str(group_id), enabled)
        configs.wiki.save(configs.common)
        return "设置成功喵"
    if sub == "猜老婆":
        enabled = read_bool(parts, True)
        set_group_ban(configs.wiki.gauss_ship_ban_list, str(group_id), enabled)
        configs.wiki.save(configs.common)
        return "设置成功喵"
    if sub == "涩涩":
        enabled = read_bool(parts, False)
        group = str(group_id)
        if enabled and group not in configs.wiki.setu_list:
            configs.wiki.setu_list.append(group)
        elif not enabled and group in configs.wiki.setu_list:
            configs.wiki.setu_list.remove(group)
        configs.wiki.save(configs.common)
        return "设置成功喵"
    return "未知配置子命令喵"


def handle_reply_text(text: str) -> str:
    parts = text.strip().split(maxsplit=2)
    if not parts:
        return "请输入 reply 子命令喵"
    sub = parts[0]
    if sub in {"list", "列表"}:
        if not configs.auto_reply.reply_command_map:
            return "还没有设置自动回复指令喵"
        return "现有自动回复指令：\n" + "\n".join(configs.auto_reply.reply_command_map.keys())
    if sub in {"delete", "删除"} and len(parts) >= 2:
        command = parts[1]
        if command in configs.auto_reply.reply_command_map:
            configs.auto_reply.reply_command_map.pop(command)
            delete_reply_images(command)
            configs.auto_reply.save(configs.common)
            return "删除成功喵"
        return "还没有该指令喵"
    if sub in {"set", "设置", "reset", "覆盖设置"} and len(parts) >= 3:
        command = parts[1]
        if sub in {"set", "设置"} and command in configs.auto_reply.reply_command_map:
            return "该自动回复指令已经被设置，覆盖请使用reset指令喵"
        if sub in {"reset", "覆盖设置"}:
            delete_reply_images(command)
        configs.auto_reply.reply_command_map[command] = "{text:" + parts[2] + "}"
        configs.auto_reply.save(configs.common)
        return "设置成功喵"
    return "参数有误喵"


async def handle_reply_message(message: Message) -> str:
    parts = _split_reply_message(message)
    if not parts:
        return "请输入 reply 子命令喵"
    sub = _segment_text(parts[0]).strip()
    if sub in {"list", "列表"}:
        if not configs.auto_reply.reply_command_map:
            return "还没有设置自动回复指令喵"
        return "现有自动回复指令：\n" + "\n".join(configs.auto_reply.reply_command_map.keys())
    if sub in {"delete", "删除"} and len(parts) >= 2:
        command = _segment_text(parts[1]).strip()
        if command in configs.auto_reply.reply_command_map:
            configs.auto_reply.reply_command_map.pop(command)
            delete_reply_images(command)
            configs.auto_reply.save(configs.common)
            return "删除成功喵"
        return "还没有该指令喵"
    if sub in {"set", "设置", "reset", "覆盖设置"} and len(parts) >= 3:
        command = _segment_text(parts[1]).strip()
        if not command:
            return "参数有误喵"
        if sub in {"set", "设置"} and command in configs.auto_reply.reply_command_map:
            return "该自动回复指令已经被设置，覆盖请使用reset指令喵"
        content = await build_reply_content(command, parts[2:])
        if not content:
            return "参数有误喵"
        if sub in {"reset", "覆盖设置"}:
            delete_reply_images(command)
        configs.auto_reply.reply_command_map[command] = content
        configs.auto_reply.save(configs.common)
        return "设置成功喵"
    return "参数有误喵"


async def build_reply_content(command: str, segments: list[MessageSegment]) -> str:
    configs.common.ensure_runtime_dirs()
    reply_parts: list[str] = []
    image_index = 0
    for segment in segments:
        if segment.type == "text":
            text = _segment_text(segment)
            if text:
                reply_parts.append(f"{{text:{text}}}")
        elif segment.type == "image":
            data = await _reply_image_bytes(segment)
            if data is None:
                continue
            path = configs.common.reply_image_path / f"{command}_{image_index}.png"
            image_index += 1
            path.write_bytes(data)
            reply_parts.append(f"{{image:{path}}}")
    return "".join(reply_parts)


def _split_reply_message(message: Message) -> list[MessageSegment]:
    segments = [segment.copy() for segment in message]
    while segments and segments[0].type == "text":
        text = _segment_text(segments[0])
        if not text.strip():
            segments.pop(0)
            continue
        leading = len(text) - len(text.lstrip())
        text = text[leading:]
        pieces = text.split(maxsplit=2)
        if len(pieces) == 1:
            segments[0].data["text"] = pieces[0]
            return segments[:1]
        if len(pieces) == 2:
            segments[0].data["text"] = pieces[0]
            segments.insert(1, MessageSegment.text(pieces[1]))
            return segments
        segments[0].data["text"] = pieces[0]
        segments.insert(1, MessageSegment.text(pieces[1]))
        segments.insert(2, MessageSegment.text(pieces[2].rstrip()))
        return segments
    return segments


def _segment_text(segment: MessageSegment) -> str:
    value = segment.data.get("text", "")
    return str(value)


async def _reply_image_bytes(segment: MessageSegment) -> bytes | None:
    for key in ("file", "path", "url"):
        value = segment.data.get(key)
        if not value:
            continue
        text = str(value)
        if text.startswith(("http://", "https://")):
            return await get_bytes(text)
        path = Path(text)
        if path.exists():
            return path.read_bytes()
    return None


def read_bool(parts: list[str], default: bool) -> bool:
    if len(parts) < 2:
        return default
    return parts[1].lower() in {"true", "1", "yes", "on", "开启", "启用"}


def set_group_ban(target: list[str], group: str, enabled: bool) -> None:
    if enabled and group in target:
        target.remove(group)
    elif not enabled and group not in target:
        target.append(group)


def clear_directory(path: Path) -> None:
    if path.exists() and path.is_dir():
        for item in path.rglob("*"):
            if item.is_file():
                item.unlink()
    path.mkdir(parents=True, exist_ok=True)


def delete_reply_images(command: str) -> None:
    pattern = re.compile(rf"{re.escape(command)}_\d+\.png")
    if not configs.common.reply_image_path.exists():
        return
    for file in configs.common.reply_image_path.iterdir():
        if file.is_file() and pattern.fullmatch(file.name):
            file.unlink()
