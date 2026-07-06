from __future__ import annotations

import asyncio
import re
import shutil

from nonebot import on_command, on_message
from nonebot.adapters.onebot.v11 import Bot, GroupMessageEvent, Message, MessageSegment
from nonebot.params import CommandArg
from nonebot.rule import to_me

from .checker import check
from .config import configs
from .constants import MESSAGE_ERROR, SEARCH_URL, NAME_LIST
from .http import clear_remote_cache, get_text
from .messages import build_message
from .parser import parse_wiki_page
from .question import Question, TRUE_MESSAGES, WRONG_MESSAGES

wiki = on_command(
    "wiki",
    aliases=set(configs.command.wiki) - {"wiki"},
    priority=20,
    block=True,
)
alias_add = on_message(priority=18, block=False)
plain_parse = on_message(priority=90, block=False)
wikiconfig = on_command("wikiconfig", aliases={"wiki-config", "wkcf"}, priority=18, block=True)
reply = on_command("reply", aliases={"设置自动回复"}, priority=18, block=True)
guess_ship = on_command("猜老婆", aliases={"猜舰娘"}, priority=18, block=True)

_question_sessions: dict[int, Question] = {}
_question_waiters: dict[int, asyncio.Event] = {}


@wiki.handle()
async def handle_wiki(event: GroupMessageEvent, args: Message = CommandArg()) -> None:
    text = args.extract_plain_text().strip()
    command_list = ["wiki"] + _split_command(text)
    if len(command_list) == 1:
        command_list.append("help")
    await _send_wiki_result(event, command_list)


@alias_add.handle()
async def handle_alias_add(event: GroupMessageEvent) -> None:
    msg = event.get_plaintext().strip()
    match = re.fullmatch(r"添加别名\s+(.+?)\s+(.+?)\s*", msg)
    if not match:
        return
    alias = match.group(1).lower()
    target_input = match.group(2)
    target = configs.alias.alias_map.get(target_input.lower(), target_input)
    if alias in configs.command.wiki:
        await alias_add.finish("这个别名和插件指令头冲突了喵，换一个吧")
    if alias == target.lower():
        await alias_add.finish("别名和正式名一样，就不用单独添加啦")
    configs.alias.add_user_alias(alias, target, configs.common)
    await alias_add.finish(f"添加别名成功喵\n{alias} -> {target}")


@plain_parse.handle()
async def handle_plain_parse(event: GroupMessageEvent) -> None:
    content = event.get_plaintext().strip()
    group_id = event.group_id
    if group_id in _question_sessions and content.upper() in _question_sessions[group_id].choices:
        await _answer_question(event)
        return
    command_list = phrase_command(content)
    if command_list is not None:
        await _send_wiki_result(event, command_list, search_again=False)


@wikiconfig.handle()
async def handle_wikiconfig(event: GroupMessageEvent, args: Message = CommandArg()) -> None:
    parts = _split_command(args.extract_plain_text())
    if not parts:
        await wikiconfig.finish("请输入配置子命令喵")
    sub = parts[0]
    if sub == "clear":
        _clear_directory(configs.common.ship_output_path)
        _clear_directory(configs.common.equip_output_path)
        clear_remote_cache()
        await wikiconfig.finish("缓存清除成功喵")
    if sub in {"舰船装备详情", "equipdetailon"}:
        configs.wiki.ship_equip_efficiency_on = _read_bool(parts, True)
        configs.wiki.save(configs.common)
        await wikiconfig.finish("设置成功喵")
    if sub == "大建":
        enabled = _read_bool(parts, True)
        _set_group_ban(configs.wiki.draw_ship_ban_list, str(event.group_id), enabled)
        configs.wiki.save(configs.common)
        await wikiconfig.finish("设置成功喵")
    if sub == "猜老婆":
        enabled = _read_bool(parts, True)
        _set_group_ban(configs.wiki.gauss_ship_ban_list, str(event.group_id), enabled)
        configs.wiki.save(configs.common)
        await wikiconfig.finish("设置成功喵")
    if sub == "涩涩":
        enabled = _read_bool(parts, False)
        group = str(event.group_id)
        if enabled and group not in configs.wiki.setu_list:
            configs.wiki.setu_list.append(group)
        elif not enabled and group in configs.wiki.setu_list:
            configs.wiki.setu_list.remove(group)
        configs.wiki.save(configs.common)
        await wikiconfig.finish("设置成功喵")
    await wikiconfig.finish("未知配置子命令喵")


