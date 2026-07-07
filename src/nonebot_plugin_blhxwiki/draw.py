from __future__ import annotations

import json
import locale
import random
from dataclasses import dataclass, field
from pathlib import Path

from .config import configs
from .draw_data import SHIP_CONTAIN_MAP
from .models import BufferImagesData, Data, DrawResultData, DrawResultItem, TextData


@dataclass
class ShipRate:
    name: str
    probability: int


@dataclass
class ActivePool:
    name: str
    ur: list[ShipRate] = field(default_factory=list)
    ssr: list[ShipRate] = field(default_factory=list)
    sr: list[ShipRate] = field(default_factory=list)
    r: list[ShipRate] = field(default_factory=list)


ACTIVE_SHIP_MAP: dict[str, ActivePool] = {}


def load_active_pools() -> None:
    ACTIVE_SHIP_MAP.clear()
    file = configs.common.json_string / "active_pool.json"
    if not file.exists():
        return
    try:
        raw = json.loads(_read_active_pool_text(file))
    except Exception:
        return
    for item in raw:
        pool = ActivePool(
            name=str(item.get("name", "")),
            ur=[ShipRate(**ship) for ship in item.get("ur", [])],
            ssr=[ShipRate(**ship) for ship in item.get("ssr", [])],
            sr=[ShipRate(**ship) for ship in item.get("sr", [])],
            r=[ShipRate(**ship) for ship in item.get("r", [])],
        )
        if pool.name:
            ACTIVE_SHIP_MAP[pool.name] = pool


def _read_active_pool_text(file: Path) -> str:
    encodings = ["utf-8", "gbk", locale.getpreferredencoding(False)]
    tried: set[str] = set()
    for encoding in encodings:
        if not encoding or encoding.lower() in tried:
            continue
        tried.add(encoding.lower())
        try:
            return file.read_text(encoding)
        except UnicodeDecodeError:
            continue
    return file.read_text("utf-8", errors="replace")


def get_rarity() -> str:
    value = random.randrange(100)
    if value <= 6:
        return "SSR"
    if value <= 18:
        return "SR"
    if value <= 69:
        return "R"
    if value <= 71:
        return "UR"
    return "N"


def draw(command: str) -> Data:
    load_active_pools()
    draw_type = "LIGHT"
    if "重池" in command or "重型" in command:
        draw_type = "HEAVY"
    elif "特池" in command or "特型" in command:
        draw_type = "SPECIAL"
    elif "轻池" in command or "轻型" in command:
        draw_type = "LIGHT"
    elif "列表" in command:
        text = "目前的建造列表有：\n轻池、重池、特池\n" + "\n".join(ACTIVE_SHIP_MAP)
        return TextData(text=text)
    elif command in ACTIVE_SHIP_MAP:
        return draw_active(ACTIVE_SHIP_MAP[command])
    elif command:
        text = "输入参数有误，目前的建造列表有：\n轻池、重池、特池\n" + "\n".join(ACTIVE_SHIP_MAP)
        return TextData(text=text)
    return draw_normal(draw_type)


def draw_normal(draw_type: str) -> Data:
    results: list[tuple[str, str]] = []
    feiqiu = True
    for _ in range(10):
        rarity = get_rarity()
        if rarity not in {"R", "N"}:
            feiqiu = False
        names = SHIP_CONTAIN_MAP.get((draw_type, rarity)) or ["其他"]
        results.append((rarity, random.choice(names)))
    return _draw_result_data(results, feiqiu)


def draw_active(pool: ActivePool) -> Data:
    thresholds: dict[int, str] = {}
    p = 0
    for ship in pool.ssr:
        p += ship.probability
        thresholds[p] = ship.name
    if p >= 70:
        return TextData(text="SSR概率错误喵\nUP的SSR概率之和应小于7%")
    thresholds[70] = "其他SSR"
    p = 70
    for ship in pool.sr:
        p += ship.probability
        thresholds[p] = ship.name
    thresholds[190] = "其他SR"
    thresholds[490] = "其他N"
    p = 490
    for ship in pool.r:
        p += ship.probability
        thresholds[p] = ship.name
    ur_probability = sum(ship.probability for ship in pool.ur)
    if ur_probability > 70:
        return TextData(text="UR概率错误喵\nUP的UR概率之和应小于7%")
    p = 1000 - ur_probability
    thresholds[p] = "其他R"
    for ship in pool.ur:
        p += ship.probability
        thresholds[p] = ship.name

    results: list[tuple[str, str]] = []
    feiqiu = True
    for _ in range(10):
        rand = random.randrange(1000)
        key = min((threshold for threshold in thresholds if threshold > rand), default=1000)
        if rand <= 69:
            rarity = "SSR"
            feiqiu = False
        elif rand <= 189:
            rarity = "SR"
            feiqiu = False
        elif rand <= 489:
            rarity = "N"
        elif rand >= 1000 - ur_probability:
            rarity = "UR"
            feiqiu = False
        else:
            rarity = "R"
        results.append((rarity, thresholds.get(key, "其他")))
    return _draw_result_data(results, feiqiu)


def _draw_result_data(results: list[tuple[str, str]], feiqiu: bool) -> Data:
    image = DrawResultData(
        results=[DrawResultItem(rarity=rarity, name=name) for rarity, name in results]
    )
    images = [image]
    feiqiu_path = configs.common.emoji_path / "feiqiu.jpg"
    if feiqiu and feiqiu_path.exists():
        images.append(feiqiu_path)
    return BufferImagesData(images=images).activate_at()
