"""Pack sprites into 1024px sheets for AI restyle, and split restyled sheets back.

pack:  python -I sheets.py pack  <src_root> <subdir> <out_dir> [cols=5] [gray=auto|no] [exclude=dir1,dir2]
qa:    python -I sheets.py qa    <out_dir> <restyled_dir> <report.png>
split: python -I sheets.py split <out_dir> <restyled_dir> <mod_textures_dir> [scale=1] [alpha=source|ai]

pack: sprites under <src_root>/<subdir> are cropped to their alpha bbox, scaled to fit
a cell (keeping aspect), placed on a flat key-color background. Grayscale sprites
(tinted by material in game) go to separate "gray" sheets. manifest.json records
everything needed to reverse it.

split: reads restyled sheets (same file names as packed ones, any resolution with the
same aspect), cuts each cell, resizes back to the original bbox, re-applies the
original alpha so silhouettes stay identical, and writes <mod_textures_dir>/<path>.png.
"""
import json
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

KEY = (255, 0, 255)
GRAY_SAT = 20  # mean HSV saturation below this → stuff-tinted sprite


# colour masks / noise overlays / tattoo stencils / shave masks: game data, not art (kept vanilla)
SKIP_KEYS = ("allegiance", "_mask", "tattoo", "shave")


def is_gray(im):
    hsv = im.convert("RGB").convert("HSV")
    s = [p[1] for p, a in zip(hsv.getdata(), im.getchannel("A").getdata()) if a > 128]
    return bool(s) and sum(s) / len(s) < GRAY_SAT


