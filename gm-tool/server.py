#!/usr/bin/env python3
"""Minimal strictly read-only Web GM lookup & command generator for NosCore lab.

- Connects to PostgreSQL in strict READ ONLY mode via psql.
- Never modifies NosCore source, databases, or services.
- Zero external Python dependencies (stdlib only).
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import struct
import subprocess
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

HOST = os.environ.get("GM_TOOL_HOST", "127.0.0.1")
PORT = int(os.environ.get("GM_TOOL_PORT", "8088"))

PGHOST = os.environ.get("PGHOST", "127.0.0.1")
PGPORT = os.environ.get("PGPORT", "5432")
PGDATABASE = os.environ.get("PGDATABASE", "noscore")
PGUSER = os.environ.get("PGUSER", "postgres")
PGPASSWORD = os.environ.get("PGPASSWORD", "")

HK_LANG_DIR = Path(
    os.environ.get(
        "HK_LANG_DIR",
        "./lang/NSlangData",
    )
)
NOSCORE_CMD_DIR = Path(
    os.environ.get(
        "NOSCORE_CMD_DIR",
        "../NosCore/src/NosCore.Data/CommandPackets",
    )
)

ITEM_TYPES: dict[int, tuple[str, str]] = {
    0: ("Weapon", "武器"),
    1: ("Armor", "防具"),
    2: ("Fashion", "時裝"),
    3: ("Jewelery", "飾品"),
    4: ("Specialist", "SP卡片"),
    5: ("Box", "禮盒"),
    6: ("Shell", "貝殼"),
    10: ("Main", "主道具"),
    11: ("Upgrade", "強化材料"),
    12: ("Production", "製作材料"),
    13: ("Map", "消耗/地城"),
    14: ("Special", "特殊道具"),
    15: ("Potion", "藥水"),
    16: ("Event", "活動"),
    17: ("Title", "稱號"),
    18: ("Quest1", "任務1"),
    20: ("Sell", "販售物"),
    21: ("Food", "食物"),
    22: ("Snack", "點心"),
    23: ("Unknown23", "其他"),
    24: ("Magical", "魔法道具"),
    25: ("Part", "部件"),
    26: ("Teacher", "訓練"),
    27: ("Ammo", "彈藥"),
    28: ("Quest2", "任務2"),
    30: ("House", "房屋"),
    31: ("Garden", "花園"),
    32: ("Minigame", "小遊戲"),
    33: ("Terrace", "露台"),
    34: ("MinilandTheme", "迷你屋主題"),
}

CLASS_FLAGS: list[tuple[int, str]] = [
    (1, "冒險者"),
    (2, "劍士"),
    (4, "弓箭手"),
    (8, "法師"),
    (16, "格鬥家"),
]

# Curated safe coordinates from NosCore docs/handlers.
MAP_SAFE_PRESETS: dict[int, tuple[int, int]] = {
    1: (80, 116),
    20: (10, 91),
    130: (10, 36),
    131: (10, 36),
    145: (13, 114),
}

# Curated metadata for the 47 real commands in NosCore.Data/CommandPackets.
# Every entry is cross-verified against the source files on load.
COMMAND_META: dict[str, dict[str, Any]] = {
    # 角色属性、等级、职业与外观
    "$ChangeClass": {
        "category": "角色与外观",
        "syntax": "$ChangeClass <ClassType:CharacterClassType> [Name:string?]",
        "desc": "切换职业（Adventurer/Swordsman/Archer/Mage/MartialArtist），可指定角色名",
        "examples": ["$ChangeClass Swordsman", "$ChangeClass Mage 墨漪"],
    },
    "$ChangeGender": {
        "category": "角色与外观",
        "syntax": "$ChangeGender",
        "desc": "切换当前角色性别（男/女互换）",
        "examples": ["$ChangeGender"],
    },
    "$SetHairColor": {
        "category": "角色与外观",
        "syntax": "$SetHairColor <Color:byte>",
        "desc": "修改当前角色发色编号",
        "examples": ["$SetHairColor 5"],
    },
    "$SetHairStyle": {
        "category": "角色与外观",
        "syntax": "$SetHairStyle <Style:byte>",
        "desc": "修改当前角色发型编号",
        "examples": ["$SetHairStyle 1"],
    },
    "$SetHeroLevel": {
        "category": "角色与外观",
        "syntax": "$SetHeroLevel <Level:byte> [Name:string?]",
        "desc": "设置英雄等级（HeroLv / Champion Level）",
        "examples": ["$SetHeroLevel 60", "$HeroLvl 80 墨漪"],
    },
    "$SetHeroXp": {
        "category": "角色与外观",
        "syntax": "$SetHeroXp <Amount:long>",
        "desc": "直接设置当前英雄经验值（HeroXp）",
        "examples": ["$SetHeroXp 100000"],
    },
    "$SetJobLevel": {
        "category": "角色与外观",
        "syntax": "$SetJobLevel <Level:byte> [Name:string?]",
        "desc": "设置角色职业等级（JobLv），可指定目标角色名",
        "examples": ["$SetJobLevel 80", "$JLvl 50 墨漪"],
    },
    "$SetJobLevelXp": {
        "category": "角色与外观",
        "syntax": "$SetJobLevelXp <Amount:long>",
        "desc": "直接设置当前职业经验值（JobXp）",
        "examples": ["$SetJobLevelXp 50000"],
    },
    "$SetLevel": {
        "category": "角色与外观",
        "syntax": "$SetLevel <Level:byte> [Name:string?]",
        "desc": "设置角色战斗等级（1..255），可指定其他在线/离线角色名",
        "examples": ["$SetLevel 99", "$Lvl 80 墨漪"],
    },
    "$SetReputation": {
        "category": "角色与外观",
        "syntax": "$SetReputation <Reputation:long> [Name:string?]",
        "desc": "设置角色声望值（Reputation）",
        "examples": ["$SetReputation 5000000", "$Reputation 1000000 墨漪"],
    },
    "$Size": {
        "category": "角色与外观",
        "syntax": "$Size <VisualType:VisualType> <VisualId:long> <Size:byte>",
        "desc": "调整实体外观缩放大小（Player/Npc/Monster）",
        "examples": ["$Size Player 0 15", "$Size Monster 1001 20"],
    },
    "$Speed": {
        "category": "角色与外观",
        "syntax": "$Speed <Speed:byte>",
        "desc": "临时调整当前角色移动速度（字节值）",
        "examples": ["$Speed 25"],
    },
    # 金币与物品发放
    "$CreateItem": {
        "category": "金币与物品",
        "syntax": "$CreateItem <VNum:short> [DesignOrAmount:short?] [Upgrade:byte?]",
        "desc": "发放物品；普通道具填<VNum> [数量]，武器/防具填[Rare] [Upgrade]，SP卡填[Upgrade] [Design]，礼盒填[Design] [Rare]；金币会被拒绝",
        "examples": ["$CreateItem 1011 99", "$CreateItem 901 15 0"],
    },
    "$Drop": {
        "category": "金币与物品",
        "syntax": "$Drop <VNum:short>",
        "desc": "在自己当前脚下位置直接掉落 1 个指定 VNum 的物品",
        "examples": ["$Drop 1011"],
    },
    "$Gift": {
        "category": "金币与物品",
        "syntax": "$Gift <VNum:short> <Amount:byte> <Rare:sbyte> <Upgrade:byte> [CharacterName:string?]",
        "desc": "通过包裹（Parcel）给指定角色发送物品（不填角色名则发给自己）",
        "examples": ["$Gift 1011 99 0 0", "$Gift 901 1 0 15 墨漪"],
    },
    "$SetBankGold": {
        "category": "金币与物品",
        "syntax": "$SetBankGold <Amount:long>",
        "desc": "直接设置银行金币总额（覆盖原值，受 MaxBankGoldAmount 约束）",
        "examples": ["$SetBankGold 1000000000"],
    },
    "$SetGold": {
        "category": "金币与物品",
        "syntax": "$SetGold <Gold:long> [Name:string?]",
        "desc": "直接设置背包金币总额（覆盖原值，受 MaxGoldAmount 约束），可指定角色名",
        "examples": ["$SetGold 50000000", "$Gold 10000000 墨漪"],
    },
    # SP 技能点与宠物/同伴
    "$Mate": {
        "category": "SP与宠物",
        "syntax": "$Mate <VNum:short> <Pet|Partner:MateType> [Level:byte?]",
        "desc": "直接获取宠物或同伴（Pet/Partner，VNum 为怪物/NPC 编号，可选等级）",
        "examples": ["$Mate 322 Pet 80", "$Mate 318 Partner 80"],
    },
    "$SetSpAdditionPoint": {
        "category": "SP与宠物",
        "syntax": "$SetSpAdditionPoint <Value:int>",
        "desc": "设置 SP 额外点数（受 MaxAdditionalSpPoints=1000000 约束）",
        "examples": ["$SetSpAdditionPoint 500000"],
    },
    "$SetSpPoint": {
        "category": "SP与宠物",
        "syntax": "$SetSpPoint <Value:int>",
        "desc": "设置 SP 普通点数（受 MaxSpPoints=10000 约束）",
        "examples": ["$SetSpPoint 10000"],
    },
    # 传送、地图、频道与刷怪/清怪
    "$ChangeChannel": {
        "category": "传送与怪物",
        "syntax": "$ChangeChannel <ChannelNumber:int>",
        "desc": "切换到指定频道编号",
        "examples": ["$ChangeChannel 1"],
    },
    "$Kill": {
        "category": "传送与怪物",
        "syntax": "$Kill",
        "desc": "自杀指令（调试复活/死亡流程用）",
        "examples": ["$Kill"],
    },
    "$KillMonsters": {
        "category": "传送与怪物",
        "syntax": "$KillMonsters [Radius:byte?]",
        "desc": "清除周围半径内的存活怪物（默认 5，范围 1..15；不给经验/掉落）",
        "examples": ["$KillMonsters", "$KillMonsters 15"],
    },
    "$Position": {
        "category": "传送与怪物",
        "syntax": "$Position",
        "desc": "在聊天框显示当前所在 MapId 与 (X, Y) 坐标",
        "examples": ["$Position"],
    },
    "$SpawnMonster": {
        "category": "传送与怪物",
        "syntax": "$SpawnMonster <VNum:short> <Count:byte>",
        "desc": "在自己当前位置召唤指定 VNum 与数量的怪物（数量 1..20）",
        "examples": ["$SpawnMonster 1 5"],
    },
    "$Teleport": {
        "category": "传送与怪物",
        "syntax": "$Teleport [TeleportArgument:string?] [X:short?] [Y:short?]",
        "desc": "传至指定 MapId（可选 X Y 坐标），或直接传入在线角色名传到对方身边",
        "examples": ["$Teleport 1 80 116", "$Teleport 20 10 91"],
    },
    # 活动、Buff、特效与状态
    "$Act4Raid": {
        "category": "状态与活动",
        "syntax": "$Act4Raid <morcos|hatus|calvina|berios>",
        "desc": "直接手动开启当前阵营的 Act 4 家族远征（门出现在 Map 134 (139, 99)）",
        "examples": ["$Act4Raid morcos", "$Act4Raid berios"],
    },
    "$Buff": {
        "category": "状态与活动",
        "syntax": "$Buff <CardId:short>",
        "desc": "给自己施加指定 CardId 的 Buff/效果",
        "examples": ["$Buff 155"],
    },
    "$Effect": {
        "category": "状态与活动",
        "syntax": "$Effect <EffectId:int>",
        "desc": "在自己身上播放指定 EffectId 特效",
        "examples": ["$Effect 857"],
    },
    "$Event": {
        "category": "状态与活动",
        "syntax": "$Event <EventType:EventType>",
        "desc": "手动触发定时活动（InstantCombat/IceBreaker/LandOfDeath/TalentArena/Act4Ship/RainbowBattle/MasterArena/SheepFarm/BushiKingDefence/DodgeMeteor）",
        "examples": ["$Event InstantCombat", "$Event LandOfDeath"],
    },
    "$GodMode": {
        "category": "状态与活动",
        "syntax": "$GodMode",
        "desc": "切换真无敌开关（免疫战斗伤害、范围扣血与 DoT/毒伤，开启时自动回满 HP/MP 或复活）",
        "examples": ["$GodMode"],
    },
    "$Heal": {
        "category": "状态与活动",
        "syntax": "$Heal",
        "desc": "清除全部负面 Buff，瞬间回满自身与出战宠物 HP/MP（死亡时直接满状态复活）",
        "examples": ["$Heal"],
    },
    "$Hide": {
        "category": "状态与活动",
        "syntax": "$Hide",
        "desc": "切换隐身状态（同 $Invisible，附加聊天提示）",
        "examples": ["$Hide"],
    },
    "$Invisible": {
        "category": "状态与活动",
        "syntax": "$Invisible",
        "desc": "切换 GM 隐身状态（开/关）",
        "examples": ["$Invisible"],
    },
    # 系统公告、维护、风控与调试
    "$Ban": {
        "category": "公告与风控",
        "syntax": "$Ban [Name:string?] <Days(0 = for good):int> [Reason:string?]",
        "desc": "封禁指定角色（Days=0 表示永久封禁）",
        "examples": ["$Ban TestPlayer 7 違規", "$Ban TestPlayer 0"],
    },
    "$BlockExp": {
        "category": "公告与风控",
        "syntax": "$BlockExp [Name:string?] <Minutes:int> [Reason:string?]",
        "desc": "禁止指定角色在若干分钟内获取经验",
        "examples": ["$BlockExp TestPlayer 60"],
    },
    "$BlockFExp": {
        "category": "公告与风控",
        "syntax": "$BlockFExp [Name:string?] <Minutes:int> [Reason:string?]",
        "desc": "禁止指定角色在若干分钟内获取家族经验",
        "examples": ["$BlockFExp TestPlayer 60"],
    },
    "$BlockRep": {
        "category": "公告与风控",
        "syntax": "$BlockRep [Name:string?] <Minutes:int> [Reason:string?]",
        "desc": "禁止指定角色在若干分钟内获取声望",
        "examples": ["$BlockRep TestPlayer 60"],
    },
    "$Help": {
        "category": "公告与风控",
        "syntax": "$Help",
        "desc": "列出当前账号权限可用的 GM 指令清单",
        "examples": ["$Help"],
    },
    "$Kick": {
        "category": "公告与风控",
        "syntax": "$Kick [Name:string?]",
        "desc": "踢下线指定角色（不填默认自己或目标）",
        "examples": ["$Kick TestPlayer"],
    },
    "$Mute": {
        "category": "公告与风控",
        "syntax": "$Mute [Name:string?] <Minutes:int> [Reason:string?]",
        "desc": "禁言指定角色若干分钟",
        "examples": ["$Mute TestPlayer 30 洗版"],
    },
    "$SetMaintenance": {
        "category": "公告与风控",
        "syntax": "$SetMaintenance <IsGlobal:bool> <MaintenanceMode:bool> [DelayInSeconds:int?]",
        "desc": "开启/关闭维护模式（可选倒计时秒数）",
        "examples": ["$SetMaintenance true true 60", "$SetMaintenance true false"],
    },
    "$Shout": {
        "category": "公告与风控",
        "syntax": "$Shout [Message:string?]",
        "desc": "发送全服公告（所有频道可见）",
        "examples": ["$Shout 伺服器測試公告"],
    },
    "$ShoutHere": {
        "category": "公告与风控",
        "syntax": "$ShoutHere [Message:string?]",
        "desc": "仅在当前频道发送公告",
        "examples": ["$ShoutHere 歡迎來到依蘭特"],
    },
    "$Unban": {
        "category": "公告与风控",
        "syntax": "$Unban [Name:string?]",
        "desc": "解除指定角色的封禁",
        "examples": ["$Unban TestPlayer"],
    },
    "$Unmute": {
        "category": "公告与风控",
        "syntax": "$Unmute [Name:string?]",
        "desc": "解除指定角色的禁言",
        "examples": ["$Unmute TestPlayer"],
    },
    "$Warn": {
        "category": "公告与风控",
        "syntax": "$Warn [Name:string?] [Reason:string?]",
        "desc": "给指定角色发送警告记录",
        "examples": ["$Warn TestPlayer 注意言行"],
    },
}

CATEGORY_ORDER = ["角色与外观", "金币与物品", "SP与宠物", "传送与怪物", "状态与活动", "公告与风控"]


def load_cp950_map(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not path.is_file():
        return result
    raw = path.read_bytes()
    text = raw.decode("cp950", errors="replace")
    for line in text.splitlines():
        if not line or "\t" not in line:
            continue
        k, v = line.split("\t", 1)
        k = k.strip()
        v = v.replace("\u3000", " ").strip()
        if k:
            result[k] = v
    return result


def psql_readonly_rows(sql: str) -> list[list[str]]:
    env = os.environ.copy()
    env["PGPASSWORD"] = PGPASSWORD
    env["PGOPTIONS"] = "-c default_transaction_read_only=on"
    wrapped = "BEGIN READ ONLY;\n" + sql.strip().rstrip(";") + ";\nCOMMIT;\n"
    proc = subprocess.run(
        [
            "psql",
            "-h",
            PGHOST,
            "-p",
            str(PGPORT),
            "-U",
            PGUSER,
            "-d",
            PGDATABASE,
            "-X",
            "-q",
            "-A",
            "-t",
            "-F",
            "\t",
            "-v",
            "ON_ERROR_STOP=1",
        ],
        input=wrapped,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"psql read-only query failed: {proc.stderr.strip()}")
    rows: list[list[str]] = []
    for line in proc.stdout.splitlines():
        if not line:
            continue
        rows.append(line.split("\t"))
    return rows


def decode_class_label(cls_val: int) -> str:
    if cls_val == 0:
        return "通用"
    if cls_val == 31:
        return "全職業"
    parts = [label for bit, label in CLASS_FLAGS if (cls_val & bit) != 0]
    return "/".join(parts) if parts else str(cls_val)


def classify_grant_mode(item_type_id: int, pocket_type: int, eq_slot: int, effect: int, is_colored: bool) -> str:
    if effect == 70:
        return "gold_refused"
    if effect == 999:
        return "box"
    if is_colored:
        return "colored"
    if pocket_type == 0:
        if eq_slot == 12:
            return "sp"
        if eq_slot in (0, 1, 5):
            return "gear"
        return "equip_other"
    return "normal"


def parse_map_grid_header_and_cells(hex_data: str) -> tuple[int, int, bytes]:
    if not hex_data:
        return 0, 0, b""
    s = hex_data[2:] if hex_data.startswith("\\x") else hex_data
    try:
        raw = bytes.fromhex(s)
    except ValueError:
        return 0, 0, b""
    if len(raw) < 4:
        return 0, 0, b""
    w, h = struct.unpack_from("<HH", raw, 0)
    return int(w), int(h), raw[4:]


def is_walkable(w: int, h: int, cells: bytes, x: int, y: int) -> bool:
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x >= w or y >= h:
        return False
    idx = y * w + x
    if idx >= len(cells):
        return False
    return (cells[idx] & 1) == 0


def find_nearest_walkable(w: int, h: int, cells: bytes, cx: int, cy: int, require_zero: bool = False) -> tuple[int, int] | None:
    if w <= 0 or h <= 0 or not cells:
        return None
    max_r = max(w, h)
    for r in range(0, min(max_r, 120) + 1):
        for dy in range(-r, r + 1):
            y = cy + dy
            if y < 0 or y >= h:
                continue
            if abs(dy) == r:
                xs = range(max(0, cx - r), min(w, cx + r + 1))
            else:
                xs = [cx - r, cx + r] if r > 0 else [cx]
            for x in xs:
                if x < 0 or x >= w:
                    continue
                idx = y * w + x
                if idx >= len(cells):
                    continue
                val = cells[idx]
                if (val == 0) if require_zero else ((val & 1) == 0):
                    return (x, y)
    return None


def scan_commands() -> list[dict[str, Any]]:
    header_re = re.compile(r'\[CommandPacketHeader\("(\$[^"]+)"\s*,\s*AuthorityType\.([A-Za-z0-9_]+)\)\]')
    alias_re = re.compile(r'\[PacketHeaderAlias\("(\$[^"]+)"\)\]')
    commands: list[dict[str, Any]] = []
    if not NOSCORE_CMD_DIR.is_dir():
        return commands

    for path in sorted(glob.glob(str(NOSCORE_CMD_DIR / "*.cs"))):
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        headers = header_re.findall(text)
        if not headers:
            continue
        aliases = alias_re.findall(text)
        for cmd, authority in headers:
            meta = COMMAND_META.get(cmd, {})
            commands.append(
                {
                    "name": cmd,
                    "aliases": aliases,
                    "authority": authority,
                    "category": meta.get("category", "其他"),
                    "syntax": meta.get("syntax", cmd),
                    "desc": meta.get("desc", ""),
                    "examples": meta.get("examples", [cmd]),
                    "source_file": os.path.basename(path),
                    "verified_in_source": True,
                }
            )

    cat_rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    commands.sort(key=lambda c: (cat_rank.get(c["category"], 99), c["name"].lower()))
    return commands


def clean_sql_text(val: str) -> str:
    return val.replace("\r", " ").replace("\n", " ").replace("\t", " ").strip()


def norm_search(val: str) -> str:
    return val.lower()


class DataStore:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.items: list[dict[str, Any]] = []
        self.maps: list[dict[str, Any]] = []
        self.monsters: list[dict[str, Any]] = []
        self.commands: list[dict[str, Any]] = []
        self.item_types: list[dict[str, Any]] = []
        self.loaded_at: str = ""
        self.hk_item_hits: int = 0
        self.hk_map_hits: int = 0
        self.hk_monster_hits: int = 0

    def load(self) -> None:
        hk_items = load_cp950_map(HK_LANG_DIR / "_code_hk_Item.txt")
        hk_maps = load_cp950_map(HK_LANG_DIR / "_code_hk_MapIDData.txt")
        hk_monsters = load_cp950_map(HK_LANG_DIR / "_code_hk_monster.txt")

        # 1) Items
        item_sql = """
