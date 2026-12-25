#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import shutil
import sys

EU_DIR = os.environ.get("EU_CLI_DIR", "./work/eu-unpacked/NScliData_UK")
HK_DIR = os.environ.get("HK_CLI_DIR", "./work/hk-unpacked/NScliData")
STAGING_DIR = os.environ.get("STAGING_DIR", "./work/merged-hk-cp950-v2/NScliData_UK")
OUT_DIR = os.environ.get("OUT_DIR", "./work/out-hk-cp950-v2")
V1_NOS = os.environ.get("V1_NOS", "")

FMT_RE = re.compile(rb"%%|%(?:\d+\$)?[-+0#]*(?:\d+|\*)?(?:\.(?:\d+|\*))?([dsufDSUF])")
NT_RE = re.compile(rb"<NEW_TYPE><([0-9,]+)>")

CP1252_PUNCT_MAP = [
    (b"\x91", b"'"),
    (b"\x92", b"'"),
    (b"\x93", b'"'),
    (b"\x94", b'"'),
    (b"\x96", b"-"),
    (b"\x97", b"-"),
    (b"\x85", b"..."),
    (b"\xa0", b" "),
]

MANUAL_OVERRIDES = {
    "2": "取消",
    "11": "名稱",
    "28": "商店",
    "2502": "主線",
    "2503": "支線",
    "3641": "公告",
    "3642": "家族廣播",
    "3643": "家族解散",
    "4535": "帳號資料錯誤",
    "4371": "增益效果#13#10(等級 %d)",
    "4372": "魔法增益#13#10(等級 %d)",
    "4373": "中毒增益#13#10(等級 %d)",
    "4374": "疾病增益#13#10(等級 %d)",
    "4375": "中性效果#13#10(等級 %d)",
    "4379": "減益效果#13#10(等級 %d)",
    "4380": "魔法減益#13#10(等級 %d)",
    "4381": "中毒減益#13#10(等級 %d)",
    "4382": "疾病減益#13#10(等級 %d)",
    "4722": "完成 %d 個隱藏時空裂縫。",
    "4733": "英雄等級 61-70",
    "4734": "英雄等級 71-80",
    "4922": "達到等級 %d。",
    "4923": "達到英雄等級 %d。",
    "4924": "完成任務 %s。",
    "5268": "遠征道具",
    "5269": "你要開啟幾個道具？",
    "5270": "遠征物品欄",
    "5272": "坐騎物品欄",
    "5274": "地圖分流",
    "5278": "分流",
    "5286": "貝殼刻印",
    "5287": "刻印貝殼",
    "5295": "自動強化",
    "5296": "達到或超過此稀有度時自動停止",
    "5310": "總計",
    "5315": "轉換手續費",
    "5316": "(每項轉換手續費 %d)",
    "5317": "轉換",
    "5321": "搜尋物品",
    "5322": "已使用道具",
}

def extract_fmt(b: bytes):
    return [m.group(1) for m in FMT_RE.finditer(b) if m.group(0) != b"%%"]

def parse_nt(b: bytes):
    m = NT_RE.search(b)
    if not m:
        return None
    return [int(x) for x in m.group(1).split(b",")]

def sanitize_eu_fallback(b: bytes):
    out = b
    for src, dst in CP1252_PUNCT_MAP:
        if src in out:
            out = out.replace(src, dst)
    return out

def sha256_file(path: str):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def map_by_nt(b: bytes):
    f = extract_fmt(b)
    nt = parse_nt(b)
    if nt is None:
        return None, f, None
    if len(f) != len(nt):
        return "LEN_MISMATCH", f, nt
    if len(set(nt)) != len(nt):
        return "DUP_IDX", f, nt
    mp = {nt[i]: f[i] for i in range(len(nt))}
    return mp, f, nt

def parse_args():
    p = argparse.ArgumentParser(description="Build enhanced CP950 conststring.dat with <NEW_TYPE> recovery and manual overrides.")
    p.add_argument("--eu-dir", default=EU_DIR, help="Unpacked EU NScliData_UK dir (env: EU_CLI_DIR)")
    p.add_argument("--hk-dir", default=HK_DIR, help="Unpacked HK NScliData dir (env: HK_CLI_DIR)")
    p.add_argument("--staging-dir", default=STAGING_DIR, help="Output staging dir for merged conststring.dat (env: STAGING_DIR)")
    p.add_argument("--out-dir", default=OUT_DIR, help="Output report dir (env: OUT_DIR)")
    p.add_argument("--v1-nos", default=V1_NOS, help="Optional v1 NScliData_UK.NOS path to verify untouched hash (env: V1_NOS)")
    return p.parse_args()

