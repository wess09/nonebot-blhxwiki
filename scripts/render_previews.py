from __future__ import annotations

import asyncio
from pathlib import Path

import nonebot

nonebot.init(driver="~none", render_backend="playwright")

from nonebot_plugin_blhxwiki.models import (  # noqa: E402
    DrawResultData,
    DrawResultItem,
    DropItem,
    DropLine,
    DropTable,
    EquipAttrData,
    EquipEfficiencyData,
    EquipIcon,
    EquipLabelData,
    HelpData,
    ShipAttrData,
    ShipEquipData,
    ShipSpecialEquipData,
    SkillData,
    SpecialEquipData,
    StageData,
    TechPointTableData,
)
from nonebot_plugin_blhxwiki.render import render_to_png_bytes  # noqa: E402


async def write_preview(path: Path, data) -> None:
    path.write_bytes(await render_to_png_bytes(data))


async def main() -> None:
    out = Path("docs/render-previews")
    out.mkdir(parents=True, exist_ok=True)

    ship = ShipAttrData(
        name="柴郡",
        code="HMS Cheshire",
        level="最高方案",
        camp="皇家",
        type="重巡",
        time="无法建造",
        normal_from="",
        other_from="科研开发船坞",
        naijiu="5260",
        zhuangjia="中型",
        zhuangtian="288",
        paoji="212",
        leiji="418",
        jidong="78",
        fangkong="133",
        hangkong="0",
        mingzhong="133",
        fanqian="0",
        hangsu="27",
        xingyun="0",
        xiaohao="13",
        skill=[
            SkillData(
                "Grin and fire！",
                "https://patchwiki.biligame.com/images/blhx/c/c6/e90lwus21f0xtioewllynavetu6slwv.png",
                "自身在战斗中受到的伤害降低，战斗开始后每15秒，有概率触发一轮弹幕射击。",
            ),
            SkillData(
                "柴郡PowerUp！",
                "https://patchwiki.biligame.com/images/blhx/2/24/3q9exer399o8p1mzonv8p2wgwjg5g7m.png",
                "自身主炮效率提高，防空炮效率提高；战斗中每20秒，提高自身炮击、防空属性。",
            ),
            SkillData(
                "专属弹幕-柴郡",
                "https://patchwiki.biligame.com/images/blhx/5/5c/3vprqr7eyw1vmippsbr500d1vzmr6st.png",
                "主炮每进行若干次攻击，触发专属弹幕。",
            ),
        ],
        equip_detail=[
            EquipEfficiencyData("槽位", "装备类型", "效率", "武器数", "预装填数"),
            EquipEfficiencyData("1", "重巡炮", "125%", "1", "0"),
            EquipEfficiencyData("2", "鱼雷", "165%", "2", "0"),
            EquipEfficiencyData("3", "防空炮", "140%", "1", "0"),
        ],
    )

    equip = EquipAttrData(
        name="五联装533mm鱼雷",
        type="鱼雷",
        tag="雷击",
        level=4,
        tno=3,
        attr=(
            "伤害:56x5\n"
            "标准射速:26.65s/轮\n"
            "雷击:45\n"
            "\t强化+10满级:80→100\n"
            "\t描述:射出五枚鱼雷，对敌方舰队造成大量雷击伤害\n"
            "大型作战增伤:0→3%"
        ),
        use={"驱逐": 1, "轻巡": 1, "重巡": 1, "潜艇": 2},
    )

    special = SpecialEquipData(
        name="维修工具",
        owner="拉菲",
        level=4,
        tno=3,
        attr=(
            "耐久:500\n"
            "机动:10\n"
            "\t描述:拉菲装备时，战斗中自身耐久、机动属性提高。"
        ),
        use="驱逐",
    )

    stage = StageData(
        name="1-1：近海演习",
        pic="https://patchwiki.biligame.com/images/blhx/9/98/0fcnms4c20jg119cb6c1ir315kkplz4.jpg",
        times_min="2次战斗敌方旗舰出现",
        level="1 - 3",
        exp="小型舰队:6  中型舰队:7  大型舰队:8",
        boss="彗星|||狐提|||",
        boss_level="Lv.3",
        boss_exp="12",
        cost_limit="该关卡没有油耗上限喵",
        drop_table=DropTable(
            [
                DropLine(
                    "舰船",
                    [
                        DropItem(
                            pic="image/icon/head/彗星.png",
                            name="彗星",
                            color="#1bb7eb",
                        ),
                        DropItem(
                            pic="image/icon/head/狐提.png",
                            name="狐提",
                            color="#1bb7eb",
                        ),
                        DropItem(
                            pic="image/icon/head/小天鹅.png",
                            name="小天鹅",
                            color="#dbdcdf",
                        ),
                        DropItem(
                            pic="image/icon/head/卡辛.png",
                            name="卡辛",
                            color="#dbdcdf",
                        ),
                    ],
                ),
                DropLine(
                    "图纸",
                    [
                        DropItem(
                            pic="image/equip/单装127mm主炮.png",
                            name="单装127mm主炮T3",
                            color="#ae90ef",
                        ),
                        DropItem(
                            pic="image/equip/三联装533mm鱼雷.png",
                            name="三联装鱼雷T2",
                            color="#1bb7eb",
                        ),
                    ],
                ),
            ]
        ),
    )

    draw = DrawResultData(
        results=[
            DrawResultItem("R", "其他R"),
            DrawResultItem("R", "其他R"),
            DrawResultItem("R", "其他R"),
            DrawResultItem("R", "其他R"),
            DrawResultItem("SSR", "不存在的舰船"),
            DrawResultItem("UR", "乌尔里希·冯·胡滕"),
            DrawResultItem("N", "其他N"),
            DrawResultItem("R", "其他R"),
            DrawResultItem("R", "其他R"),
            DrawResultItem("N", "其他N"),
        ]
    )

    tech_table = TechPointTableData(
        ship_class="驱逐",
        tech_class="炮击",
        page=1,
        rows=[
            ["拉菲", "白鹰", "稀有", "+1", "+2"],
            ["标枪", "皇家", "精锐", "+1", "+2"],
            ["绫波", "重樱", "精锐", "+1", "+2"],
            ["岛风", "重樱", "海上传奇", "+2", "+3"],
            ["埃尔德里奇", "白鹰", "超稀有", "+1", "+2"],
        ],
    )

    ship_equip = ShipEquipData(
        equip_lists=[
            [
                EquipLabelData("主炮", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("破格最强，限1，以下和特殊配装均省略“除此炮”", ["138.6mm单装炮Mle1929"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("对重最强，打弹幕最强", ["127mm单装两用炮"], bg_color="#ae90ef", font_color="#000000"),
                EquipLabelData("只有该炮+13则带+13的", ["130mm单装炮"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("无重甲环境次强", ["120mm单装炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("中甲极多环境最强", ["100mm88式火炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("量产泛用", ["127mm单装炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("偏弹幕", ["76mm火炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("萌新强力炮", ["单装127mm主炮", "127mm单装炮", "120mm单装炮"], bg_color="#ae90ef", font_color="#000000"),
            ],
            [
                EquipLabelData("水面鱼雷", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("泛用散射最强", ["五联装533mm鱼雷"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("泛用散射次强", ["四联装610mm鱼雷"], bg_color="#ae90ef", font_color="#000000"),
                EquipLabelData("对单体、对轴减速限定", ["三联装533mm鱼雷Mk17"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("手操雷不列出", bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("较贵，高伤慢轴散射", ["五联装610mm鱼雷改"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("足够可用", ["三联装533mm鱼雷", "四联装533mm鱼雷"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("少敌，如boss；或快轴", ["双联装610mm鱼雷"], bg_color="#ae90ef", font_color="#000000"),
                EquipLabelData("次选鱼雷", ["三联装610mm鱼雷", "五联装533mm鱼雷Mark IX"], bg_color="#ae90ef", font_color="#000000"),
            ],
            [
                EquipLabelData("防空炮", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("泛用最强防空炮", ["六联装40mm博福斯对空机炮"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("尽量带有+13的", ["双联装40mm博福斯STAAG", "高性能对空雷达"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("泛用第二梯队防空炮", ["四联40mm博福斯对空机炮"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("防空断档强的前排才考虑", ["八联装40mm“砰砰”炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("贪炮击但极亏防空", ["单装102mm副炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("泛用普通金防空炮", ["四联40mm博福斯对空机炮", "四联装40mm“砰砰”炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("较弱金防空炮", ["102mm高射炮"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("泛用紫炮中最强", ["四联装20mm厄利孔高射炮Mk15", "76mm高射炮"], bg_color="#ae90ef", font_color="#000000"),
            ],
            [
                EquipLabelData("设备", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("活动限1大维修", ["维修工具", "舰艇维修设备", "白鹰精英损管"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("泛用必备，至少一个", ["高性能舵机"], bg_color="#ae90ef", font_color="#000000"),
                EquipLabelData("攻防双高，活动限定", ["煌翼炎龙", "古立特圣剑"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("炎龙下位，兼顾输出", ["火控雷达", "高性能火控雷达"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("肉度确定绝对溢出时才贪输出", bg_color="#dddddd", font_color="#ff0000"),
                EquipLabelData("一般驱逐撑雷击输出", ["九三式纯氧鱼雷"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("中高难撑炮击", ["高性能火控雷达", "火控雷达", "电动扬弹机"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("虐菜", ["海军迷彩", "改良锅炉", "SG雷达", "归航信标"], bg_color="#ae90ef", font_color="#000000"),
            ],
            [
                EquipLabelData("设备", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("需反潜时必带", ["刺猬弹"], bg_color="#f9f593", font_color="#000000"),
                EquipLabelData("有点燃时必带", ["维修工具"], bg_color="#ae90ef", font_color="#000000"),
                EquipLabelData("无以上需求，才带维修等血装", bg_color="#dddddd", font_color="#ff0000"),
                EquipLabelData("或左边这些功能血装", ["高性能舵机"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("或其他任意500+血装", ["液压舵机"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("尤其对重樱敌时", ["对空雷达"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("前排肉度够但后排有压力", ["防鱼雷隔舱"], bg_color="#dddddd", font_color="#000000"),
                EquipLabelData("皇家肉驱逐必带", ["舰艇维修设备"], bg_color="#ae90ef", font_color="#000000"),
            ],
            [
                EquipLabelData("特殊兵装", bg_color="#cccccc", font_color="#000000"),
                EquipLabelData("专属特殊兵装", ["维修工具"], bg_color="#d8f3ff", font_color="#12394e"),
                EquipLabelData("泛用增肉+输出", ["高性能舵机"], bg_color="#d8f3ff", font_color="#12394e"),
                EquipLabelData("确定知道需要凑三放射时", ["火控雷达"], bg_color="#d8f3ff", font_color="#12394e"),
                EquipLabelData("保证不沉才贪伤害", bg_color="#d8f3ff", font_color="#ff0000"),
                EquipLabelData("其余时一般EX玩家限定", ["高性能舵机"], bg_color="#d8f3ff", font_color="#12394e"),
                EquipLabelData("或雷暴/后排导驱贪伤害", bg_color="#d8f3ff", font_color="#12394e"),
                EquipLabelData("   ", bg_color="#ffffff", font_color="#000000"),
                EquipLabelData("   ", bg_color="#ffffff", font_color="#000000"),
            ],
        ],
        special_equip_list=[
            ShipSpecialEquipData(
                list=[EquipIcon("维修工具", "维修工具"), EquipIcon("高性能舵机", "高性能舵机")],
                msg="拉菲专属兵装优先，缺少时使用通用生存装过渡。",
                recommender="伊莉丝",
            )
        ],
    )

    await write_preview(out / "ship_attr_cheshire.png", ship)
    await write_preview(out / "equip_attr_533.png", equip)
    await write_preview(out / "special_equip_laffey.png", special)
    await write_preview(out / "stage_1_1_htmlrender.png", stage)
    await write_preview(out / "draw_result_htmlrender.png", draw)
    await write_preview(out / "tech_point_table_htmlrender.png", tech_table)
    await write_preview(out / "ship_equip_htmlrender.png", ship_equip)
    await write_preview(out / "help_page_htmlrender.png", HelpData())


if __name__ == "__main__":
    asyncio.run(main())
