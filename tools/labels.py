"""Map texture paths to in-game names/descriptions using the game's Defs XML.

Used by sheets.py so prompts can tell the AI what each cell actually is.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

TEX_TAGS = ("texPath", "wornGraphicPath", "dessicatedTexPath", "leaflessGraphicPath", "immatureGraphicPath")
SUFFIX = re.compile(r"(_(north|south|east|west|m|[a-f]|\d+))+$", re.I)


def _short(desc, n=110):
    s = re.split(r"(?<=[.!?])\s", (desc or "").replace("\\n", " ").strip())[0]
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def build_index(data_dir):
    idx = {}
    for f in Path(data_dir).glob("*/Defs/**/*.xml"):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for d in root:
            label = d.findtext("label")
            if not label:
                continue
            desc = _short(d.findtext("description"))
            for tag in TEX_TAGS:
                for t in d.iter(tag):
                    if t.text:
                        k = t.text.strip().lower()
                        if k not in idx:
                            idx[k] = (label, desc)
                        elif label not in idx[k][0].split(" / "):  # shared texture
                            idx[k] = (f"{idx[k][0]} / {label}", idx[k][1])
    return idx


def lookup(idx, tex_path):
    """tex_path like 'Things/Item/Drug/Yayo/Yayo_a.png' → (label, desc) or None."""
    p = tex_path.rsplit(".", 1)[0]
    stem_dir, stem = p.rsplit("/", 1) if "/" in p else ("", p)
    for cand in (p, stem_dir, f"{stem_dir}/{SUFFIX.sub('', stem)}", SUFFIX.sub("", p)):
        hit = idx.get(cand.lower())
        if hit:
            return hit
    return None


PART = {"/hairs/": "hairstyle (hair only)", "/beards/": "beard (facial hair only)",
        "/heads/": "head",
        "/bodies/": "naked body (plain smooth cartoon torso: no muscles, no abs, no chest, no navel, no anatomy)",
        "/headattachments/": "head attachment"}


def head_label(tex_path):
    """Heads/Male/Male_Average_Pointy_south → cartoon head description (gender heads, not body types)."""
    name = Path(tex_path).stem
    view = re.search(r"_(north|south|east)$", name)
    view = f", {view.group(1)} view" if view else ""
    parts = re.sub(r"_(north|south|east|west)$", "", name).split("_")
    if parts[0].lower() == "none":
        kind = parts[-1].lower()
        if kind == "stump":
            return (f"NECK STUMP shown when a character has lost its head: a short flesh-coloured neck with a "
                    f"flat cut top, NOT a tree stump{view}")
        return f"bare human skull ({kind}){view}"
    gender, width, chin = (parts + ["", "", ""])[:3]
    return (f"cartoon human head ({gender.lower()}, {width.lower()} face, {chin.lower()} chin): smooth simple "
            f"head with the source's big black dot eyes, no nose, no mouth{view}")


SPECIAL = [  # (substring, extra note) for sprites the AI misreads
    ("_mover", "ONE single door leaf: the game draws two of these mirrored to make the door, so draw only "
               "one panel/half, never a complete double door or two curtains"),
    ("/minified/burlap", "furniture packed for transport: a WIDE, SHORT, FLAT wrapped bundle lying down, same "
                   "flat shape as the source, not an upright sack"),
    ("treeoak", "broad ROUNDED leafy crown with a soft round silhouette, never pointed or triangular"),
    ("/gorehulk/", "pale hairless fleshy creature with long black quills; each letter variant has its OWN body shape: "
                   "copy this cell's exact silhouette and quill layout, never a generic horned blob"),
    ("/nociosphere/shell/", "one thin curved dark metal shell fragment: keep the exact flat arc outline and size, "
                            "not a full dome or helmet"),
    ("/metalhorror/", "small pale segmented larva/creature: keep the exact silhouette"),
    ("furskin", "the body silhouette covered in short soft fur with a few painted fur tufts, smooth cartoon shape, "
                "no muscles, no anatomy"),
    ("/hairs/", "soft painted hair strands that completely fill the source silhouette; never metal, never a "
                "helmet or hat, no dark or empty interior"),
    ("doubletuft", "just two tiny separate spiky hair tufts, nothing else"),
    ("grenadierarmor", "armor torso shell only, inside the exact blocky source outline, no extra parts outside it"),
    ("locustarmor", "armor torso shell only, inside the exact blocky source outline, no extra parts outside it"),
    ("securitydoor2x1_support", "a very narrow vertical metal door-frame post exactly as the source"),
    ("chokevine", "a few small thin pale fungal vine stalks, sparse and small exactly like the source"),
    ("swimming_seal", "swimming seal seen from behind: only the small round top of the head above the water"),
    ("crownstellic", "a slim sleek high-tech circlet/visor helmet hugging the head, exactly the source outline: "
                     "NOT a royal crown, no spikes, no points"),
    ("vacsuithelmet", "the WHOLE small round space helmet visible in full, same size as the source"),
    ("/sash/", "one thin curved cloth sash strip, exactly the source curve and width, nothing else"),
    ("shelfsmall", "seen from directly ABOVE (top-down): a small square shelf top, same outline as the source, "
                   "not a side view"),
    ("trapspike", "a few sharp wooden stakes laid out exactly like the source shape, not a fence"),
    ("walltorch", "ONE wall-mounted torch or sconce exactly as the source; no frame, no box, no grid lines around it"),
]


def describe(idx, tex_path):
    if "/heads/" in tex_path.lower():
        return head_label(tex_path)
    low = tex_path.lower()
    notes = [n for k, n in SPECIAL if k in low]
    if notes:
        return f"{_describe_full(idx, tex_path)} [{'; '.join(notes)}]"
    return _describe_full(idx, tex_path)


def _describe_full(idx, tex_path):
    part = next((v for k, v in PART.items() if k in tex_path.lower()), None)
    text = _describe(idx, tex_path)
    return f"{part}: {text}" if part else text


def _describe(idx, tex_path):
    hit = lookup(idx, tex_path)
    name = Path(tex_path).stem
    view = re.search(r"_(north|south|east)", name)
    view = f", {view.group(1)} view" if view else ""
    if name.lower().startswith("dessicated"):
        view = (f" (desiccated remains: a BARE BLEACHED SKELETON, ivory bones only, no flesh, no fur, no hide, "
                f"same pose and silhouette as the source){view}")
    low = tex_path.lower()
    if "/animal/" in low and re.search(r"pack_(north|south|east|west)", name.lower()):  # cargo overlay
        hit = hit or lookup(idx, re.sub(r"Pack(?=_)", "", tex_path))
        return (f"PACK OVERLAY for {hit[0] if hit else 'an animal'}{view}: draw ONLY the cargo saddlebags/packs "
                "and straps, no animal body, no head, no legs")
    if name.lower().startswith("swimming"):
        view = f" (swimming: only the head and top of the back above water, no legs){view}"
    extra = []
    body = re.search(r"_(Fat|Female|Hulk|Male|Thin)(?=_|$)", name, re.I) if "/humanlike/" in low else None
    if body:  # apparel/bodies are drawn per body type
        extra.append(f"for the {body.group(1).lower()} body type")
        hit = hit or lookup(idx, tex_path.replace(body.group(0), ""))
        name = name.replace(body.group(0), "")
    sex = None if body or "/humanlike/" in low else re.search(r"(female|male)", name, re.I)
    if sex:
        extra.append(sex.group(1).lower())
    fly = re.search(r"flying_(\d+)", name, re.I)
    if fly:
        extra.append(f"flying, animation frame {fly.group(1)}: keep the exact wing pose of the source")
    if "/meal/" in low:
        m = re.search(r"_(m|v)_[a-c]$", name, re.I)
        if m:
            extra.append({"m": "meat version: meat-heavy dish",
                          "v": "vegetarian version: vegetables only, no meat"}[m.group(1).lower()])
        elif hit and not re.search(r"carnivore|vegetarian", hit[0]):
            extra.append("standard version: mix of meat and vegetables")
    if "/item/" in low and re.search(r"_[a-c]$", name, re.I):
        extra.append(f"stack {name[-1].lower()}")
    if extra:
        view = f" ({'; '.join(extra)}){view}"
    name = re.sub(r"(Female|Male|_Flying_\d+|^Swimming)", "", name)  # base species for fallback words
    if "snowy" in low:  # overlay drawn on top of the plant: only the snow itself
        hit = hit or lookup(idx, re.sub(r"_?(leafless|immature|snowy)", "", tex_path, flags=re.I))
        return (f"SNOW OVERLAY LAYER for {hit[0] if hit else 'a plant'}: draw ONLY the white snow "
                "clumps, no branches, leaves or plant parts")
    leafless = "dry dead stubble" if "grass" in low else "leafless, bare branches"
    quals = [q for k, q in (("leafless", leafless), ("immature", "young immature plant")) if k in low]
    if quals:
        view = f" ({', '.join(quals)}){view}"
        hit = hit or lookup(idx, re.sub(r"_?(leafless|immature|snowy)", "", tex_path, flags=re.I))
    if hit:
        return f"{hit[0]}{view} — {hit[1]}" if hit[1] else f"{hit[0]}{view}"
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"(?<=[a-z])[A-F]$", "", SUFFIX.sub("", name))).lower()
    return words + view