SELECT i."VNum",
       COALESCE(i."Name", ''),
       COALESCE(en."Text", ''),
       i."Type",
       i."ItemType",
       i."EquipmentSlot",
       i."Effect",
       CASE WHEN i."IsColored" THEN '1' ELSE '0' END,
       i."LevelMinimum",
       i."LevelJobMinimum",
       i."Class",
       i."BasicUpgrade"
FROM "Item" i
LEFT JOIN "I18NItem" en ON en."Key" = i."Name" AND en."RegionType" = 0
ORDER BY i."VNum"
"""
        item_rows = psql_readonly_rows(item_sql)
        items: list[dict[str, Any]] = []
        type_counts: dict[int, int] = {}
        hk_item_hits = 0
        for r in item_rows:
            if len(r) < 12:
                continue
            vnum = int(r[0])
            i18n_key = r[1]
            name_en = clean_sql_text(r[2])
            zh = hk_items.get(i18n_key, "")
            if zh:
                hk_item_hits += 1
            name_zh = zh or name_en
            pocket_type = int(r[3])
            item_type = int(r[4])
            eq_slot = int(r[5])
            effect = int(r[6])
            is_colored = r[7] == "1"
            lvl_min = int(r[8])
            jlvl_min = int(r[9])
            cls_val = int(r[10])
            basic_upg = int(r[11])
            en_type, zh_type = ITEM_TYPES.get(item_type, (f"Type{item_type}", f"類型{item_type}"))
            grant_mode = classify_grant_mode(item_type, pocket_type, eq_slot, effect, is_colored)
            type_counts[item_type] = type_counts.get(item_type, 0) + 1
            items.append(
                {
                    "vnum": vnum,
                    "name_zh": name_zh,
                    "name_en": name_en,
                    "has_zh": bool(zh),
                    "key": i18n_key,
                    "pocket_type": pocket_type,
                    "item_type": item_type,
                    "item_type_en": en_type,
                    "item_type_zh": zh_type,
                    "equipment_slot": eq_slot,
                    "effect": effect,
                    "is_colored": is_colored,
                    "level_min": lvl_min,
                    "job_level_min": jlvl_min,
                    "class_label": decode_class_label(cls_val),
                    "basic_upgrade": basic_upg,
                    "grant_mode": grant_mode,
                    "_s": f"{vnum} {norm_search(name_zh)} {norm_search(name_en)}",
                }
            )

        item_types = [
            {
                "id": tid,
                "en": ITEM_TYPES.get(tid, (f"Type{tid}", f"類型{tid}"))[0],
                "zh": ITEM_TYPES.get(tid, (f"Type{tid}", f"類型{tid}"))[1],
                "count": cnt,
            }
            for tid, cnt in sorted(type_counts.items())
        ]

        # 2) Portals (for safe coordinates)
        portal_sql = """
