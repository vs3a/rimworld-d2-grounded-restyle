"""Extract RimWorld 1.7 textures (Assets.zip, *.dds.split) to PNG.

Usage: python -I extract_textures.py <Assets.zip> <out_dir>
Needs 7-Zip >= 24 (zstd zip) and Pillow.

BC7 unsplit is a port of renderer/dds.js from
https://github.com/Havoksygene/RimworldModdingTool (MIT), which reverses
Waylith.Graphics.Textures.BlockCompression.Bc7StreamSplit.TryJoin.
"""
import io
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

SEVEN_ZIP = r"C:\Program Files\7-Zip\7z.exe"
ORDER = [9, 6, 10, 5, 1, 3, 4, 0, 2, 7, 8]
EP = [8, 8, 8, 8, 8, 9, 9, 8, 8, 6, 7]
IB = [8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 4]
M64 = (1 << 64) - 1


def rd(b, o, n):
    return int.from_bytes(b[o:o + n], "little")


def join_rgb(b, o, sh):
    c = b[o + 2]
    x3 = (b[o + 3] + c) & 127
    xs = [(b[o] + c) & 127, (b[o + 1] + x3) & 127, c, x3, (b[o + 4] + c) & 127, (b[o + 5] + x3) & 127]
    r = 0
    for i, x in enumerate(xs):
        r |= x << ((sh + 7 * i) & 63)
    return r


def unpad(v):
    return (v & 1) | ((v >> 1) & 0x7FFFFFFE)


def blocks_in_chain(w, h, mips):
    t = 0
    for _ in range(mips):
        t += -(-w // 4) * -(-h // 4)
        w, h = max(1, w >> 1), max(1, h >> 1)
    return t


def unsplit_bc7(pay, n):
    cnt = [0] * 11
    for m in pay[:n]:
        if m > 10:
            raise ValueError("bad block mode")
        cnt[m] += 1
    pos, eo, io_ = n, [0] * 11, [0] * 11
    for m in ORDER:
        eo[m] = pos
        pos += cnt[m] * EP[m]
    for m in ORDER:
        io_[m] = pos
        pos += cnt[m] * IB[m]
    if pos != len(pay):
        raise ValueError("split size mismatch")
    out = bytearray(n * 16)
    for i in range(n):
        m = pay[i]
        e, x = eo[m], io_[m]
        eo[m] += EP[m]
        io_[m] += IB[m]
        if m == 6:
            lo = 64 | join_rgb(pay, e, 7) | (pay[e + 6] << 49) | (pay[e + 7] << 56) | (pay[e + 8] << 63)
            hi = rd(pay, x, 8)
        elif m == 9:
            lo = 64 | join_rgb(pay, e, 7) | 0xFFFE000000000000
            hi = rd(pay, x, 8)
        elif m == 5:
            lo = 32 | (pay[e] << 6) | join_rgb(pay, e + 1, 8) | (pay[e + 7] << 50) | (pay[e + 8] << 58)
            hi = (pay[e + 8] >> 6) | (unpad(rd(pay, x, 4)) << 2) | (unpad(rd(pay, x + 4, 4)) << 33)
        elif m == 10:
            lo = 32 | join_rgb(pay, e, 8) | 0x03FC000000000000 | (pay[e + 6] << 58)
            hi = (pay[e + 6] >> 6) | (unpad(rd(pay, x, 4)) << 2)
        else:
            lo = rd(pay, e, 8)
            hi = rd(pay, x, 8)
        struct.pack_into("<QQ", out, i * 16, lo & M64, hi & M64)
    return bytes(out)


def to_plain_dds(data):
    """Return plain DDS bytes, or None if this split format is unsupported."""
    if data[:4] != b"DDS " or len(data) < 148 or data[84:88] != b"DX10":
        return data
    h, w = struct.unpack_from("<II", data, 12)
    mips = struct.unpack_from("<I", data, 28)[0] or 1
    dxgi = struct.unpack_from("<I", data, 128)[0]
    bpb = 16 if dxgi in (74, 75, 77, 78, 83, 84, 94, 95, 98, 99) else 8 if dxgi in (71, 72, 80, 81) else 0
    if not bpb:
        return data
    n = blocks_in_chain(w, h, mips)
    pay_len = len(data) - 148
    if dxgi in (98, 99):
        # a split payload can by chance have exactly the plain size, so try unsplitting first
        try:
            return data[:148] + unsplit_bc7(data[148:], n)
        except ValueError:
            pass
    if pay_len in (n * bpb, -(-w // 4) * -(-h // 4) * bpb):
        return data
    return None


def main(zip_path, out_dir):
    out_dir = Path(out_dir)
    ok = skipped = failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        # Core keeps textures under Resources/Textures, DLC zips under Textures
        subprocess.run([SEVEN_ZIP, "x", "-y", f"-o{tmp}", zip_path, "Resources/Textures/*", "Textures/*"],
                       check=True, stdout=subprocess.DEVNULL)
        root = Path(tmp) / "Resources" / "Textures"
        if not root.exists():
            root = Path(tmp) / "Textures"
        for f in root.rglob("*.dds*"):
            rel = f.relative_to(root).as_posix()
            # Foo.psd.dds.split -> Foo.png (mod override path uses the bare name)
            name = rel.split(".")[0] + ".png"
            try:
                plain = to_plain_dds(f.read_bytes())
                if plain is None:
                    skipped += 1
                    print("skip (non-BC7 split):", rel)
                    continue
                dst = out_dir / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                Image.open(io.BytesIO(plain)).convert("RGBA").save(dst)
                ok += 1
            except Exception as ex:  # keep going, report at the end
                failed += 1
                print("fail:", rel, ex)
    print(f"ok={ok} skipped={skipped} failed={failed}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
