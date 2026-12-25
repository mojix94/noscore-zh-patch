#!/usr/bin/env python3
import argparse
import hashlib
import os
import struct

SRC = os.environ.get("SRC_EXE", "./NostaleClientX.exe")
DST = os.environ.get("DST_EXE", "./NostaleClientX_zh.exe")

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def compute_pe_checksum(buf: bytearray, checksum_off: int) -> int:
    # Standard PE CheckSumMappedFile (16-bit one's complement sum skipping CheckSum field, + file length)
    old = bytes(buf[checksum_off:checksum_off+4])
    buf[checksum_off:checksum_off+4] = b"\x00\x00\x00\x00"
    total = 0
    length = len(buf)
    limit = length & ~1
    for i in range(0, limit, 2):
        word = buf[i] | (buf[i+1] << 8)
        total += word
        total = (total & 0xFFFF) + (total >> 16)
    if length & 1:
        total += buf[-1]
        total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    buf[checksum_off:checksum_off+4] = old
    return (total + length) & 0xFFFFFFFF

def parse_args():
    p = argparse.ArgumentParser(description="Patch NosTale client executable for Traditional Chinese (CP950 / MingLiU / zh-HK).")
    p.add_argument("--src", default=SRC, help="Input client executable path (env: SRC_EXE)")
    p.add_argument("--dst", default=DST, help="Output patched executable path (env: DST_EXE)")
    return p.parse_args()

def main():
    global SRC, DST
    args = parse_args()
    SRC = args.src
    DST = args.dst
    orig_bytes = open(SRC, "rb").read()
    buf = bytearray(orig_bytes)

    e_lfanew = struct.unpack_from("<I", buf, 0x3C)[0]
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", buf, coff + 2)[0]
    opt_size = struct.unpack_from("<H", buf, coff + 16)[0]
    opt = coff + 20
    image_base = struct.unpack_from("<I", buf, opt + 28)[0]
    csum_off = opt + 64
    old_csum = struct.unpack_from("<I", buf, csum_off)[0]

    # Locate .rdata section header dynamically
    rdata_hdr_off = None
    for i in range(nsec):
        s = opt + opt_size + i * 40
        name = bytes(buf[s:s+8]).rstrip(b"\x00")
        if name == b".rdata":
            rdata_hdr_off = s
            break
    assert rdata_hdr_off is not None, ".rdata section not found"
    old_rdata_vsize = struct.unpack_from("<I", buf, rdata_hdr_off + 8)[0]
    rdata_va = image_base + struct.unpack_from("<I", buf, rdata_hdr_off + 12)[0]
    rdata_rsize = struct.unpack_from("<I", buf, rdata_hdr_off + 16)[0]
    rdata_roff = struct.unpack_from("<I", buf, rdata_hdr_off + 20)[0]
    assert old_rdata_vsize == 0x18, f"Unexpected .rdata VSize: 0x{old_rdata_vsize:x}"
    assert rdata_va == 0x00931000 and rdata_roff == 0x39ea00 and rdata_rsize == 0x200

    # Record patches cleanly
    patches = []
    def apply_patch(desc: str, va: int, off: int, old_hex: bytes, new_hex: bytes):
        actual = bytes(buf[off:off+len(old_hex)])
        assert actual == old_hex, f"Assertion failed for {desc} @ off=0x{off:06x}: got {actual.hex()}, expected {old_hex.hex()}"
        buf[off:off+len(new_hex)] = new_hex
        patches.append((desc, va, off, old_hex, new_hex))

    # 1. Place new Delphi AnsiStrings (refcount=-1, len, ASCII bytes, NUL) in .rdata zero cave
    str_mingliu_ttc = struct.pack("<ii", -1, 11) + b"mingliu.ttc\x00"   # 20 bytes @ 0x39ea20 (VA 0x00931020), ptr VA 0x00931028
    str_mingliu     = struct.pack("<ii", -1, 7)  + b"MingLiU\x00"       # 16 bytes @ 0x39ea34 (VA 0x00931034), ptr VA 0x0093103c
    apply_patch(".rdata Delphi str 'mingliu.ttc'", 0x00931020, 0x39ea20, b"\x00"*len(str_mingliu_ttc), str_mingliu_ttc)
    apply_patch(".rdata Delphi str 'MingLiU'",     0x00931034, 0x39ea34, b"\x00"*len(str_mingliu),     str_mingliu)

    # 2. Expand .rdata VirtualSize from 0x18 -> 0x44 (well within RawSize 0x200)
    apply_patch(".rdata VirtualSize header", 0x00000000, rdata_hdr_off + 8, struct.pack("<I", 0x18), struct.pack("<I", 0x44))

    # 3. Repoint the 4 font string pointer immediates in CODE (all 4 retain HIGHLOW relocs)
    apply_patch("push 'tahoma.ttf' -> 'mingliu.ttc'", 0x005595f8, 0x1589f8, struct.pack("<I", 0x00559cb4), struct.pack("<I", 0x00931028))
    apply_patch("mov ecx, 'tahoma' -> 'MingLiU' #1",  0x0055961a, 0x158a1a, struct.pack("<I", 0x00559cc8), struct.pack("<I", 0x0093103c))
    apply_patch("mov ecx, 'tahoma' -> 'MingLiU' #2",  0x00559630, 0x158a30, struct.pack("<I", 0x00559cc8), struct.pack("<I", 0x0093103c))
    apply_patch("mov ecx, 'tahoma' -> 'MingLiU' #3",  0x00559646, 0x158a46, struct.pack("<I", 0x00559cc8), struct.pack("<I", 0x0093103c))

    # 4. UK startup locale branch: 0x0809 (en-GB) -> 0x0C04 (zh-HK / CP950, matching HK NostaleX.dat @ 0x0050e2f3)
    apply_patch("UK startup locale -> 0x0C04 (zh-HK)", 0x00559152, 0x158552, b"\xb2\x02\xb0\x09", b"\xb2\x03\xb0\x04")

    # 5. Delphi DefaultUserCodePage (ds:0x79d5c0): CP_THREAD_ACP(3) -> CP950(0x3B6)
    apply_patch("DefaultUserCodePage 3 -> 950",        0x004078be, 0x006cbe, struct.pack("<I", 3), struct.pack("<I", 950))

    # 6. Recompute PE CheckSum
    new_csum = compute_pe_checksum(buf, csum_off)
    apply_patch("PE OptionalHeader.CheckSum", 0x00000000, csum_off, struct.pack("<I", old_csum), struct.pack("<I", new_csum))

    open(DST, "wb").write(buf)
    assert len(buf) == len(orig_bytes), "File length changed!"

    print(f"Source: {SRC} ({len(orig_bytes):,} bytes) sha256={sha256(orig_bytes)}")
    print(f"Output: {DST} ({len(buf):,} bytes) sha256={sha256(bytes(buf))}")
    print("\n=== PATCH TABLE ===")
    for desc, va, off, oh, nh in patches:
        va_s = f"0x{va:08x}" if va else "(PE header)"
        print(f"  {desc:<38} VA={va_s:<11} off=0x{off:06x}  {oh.hex(' ')}  ->  {nh.hex(' ')}")

if __name__ == "__main__":
    main()
