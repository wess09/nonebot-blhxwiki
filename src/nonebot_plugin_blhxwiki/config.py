from __future__ import annotations

import os
import locale
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import constants

ALIAS_MAPS = constants.ALIAS_MAPS


def _driver_config_value(name: str) -> Any:
    try:
        from nonebot import get_driver

        return getattr(get_driver().config, name, None)
    except Exception:
        return None


def _data_root() -> Path:
    cwd = Path.cwd()
    configured = (
        _driver_config_value("blhxwiki_data_dir")
        or os.getenv("BLHXWIKI_DATA_DIR")
        or _first_existing_data_root(cwd)
        or cwd / "data" / "org.iris.wiki"
    )
    return Path(configured).expanduser().resolve()


def _first_existing_data_root(cwd: Path) -> Path | None:
    candidates: list[Path] = []
    for name in ("blhx-wiki", "blhx_wiki"):
        candidate = cwd / name
        if (candidate / "image").is_dir() and (candidate / "config").is_dir():
            candidates.append(candidate)
    if not candidates:
        return None
    return max(candidates, key=_resource_pack_score)


def _resource_pack_score(path: Path) -> int:
    score = 0
    for file in ("CommandConfig.yml", "AliasConfig.yml", "WikiConfig.yml", "AutoReplyConfig.yml"):
        if (path / "config" / file).exists():
            score += 100
    score += _count_files(path / "image" / "equip", "*.png")
    score += _count_files(path / "image" / "ship", "*.png")
    score += _count_files(path / "image" / "icon" / "head", "*.png")
    return score


def _count_files(path: Path, pattern: str) -> int:
    if not path.is_dir():
        return 0
    return sum(1 for item in path.glob(pattern) if item.is_file())


@dataclass(frozen=True)
class CommonPaths:
    root: Path = field(default_factory=_data_root)

    @property
    def ttf(self) -> Path:
        return self.root / "思源黑体.ttf"

    @property
    def output_path(self) -> Path:
        return self.root / "out"

    @property
    def equip_output_path(self) -> Path:
        return self.output_path / "equip"

    @property
    def ship_output_path(self) -> Path:
        return self.output_path / "ship"

    @property
    def stage_output_path(self) -> Path:
        return self.output_path / "stage"

    @property
    def reply_image_path(self) -> Path:
        return self.output_path / "reply"

    @property
    def network_cache_path(self) -> Path:
        return self.root / "cache" / "network"

    @property
    def network_text_cache_path(self) -> Path:
        return self.network_cache_path / "text"

    @property
    def network_binary_cache_path(self) -> Path:
        return self.network_cache_path / "binary"

    @property
    def emoji_path(self) -> Path:
        return self.root / "image" / "emoji"

    @property
    def json_string(self) -> Path:
        return self.root / "config"

    @property
    def head_path(self) -> Path:
        return self.root / "image" / "icon" / "head"

    @property
    def equip_path(self) -> Path:
        return self.root / "image" / "equip"

    @property
    def ship_path(self) -> Path:
        return self.root / "image" / "ship"

    @property
    def ship_skin_path(self) -> Path:
        return self.root / "image" / "skin"

    @property
    def ship_label_path(self) -> Path:
        return self.root / "config" / "label"

    @property
    def config_path(self) -> Path:
        return self.root / "config"

    @property
    def runtime_name_list_path(self) -> Path:
        return self.config_path / "RuntimeNameList.yml"

    def ensure_runtime_dirs(self) -> None:
        for path in (
            self.output_path,
            self.equip_output_path,
            self.ship_output_path,
            self.stage_output_path,
            self.reply_image_path,
            self.network_text_cache_path,
            self.network_binary_cache_path,
            self.config_path,
        ):
            path.mkdir(parents=True, exist_ok=True)


def load_yaml_map(file: Path) -> dict[str, Any]:
    if not file.exists():
        return {}
    value = yaml.safe_load(_read_text_compatible(file))
    return value if isinstance(value, dict) else {}