@reply.handle()
async def handle_reply(args: Message = CommandArg()) -> None:
    text = args.extract_plain_text().strip()
    parts = text.split(maxsplit=2)
    if not parts:
        await reply.finish("请输入 reply 子命令喵")
    sub = parts[0]
    if sub in {"list", "列表"}:
        if not configs.auto_reply.reply_command_map:
            await reply.finish("还没有设置自动回复指令喵")
        await reply.finish("现有自动回复指令：\n" + "\n".join(configs.auto_reply.reply_command_map.keys()))
    if sub in {"delete", "删除"} and len(parts) >= 2:
        command = parts[1]
        if command in configs.auto_reply.reply_command_map:
            configs.auto_reply.reply_command_map.pop(command)
            _delete_reply_images(command)
            configs.auto_reply.save(configs.common)
            await reply.finish("删除成功喵")
        await reply.finish("还没有该指令喵")
    if sub in {"set", "设置", "reset", "覆盖设置"} and len(parts) >= 3:
        command = parts[1]
        if sub in {"set", "设置"} and command in configs.auto_reply.reply_command_map:
            await reply.finish("该自动回复指令已经被设置，覆盖请使用reset指令喵")
        if sub in {"reset", "覆盖设置"}:
            _delete_reply_images(command)
        configs.auto_reply.reply_command_map[command] = "{text:" + parts[2] + "}"
        configs.auto_reply.save(configs.common)
        await reply.finish("设置成功喵")
    await reply.finish("参数有误喵")


@guess_ship.handle()
async def handle_guess_ship(event: GroupMessageEvent) -> None:
    group_id = event.group_id
    if str(group_id) in configs.wiki.gauss_ship_ban_list:
        await guess_ship.finish("本群未开启猜老婆功能喵")
    if group_id in _question_sessions:
        await guess_ship.finish("上一题还没回答正确哦~")
    try:
        question = Question().question_ship()
    except Exception as exc:
        await guess_ship.finish(f"猜老婆启动失败喵\n{exc}")
    _question_sessions[group_id] = question
    _question_waiters[group_id] = asyncio.Event()
    await guess_ship.send(await question.to_message())
    try:
        await asyncio.wait_for(_question_waiters[group_id].wait(), timeout=question.max_time)
    except asyncio.TimeoutError:
        await guess_ship.send(f"回答超时~，正确答案是{question.result}哒！")
    finally:
        _question_sessions.pop(group_id, None)
        _question_waiters.pop(group_id, None)


async def _answer_question(event: GroupMessageEvent) -> None:
    question = _question_sessions[event.group_id]
    answer = event.get_plaintext().strip().upper()
    msg = Message(MessageSegment.at(event.user_id))
    if answer == question.result:
        msg += __import__("random").choice(TRUE_MESSAGES)
        waiter = _question_waiters.get(event.group_id)
        if waiter:
            waiter.set()
    else:
        msg += __import__("random").choice(WRONG_MESSAGES)
    await plain_parse.send(msg)


async def _send_wiki_result(
    event: GroupMessageEvent, command_list: list[str], search_again: bool = True
) -> None:
    if len(command_list) < 2:
        await wiki.finish(MESSAGE_ERROR)
    command_list = [item.lower() if index == 0 else item for index, item in enumerate(command_list)]
    lookup = command_list[1].lower()
    if lookup in configs.alias.alias_map:
        command_list[1] = configs.alias.alias_map[lookup]
    result = check(command_list, event.group_id)
    if result is None:
        result = await parse_wiki_page(
            await get_text(SEARCH_URL + command_list[1]),
            command_list,
            get_text,
        )
    if (
        search_again
        and configs.wiki.command_parse_on
        and result is not None
        and result.__class__.__name__ == "SearchData"
        and not getattr(result, "result", [])
    ):
        guessed = phrase_command("".join(command_list))
        if guessed is not None:
            await _send_wiki_result(event, guessed, search_again=False)
            return
    await wiki.finish(await build_message(result, command_list, event.user_id))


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


def _split_command(text: str) -> list[str]:
    return [part for part in re.split(r"[ ]+", text.strip()) if part]


def _read_bool(parts: list[str], default: bool) -> bool:
    if len(parts) < 2:
        return default
    return parts[1].lower() in {"true", "1", "yes", "on", "开启", "启用"}


def _set_group_ban(target: list[str], group: str, enabled: bool) -> None:
    if enabled and group in target:
        target.remove(group)
    elif not enabled and group not in target:
        target.append(group)


def _clear_directory(path) -> None:
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def _delete_reply_images(command: str) -> None:
    pattern = re.compile(rf"{re.escape(command)}_[^_.].png")
    if not configs.common.reply_image_path.exists():
        return
    for file in configs.common.reply_image_path.iterdir():
        if file.is_file() and pattern.fullmatch(file.name):
            file.unlink()
