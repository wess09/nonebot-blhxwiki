from __future__ import annotations

import asyncio
from typing import Any

from nonebot import on_command, on_message, on_notice
from nonebot.adapters.onebot.v11 import Bot, GroupMessageEvent, Message, MessageSegment, PokeNotifyEvent
from nonebot.params import CommandArg

from .config import configs
from .images import load_image_bytes, maybe_reduce_image_bytes
from .messages import build_message
from .models import ImagesData
from .question import Question, TRUE_MESSAGES, WRONG_MESSAGES
from .services import (
    handle_alias_text,
    handle_reply_message,
    handle_wikiconfig_parts_async,
    parse_dynamic_wiki_command_text,
    parse_wiki_command_text,
    phrase_command,
    poke_wiki_command,
    run_wiki_query,
    split_command,
)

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
poke = on_notice(priority=18, block=False)

_question_sessions: dict[int, Question] = {}
_question_waiters: dict[int, asyncio.Event] = {}


@wiki.handle()
async def handle_wiki(bot: Bot, event: GroupMessageEvent, args: Message = CommandArg()) -> None:
    await _send_wiki_result(bot, event, parse_wiki_command_text(args.extract_plain_text()), wiki)


@alias_add.handle()
async def handle_alias_add(event: GroupMessageEvent) -> None:
    result = handle_alias_text(event.get_plaintext())
    if not result.handled:
        return
    await alias_add.finish(result.message)


@plain_parse.handle()
async def handle_plain_parse(bot: Bot, event: GroupMessageEvent) -> None:
    content = event.get_plaintext().strip()
    group_id = event.group_id
    if group_id in _question_sessions and content.upper() in _question_sessions[group_id].choices:
        await _answer_question(event)
        return
    if content in {"猜老婆", "猜舰娘"}:
        await _start_guess_ship(event, plain_parse)
        return
    dynamic_command_list = parse_dynamic_wiki_command_text(content)
    if dynamic_command_list is not None:
        await _send_wiki_result(bot, event, dynamic_command_list, plain_parse)
        return
    command_list = phrase_command(content)
    if command_list is not None:
        await _send_wiki_result(bot, event, command_list, plain_parse, search_again=False)


@wikiconfig.handle()
async def handle_wikiconfig(event: GroupMessageEvent, args: Message = CommandArg()) -> None:
    await wikiconfig.finish(
        await handle_wikiconfig_parts_async(split_command(args.extract_plain_text()), event.group_id)
    )


@reply.handle()
async def handle_reply(args: Message = CommandArg()) -> None:
    await reply.finish(await handle_reply_message(args))


@guess_ship.handle()
async def handle_guess_ship(event: GroupMessageEvent) -> None:
    await _start_guess_ship(event, guess_ship)


async def _start_guess_ship(event: GroupMessageEvent, matcher: Any) -> None:
    group_id = event.group_id
    if str(group_id) in configs.wiki.gauss_ship_ban_list:
        await matcher.finish("本群未开启猜老婆功能喵")
    if group_id in _question_sessions:
        await matcher.finish("上一题还没回答正确哦~")
    try:
        question = Question().question_ship()
    except Exception as exc:
        await matcher.finish(f"猜老婆启动失败喵\n{exc}")
    _question_sessions[group_id] = question
    _question_waiters[group_id] = asyncio.Event()
    await matcher.send(await question.to_message())
    try:
        await asyncio.wait_for(_question_waiters[group_id].wait(), timeout=question.max_time)
    except asyncio.TimeoutError:
        await matcher.send(f"回答超时~，正确答案是{question.result}哒！")
    finally:
        _question_sessions.pop(group_id, None)
        _question_waiters.pop(group_id, None)


@poke.handle()
async def handle_poke(event: PokeNotifyEvent) -> None:
    if event.group_id is None or event.target_id != event.self_id:
        return
    command_list = poke_wiki_command()
    if command_list is None:
        return
    result = await run_wiki_query(command_list, event.group_id)
    await poke.finish(await build_message(result.data, result.command_list, event.user_id))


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
    bot: Bot | None,
    event: GroupMessageEvent,
    command_list: list[str],
    matcher: Any = wiki,
    search_again: bool = True,
) -> None:
    result = await run_wiki_query(command_list, event.group_id, search_again=search_again)
    if bot is not None and await _try_send_images_forward(bot, event, result.data):
        await matcher.finish()
    await matcher.finish(await build_message(result.data, result.command_list, event.user_id))


async def _try_send_images_forward(bot: Bot, event: GroupMessageEvent, data: Any) -> bool:
    if not isinstance(data, ImagesData) or len(data.images) <= 1:
        return False
    nodes = []
    nickname = getattr(bot, "self_id", "bot")
    for image in data.images:
        try:
            content = Message(
                MessageSegment.image(maybe_reduce_image_bytes(await load_image_bytes(image)))
            )
        except Exception:
            return False
        nodes.append(MessageSegment.node_custom(int(bot.self_id), str(nickname), content))
    try:
        await bot.call_api("send_group_forward_msg", group_id=event.group_id, messages=nodes)
    except Exception:
        return False
    return True