SELECT "DestinationMapId", "DestinationX", "DestinationY",
       "SourceMapId", "SourceX", "SourceY"
FROM "Portal"
ORDER BY "PortalId"
"""
        dest_portals: dict[int, list[tuple[int, int]]] = {}
        src_portals: dict[int, list[tuple[int, int]]] = {}
        for r in psql_readonly_rows(portal_sql):
            if len(r) < 6:
                continue
            dm, dx, dy, sm, sx, sy = int(r[0]), int(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5])
            dest_portals.setdefault(dm, []).append((dx, dy))
            src_portals.setdefault(sm, []).append((sx, sy))

        # 3) Maps (read grid bytes once, compute safe coords, discard grid bytes)
        map_sql = """
SELECT m."MapId",
       COALESCE(m."Name", ''),
       COALESCE(en."Text", ''),
       COALESCE(m."GridMapId"::text, ''),
       CASE WHEN m."ShopAllowed" THEN '1' ELSE '0' END,
       m."MinimumHeroLevel",
       encode(COALESCE(gm."Data", m."Data"), 'hex')
FROM "Map" m
LEFT JOIN "Map" gm ON gm."MapId" = m."GridMapId"
LEFT JOIN "I18NMapIdData" en ON en."Key" = m."Name" AND en."RegionType" = 0
ORDER BY m."MapId"
"""
        maps: list[dict[str, Any]] = []
        hk_map_hits = 0
        for r in psql_readonly_rows(map_sql):
            if len(r) < 7:
                continue
            map_id = int(r[0])
            i18n_key = r[1]
            name_en = clean_sql_text(r[2])
            zh = hk_maps.get(i18n_key, "")
            if zh:
                hk_map_hits += 1
            name_zh = zh or name_en
            grid_map_id = int(r[3]) if r[3] else None
            shop_allowed = r[4] == "1"
            min_hero = int(r[5])
            w, h, cells = parse_map_grid_header_and_cells(r[6])

            safe_x, safe_y, coord_source = 0, 0, "default"
            if map_id in MAP_SAFE_PRESETS:
                safe_x, safe_y = MAP_SAFE_PRESETS[map_id]
                coord_source = "preset"
            else:
                picked = None
                for px, py in dest_portals.get(map_id, ()):
                    if is_walkable(w, h, cells, px, py):
                        picked = (px, py, "portal_dest")
                        break
                if not picked:
                    for px, py in src_portals.get(map_id, ()):
                        if is_walkable(w, h, cells, px, py):
                            picked = (px, py, "portal_src")
                            break
                if not picked and w > 0 and h > 0:
                    cx, cy = w // 2, h // 2
                    cell = find_nearest_walkable(w, h, cells, cx, cy, require_zero=True)
                    if cell is None:
                        cell = find_nearest_walkable(w, h, cells, cx, cy, require_zero=False)
                    if cell is not None:
                        picked = (cell[0], cell[1], "center_walkable")
                if picked:
                    safe_x, safe_y, coord_source = picked
                elif w > 0 and h > 0:
                    safe_x, safe_y, coord_source = w // 2, h // 2, "center_fallback"

            maps.append(
                {
                    "map_id": map_id,
                    "name_zh": name_zh,
                    "name_en": name_en,
                    "has_zh": bool(zh),
                    "key": i18n_key,
                    "grid_map_id": grid_map_id,
                    "shop_allowed": shop_allowed,
                    "min_hero_level": min_hero,
                    "width": w,
                    "height": h,
                    "safe_x": safe_x,
                    "safe_y": safe_y,
                    "coord_source": coord_source,
                    "_s": f"{map_id} {norm_search(name_zh)} {norm_search(name_en)}",
                }
            )

        # 4) Monsters
        mob_sql = """
