from nonebot import on_command
from nonebot.adapters.onebot.v11 import Message
from nonebot.params import CommandArg

from .config import configs
from .metadata import HELP_TEXT

wiki = on_command(
    "wiki",
    aliases=set(configs.command.wiki) - {"wiki"},
    priority=20,
    block=True,
)


@wiki.handle()
async def handle_wiki(args: Message = CommandArg()) -> None:
    text = args.extract_plain_text().strip()
    if not text:
        await wiki.finish(HELP_TEXT)
    await wiki.finish("NoneBot2 迁移骨架已加载，业务逻辑正在迁移中。")