def _read_text_compatible(file: Path) -> str:
    encodings = ("utf-8", "gbk", locale.getpreferredencoding(False))
    last_error: UnicodeDecodeError | None = None
    for encoding in dict.fromkeys(encodings):
        try:
            return file.read_text(encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    return file.read_text()


def save_yaml_map(file: Path, values: dict[str, Any]) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", encoding="utf-8") as stream:
        yaml.safe_dump(values, stream, allow_unicode=True, sort_keys=False)


def load_runtime_name_lists(common: CommonPaths) -> None:
    values = load_yaml_map(common.runtime_name_list_path)
    ship_list = _merge_runtime_with_defaults(
        _dedupe_string_list(values.get("ship_list")),
        constants.DEFAULT_SHIP_LIST,
    )
    equip_list = _merge_runtime_with_defaults(
        _dedupe_string_list(values.get("equip_list")),
        constants.DEFAULT_EQUIP_LIST,
    )
    changed = False
    if ship_list:
        constants.SHIP_LIST[:] = ship_list
        changed = True
    if equip_list:
        constants.EQUIP_LIST[:] = equip_list
        changed = True
    if changed:
        rebuild_name_list()


def save_runtime_name_lists(common: CommonPaths) -> None:
    save_yaml_map(
        common.runtime_name_list_path,
        {
            "ship_list": list(constants.SHIP_LIST),
            "equip_list": list(constants.EQUIP_LIST),
        },
    )


def rebuild_name_list() -> None:
    constants.NAME_LIST[:] = constants.SHIP_LIST + constants.EQUIP_LIST + constants.OTHER_LIST


def _merge_runtime_with_defaults(runtime: list[str], defaults: tuple[str, ...]) -> list[str]:
    if not runtime:
        return []
    names = list(runtime)
    seen = set(names)
    for name in defaults:
        if name not in seen:
            names.append(name)
            seen.add(name)
    return names


def _dedupe_string_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    names: list[str] = []
    seen: set[str] = set()
    for item in value:
        if item is None:
            continue
        name = str(item).strip()
        if not name or name in seen:
            continue
        names.append(name)
        seen.add(name)
    return names


def read_string(values: dict[str, Any], key: str, default: str) -> str:
    value = values.get(key)
    return str(value) if value is not None else default


def read_bool(values: dict[str, Any], key: str, default: bool) -> bool:
    value = values.get(key)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() == "true"
    return default


def read_string_list(values: dict[str, Any], key: str, default: list[str]) -> list[str]:
    value = values.get(key)
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    if isinstance(value, tuple):
        return [str(item) for item in value if item is not None]
    if isinstance(value, str):
        return [value]
    return list(default)


def read_string_map(
    values: dict[str, Any], key: str, default: dict[str, str] | None = None
) -> OrderedDict[str, str]:
    value = values.get(key)
    if not isinstance(value, dict):
        return OrderedDict(default or {})
    return OrderedDict((str(map_key), str(map_value)) for map_key, map_value in value.items())


@dataclass
class CommandConfig:
    wiki: list[str] = field(default_factory=lambda: ["wiki", ".wiki", "/wiki", "yls"])
    attribute: list[str] = field(default_factory=lambda: ["属性", "基本信息", "基本"])
    dress: list[str] = field(default_factory=lambda: ["皮肤", "换装"])
    dress_large: list[str] = field(default_factory=lambda: ["皮肤原图", "皮肤大图"])
    pic_large: list[str] = field(default_factory=lambda: ["原皮", "大图"])
    update: list[str] = field(default_factory=lambda: ["改造", "改"])
    from_: list[str] = field(default_factory=lambda: ["出处", "建造", "来源", "获得途径"])
    tech: list[str] = field(default_factory=lambda: ["科技点", "科技", "舰队科技"])
    evaluate: list[str] = field(default_factory=lambda: ["评价"])
    other: list[str] = field(default_factory=lambda: ["角色信息", "其他", "其它"])
    equip: list[str] = field(default_factory=lambda: ["装备", "出装", "配装"])
    table: list[str] = field(default_factory=lambda: ["榜单", "表单", "图榜"])
    wedding: list[str] = field(default_factory=lambda: ["婚皮原图", "婚皮大图", "婚纱原图", "婚纱大图"])
    touch_first_param: str = "小加加"
    touch_second_param: str = "触摸"
    setu: list[str] = field(default_factory=lambda: ["涩图", "涩涩", "色图", "色色"])
    setu_path: str = "无"
    table_list: str = (
        "目前支持查询的榜单有：\n"
        "*()内为简写\n"
        "PVE用舰船综合性能强度榜(舰娘一图榜)\n"
        "装备一图榜\n"
        "认知觉醒推荐榜(觉醒榜)\n"
        "萌新入坑推荐榜(萌新榜)\n"
        "兑换装备推荐榜(兑换榜)\n"
        "装备研发推荐榜(研发榜)\n"
        "改造舰船推荐榜(改造榜)\n"
        "井号打捞表(打捞表)\n"
    )

    voice_list: str = (
        "请输入具体语音类型，如：\n"
        "wiki 小加加 技能\n"
        "目前支持查询的语音有：\n"
        "自我介绍，获取语音，"
        "登录，查看详情，主页，"
        "触摸，特触，摸头，"
        "任务提醒，任务完成，邮件，"
        "回港，失望/未知，陌生/调率/普通，"
        "友好/理解，喜欢/同步/协作，爱/共鸣/应援，"
        "誓约，委托完成，强化，"
        "开战，mvp，失败，"
        "技能，大破"
    )
    voice_map: dict[str, str] = field(
        default_factory=lambda: {
            "自我介绍": "profile",
            "获取台词": "unlock",
            "获取语音": "unlock",
            "登录": "login",
            "hello": "login",
            "你好": "login",
            "登录台词": "login",
            "登录语音": "login",
            "查看详情": "detail",
            "主界面": "main",
            "主页": "main",
            "摸摸": "touch",
            "戳戳": "touch",
            "触摸": "touch",
            "触摸台词": "touch",
            "触摸语音": "touch",
            "特触": "touch2",
            "特触语音": "touch2",
            "摸胸": "touch2",
            "特殊触摸": "touch2",
            "摸摸头": "headtouch",
            "摸头": "headtouch",
            "摸头台词": "headtouch",
            "摸头语音": "headtouch",
            "任务": "mission",
            "任务提醒": "mission",
            "任务完成": "mission_complete",
            "任务完成提醒": "mission_complete",
            "邮件": "mail",
            "邮件提醒": "mail",
            "回港": "home",
            "回港台词": "home",
            "回港语音": "home",
            "失望": "feeling1",
            "未知": "feeling1m",
            "骂我": "feeling1",
            "陌生": "feeling2",
            "调率": "feeling2m",
            "普通": "feeling2i",
            "友好": "feeling3",
            "理解": "feeling3m",
            "喜欢": "feeling4",
            "同步": "feeling4m",
            "协作": "feeling4i",
            "爱": "feeling5",
            "共鸣": "feeling5m",
            "应援": "feeling5i",
            "誓约": "propose",
            "结婚": "propose",
            "誓约台词": "propose",
            "誓约语音": "propose",
            "委托完成": "expedition",
            "强化": "upgrade",
            "强化语音": "upgrade",
            "升级": "upgrade",
            "旗舰开战": "battle",
            "战斗": "battle",
            "开战": "battle",
            "胜利台词": "win_mvp",
            "胜利语音": "win_mvp",
            "mvp": "win_mvp",
            "mvp台词": "win_mvp",
            "mvp语音": "win_mvp",
            "失败台词": "lose",
            "失败语音": "lose",
            "失败": "lose",
            "技能台词": "skill",
            "技能语音": "skill",
            "技能": "skill",
            "血量告急": "hp_warning",
            "残血语音": "hp_warning",
            "大破": "hp_warning",
            "大破语音": "hp_warning",
        }
    )
    all_command: set[str] = field(default_factory=set)

    def file_path(self, common: CommonPaths) -> Path:
        return common.config_path / "CommandConfig.yml"

    def load(self, common: CommonPaths) -> None:
        file = self.file_path(common)
        if not file.exists():
            self.save(common)
            self.rebuild_all_commands()
            return

        values = load_yaml_map(file)
        self.wiki = read_string_list(values, "wiki", self.wiki)
        self.attribute = read_string_list(values, "attribute", self.attribute)
        self.dress = read_string_list(values, "dress", self.dress)
        self.dress_large = read_string_list(values, "dressLarge", self.dress_large)
        self.pic_large = read_string_list(values, "picLarge", self.pic_large)
        self.update = read_string_list(values, "update", self.update)
        self.from_ = read_string_list(values, "from", self.from_)
        self.tech = read_string_list(values, "tech", self.tech)
        self.evaluate = read_string_list(values, "evaluate", self.evaluate)
        self.other = read_string_list(values, "other", self.other)
        self.equip = read_string_list(values, "equip", self.equip)
        self.table = read_string_list(values, "table", self.table)
        self.wedding = read_string_list(values, "wedding", self.wedding)
        self.touch_first_param = read_string(values, "touch_first_param", self.touch_first_param)
        self.touch_second_param = read_string(values, "touch_second_param", self.touch_second_param)
        self.setu = read_string_list(values, "setu", self.setu)
        self.setu_path = read_string(values, "setu_path", self.setu_path)
        self.table_list = read_string(values, "tableList", self.table_list)
        self.rebuild_all_commands()

    def save(self, common: CommonPaths) -> None:
        save_yaml_map(
            self.file_path(common),
            {
                "wiki": self.wiki,
                "attribute": self.attribute,
                "dress": self.dress,
                "dressLarge": self.dress_large,
                "picLarge": self.pic_large,
                "update": self.update,
                "from": self.from_,
                "tech": self.tech,
                "evaluate": self.evaluate,
                "other": self.other,
                "equip": self.equip,
                "table": self.table,
                "wedding": self.wedding,
                "touch_first_param": self.touch_first_param,
                "touch_second_param": self.touch_second_param,
                "setu": self.setu,
                "setu_path": self.setu_path,
                "tableList": self.table_list,
            },
        )

    def rebuild_all_commands(self) -> None:
        self.all_command.clear()
        for commands in (
            self.attribute,
            self.dress,
            self.dress_large,
            self.pic_large,
            self.update,
            self.from_,
            self.tech,
            self.evaluate,
            self.equip,
            self.wedding,
        ):
            self.all_command.update(commands)
        self.all_command.update(self.voice_map.keys())


@dataclass
class WikiConfig:
    ship_equip_efficiency_on: bool = False
    image_noise_on: bool = False
    command_parse_on: bool = True
    gauss_ship_ban_list: list[str] = field(default_factory=list)
    draw_ship_ban_list: list[str] = field(default_factory=list)
    setu_list: list[str] = field(default_factory=list)

    def file_path(self, common: CommonPaths) -> Path:
        return common.config_path / "WikiConfig.yml"

    def load(self, common: CommonPaths) -> None:
        file = self.file_path(common)
        if not file.exists():
            self.save(common)
            return
        values = load_yaml_map(file)
        self.ship_equip_efficiency_on = read_bool(
            values, "ship_equip_efficiency_on", self.ship_equip_efficiency_on
        )
        self.image_noise_on = read_bool(values, "image_noise_on", self.image_noise_on)
        self.command_parse_on = read_bool(values, "command_parse_on", self.command_parse_on)
        self.gauss_ship_ban_list = read_string_list(
            values, "gauss_ship_ban_list", self.gauss_ship_ban_list
        )
        self.draw_ship_ban_list = read_string_list(
            values, "draw_ship_ban_list", self.draw_ship_ban_list
        )
        self.setu_list = read_string_list(values, "setu_list", self.setu_list)

    def save(self, common: CommonPaths) -> None:
        save_yaml_map(
            self.file_path(common),
            {
                "ship_equip_efficiency_on": self.ship_equip_efficiency_on,
                "image_noise_on": self.image_noise_on,
                "command_parse_on": self.command_parse_on,
                "gauss_ship_ban_list": self.gauss_ship_ban_list,
                "draw_ship_ban_list": self.draw_ship_ban_list,
                "setu_list": self.setu_list,
            },
        )


@dataclass
class AutoReplyConfig:
    reply_command_map: OrderedDict[str, str] = field(default_factory=OrderedDict)

    def file_path(self, common: CommonPaths) -> Path:
        return common.config_path / "AutoReplyConfig.yml"

    def load(self, common: CommonPaths) -> None:
        file = self.file_path(common)
        if not file.exists():
            self.save(common)
            return
        self.reply_command_map = read_string_map(load_yaml_map(file), "REPLY_COMMAND_MAP")

    def save(self, common: CommonPaths) -> None:
        save_yaml_map(self.file_path(common), {"REPLY_COMMAND_MAP": dict(self.reply_command_map)})


@dataclass
class AliasConfig:
    alias_user_map: OrderedDict[str, str] = field(default_factory=OrderedDict)
    alias_map: dict[str, str] = field(default_factory=dict)

    def file_path(self, common: CommonPaths) -> Path:
        return common.config_path / "AliasConfig.yml"

    def load(self, common: CommonPaths) -> None:
        file = self.file_path(common)
        if not file.exists():
            self.save(common)
            self.rebuild_alias_map()
            return
        self.alias_user_map = read_string_map(load_yaml_map(file), "ALIAS_USER_MAP")
        self.rebuild_alias_map()

    def save(self, common: CommonPaths) -> None:
        save_yaml_map(self.file_path(common), {"ALIAS_USER_MAP": dict(self.alias_user_map)})

    def rebuild_alias_map(self) -> None:
        self.alias_map.clear()
        for mapping in ALIAS_MAPS.values():
            for alias, target in mapping.items():
                self.alias_map[alias] = target
                self.alias_map.setdefault(alias.lower(), target)
        for alias, target in self.alias_user_map.items():
            self.alias_map[alias] = target
            self.alias_map.setdefault(alias.lower(), target)

    def add_user_alias(self, alias: str, target: str, common: CommonPaths) -> None:
        self.alias_user_map[alias] = target
        self.save(common)
        self.rebuild_alias_map()


@dataclass
class ConfigStore:
    common: CommonPaths = field(default_factory=CommonPaths)
    command: CommandConfig = field(default_factory=CommandConfig)
    wiki: WikiConfig = field(default_factory=WikiConfig)
    auto_reply: AutoReplyConfig = field(default_factory=AutoReplyConfig)
    alias: AliasConfig = field(default_factory=AliasConfig)

    def load_all(self) -> None:
        self.common.ensure_runtime_dirs()
        load_runtime_name_lists(self.common)
        self.alias.load(self.common)
        self.command.load(self.common)
        self.wiki.load(self.common)
        self.auto_reply.load(self.common)
        self.alias.rebuild_alias_map()
        self.command.rebuild_all_commands()


configs = ConfigStore()
configs.load_all()
