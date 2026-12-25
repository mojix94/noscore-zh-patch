#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
from collections import Counter

EU_UNP = os.environ.get("EU_UNP", "./work/eu-unpacked")
HK_UNP = os.environ.get("HK_UNP", "./work/hk-unpacked")
MERGED_DIR = os.environ.get("MERGED_DIR", "./work/merged-hk-cp950")
OUT_DIR = os.environ.get("OUT_DIR", "./work/out-hk-cp950")

# Match printf format specifiers (skip escaped %%)
FMT_RE = re.compile(rb"%%|%(?:\d+\$)?[-+0#]*(?:\d+|\*)?(?:\.(?:\d+|\*))?([dsufDSUF])")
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

def extract_fmt_tokens(b: bytes):
    toks = []
    for m in FMT_RE.finditer(b):
        if m.group(0) == b"%%":
            continue
        toks.append(m.group(1))
    return toks

def sanitize_eu_fallback(b: bytes):
    out = b
    changed = False
    for src, dst in CP1252_PUNCT_MAP:
        if src in out:
            out = out.replace(src, dst)
            changed = True
    return out, changed

def has_non_ascii(b: bytes):
    return any(x >= 0x80 for x in b)

def merge_delimited_file(eu_path, hk_path, out_path, delim, report_lines, label):
    eu_raw = open(eu_path, "rb").read()
    hk_raw = open(hk_path, "rb").read()

    # Load HK key -> raw value bytes (keep first occurrence if ever duplicated)
    hk_map = {}
    hk_parts = hk_raw.split(b"\r")
    for part in hk_parts:
        if not part or delim not in part:
            continue
        k, v = part.split(delim, 1)
        if k not in hk_map:
            hk_map[k] = v

    eu_parts = eu_raw.split(b"\r")
    out_parts = []
    eu_keys = 0
    replaced = 0
    ph_skipped = 0
    eu_fallback = 0
    eu_fallback_non_ascii_before = 0
    eu_fallback_sanitized = 0
    eu_fallback_non_ascii_after = 0
    ph_samples = []
    non_ascii_samples = []
    br_n_diff = 0

    for part in eu_parts:
        if not part or delim not in part:
            out_parts.append(part)
            continue
        k, eu_v = part.split(delim, 1)
        eu_keys += 1
        if k in hk_map:
            hk_v = hk_map[k]
            eu_fmt = extract_fmt_tokens(eu_v)
            hk_fmt = extract_fmt_tokens(hk_v)
            if eu_fmt != hk_fmt:
                ph_skipped += 1
                if len(ph_samples) < 5:
                    ph_samples.append((
                        k.decode("ascii", errors="replace"),
                        [x.decode() for x in eu_fmt],
                        [x.decode() for x in hk_fmt],
                        eu_v.decode("cp1252", errors="replace")[:70],
                        hk_v.decode("cp950", errors="replace")[:70],
                    ))
                val_out = eu_v
            else:
                if eu_v.count(b"[n]") != hk_v.count(b"[n]"):
                    br_n_diff += 1
                val_out = hk_v
                replaced += 1
        else:
            eu_fallback += 1
            if has_non_ascii(eu_v):
                eu_fallback_non_ascii_before += 1
                san_v, changed = sanitize_eu_fallback(eu_v)
                if changed:
                    eu_fallback_sanitized += 1
                if has_non_ascii(san_v):
                    eu_fallback_non_ascii_after += 1
                    if len(non_ascii_samples) < 5:
                        non_ascii_samples.append((
                            k.decode("ascii", errors="replace"),
                            san_v.decode("cp1252", errors="replace")[:80],
                        ))
                val_out = san_v
            else:
                val_out = eu_v

        out_parts.append(k + delim + val_out)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    merged_raw = b"\r".join(out_parts)
    open(out_path, "wb").write(merged_raw)

    stats = {
        "file": label,
        "eu_keys": eu_keys,
        "hk_keys": len(hk_map),
        "replaced": replaced,
        "ph_skipped": ph_skipped,
        "eu_fallback": eu_fallback,
        "br_n_diff": br_n_diff,
        "fb_non_ascii_before": eu_fallback_non_ascii_before,
        "fb_sanitized": eu_fallback_sanitized,
        "fb_non_ascii_after": eu_fallback_non_ascii_after,
    }
    if ph_samples:
        report_lines.append(f"\n[Placeholder mismatch] {label} (total={ph_skipped}):")
        for k, ef, hf, ev, hv in ph_samples:
            report_lines.append(f"  Key={k} EU_fmt={ef} HK_fmt={hf}")
            report_lines.append(f"    EU: {ev}")
            report_lines.append(f"    HK: {hv}")
    if non_ascii_samples:
        report_lines.append(f"\n[EU fallback remaining non-ASCII] {label} (total={eu_fallback_non_ascii_after}):")
        for k, ev in non_ascii_samples:
            report_lines.append(f"  Key={k}: {ev}")
    return stats

def parse_args():
    p = argparse.ArgumentParser(description="Merge HK Traditional Chinese (CP950) text packs into EU unpacked client resources.")
    p.add_argument("--eu-dir", default=EU_UNP, help="Unpacked EU dir containing NScliData_UK/ and NSlangData_UK/ (env: EU_UNP)")
    p.add_argument("--hk-dir", default=HK_UNP, help="Unpacked HK dir containing NScliData/ and NSlangData/ (env: HK_UNP)")
    p.add_argument("--merged-dir", default=MERGED_DIR, help="Output merged unpacked dir (env: MERGED_DIR)")
    p.add_argument("--out-dir", default=OUT_DIR, help="Output report dir (env: OUT_DIR)")
    return p.parse_args()

