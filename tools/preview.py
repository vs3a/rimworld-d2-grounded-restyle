"""Before/after preview boards for the README: python -I tools/preview.py → docs/preview_<part>.png"""
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod_D2_combined" / "D2GroundedRestyle" / "Parts"
EXT = ROOT / "extracted"
T, COLS, ROWS = 160, 4, 3  # tile size, pairs per row, rows
BG, CELL = (34, 34, 38), (72, 66, 58)


def orig_of(rel):
    return next((p for p in EXT.glob(f"*/{rel}") if p.is_file()), None)


def colourful(im):
    """Skip grayscale 'tinted' textures (game colours them at runtime) and tiny/empty ones."""
    a = im.getchannel("A")
    if a.getbbox() is None or sum(a.histogram()[200:]) < 400:
        return False
    s = ImageStat.Stat(im.convert("HSV"), mask=a.point(lambda v: 255 if v > 200 else 0))
    return s.mean[1] > 45


TINT = {"HairBeards": (120, 78, 45), "Bodies": (225, 180, 150), "Mechanoids": (220, 220, 215)}  # grayscale parts: colour like the game does


def tile(path, scale=1, tint=None):
    im = Image.open(path).convert("RGBA")
    if scale != 1:  # vanilla is 1x, mod 2x: compare at the same size
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    if tint:
        im = ImageChops.multiply(im, Image.new("RGBA", im.size, tint + (255,)))
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox())
    im.thumbnail((T - 12, T - 12), Image.LANCZOS)
    t = Image.new("RGBA", (T, T), CELL + (255,))
    t.alpha_composite(im, ((T - im.width) // 2, (T - im.height) // 2))
    return t


def board(part, rng):
    files = sorted((MOD / part / "Textures").rglob("*.png"))
    rng.shuffle(files)
    picks, seen = [], set()
    for f in files:
        rel = f.relative_to(MOD / part / "Textures").as_posix()
        key = f.stem.rsplit("_", 1)[0] if part in ("HairBeards", "Mechanoids") else f.parent.name  # one per object
        if key in seen or "_north" in rel or "_east" in rel:
            continue
        o = orig_of(rel)
        if o and (part in TINT or colourful(Image.open(f).convert("RGBA"))) and "/Wounds/" not in rel:
            picks.append((o, f)); seen.add(key)
        if len(picks) == COLS * ROWS:
            break
    if not picks:
        return None
    gap, head = 14, 34
    W = COLS * (2 * T + gap) + gap
    H = head + ROWS * (T + 22) + gap
    cv = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(cv)
    d.text((gap, 10), f"{part}  -  left: vanilla   right: D2 Grounded Restyle", fill=(230, 220, 200))
    for i, (o, f) in enumerate(picks):
        x = gap + (i % COLS) * (2 * T + gap)
        y = head + (i // COLS) * (T + 22)
        k, tn = Image.open(f).width / Image.open(o).width, TINT.get(part)
        cv.paste(tile(o, k, tn).convert("RGB"), (x, y))
        cv.paste(tile(f, 1, tn).convert("RGB"), (x + T, y))
        d.text((x + 2, y + T + 4), f.stem[:38], fill=(170, 165, 150))
    out = ROOT / "docs" / f"preview_{part.lower()}.png"
    cv.save(out, optimize=True)
    return out


if __name__ == "__main__":
    rng = random.Random(7)
    for p in sorted(d.name for d in MOD.iterdir() if d.is_dir()):
        print(p, board(p, rng))