def pack(src_root, subdir, out_dir, cols=5, gray="auto", exclude="", include="", side=1024):
    """gray=auto: split stuff-tinted grayscale sprites into their own sheets (items,
    buildings). gray=no: everything is 'color' (animals, plants: natural colours)."""
    src_root, out_dir = Path(src_root), Path(out_dir)
    cols = int(cols)
    cell = side // cols
    out_dir.mkdir(parents=True, exist_ok=True)
    pad = cell // 16  # gutter on each side of a cell
    inner = cell - 2 * pad
    groups = {"color": [], "gray": []}
    for f in sorted((src_root / subdir).rglob("*.png")):
        if re.search(r"_(north|south|east|west)?m$", f.stem):  # masks are not restyled
            continue
        if any(k in f.as_posix().lower() for k in SKIP_KEYS):  # game data overlays, kept vanilla
            continue
        if exclude and f.relative_to(src_root / subdir).parts[0] in exclude.split(","):
            continue
        if include and not any(k in f.as_posix() for k in include.split(",")):  # fix sheets
            continue
        im = Image.open(f).convert("RGBA")
        bbox = im.getchannel("A").getbbox()
        if bbox:
            groups["gray" if gray == "auto" and is_gray(im) else "color"].append((f, im, bbox))

    sys.path.insert(0, str(Path(__file__).parent))  # -I drops the script dir
    import labels
    idx = labels.build_index(Path(src_root).resolve().parents[2] / "Data")
    manifest = {"cell": cell, "cols": cols, "key": KEY, "sheets": []}
    per_sheet = cols * cols
    tag = subdir.replace("/", "_").replace("\\", "_").lower()
    for group, items in groups.items():
        for n in range(0, len(items), per_sheet):
            chunk = items[n:n + per_sheet]
            name = f"{tag}_{group}_{n // per_sheet + 1:02d}.png"
            sheet = Image.new("RGBA", (cols * cell, cols * cell), KEY + (255,))
            cells = []
            for i, (f, im, bbox) in enumerate(chunk):
                crop = im.crop(bbox)
                # semi-transparent pixels (hair fades, shadows) would blend into purple on the
                # magenta key and the AI copies that as colour: show their true colour, solid.
                crop.putalpha(crop.getchannel("A").point(lambda v: 255 if v > 16 else 0))
                k = min(inner / crop.width, inner / crop.height)
                w, h = max(1, round(crop.width * k)), max(1, round(crop.height * k))
                x = (i % cols) * cell + pad + (inner - w) // 2
                y = (i // cols) * cell + pad + (inner - h) // 2
                sheet.alpha_composite(crop.resize((w, h), Image.LANCZOS), (x, y))
                cells.append({
                    "path": f.relative_to(src_root).as_posix(),
                    "size": im.size, "bbox": bbox, "rect": [x, y, x + w, y + h],
                    "label": labels.describe(idx, f.relative_to(src_root).as_posix()),
                })
            sheet.convert("RGB").save(out_dir / name)
            # cell list to paste into the prompt
            lines = [f"Row {r + 1}, col {k + 1}: {c['label']}"
                     for i, c in enumerate(cells) for r, k in [divmod(i, cols)]]
            (out_dir / name.replace(".png", ".cells.txt")).write_text("\n".join(lines), encoding="utf-8")
            manifest["sheets"].append({"file": name, "group": group, "cells": cells})
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    for s in manifest["sheets"]:
        print(s["file"], len(s["cells"]))


def despill(im, band):
    """Remove magenta key bleed in a `band`-px strip inside the alpha edge:
    where min(R,B) exceeds G, pull R and B down to G (magenta → neutral dark)."""
    from PIL import ImageChops, ImageFilter
    a = im.getchannel("A")
    inner = a.point(lambda v: 255 if v > 128 else 0)
    for _ in range(band):  # repeated 3x3 erosion: far faster than one big MinFilter
        inner = inner.filter(ImageFilter.MinFilter(3))
    edge = ImageChops.subtract(a.point(lambda v: 255 if v else 0), inner)
    r, g, b = im.convert("RGB").split()
    spill = ImageChops.subtract(ImageChops.darker(r, b), g)  # how magenta a pixel is
    fixed = Image.merge("RGB", (ImageChops.subtract(r, spill), g, ImageChops.subtract(b, spill)))
    out = Image.composite(fixed, im.convert("RGB"), edge)
    out.putalpha(a)
    return out


def outline_holes(im, width):
    """The AI tends to paint over interior holes (neck/face openings); the source alpha cuts
    them out again but leaves a raw edge. Darken a `width`-px ring around each interior hole
    so it gets the same dark outline as the rest of the sprite."""
    from PIL import ImageChops, ImageDraw, ImageFilter
    # Applies to the outer edge too: the source silhouette carries the original thick outline,
    # the AI draws a thinner one inside it, and the gap would show as a pale rim.
    a = im.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    inner = a
    for _ in range(width):
        inner = inner.filter(ImageFilter.MinFilter(3))
    ring = ImageChops.subtract(a, inner)  # opaque pixels within `width` of any transparency
    dark = Image.eval(im.convert("RGB"), lambda v: v * 30 // 100)
    out = Image.composite(dark, im.convert("RGB"), ring)
    out.putalpha(im.getchannel("A"))
    return out


def orig_outline(out, orig):
    """Paint the original's dark outline back on top: dark original pixels near the silhouette
    edge (and its anti-aliased rim) take the original colour. Gives the even, vanilla-thick
    outline instead of the AI's wobbly one; also covers half-magenta fringe at the edge."""
    import numpy as np
    from PIL import ImageChops, ImageFilter
    oa = orig.getchannel("A")
    solid = oa.point(lambda v: 255 if v > 128 else 0)
    inner = solid
    for _ in range(max(2, orig.width // 40)):
        inner = inner.filter(ImageFilter.MinFilter(3))
    band = np.array(ImageChops.subtract(oa.point(lambda v: 255 if v else 0), inner)) > 0
    o = np.array(orig.convert("RGB")).astype(int)
    lum = (o[..., 0] * 3 + o[..., 1] * 6 + o[..., 2]) // 10
    a = np.array(oa)
    m = band & ((lum < 70) | (a < 200))
    res = np.array(out.convert("RGBA"))
    res[m, :3] = o[m]
    return Image.fromarray(res, "RGBA")


def pinkish(rgb):
    """Key-tinted pixels: both red and blue clearly above green (magenta/pink/purple family)."""
    import numpy as np
    r, g, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
    return (r - g > 25) & (b - g > 25)


def has_pink(orig):
    """Does the original sprite genuinely use pink/purple (agarilux glow, psychic items)?"""
    import numpy as np
    a = np.array(orig.convert("RGBA"))
    vis = a[..., 3] > 128
    return vis.sum() > 0 and (pinkish(a[..., :3]) & vis).sum() > 0.02 * vis.sum()


def depurple(im):
    """Mild mauve cast left by the key (crater rims, dusty edges): clamp blue down to green where a
    pixel leans purple, turning mauve into the neighbouring brown. Only call for sprites whose
    original has no pink of its own."""
    import numpy as np
    a = np.array(im.convert("RGBA")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = (b > g + 4) & (r > g + 8)
    a[..., 2] = np.where(m, g, b)  # blue down to green on mauve pixels
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def bleed_edges(im, solid=230, radius=3, clean_pink=False):
    """Colour decontamination: semi-transparent pixels get the colour of nearby solid pixels
    (normalised blur), never the key-tinted colour the AI left there. Alpha is unchanged.
    Without this the magenta fringe shows as a purple glow once the game blends with the ground."""
    import numpy as np
    from PIL import ImageFilter
    a = np.array(im.getchannel("A"))
    if not (a > 0).any():
        return im
    rgb = np.array(im.convert("RGB")).astype(float)
    bad = pinkish(rgb) if clean_pink else np.zeros(a.shape, bool)  # AI-painted key tint: refill too
    m = ((a >= solid) & ~bad).astype(float)
    if not m.any():
        return im
    out = rgb.copy()
    need = (a < solid) | bad
    for r in (radius, radius * 3, radius * 9):  # widen until every soft pixel has a solid neighbour
        mi = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))
        w = np.array(mi).astype(float) / 255
        acc = np.zeros_like(rgb)
        for ch in range(3):
            ci = Image.fromarray(np.clip(rgb[..., ch] * m, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))
            acc[..., ch] = np.array(ci).astype(float)
        ok = need & (w > 0.02)
        out[ok] = acc[ok] / w[ok][:, None]
        need = need & ~ok
        if not need.any():
            break
    res = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    res.putalpha(im.getchannel("A"))
    return res


def match_brightness(out, orig):
    """Tinted sprites (hair, apparel, stuff-coloured furniture) are multiplied by a colour in game,
    so their brightness *is* the final shade. The AI drifts (same afro light from the front, near
    black from the side): scale each sprite so its mean brightness equals the original's."""
    from PIL import ImageStat
    mask = out.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    omask = orig.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    if not mask.getbbox() or not omask.getbbox():
        return out
    cs, os_ = ImageStat.Stat(out.convert("L"), mask), ImageStat.Stat(orig.convert("L"), omask)
    mu, sd = cs.mean[0], max(cs.stddev[0], 1)
    mu_o = os_.mean[0]
    # target contrast: the original's, but leave room for some painted texture
    sd_o = min(max(os_.stddev[0], 28), sd)
    k = sd_o / sd
    rgb = out.convert("RGB").point(lambda v: max(0, min(255, round((v - mu) * k + mu_o))))
    rgb.putalpha(out.getchannel("A"))
    return rgb


def _ray_boundary(mask, cx, cy, angles):
    """Farthest mask pixel from (cx, cy) along each angle (outer silhouette, polar sampling)."""
    import numpy as np
    h, w = mask.shape
    rmax = float(np.hypot(w, h))
    steps = np.arange(0, rmax, 0.5)
    pts = []
    for t in angles:
        xs = cx + steps * np.cos(t)
        ys = cy + steps * np.sin(t)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        xi, yi = xs[ok].astype(int), ys[ok].astype(int)
        hit = np.nonzero(mask[yi, xi])[0]
        r = steps[ok][hit[-1]] if len(hit) else 0.0
        pts.append((cx + r * np.cos(t), cy + r * np.sin(t)))
    return np.array(pts)


def _tps(src, dst, reg=1.0):
    """Thin-plate spline mapping src points → dst points; returns f(xy array) → mapped xy."""
    import numpy as np
    n = len(src)

    def U(r2):
        with np.errstate(divide="ignore", invalid="ignore"):
            v = r2 * np.log(r2)
        return np.nan_to_num(v)

    d2 = ((src[:, None, :] - src[None, :, :]) ** 2).sum(-1)
    K = U(d2) + reg * np.eye(n)
    P = np.hstack([np.ones((n, 1)), src])
    A = np.zeros((n + 3, n + 3))
    A[:n, :n], A[:n, n:], A[n:, :n] = K, P, P.T
    b = np.zeros((n + 3, 2))
    b[:n] = dst
    coef = np.linalg.solve(A, b)

    def f(xy):
        out = np.zeros_like(xy, dtype=float)
        for i in range(0, len(xy), 65536):  # chunked: memory
            q = xy[i:i + 65536]
            r2 = ((q[:, None, :] - src[None, :, :]) ** 2).sum(-1)
            out[i:i + 65536] = U(r2) @ coef[:n] + coef[n] + q @ coef[n + 1:]
        return out
    return f


def _sample(arr, xy):
    """Bilinear sample arr (H, W, C) at float coords xy (N, 2)."""
    import numpy as np
    h, w = arr.shape[:2]
    x = np.clip(xy[:, 0], 0, w - 1.001)
    y = np.clip(xy[:, 1], 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    a, b = arr[y0, x0], arr[y0, x0 + 1]
    c, d = arr[y0 + 1, x0], arr[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def warp_cell(sheet, c, cell, gut, orig, scale, gray, n_rays=72):
    """Puppet-warp: bend the AI drawing so its silhouette lands exactly on the original's, then
    cut with the original alpha. The AI outline ends up on the original outline, so no pale rim
    and no lost outline; interior holes are re-opened with a dark rim.
    Returns None if the AI cell is empty."""
    import numpy as np
    rx0, ry0, rx1, ry1 = c["rect"]
    cx0, cy0 = (rx0 // cell) * cell, (ry0 // cell) * cell
    region = sheet.crop((max(rx0 - gut, cx0), max(ry0 - gut, cy0),
                         min(rx1 + gut, cx0 + cell), min(ry1 + gut, cy0 + cell)))
    ka = key_alpha(region)
    bb = ka.point(lambda v: 255 if v > 128 else 0).getbbox()
    src_a_img = orig.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    tb = src_a_img.getbbox()
    if not bb or not tb:
        return None
    W, H = orig.size
    # 1) rough fit: AI bbox stretched onto the original bbox, in texture coordinates
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    art = Image.new("RGB", (W, H), (255, 0, 255))
    art.paste(region.crop(bb).resize((tw, th), Image.LANCZOS), tb[:2])
    a_ai = Image.new("L", (W, H), 0)
    a_ai.paste(ka.crop(bb).resize((tw, th), Image.LANCZOS), tb[:2])
    src_m = np.array(src_a_img) > 0
    ai_m = np.array(a_ai) > 128
    if ai_m.sum() < 10:
        return None
    # 2) matching boundary points on rays from each shape's centroid
    ys, xs = np.nonzero(src_m)
    scx, scy = xs.mean(), ys.mean()
    ys, xs = np.nonzero(ai_m)
    acx, acy = xs.mean(), ys.mean()
    ang = np.linspace(0, 2 * np.pi, n_rays, endpoint=False)
    ps = _ray_boundary(src_m, scx, scy, ang)
    pa = _ray_boundary(ai_m, acx, acy, ang)
    ctrl_s = np.vstack([ps, [[scx, scy]], (ps + [scx, scy]) / 2])  # rim, centre and a mid ring
    ctrl_a = np.vstack([pa, [[acx, acy]], (pa + [acx, acy]) / 2])
    f = _tps(ctrl_s, ctrl_a, reg=0.5 * scale)
    # 3) inverse map every opaque output pixel into the AI image and sample
    oy, ox = np.nonzero(src_m | (np.array(orig.getchannel("A")) > 0))
    q = np.stack([ox, oy], 1).astype(float)
    uv = f(q)
    rgb = np.array(art, dtype=float)
    out = np.zeros((H, W, 4), dtype=np.uint8)
    out[oy, ox, :3] = np.clip(_sample(rgb, uv), 0, 255).astype(np.uint8)
    # parts the AI left as background (magenta) but the original has: show the original there
    ai_alpha = _sample(np.array(a_ai, dtype=float)[..., None], uv)[:, 0]
    gap = ai_alpha < 128
    if gap.any():
        o_rgb = np.array(orig.convert("RGB"))
        out[oy[gap], ox[gap], :3] = o_rgb[oy[gap], ox[gap]]
    # anti-aliased fringe between AI paint and AI gaps is half magenta: if the original pixel is
    # not magenta itself, take the original there too
    o_rgb = np.array(orig.convert("RGB")).astype(int)
    c_ = out[..., :3].astype(int)
    mag = pinkish(c_)  # strong key and the softer pink the AI copied from blended edges
    omag = pinkish(o_rgb)
    # pink shift relative to the original (brown turned rosy): blue rose against green
    shift = ((c_[..., 2] - c_[..., 1]) - (o_rgb[..., 2] - o_rgb[..., 1]) > 18) & \
            ((c_[..., 0] - c_[..., 1]) > 10)
    fix = (mag & ~omag) | (shift & ~omag)
    out[fix, :3] = o_rgb[fix]
    oa = np.array(orig.getchannel("A"))
    soft = (oa > 0) & (oa < 230)  # original soft parts (shadows, crater halos, glows): original colour
    out[soft, :3] = o_rgb[soft]
    out[..., 3] = oa
    res = Image.fromarray(out, "RGBA")
    if gray:
        sat = orig.convert("RGB").convert("HSV").getchannel("S").point(lambda v: 255 if v > 60 else 0)
        g = ImageOps.grayscale(res.convert("RGB")).convert("RGB")
        rgb2 = Image.composite(res.convert("RGB"), g, sat)
        rgb2.putalpha(res.getchannel("A"))
        res = match_brightness(rgb2, orig)
    # dark rim only around re-opened interior holes; the outer outline is the AI's own (warped in place)
    holes = interior_holes(src_a_img)
    if holes.getbbox():
        from PIL import ImageChops, ImageFilter
        ring = holes
        for _ in range(scale):
            ring = ring.filter(ImageFilter.MaxFilter(3))
        ring = ImageChops.multiply(ring, src_a_img)
        dark = Image.eval(res.convert("RGB"), lambda v: v * 30 // 100)
        rgb3 = Image.composite(dark, res.convert("RGB"), ring)
        rgb3.putalpha(res.getchannel("A"))
        res = rgb3
    return orig_outline(res, orig)  # even vanilla outline over the AI's wobbly one


def interior_holes(mask):
    """Transparent pixels of a binary mask not reachable from the border (neck/face openings)."""
    from PIL import ImageDraw
    pad = Image.new("L", (mask.width + 2, mask.height + 2), 0)
    pad.paste(mask, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    return pad.crop((1, 1, mask.width + 1, mask.height + 1)).point(lambda v: 255 if v == 0 else 0)


def fit_cell(sheet, c, cell, gut, orig, scale, gray):
    """'Puppet-fit' for layered sprites: take the AI drawing with its own silhouette and outline,
    stretch its bounding box onto the original's bounding box, keep it inside a slightly grown
    original silhouette, and re-open the original's interior holes (with a dark rim).
    Returns None when the AI cell is empty (caller falls back to source mode)."""
    from PIL import ImageChops, ImageFilter
    rx0, ry0, rx1, ry1 = c["rect"]
    cx, cy = (rx0 // cell) * cell, (ry0 // cell) * cell
    region = sheet.crop((max(rx0 - gut, cx), max(ry0 - gut, cy),
                         min(rx1 + gut, cx + cell), min(ry1 + gut, cy + cell)))
    ka = key_alpha(region)
    bb = ka.point(lambda v: 255 if v > 128 else 0).getbbox()
    src_a = orig.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    tb = src_a.getbbox()
    if not bb or not tb:
        return None
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    art = region.crop(bb).resize((tw, th), Image.LANCZOS)
    a_art = ka.crop(bb).resize((tw, th), Image.LANCZOS)
    if gray:  # keep tintable: gray except where the original had colour accents
        sat = orig.crop(tb).convert("RGB").convert("HSV").getchannel("S")
        accent = sat.point(lambda v: 255 if v > 60 else 0)
        art = Image.composite(art, ImageOps.grayscale(art).convert("RGB"), accent)
    out = Image.new("RGBA", orig.size, (0, 0, 0, 0))
    out.paste(art, tb[:2])
    a = Image.new("L", orig.size, 0)
    a.paste(a_art, tb[:2])
    allow = src_a
    for _ in range(1 + scale):  # small tolerance outside the original silhouette
        allow = allow.filter(ImageFilter.MaxFilter(3))
    holes = interior_holes(src_a)
    a = ImageChops.subtract(ImageChops.multiply(a, allow), holes)
    out.putalpha(a)
    if holes.getbbox():  # dark rim where the hole was re-opened
        ring = holes
        for _ in range(1 + scale):
            ring = ring.filter(ImageFilter.MaxFilter(3))
        ring = ImageChops.multiply(ring, a.point(lambda v: 255 if v > 128 else 0))
        dark = Image.eval(out.convert("RGB"), lambda v: v * 30 // 100)
        rgb = Image.composite(dark, out.convert("RGB"), ring)
        rgb.putalpha(a)
        out = rgb
    return out


def key_alpha(rgb):
    """Alpha from the magenta key: pure magenta → 0, clearly non-magenta → 255."""
    from PIL import ImageChops
    r, g, b = rgb.split()
    m = ImageChops.subtract(ImageChops.darker(r, b), g)
    return m.point(lambda v: 255 if v < 120 else 0 if v > 200 else (200 - v) * 255 // 80)


def split(out_dir, restyled_dir, mod_dir, scale=1, alpha="source"):
    """alpha=source: original silhouette (needed for layered sprites: pawns, apparel, animals).
    alpha=ai: silhouette keyed from the AI drawing (single-layer things: items, plants).
    alpha=fit: AI silhouette stretched onto the original box, holes re-opened (layered sprites)."""
    import numpy as np
    out_dir, restyled_dir, mod_dir = Path(out_dir), Path(restyled_dir), Path(mod_dir)
    m = json.loads((out_dir / "manifest.json").read_text())
    src_root = Path(m["src_root"])
    scale = int(scale)  # 2 → HD textures at 2x original resolution
    side = m["cols"] * m["cell"]
    gut = m["cell"] // 16  # AI may draw into the gutter: include it in ai mode
    done = 0
    for s in m["sheets"]:
        p = restyled_dir / s["file"]
        if not p.exists():
            print("missing:", p)
            continue
        sheet = Image.open(p).convert("RGB")
        if sheet.size != (side, side):  # AI output may be 2k/4k or slightly off
            sheet = sheet.resize((side, side), Image.LANCZOS)
        for c in s["cells"]:
            low = c["path"].lower()
            # warp only for worn layers; hair/beards have shapes the ray warp bends badly
            mode = "ai" if alpha == "warp" and ("/hairs/" in low or "/beards/" in low) else alpha
            if (("fix4" in str(out_dir) or "fix5" in str(out_dir)) and "/hairs/" in low) or "/stephen_" in low:
                mode = "source"  # reruns of hair the AI reshaped: cut to the original silhouette
            if alpha == "ai" and "/animal/" in low and "pack" in low.rsplit("/", 1)[-1]:
                mode = "source"  # pack overlay: AI draws the whole animal under the bags, keep only the bags
            # tiling atlases / translucent ghosts / heads (user choice 2026-11-22) keep the original
            if "atlas" in low or "blueprint" in low or "/heads/" in low:
                continue
            # colour masks / noise overlays / tattoo stencils / shave masks: game data, not art (keep vanilla)
            if any(k in low for k in SKIP_KEYS):
                continue
            orig = Image.open(src_root / c["path"]).convert("RGBA")
            if not (mode == "source" and "/filth/" in low):  # source keeps orig alpha, so soft filth is safe
                # mostly-translucent overlays (stubble, glass, glows): keep the original
                h = orig.getchannel("A").histogram()
                if sum(h[1:]) and sum(h[17:230]) / sum(h[1:]) > 0.6:
                    continue
            if scale != 1:
                orig = orig.resize((orig.width * scale, orig.height * scale), Image.LANCZOS)
            x0, y0, x1, y1 = (v * scale for v in c["bbox"])
            rx0, ry0, rx1, ry1 = c["rect"]
            if mode == "ai":  # widen both boxes by the gutter, same proportion
                k = (x1 - x0) / (rx1 - rx0)
                cx, cy = (rx0 // m["cell"]) * m["cell"], (ry0 // m["cell"]) * m["cell"]
                e = (max(rx0 - gut, cx) , max(ry0 - gut, cy),
                     min(rx1 + gut, cx + m["cell"]), min(ry1 + gut, cy + m["cell"]))
                x0, y0 = x0 - round((rx0 - e[0]) * k), y0 - round((ry0 - e[1]) * k)
                x1, y1 = x1 + round((e[2] - rx1) * k), y1 + round((e[3] - ry1) * k)
                rx0, ry0, rx1, ry1 = e
            if mode in ("fit", "warp"):
                fn = warp_cell if mode == "warp" else fit_cell
                out = fn(sheet, c, m["cell"], gut, orig, scale, s["group"] == "gray")
                if out is not None:
                    out = despill(out, 2 + scale)
                    if not has_pink(orig):
                        out = depurple(out)
                    dst = mod_dir / c["path"]
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    out.save(dst)
                    done += 1
                    continue
            part = sheet.crop((rx0, ry0, rx1, ry1)).resize((x1 - x0, y1 - y0), Image.LANCZOS)
            keyed = key_alpha(part) if mode == "ai" else None  # before graying kills the magenta
            if s["group"] == "gray":
                # keep tintable by material color: gray where the original was gray,
                # restyled colour only where the original had colour accents
                sat = orig.crop((x0, y0, x1, y1)).convert("RGB").convert("HSV").getchannel("S")
                accent = sat.point(lambda v: 255 if v > 60 else 0)
                part = Image.composite(part, ImageOps.grayscale(part).convert("RGB"), accent)
            out = Image.new("RGBA", orig.size, (0, 0, 0, 0))
            out.paste(part, (x0, y0))  # paste clips anything outside the canvas
            if mode == "ai":
                a = Image.new("L", orig.size, 0)
                a.paste(keyed, (x0, y0))
                out.putalpha(a)
            else:
                out.putalpha(orig.getchannel("A"))
                if s["group"] == "gray":  # before the outline, or it gets lifted too
                    out = match_brightness(out, orig)
                o_rgb, c_ = np.array(orig.convert("RGB")), np.array(out)
                gap = pinkish(c_[..., :3].astype(int)) & ~pinkish(o_rgb.astype(int))  # AI left key
                c_[gap, :3] = o_rgb[gap]
                out = orig_outline(Image.fromarray(c_, "RGBA"), orig)
            # bleed width grows with the upscale factor sheet→texture
            out = despill(out, 3 + round(4 * max(out.width / (c["rect"][2] - c["rect"][0]), 1)))
            if mode == "ai":  # kill the purple fringe of keyed edges (and AI-painted pink, unless real)
                real_pink = has_pink(orig)
                out = bleed_edges(out, clean_pink=not real_pink)
                if not real_pink:
                    out = depurple(out)
                if s["group"] == "gray":
                    out = match_brightness(out, orig)
            dst = mod_dir / c["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            out.save(dst)
            done += 1
    print("written:", done)


def qa(out_dir, restyled_dir, report_png):
    """Per cell: IoU between AI object mask (non-key pixels) and original alpha.
    Low IoU = AI moved/reshaped the object. Writes a labelled original|restyled board."""
    from PIL import ImageDraw
    out_dir, restyled_dir = Path(out_dir), Path(restyled_dir)
    m = json.loads((out_dir / "manifest.json").read_text())
    src_root, side = Path(m["src_root"]), m["cols"] * m["cell"]
    rows = []
    for s in m["sheets"]:
        p = restyled_dir / s["file"]
        if not p.exists():
            continue
        sheet = Image.open(p).convert("RGB").resize((side, side), Image.LANCZOS)
        for c in s["cells"]:
            x0, y0, x1, y1 = c["rect"]
            part = sheet.crop(c["rect"])
            # AI mask: pixels clearly away from magenta
            ai = part.point(lambda v: v).convert("RGB")
            ai_mask = Image.eval(ImageOps.grayscale(Image.merge("RGB", (
                ai.getchannel("G"), Image.eval(ai.getchannel("R"), lambda v: 255 - v),
                Image.eval(ai.getchannel("B"), lambda v: 255 - v)))), lambda v: 255 if v > 60 else 0)
            orig = Image.open(src_root / c["path"]).convert("RGBA").crop(c["bbox"])
            om = orig.getchannel("A").resize(part.size).point(lambda v: 255 if v > 128 else 0)
            a, b = list(ai_mask.getdata()), list(om.getdata())
            inter = sum(1 for u, v in zip(a, b) if u and v)
            union = sum(1 for u, v in zip(a, b) if u or v) or 1
            rows.append((inter / union, s["file"], c, orig, part))
    rows.sort(key=lambda r: r[0])
    tile, lab = 160, 28
    board = Image.new("RGB", (4 * (2 * tile + 10), ((len(rows) + 3) // 4) * (tile + lab)), (40, 40, 40))
    d = ImageDraw.Draw(board)
    for i, (iou, f, c, orig, part) in enumerate(rows):
        bx, by = (i % 4) * (2 * tile + 10), (i // 4) * (tile + lab)
        o = Image.new("RGBA", orig.size, (70, 70, 70, 255))
        o.alpha_composite(orig)
        board.paste(o.convert("RGB").resize((tile, tile)), (bx, by))
        board.paste(part.resize((tile, tile)), (bx + tile, by))
        d.text((bx + 2, by + tile + 2), f"{iou:.2f} {Path(c['path']).stem}"[:44],
               fill=(255, 80, 80) if iou < 0.8 else (220, 220, 220))
        print(f"{iou:.2f}  {f}  {c['path']}")
    board.save(report_png)


def check(out_dir, restyled_dir):
    """Flag problems a human would see:
    views: same object in several facings drawn inconsistently (colour spread between views
           in the AI result much larger than in the original);
    holes: transparent holes inside the original sprite (face/neck openings) painted over."""
    from PIL import ImageDraw, ImageStat
    out_dir, restyled_dir = Path(out_dir), Path(restyled_dir)
    m = json.loads((out_dir / "manifest.json").read_text())
    src_root, side = Path(m["src_root"]), m["cols"] * m["cell"]
    view_re = re.compile(r"_(north|south|east|west)$")
    report = {}
    for s in m["sheets"]:
        p = restyled_dir / s["file"]
        if not p.exists():
            continue
        sheet = Image.open(p).convert("RGB").resize((side, side), Image.LANCZOS)
        groups, holes = {}, []
        for c in s["cells"]:
            part = sheet.crop(c["rect"])
            orig = Image.open(src_root / c["path"]).convert("RGBA").crop(c["bbox"]).resize(part.size)
            a = orig.getchannel("A").point(lambda v: 255 if v > 128 else 0)
            if not a.getbbox():  # faint sprite (shadow/glow only): nothing to compare
                continue
            mean_ai = ImageStat.Stat(part, a).mean
            mean_or = ImageStat.Stat(orig.convert("RGB"), a).mean
            key = view_re.sub("", c["path"].rsplit(".", 1)[0])
            if key != c["path"].rsplit(".", 1)[0]:
                groups.setdefault(key, []).append((mean_ai, mean_or))
            # holes = transparent pixels not reachable from the border
            mask = a.copy()
            pad = Image.new("L", (mask.width + 2, mask.height + 2), 0)
            pad.paste(mask, (1, 1))
            ImageDraw.floodfill(pad, (0, 0), 128)
            hole = pad.crop((1, 1, mask.width + 1, mask.height + 1)).point(lambda v: 255 if v == 0 else 0)
            n_hole = sum(1 for v in hole.getdata() if v)
            if n_hole > 0.01 * mask.width * mask.height:
                filled = Image.composite(key_alpha(part).point(lambda v: 255 if v > 128 else 0),
                                         Image.new("L", part.size, 0), hole)
                frac = sum(1 for v in filled.getdata() if v) / n_hole
                if frac > 0.4:
                    holes.append((round(frac, 2), Path(c["path"]).stem))
        bad_views = []
        for key, vs in groups.items():
            if len(vs) < 2:
                continue
            def spread(i):
                return max(sum(abs(x - y) for x, y in zip(u[i], w[i])) for u in vs for w in vs)
            extra = spread(0) - spread(1)
            if extra > 60:  # summed RGB difference between views grew by > 60
                bad_views.append((round(extra), Path(key).name))
        if bad_views or holes:
            report[s["file"]] = {"views": sorted(bad_views, reverse=True), "holes": sorted(holes, reverse=True)}
    for f, r in report.items():
        print(f, "| views:", r["views"][:6], "| holes:", r["holes"][:6])
    print(f"sheets flagged: {len(report)}")
    return report


def restack(src_root, mod_dir, subdir="Things/Item/Meal", max_angle=4):
    """Meal stacks (_b = 2 trays, _c = 3 trays) rebuilt from the restyled single tray (_a),
    because the AI draws stacks inconsistently. Layout copied from the original:
    top tray at the original top, each lower tray shifted down by an equal step."""
    src_root, mod_dir = Path(src_root), Path(mod_dir)

    def bbox(im):
        return im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()

    done = 0
    for fa in sorted((mod_dir / subdir).rglob("*_a.png")):
        rel = fa.relative_to(mod_dir)
        oa = Image.open(src_root / rel).convert("RGBA")
        tray = Image.open(fa).convert("RGBA")
        k = tray.width / oa.width  # 1 or HD scale
        ax0, ay0, ax1, ay1 = (round(v * k) for v in bbox(oa))
        top = tray.crop((ax0, ay0, ax1, ay1))
        for n, v in ((2, "b"), (3, "c")):
            ov_path = src_root / rel.with_name(rel.name[:-6] + f"_{v}.png")
            if not ov_path.exists():
                continue
            vx0, vy0, vx1, vy1 = (round(t * k) for t in bbox(Image.open(ov_path).convert("RGBA")))
            step = ((vy1 - vy0) - top.height) / (n - 1)
            x = (vx0 + vx1 - top.width) // 2
            out = Image.new("RGBA", tray.size, (0, 0, 0, 0))
            rng = random.Random(str(rel.with_name(rel.name[:-6] + v)))  # same result every run
            for i in reversed(range(n)):  # bottom tray first
                # small random turn per tray (top one less) so the stack looks hand-placed
                layer = top.rotate(rng.uniform(-max_angle, max_angle) * (0.5 if i == 0 else 1),
                                   resample=Image.BICUBIC, expand=True)
                cx, cy = x + top.width / 2, vy0 + round(i * step) + top.height / 2
                out.alpha_composite(layer, (round(cx - layer.width / 2), round(cy - layer.height / 2)))
            out.save(mod_dir / ov_path.relative_to(src_root))
            done += 1
    print("restacked:", done)


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "restack":
        restack(*a)
        sys.exit()
    if cmd == "pack":
        pack(*a)
        mf = Path(a[2]) / "manifest.json"
        d = json.loads(mf.read_text())
        d["src_root"] = str(Path(a[0]).resolve())
        mf.write_text(json.dumps(d, indent=1))
    elif cmd == "split":
        split(*a)
    elif cmd == "qa":
        qa(*a)
    elif cmd == "check":
        check(*a)
