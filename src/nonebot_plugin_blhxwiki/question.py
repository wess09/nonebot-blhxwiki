from __future__ import annotations

import random
from dataclasses import dataclass, field

from nonebot.adapters.onebot.v11 import Message, MessageSegment

from .config import configs
from .images import get_image_piece, image_to_bytes

CHOICES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
WRONG_MESSAGES = [" 回答错误哦~", " 差一点就对了(｀・ω・´)", " 不对哦(｡･ω･｡)", " 没有答对哦(=´ω｀=)"]
TRUE_MESSAGES = [" 回答正确φ(>ω<*)"]


@dataclass
class Question:
    max_time: float = 30.0
    size: int = 6
    pic: str = ""
    choices: dict[str, str] = field(default_factory=dict)
    result: str = ""

    def question_ship(self) -> Question:
        images = [
            file
            for file in configs.common.ship_path.iterdir()
            if file.is_file() and file.suffix.lower() == ".png"
        ]
        if len(images) < self.size:
            raise RuntimeError("舰船图片不足，无法开始猜老婆")
        for index, image in enumerate(random.sample(images, self.size)):
            self.choices[CHOICES[index]] = image.name
        self.result = random.choice(list(self.choices.keys()))
        self.pic = str(configs.common.ship_path / self.choices[self.result])
        return self

    async def to_message(self) -> Message:
        piece = await get_image_piece(self.pic, 200, 200)
        msg = Message(MessageSegment.image(image_to_bytes(piece)))
        lines = [
            f"{key}. {value[:-4] if value.lower().endswith('.png') else value}"
            for key, value in self.choices.items()
        ]
        msg += MessageSegment.text("\n" + "\n".join(lines))
        return msg
