from __future__ import annotations

from pathlib import Path

from PIL import Image

from .config import configs
from .draw import draw
from .models import AutoReplyData, BufferImagesData, Data, ImagesData, TextData


def check(command_list: list[str], group_id: int | None = None) -> Data | None:
    if len(command_list) < 2:
        return None
    command = command_list[1]
    if command in configs.command.table:
        return TextData(text=configs.command.table_list)
    if command in {"help", "Help", "HELP", "帮助", "指令"}:
        return ImagesData(images=[configs.common.emoji_path / "help.png"])
    if command in {"锉刀", "锉宝", "挫刀", "小锉锉"}:
        return ImagesData(images=[configs.common.emoji_path / f"cuodao_{__import__('random').randint(1, 4)}.jpg"]).activate_at()
    if "大建" in command or (len(command_list) > 2 and "大建" in command_list[2]):
        if group_id is not None and str(group_id) in configs.wiki.draw_ship_ban_list:
            return TextData(text="本群未开启大建喵")
        draw_command = command
        if len(command_list) > 2:
            draw_command += command_list[2]
        return draw(draw_command.replace("大建", ""))
    if len(command_list) > 2 and command_list[2] in {"语音", "[语音]"}:
        return TextData(text=configs.command.voice_list)
    if command in configs.auto_reply.reply_command_map:
        return AutoReplyData(msg=configs.auto_reply.reply_command_map[command])
    if command in configs.command.setu:
        return setu(group_id)
    return None


def setu(group_id: int | None) -> Data:
    setu_path = Path(configs.command.setu_path)
    if (
        group_id is None
        or str(group_id) not in configs.wiki.setu_list
        or not setu_path.exists()
        or not setu_path.is_dir()
    ):
        return TextData(text="不许涩涩喵")
    files = [file for file in setu_path.iterdir() if file.is_file()]
    if not files:
        return TextData(text="不许涩涩喵")
    image = Image.open(__import__("random").choice(files)).convert("RGBA")
    pixels = image.load()
    pixels[0, 0] = (0, 0, 0, 255)
    for _ in range(6):
        x = __import__("random").randrange(image.width)
        y = __import__("random").randrange(image.height)
        pixels[x, y] = (255, 255, 255, 255)
    return BufferImagesData(images=[image])