SELECT n."NpcMonsterVNum",
       COALESCE(n."Name", ''),
       COALESCE(en."Text", ''),
       n."Level",
       n."MaxHp",
       n."MaxMp",
       n."Race",
       n."MonsterType",
       n."Xp"
FROM "NpcMonster" n
LEFT JOIN "I18NNpcMonster" en ON en."Key" = n."Name" AND en."RegionType" = 0
ORDER BY n."NpcMonsterVNum"
"""
        monsters: list[dict[str, Any]] = []
        hk_monster_hits = 0
        for r in psql_readonly_rows(mob_sql):
            if len(r) < 9:
                continue
            vnum = int(r[0])
            i18n_key = r[1]
            name_en = clean_sql_text(r[2])
            zh = hk_monsters.get(i18n_key, "")
            if zh:
                hk_monster_hits += 1
            name_zh = zh or name_en
            monsters.append(
                {
                    "vnum": vnum,
                    "name_zh": name_zh,
                    "name_en": name_en,
                    "has_zh": bool(zh),
                    "key": i18n_key,
                    "level": int(r[3]),
                    "max_hp": int(r[4]),
                    "max_mp": int(r[5]),
                    "race": int(r[6]),
                    "monster_type": int(r[7]),
                    "xp": int(r[8]),
                    "_s": f"{vnum} {norm_search(name_zh)} {norm_search(name_en)}",
                }
            )

        commands = scan_commands()

        with self.lock:
            self.items = items
            self.item_types = item_types
            self.maps = maps
            self.monsters = monsters
            self.commands = commands
            self.hk_item_hits = hk_item_hits
            self.hk_map_hits = hk_map_hits
            self.hk_monster_hits = hk_monster_hits
            self.loaded_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


STORE = DataStore()


def strip_private(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def search_records(
    records: list[dict[str, Any]],
    q: str,
    id_field: str,
    limit: int,
    offset: int,
) -> tuple[int, list[dict[str, Any]]]:
    q_clean = q.strip().lower()
    if not q_clean:
        total = len(records)
        return total, [strip_private(r) for r in records[offset : offset + limit]]

    tokens = [t for t in q_clean.split() if t]
    is_num = q_clean.isdigit()
    ranked: list[tuple[int, int, dict[str, Any]]] = []
    for r in records:
        hay = r["_s"]
        if not all(t in hay for t in tokens):
            continue
        rid = r[id_field]
        rid_str = str(rid)
        if is_num and rid_str == q_clean:
            rank = 0
        elif is_num and rid_str.startswith(q_clean):
            rank = 1
        elif norm_search(r["name_zh"]) == q_clean or norm_search(r["name_en"]) == q_clean:
            rank = 2
        elif norm_search(r["name_zh"]).startswith(q_clean) or norm_search(r["name_en"]).startswith(q_clean):
            rank = 3
        else:
            rank = 4
        ranked.append((rank, rid, r))
    ranked.sort(key=lambda x: (x[0], x[1]))
    total = len(ranked)
    page = [strip_private(x[2]) for x in ranked[offset : offset + limit]]
    return total, page


class GMToolHandler(BaseHTTPRequestHandler):
    server_version = "NosCoreGMTool/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, path: Path) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        def qstr(key: str, default: str = "") -> str:
            vals = qs.get(key)
            return vals[0] if vals else default

        def qint(key: str, default: int, lo: int, hi: int) -> int:
            raw = qstr(key, "")
            try:
                v = int(raw)
            except ValueError:
                return default
            return max(lo, min(hi, v))

        if path in ("/", "/index.html"):
            index_file = STATIC_DIR / "index.html"
            if not index_file.is_file():
                self.send_json({"error": "index.html not found"}, 404)
                return
            self.send_html(index_file)
            return

        if path == "/api/health":
            with STORE.lock:
                self.send_json(
                    {
                        "ok": True,
                        "readonly": True,
                        "db": f"{PGHOST}:{PGPORT}/{PGDATABASE}",
                        "loaded_at": STORE.loaded_at,
                        "counts": {
                            "items": len(STORE.items),
                            "maps": len(STORE.maps),
                            "monsters": len(STORE.monsters),
                            "commands": len(STORE.commands),
                        },
                    }
                )
            return

        if path == "/api/meta":
            with STORE.lock:
                self.send_json(
                    {
                        "readonly": True,
                        "db": f"{PGHOST}:{PGPORT}/{PGDATABASE} (RO)",
                        "loaded_at": STORE.loaded_at,
                        "counts": {
                            "items": len(STORE.items),
                            "maps": len(STORE.maps),
                            "monsters": len(STORE.monsters),
                            "commands": len(STORE.commands),
                        },
                        "hk_hits": {
                            "items": STORE.hk_item_hits,
                            "maps": STORE.hk_map_hits,
                            "monsters": STORE.hk_monster_hits,
                        },
                        "item_types": STORE.item_types,
                        "command_categories": CATEGORY_ORDER,
                        "listen": f"{HOST}:{PORT}",
                    }
                )
            return

        if path == "/api/items":
            q = qstr("q")
            item_type_raw = qstr("item_type")
            limit = qint("limit", 80, 1, 300)
            offset = qint("offset", 0, 0, 50000)
            with STORE.lock:
                pool = STORE.items
                if item_type_raw != "":
                    try:
                        tid = int(item_type_raw)
                        pool = [r for r in pool if r["item_type"] == tid]
                    except ValueError:
                        pool = []
                total, rows = search_records(pool, q, "vnum", limit, offset)
            self.send_json({"total": total, "limit": limit, "offset": offset, "items": rows})
            return

        if path == "/api/maps":
            q = qstr("q")
            limit = qint("limit", 80, 1, 300)
            offset = qint("offset", 0, 0, 50000)
            with STORE.lock:
                total, rows = search_records(STORE.maps, q, "map_id", limit, offset)
            self.send_json({"total": total, "limit": limit, "offset": offset, "maps": rows})
            return

        if path == "/api/monsters":
            q = qstr("q")
            limit = qint("limit", 80, 1, 300)
            offset = qint("offset", 0, 0, 50000)
            with STORE.lock:
                total, rows = search_records(STORE.monsters, q, "vnum", limit, offset)
            self.send_json({"total": total, "limit": limit, "offset": offset, "monsters": rows})
            return

        if path == "/api/commands":
            q = qstr("q").strip().lower()
            cat = qstr("category").strip()
            with STORE.lock:
                rows = STORE.commands
                if cat:
                    rows = [c for c in rows if c["category"] == cat]
                if q:
                    rows = [
                        c
                        for c in rows
                        if q in c["name"].lower()
                        or q in c["desc"].lower()
                        or q in c["syntax"].lower()
                        or any(q in a.lower() for a in c["aliases"])
                    ]
            self.send_json(
                {
                    "total": len(rows),
                    "categories": CATEGORY_ORDER,
                    "missing_commands": ["$ClearInventory", "$Skill", "$SpawnNpc", "$TimeSpace"],
                    "commands": rows,
                }
            )
            return

        if path == "/api/reload":
            try:
                STORE.load()
                self.send_json({"ok": True, "loaded_at": STORE.loaded_at})
            except Exception as exc:
                self.send_json({"ok": False, "error": str(exc)}, 500)
            return

        self.send_json({"error": "Not found"}, 404)


def main() -> None:
    print(f"[gm-tool] Loading read-only data from {PGHOST}:{PGPORT}/{PGDATABASE} ...")
    STORE.load()
    print(
        f"[gm-tool] Loaded items={len(STORE.items)} (zh={STORE.hk_item_hits}), "
        f"maps={len(STORE.maps)} (zh={STORE.hk_map_hits}), "
        f"monsters={len(STORE.monsters)} (zh={STORE.hk_monster_hits}), "
        f"commands={len(STORE.commands)}"
    )
    httpd = ThreadingHTTPServer((HOST, PORT), GMToolHandler)
    print(f"[gm-tool] Listening read-only on http://{HOST}:{PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
