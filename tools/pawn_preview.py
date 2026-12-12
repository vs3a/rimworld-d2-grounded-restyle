"""Compose a pawn like the game does (body + apparel + head + hair) to check layer fit.

python -I pawn_preview.py <out.png> <root1> [<root2> ...]
Each root is a Textures folder (original extract or mod output); one row per root,
columns = south / east / north. Edit PAWN below to try other combos.
"""
import sys
from pathlib import Path

from PIL import Image

H = "Things/Pawn/Humanlike/"
PAWN = {
    "body": "Male",
    "head": H + "Heads/Male/Male_Average_Normal",
    "hair": H + "Hairs/Afro",
    "apparel": [H + "Apparel/ShirtButton/ShirtButton_Male", H + "Apparel/Parka/Parka_Male"],
}
HEAD_OFFSET = {"Male": (0.04, 0.34), "Female": (0.10, 0.34), "Thin": (0.09, 0.34),
               "Hulk": (0.10, 0.34), "Fat": (0.09, 0.34)}  # BodyTypes.xml
PX = 256  # pixels per 1.5 game units (body/head draw size)
BG = (122, 104, 80, 255)


def load(root, path, facing):
    p = Path(root) / f"{path}_{facing}.png"
    if not p.exists():  # the mod leaves some layers vanilla (heads, stubble): fall back like the game does
        p = Path("extracted/Core") / f"{path}_{facing}.png"
    if not p.exists():
        return None
    return Image.open(p).convert("RGBA").resize((PX, PX), Image.LANCZOS)


def frame(root, facing):
    canvas = Image.new("RGBA", (PX * 2, PX * 2), BG)
    ox, oy = PX // 2, PX // 2 + PX // 6  # body position on the canvas
    hx, hy = HEAD_OFFSET[PAWN["body"]]
    hdx = round(hx / 1.5 * PX) if facing == "east" else 0
    hdy = -round(hy / 1.5 * PX)
    # headgear has no body-type suffix in its path: it sits on the head, over the hair
    worn = [a for a in PAWN["apparel"]
            if any(a.endswith("_" + b) for b in HEAD_OFFSET) or "Pack" in a or "Belt" in a]
    gear = [a for a in PAWN["apparel"] if a not in worn]
    body = [H + f"Bodies/Naked_{PAWN['body']}"] + worn
    head = [PAWN["head"], PAWN["hair"]] + gear
    order = body + head
    for layer in order:
        im = load(root, layer, facing)
        if im is None:
            continue
        dx, dy = (hdx, hdy) if layer in head else (0, 0)
        canvas.alpha_composite(im, (ox + dx, oy + dy))
    return canvas


def main(out, *roots):
    cols = ["south", "east", "north"]
    sheet = Image.new("RGBA", (PX * 2 * len(cols), PX * 2 * len(roots)), BG)
    for r, root in enumerate(roots):
        for c, facing in enumerate(cols):
            sheet.alpha_composite(frame(root, facing), (c * PX * 2, r * PX * 2))
    sheet.save(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
