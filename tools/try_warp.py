"""Re-process only the sprites whose path contains one of the given keys with a split mode.
python -I try_warp.py <group> <restyled_dir> <mod_textures> <mode> <scale> key1 [key2 ...]
"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import sheets as S


def main(group, restyled, mod, mode, scale, *keys):
    scale = int(scale)
    m = json.loads(Path(f"sheets/{group}/manifest.json").read_text())
    side = m["cols"] * m["cell"]
    gut = m["cell"] // 16
    n = 0
    for s in m["sheets"]:
        cells = [c for c in s["cells"] if any(k in c["path"] for k in keys)]
        if not cells:
            continue
        sheet = Image.open(Path(restyled) / s["file"]).convert("RGB").resize((side, side), Image.LANCZOS)
        for c in cells:
            orig = Image.open(Path(m["src_root"]) / c["path"]).convert("RGBA")
            orig = orig.resize((orig.width * scale, orig.height * scale), Image.LANCZOS)
            fn = S.warp_cell if mode == "warp" else S.fit_cell
            out = fn(sheet, c, m["cell"], gut, orig, scale, s["group"] == "gray")
            if out is None:
                continue
            dst = Path(mod) / c["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            out.save(dst)
            n += 1
    print("written", n)


if __name__ == "__main__":
    main(*sys.argv[1:])
