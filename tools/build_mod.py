"""Build the test mod from the restyled sheets.

python -I build_mod.py [--copy]
  → Claude/mod_D2/{About/About.xml, About/Preview.png, Textures/...}
  --copy also mirrors it into <RimWorld>/Mods/D2GroundedRestyle for in-game testing.
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import sheets as S

ROOT = Path(__file__).resolve().parents[1]          # Claude/
GAME = ROOT.parent                                   # RimWorld/
MOD = ROOT / "mod_D2"
TEX = MOD / "Textures"
SCALE = 2
# group → split mode. Single-layer sprites keep the AI silhouette undistorted ("ai"; animal packs are cut to the original, see sheets.split);
# apparel/hair/bodies are warped onto the original silhouette so they sit on the pawn.
# Order matters: fix sheets come after the group they patch. Missing restyled sheets are skipped.
GROUPS = [("item", "ai"), ("fix_item", "ai"), ("plant", "ai"), ("fix_plant", "ai"),
          ("animal", "ai"), ("building", "ai"), ("fix_building", "ai"), ("mechanoid", "ai"),
          ("humanlike", "warp"), ("fix_humanlike", "warp")]
# DLC groups (prompts/dlc_groups.txt: "<group> <kind> <n>"), then their fix3 rerun sheets, which override
for _line in (ROOT / "prompts" / "dlc_groups.txt").read_text().split(chr(10)):
    if _line.strip():
        _g, _kind = _line.split()[:2]
        GROUPS.append((_g, "warp" if _kind == "humanlike" else "ai"))
GROUPS += [("fix3_" + g, m) for g, m in list(GROUPS) if (ROOT / "sheets" / ("fix3_" + g)).exists()]
GROUPS += [(d.name, "warp" if d.name.endswith("humanlike") else "source" if d.name.endswith(("wounds", "filth")) else "ai")
           for d in sorted((ROOT / "sheets").glob("fix[456]_*"))]  # wounds/filth are overlays: keep exact shape
KEEP_VANILLA =["Things/Pawn/Animal/Cobra/Cobra_east.png"]  # user: AI version cut wrong, keep original
# QA rejects (shape IoU < 0.6 after visual review): prompts/keep_vanilla.txt
KEEP_VANILLA += [l for l in (ROOT / "prompts" / "keep_vanilla.txt").read_text().split(chr(10)) if l.strip()]

ABOUT = """<?xml version="1.0" encoding="utf-8"?>
<ModMetaData>
  <name>D2 Grounded Restyle (test)</name>
  <author>D2 Restyle</author>
  <packageId>D2Restyle.GroundedRealism</packageId>
  <supportedVersions>
    <li>1.7</li>
  </supportedVersions>
  <description>Repainted vanilla sprites in a grounded, semi-realistic painted style (2x resolution): items, plants, animals, buildings, mechanoids, apparel and hair. Heads, blueprints and wall/fence atlases stay vanilla. Texture-only, safe to add or remove mid-save.</description>