def main():
    global EU_DIR, HK_DIR, STAGING_DIR, OUT_DIR, V1_NOS
    args = parse_args()
    EU_DIR = args.eu_dir
    HK_DIR = args.hk_dir
    STAGING_DIR = args.staging_dir
    OUT_DIR = args.out_dir
    V1_NOS = args.v1_nos
    report_path = os.path.join(OUT_DIR, "v2_report.txt")
    eu_raw = open(os.path.join(EU_DIR, "conststring.dat"), "rb").read()
    hk_raw = open(os.path.join(HK_DIR, "conststring.dat"), "rb").read()

    hk_map = {}
    for part in hk_raw.split(b"\r"):
        if not part or b"\x0b" not in part:
            continue
        k, v = part.split(b"\x0b", 1)
        if k not in hk_map:
            hk_map[k] = v

    out_parts = []
    eu_keys = 0
    v1_replaced = 0
    eu_fallback_remaining = 0
    nt_recovered = []
    nt_still_skipped = []
    overrides_applied = []
    override_prev_status = {}

    seen_overrides = set()

    for part in eu_raw.split(b"\r"):
        if not part or b"\x0b" not in part:
            out_parts.append(part)
            continue
        k, eu_v = part.split(b"\x0b", 1)
        ks = k.decode("ascii")
        eu_keys += 1

        # Determine v1 baseline status
        if k in hk_map:
            hk_v = hk_map[k]
            ef = extract_fmt(eu_v)
            hf = extract_fmt(hk_v)
            if ef == hf:
                prev_status = "HK_NATIVE_ASCII" if all(c < 0x80 for c in hk_v) else "HK_REPLACED_ZH"
                base_val = hk_v
                v1_replaced += 1
            else:
                em, _, ent = map_by_nt(eu_v)
                hm, _, hnt = map_by_nt(hk_v)
                if (
                    isinstance(em, dict)
                    and isinstance(hm, dict)
                    and sorted(ent) == sorted(hnt)
                    and em == hm
                ):
                    prev_status = "PH_SKIP_RECOVERED"
                    base_val = hk_v
                    nt_recovered.append((
                        ks,
                        [x.decode() for x in ef], ent,
                        [x.decode() for x in hf], hnt,
                        eu_v.decode("cp1252", errors="replace"),
                        hk_v.decode("cp950", errors="replace"),
                    ))
                else:
                    prev_status = "PH_SKIP_STILL"
                    base_val = sanitize_eu_fallback(eu_v)
                    nt_still_skipped.append((
                        ks,
                        [x.decode() for x in ef], ent, em if not isinstance(em, dict) else {i: v.decode() for i, v in em.items()},
                        [x.decode() for x in hf], hnt, hm if not isinstance(hm, dict) else {i: v.decode() for i, v in hm.items()},
                        eu_v.decode("cp1252", errors="replace"),
                        hk_v.decode("cp950", errors="replace"),
                    ))
        else:
            prev_status = "EU_FALLBACK"
            base_val = sanitize_eu_fallback(eu_v)

        if ks in MANUAL_OVERRIDES:
            seen_overrides.add(ks)
            override_prev_status[ks] = prev_status
            txt = MANUAL_OVERRIDES[ks]
            try:
                encoded = txt.encode("cp950", errors="strict")
            except UnicodeEncodeError as e:
                print(f"FATAL: strict cp950 encode failed for key={ks} text={txt!r}: {e}", file=sys.stderr)
                sys.exit(2)
            m_nt = NT_RE.search(eu_v)
            if m_nt:
                encoded += m_nt.group(0)
            # Assert exact fmt & NEW_TYPE parity
            ov_fmt = extract_fmt(encoded)
            eu_fmt = extract_fmt(eu_v)
            ov_nt = parse_nt(encoded)
            eu_nt = parse_nt(eu_v)
            if ov_fmt != eu_fmt:
                print(f"FATAL: fmt mismatch for override key={ks}: ov={ov_fmt} eu={eu_fmt}", file=sys.stderr)
                sys.exit(3)
            if ov_nt != eu_nt:
                print(f"FATAL: NEW_TYPE mismatch for override key={ks}: ov={ov_nt} eu={eu_nt}", file=sys.stderr)
                sys.exit(4)
            final_val = encoded
            overrides_applied.append((ks, prev_status, eu_v.decode("cp1252", errors="replace"), encoded.decode("cp950", errors="strict")))
        else:
            final_val = base_val
            if prev_status in ("EU_FALLBACK", "PH_SKIP_STILL"):
                eu_fallback_remaining += 1

        out_parts.append(k + b"\x0b" + final_val)

    missing_ov = set(MANUAL_OVERRIDES.keys()) - seen_overrides
    if missing_ov:
        print(f"FATAL: override keys not found in EU conststring.dat: {sorted(missing_ov)}", file=sys.stderr)
        sys.exit(5)

    # Optional: verify v1 archive untouched
    v1_sha = sha256_file(V1_NOS) if (V1_NOS and os.path.isfile(V1_NOS)) else None

    # Write staged file & manifest (if present)
    if os.path.exists(STAGING_DIR):
        shutil.rmtree(STAGING_DIR)
    os.makedirs(STAGING_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    merged_bytes = b"\r".join(out_parts)
    staged_cs = os.path.join(STAGING_DIR, "conststring.dat")
    with open(staged_cs, "wb") as f:
        f.write(merged_bytes)
    eu_manifest = os.path.join(EU_DIR, "manifest.json")
    if os.path.isfile(eu_manifest):
        dst_manifest = os.path.join(STAGING_DIR, "manifest.json")
        shutil.copy2(eu_manifest, dst_manifest)
        m = json.load(open(dst_manifest, "r", encoding="utf-8"))
        for ent in m.get("Entries", []):
            if ent.get("Name") == "conststring.dat":
                ent["Size"] = len(merged_bytes)
        json.dump(m, open(dst_manifest, "w", encoding="utf-8"), indent=2)

    # Write report
    lines = []
    lines.append("conststring.dat v2 Build Report")
    lines.append("=" * 60)
    lines.append(f"EU total keys         : {eu_keys}")
    lines.append(f"v1 normal HK matches  : {v1_replaced}")
    lines.append(f"PH_SKIP auto-recovered: {len(nt_recovered)}")
    lines.append(f"PH_SKIP still skipped : {len(nt_still_skipped)}")
    lines.append(f"Manual overrides      : {len(overrides_applied)}")
    lines.append(f"Remaining EU fallback : {eu_fallback_remaining}")
    lines.append("")

    # Breakdown of override previous statuses
    from collections import Counter
    cnt = Counter(override_prev_status.values())
    lines.append(f"Manual override previous-status breakdown: {dict(cnt)}")
    lines.append("")

    lines.append(f"=== Manual Overrides ({len(overrides_applied)}) ===")
    for ks, pst, ev, ov in overrides_applied:
        lines.append(f"  {ks:>5s} [{pst}] EU={ev!r} -> V2={ov!r}")
    lines.append("")

    lines.append(f"=== PH_SKIP Auto-Recovered via <NEW_TYPE> ({len(nt_recovered)}) ===")
    for ks, ef, ent, hf, hnt, ev, hv in nt_recovered:
        lines.append(f"  PASS {ks:>5s} | EU={ef}{ent} | HK={hf}{hnt}")
        lines.append(f"       EU: {ev}")
        lines.append(f"       HK: {hv}")
    lines.append("")

    lines.append(f"=== PH_SKIP Still Skipped ({len(nt_still_skipped)}) ===")
    for ks, ef, ent, em, hf, hnt, hm, ev, hv in nt_still_skipped:
        lines.append(f"  FAIL {ks:>5s} | EU={ef}{ent} map={em} | HK={hf}{hnt} map={hm}")
        lines.append(f"       EU: {ev}")
        lines.append(f"       HK: {hv}")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"STAGED conststring.dat size={len(merged_bytes)} sha256={sha256_file(staged_cs)}")
    if v1_sha:
        print(f"V1 NScliData_UK.NOS sha256={v1_sha}")
    print(f"Counts: eu_keys={eu_keys}, v1_replaced={v1_replaced}, nt_recovered={len(nt_recovered)}, nt_still_skipped={len(nt_still_skipped)}, manual_overrides={len(overrides_applied)}, remaining_eu_fb={eu_fallback_remaining}")
    print(f"Override prev-status breakdown: {dict(cnt)}")

if __name__ == "__main__":
    main()
