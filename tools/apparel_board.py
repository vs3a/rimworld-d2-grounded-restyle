"""Review board: every apparel / hair item worn by a male pawn, restyled, south/east/north.
python -I apparel_board.py <textures_root> <out.png> [apparel|hairs]
Items are numbered; the index list is printed so problems can be named by number.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import pawn_preview as pp

H = pp.H


def main(root, out, what="apparel"):
    base = Path("extracted/Core") / H / ("Apparel" if what == "apparel" else "Hairs")
    if what == "apparel":
        items = sorted(d.name for d in base.iterdir() if d.is_dir())
    else:
        items = sorted({p.stem.rsplit("_", 1)[0] for p in base.glob("*_south.png")})
    T = 300
    cols = 3
    per_row = 2  # items per board row
    rows = (len(items) + per_row - 1) // per_row
    board = Image.new("RGBA", (per_row * cols * T, rows * (T + 20)), pp.BG)
    d = ImageDraw.Draw(board)
    for i, it in enumerate(items):
        if what == "apparel":
            p = f"{H}Apparel/{it}/{it}_Male"
            if not (Path(root) / f"{p}_south.png").exists():
                p = f"{H}Apparel/{it}/{it}"  # headgear has no body type
            pp.PAWN.update(apparel=[p], hair=H + "Hairs/Shaved")
        else:
            pp.PAWN.update(apparel=[], hair=f"{H}Hairs/{it}")
        bx, by = (i % per_row) * cols * T, (i // per_row) * (T + 20)
        for c, facing in enumerate(["south", "east", "north"]):
            f = pp.frame(root, facing).crop((pp.PX * 2 // 5, pp.PX // 4, pp.PX * 8 // 5, pp.PX * 29 // 20)).resize((T, T))
            board.alpha_composite(f, (bx + c * T, by))
        d.text((bx + 4, by + T + 3), f"{i}: {it}", fill=(255, 255, 255))
        print(i, it)
    board.save(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