</ModMetaData>
"""


# One small mod per category so players can switch groups on/off in the mod list
# (texture-only mods cannot read settings without C#; a Workshop collection bundles them).
PARTS = [
    ("Items", ["Things/Item/"]),
    ("Plants", ["Things/Plant/"]),
    ("Animals", ["Things/Pawn/Animal/"]),
    ("Mechanoids", ["Things/Pawn/Mechanoid/"]),
    ("Buildings", ["Things/Building/"]),
    ("Apparel", ["Things/Pawn/Humanlike/Apparel/", "Things/Pawn/Humanlike/ApparelStyles/"]),
    ("Hair & Beards", ["Things/Pawn/Humanlike/Hairs/", "Things/Pawn/Humanlike/Beards/", "Things/Pawn/Ghoul/Hairs/"]),
    ("Bodies", ["Things/Pawn/Humanlike/Bodies/", "Things/Pawn/Humanlike/HeadAttachments/",
                "Things/Pawn/Humanlike/BodyAttachments/", "Things/Pawn/Ghoul/", "Things/Pawn/Wounds/"]),
]


def build_parts(copy=False):
    out = ROOT / "mod_D2_parts"
    if out.exists():
        shutil.rmtree(out)
    files = [f.relative_to(TEX).as_posix() for f in TEX.rglob("*.png")]
    used = set()
    for name, prefixes in PARTS:
        sel = [f for f in files if any(f.startswith(p) for p in prefixes)]
        used.update(sel)
        folder = "D2Restyle_" + "".join(ch for ch in name if ch.isalnum())
        d = out / folder
        for f in sel:
            (d / "Textures" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEX / f, d / "Textures" / f)
        (d / "About").mkdir(parents=True, exist_ok=True)
        about = (ABOUT.replace("D2 Grounded Restyle (test)", f"D2 Grounded Restyle - {name}")
                      .replace("D2Restyle.GroundedRealism", f"D2Restyle.{folder.split('_', 1)[1]}")
                      .replace("&", "&amp;"))
        (d / "About" / "About.xml").write_text(about, encoding="utf-8")
        shutil.copy2(MOD / "About" / "Preview.png", d / "About" / "Preview.png")
        print(f"{folder}: {len(sel)} textures")
        if copy:
            dst = GAME / "Mods" / folder
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(d, dst)
    left = sorted(set(files) - used)
    print("not in any part:", len(left), left[:5])


def build_combined(copy=False):
    """One mod, in-game toggles: textures in Parts/<name>/Textures, chosen by LoadFolders.xml, which the
    small C# settings mod (mod_src/D2Restyle.cs -> Assemblies/D2Restyle.dll) rewrites from Mod Settings."""
    out = ROOT / "mod_D2_combined" / "D2GroundedRestyle"
    if out.parent.exists():
        shutil.rmtree(out.parent)
    files = [f.relative_to(TEX).as_posix() for f in TEX.rglob("*.png")]
    used = set()
    names = []
    for name, prefixes in PARTS:
        folder = "".join(ch for ch in name if ch.isalnum())
        names.append(folder)
        sel = [f for f in files if any(f.startswith(p) for p in prefixes)]
        used.update(sel)
        for f in sel:
            (out / "Parts" / folder / "Textures" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEX / f, out / "Parts" / folder / "Textures" / f)
        print(f"{folder}: {len(sel)} textures")
    for f in sorted(set(files) - used):  # DLC creatures (Things/Pawn/<Entity>) go with animals; rest always on
        base = out / "Parts" / "Animals" / "Textures" if f.startswith("Things/Pawn/") else out / "Textures"
        (base / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TEX / f, base / f)
    (out / "Assemblies").mkdir(parents=True)
    shutil.copy2(ROOT / "mod_src" / "D2Restyle.dll", out / "Assemblies" / "D2Restyle.dll")
    nl = chr(10)
    lf = "".join(f"    <li>Parts/{n}</li>{nl}" for n in names)
    blocks = "".join(f"  <{v}>{nl}    <li>/</li>{nl}{lf}  </{v}>{nl}" for v in ("v1.7", "default"))
    # default: everything on (the DLL rewrites it from settings)
    (out / "LoadFolders.xml").write_text(
        f'<?xml version="1.0" encoding="utf-8"?>{nl}<loadFolders>{nl}{blocks}</loadFolders>{nl}', encoding="utf-8")
    (out / "About").mkdir()
    about = ABOUT.replace("D2 Grounded Restyle (test)", "D2 Grounded Restyle").replace(
        "Texture-only, safe", "Toggle each group (items, plants, animals, mechanoids, buildings, apparel, hair, bodies) "
        "in Options > Mod Settings > D2 Grounded Restyle; changes apply after a restart. Safe")
    (out / "About" / "About.xml").write_text(about, encoding="utf-8")
    shutil.copy2(MOD / "About" / "Preview.png", out / "About" / "Preview.png")
    print("uncategorised:", len(set(files) - used))
    if copy:
        mods = GAME / "Mods"
        for old in list(mods.glob("D2Restyle_*")):  # the per-category test mods are replaced by this one
            if old.name != "D2Restyle_Showcase":
                shutil.rmtree(old)
        dst = mods / "D2GroundedRestyle"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(out, dst)
        print("copied to", dst)


def preview():
    """640x360 collage of restyled sprites for the mod list / Workshop."""
    picks = ["Things/Item/Meal/Fine/Fine_c", "Things/Item/Equipment/WeaponRanged/AssaultRifle",
             "Things/Pawn/Animal/Muffalo/Muffalo_east", "Things/Pawn/Animal/Bison/Bison_east",
             "Things/Plant/Agarilux/AgariluxA", "Things/Item/Resource/Medicine/MedicineHerbal/MedicineHerbal_b",
             "Things/Pawn/Humanlike/Apparel/CowboyHat/CowboyHat_south", "Things/Item/Resource/Silver/Silver_c"]
    im = Image.new("RGBA", (640, 360), (58, 52, 44, 255))
    for i, p in enumerate(picks):
        f = TEX / f"{p}.png"
        if f.exists():
            s = Image.open(f).convert("RGBA")
            s.thumbnail((150, 150), Image.LANCZOS)
            x, y = 15 + (i % 4) * 157, 20 + (i // 4) * 170
            im.alpha_composite(s, (x + (150 - s.width) // 2, y + (150 - s.height) // 2))
    im.convert("RGB").save(MOD / "About" / "Preview.png")


def main(copy=False):
    if TEX.exists():
        shutil.rmtree(TEX)
    for g, mode in GROUPS:
        if not (ROOT / "restyled" / "D2" / g).exists():
            print("== skip (not restyled yet):", g)
            continue
        print("==", g, mode)
        S.split(ROOT / "sheets" / g, ROOT / "restyled" / "D2" / g, TEX, SCALE, mode)
    S.restack(ROOT / "extracted" / "Core", TEX)
    for f in (ROOT / "overrides" / "Textures").rglob("*.png"):  # hand-picked B variants etc.
        shutil.copy2(f, TEX / f.relative_to(ROOT / "overrides" / "Textures"))
    for k in KEEP_VANILLA:
        (TEX / k).unlink(missing_ok=True)
    (MOD / "About").mkdir(parents=True, exist_ok=True)
    (MOD / "About" / "About.xml").write_text(ABOUT, encoding="utf-8")
    preview()
    files = list(TEX.rglob("*.png"))
    print("textures:", len(files), "size MB:", round(sum(f.stat().st_size for f in files) / 2**20, 1))
    if copy:
        dst = GAME / "Mods" / "D2GroundedRestyle"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(MOD, dst)
        print("copied to", dst)


if __name__ == "__main__":
    if "--combined" in sys.argv:  # one mod with in-game toggles
        build_combined("--copy" in sys.argv)
    elif "--parts" in sys.argv:  # split an existing build into per-category mods
        build_parts("--copy" in sys.argv)
    else:
        main("--copy" in sys.argv)