def main():
    global EU_UNP, HK_UNP, MERGED_DIR, OUT_DIR
    args = parse_args()
    EU_UNP = args.eu_dir
    HK_UNP = args.hk_dir
    MERGED_DIR = args.merged_dir
    OUT_DIR = args.out_dir
    if os.path.exists(MERGED_DIR):
        shutil.rmtree(MERGED_DIR)
    os.makedirs(OUT_DIR, exist_ok=True)

    # Copy EU manifests verbatim
    for pkg in ("NScliData_UK", "NSlangData_UK"):
        dst_pkg = os.path.join(MERGED_DIR, pkg)
        os.makedirs(dst_pkg, exist_ok=True)
        shutil.copy2(os.path.join(EU_UNP, pkg, "manifest.json"), os.path.join(dst_pkg, "manifest.json"))

    report_lines = []
    all_stats = []

    # 1. conststring.dat (0x0B delimiter)
    all_stats.append(merge_delimited_file(
        f"{EU_UNP}/NScliData_UK/conststring.dat",
        f"{HK_UNP}/NScliData/conststring.dat",
        f"{MERGED_DIR}/NScliData_UK/conststring.dat",
        b"\x0b",
        report_lines,
        "conststring.dat",
    ))

    # 2. _code_uk_*.txt (0x09 tab delimiter)
    m_lang = json.load(open(f"{EU_UNP}/NSlangData_UK/manifest.json"))
    for e in m_lang["Entries"]:
        eu_name = e["Name"]
        hk_name = eu_name.replace("_code_uk_", "_code_hk_")
        all_stats.append(merge_delimited_file(
            f"{EU_UNP}/NSlangData_UK/{eu_name}",
            f"{HK_UNP}/NSlangData/{hk_name}",
            f"{MERGED_DIR}/NSlangData_UK/{eu_name}",
            b"\t",
            report_lines,
            eu_name,
        ))

    hdr = f"{'File':<26} {'EU_keys':>7} {'Replaced':>8} {'PH_skip':>7} {'EU_fb':>6} {'[n]dif':>6} {'FB_nonASC':>9} {'San':>4} {'Rem>80':>6}"
    print(hdr)
    print("-" * len(hdr))
    tot = Counter()
    with open(f"{OUT_DIR}/merge_report.txt", "w", encoding="utf-8") as rf:
        rf.write(hdr + "\n" + "-" * len(hdr) + "\n")
        for s in all_stats:
            row = (f"{s['file']:<26} {s['eu_keys']:>7,} {s['replaced']:>8,} {s['ph_skipped']:>7,} "
                   f"{s['eu_fallback']:>6,} {s['br_n_diff']:>6,} {s['fb_non_ascii_before']:>9,} "
                   f"{s['fb_sanitized']:>4,} {s['fb_non_ascii_after']:>6,}")
            print(row)
            rf.write(row + "\n")
            for k in ("eu_keys", "replaced", "ph_skipped", "eu_fallback", "br_n_diff", "fb_non_ascii_before", "fb_sanitized", "fb_non_ascii_after"):
                tot[k] += s[k]
        trow = (f"{'TOTAL':<26} {tot['eu_keys']:>7,} {tot['replaced']:>8,} {tot['ph_skipped']:>7,} "
                f"{tot['eu_fallback']:>6,} {tot['br_n_diff']:>6,} {tot['fb_non_ascii_before']:>9,} "
                f"{tot['fb_sanitized']:>4,} {tot['fb_non_ascii_after']:>6,}")
        print("-" * len(hdr))
        print(trow)
        rf.write("-" * len(hdr) + "\n" + trow + "\n")
        for line in report_lines:
            rf.write(line + "\n")

    print("\n=== PLACEHOLDER / NON-ASCII DETAILS ===")
    print("\n".join(report_lines[:80]))

    # Samples decoded as cp950
    print("\n=== MERGED SAMPLES (cp950) ===")
    cs_parts = open(f"{MERGED_DIR}/NScliData_UK/conststring.dat", "rb").read().split(b"\r")
    print("--- conststring.dat (first 3 + sample Chinese entries) ---")
    for p in cs_parts[:3]:
        print(" ", p.decode("cp950", errors="replace"))
    shown = 0
    for p in cs_parts:
        if any(x >= 0x80 for x in p):
            print(" ", p.decode("cp950", errors="replace"))
            shown += 1
            if shown >= 3: break

    for label, fn, target in [
        ("Item zts3e/zts5e", "_code_uk_Item.txt", [b"zts3e\t", b"zts4e\t", b"zts5e\t"]),
        ("Quest sample", "_code_uk_quest.txt", None),
        ("NPC Talk sample", "_code_uk_npctalk.txt", None),
    ]:
        parts = open(f"{MERGED_DIR}/NSlangData_UK/{fn}", "rb").read().split(b"\r")
        print(f"--- {label} ({fn}) ---")
        if target:
            for p in parts:
                if any(p.startswith(t) for t in target):
                    print(" ", p.decode("cp950", errors="replace")[:120])
        else:
            shown = 0
            for p in parts:
                if any(x >= 0x80 for x in p):
                    print(" ", p.decode("cp950", errors="replace")[:120])
                    shown += 1
                    if shown >= 2: break

    # Refresh Size in merged manifest.json so round-trip checks match merged payloads
    for pkg in ("NScliData_UK", "NSlangData_UK"):
        mp = os.path.join(MERGED_DIR, pkg, "manifest.json")
        m = json.load(open(mp, "r", encoding="utf-8"))
        for ent in m["Entries"]:
            ent["Size"] = os.path.getsize(os.path.join(MERGED_DIR, pkg, ent["Name"]))
        json.dump(m, open(mp, "w", encoding="utf-8"), indent=2)

if __name__ == "__main__":
    main()
