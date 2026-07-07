from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

from nonebot.adapters.onebot.v11 import Message, MessageSegment
from PIL import Image

from .constants import MESSAGE_PARSE_ERROR, SEARCH_URL
from .images import load_image_bytes, maybe_reduce_image_bytes
from .images import image_to_bytes
from .http import get_bytes
from .models import (
    AudioData,
    AutoReplyData,
    BufferImagesData,
    Data,
    DrawResultData,
    EquipAttrData,
    EquipData,
    HelpData,
    ImagesData,
    SearchData,
    ShipAttrData,
    ShipData,
    ShipEquipData,
    SpecialEquipData,
    StageData,
    TechPointTableData,
    TextData,
)
from .render import render_to_png_bytes


async def build_message(data: Data | None, command_list: list[str], user_id: int | None = None) -> Message:
    if data is None:
        target = quote(command_list[1]) if len(command_list) > 1 else ""
        return Message(MESSAGE_PARSE_ERROR + SEARCH_URL + target)
    try:
        message = Message()
        if data.at and user_id is not None:
            message += MessageSegment.at(user_id)
        message += await data_to_message(data)
        for extra in data.extra_messages:
            message += MessageSegment.text(extra)
        return message
    except OSError as exc:
        return Message(
            "图片读取失败，可能是数据文件不是最新版本喵\n"
            "如果是大建报错请使用命令 /wikiconfig updateShipIcon 更新舰娘头像数据喵\n"
            f"{exc}"
        )
    except Exception as exc:
        return Message(f"出错了喵 QAQ\n{exc}")


async def data_to_message(data: Data) -> Message:
    if isinstance(data, TextData):
        return Message(data.text)
    if isinstance(data, SearchData):
        return Message(data.plain_text())
    if isinstance(data, ImagesData):
        return await images_to_message(data.images)
    if isinstance(data, AudioData):
        if data.url is None:
            return Message("该舰娘没有此语音哦~")
        if data.url.startswith("http"):
            audio = await get_bytes(data.url)
            if audio is None:
                return Message("语音下载失败QAQ")
            return Message(MessageSegment.record(audio))
        return Message(MessageSegment.record(Path(data.url)))
    if isinstance(data, AutoReplyData):
        return await auto_reply_to_message(data.msg)
    if isinstance(data, BufferImagesData):
        message = Message()
        for image in data.images:
            if isinstance(image, bytes):
                message += MessageSegment.image(image)
            elif isinstance(image, Path) or isinstance(image, str):
                message += MessageSegment.image(Path(image))
            elif isinstance(image, Image.Image):
                message += MessageSegment.image(image_to_bytes(image))
            else:
                message += MessageSegment.image(await render_to_png_bytes(image))
        return message
    if isinstance(
        data,
        (
            ShipAttrData,
            EquipAttrData,
            SpecialEquipData,
            ShipEquipData,
            StageData,
            DrawResultData,
            HelpData,
            TechPointTableData,
        ),
    ):
        return Message(MessageSegment.image(await render_to_png_bytes(data)))
    if isinstance(data, ShipData):
        message = Message(data.plain_text())
        pic = getattr(data, "pic", "")
        if pic:
            try:
                message += MessageSegment.image(maybe_reduce_image_bytes(await load_image_bytes(pic)))
            except Exception:
                pass
        return message
    if isinstance(data, EquipData):
        return await equip_data_to_message(data)
    return Message(data.plain_text())


async def images_to_message(images: list[str | Path]) -> Message:
    message = Message()
    for image in images:
        if isinstance(image, Path) or not str(image).startswith("http"):
            message += MessageSegment.image(Path(image))
        else:
            message += MessageSegment.image(maybe_reduce_image_bytes(await load_image_bytes(str(image))))
    return message


async def auto_reply_to_message(msg: str) -> Message:
    message = Message()
    for match in re.finditer(r"\{[^}]+}", msg):
        value = match.group(0)
        if value.startswith("{text"):
            message += MessageSegment.text(value[6:-1])
        elif value.startswith("{image"):
            path = Path(value[7:-1])
            message += MessageSegment.image(path) if path.exists() else MessageSegment.text("[图片文件丢失]")
    return message


async def equip_data_to_message(data: EquipData) -> Message:
    message = Message(f"{data.name}\n")
    if data.pic:
        try:
            message += MessageSegment.image(maybe_reduce_image_bytes(await load_image_bytes(data.pic)))
        except Exception:
            pass
    message += Message(
        f"{data.camp}{data.type}\n"
        f"整装获取:\n  {data.from_ or '无'}\n"
        f"设计图获取:\n  {data.piece or '无'}"
    )
    if data.route:
        message += MessageSegment.text("\n研发路线：\n")
        for item in data.route:
            if item.startswith("http"):
                try:
                    message += MessageSegment.image(maybe_reduce_image_bytes(await load_image_bytes(item)))
                except Exception:
                    pass
            else:
                message += MessageSegment.text(item)
    return message
