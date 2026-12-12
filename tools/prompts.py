"""Build restyle prompts for a packed sheet: layout rules + kind rules + cell list + style.

python -I prompts.py <sheets_dir> <sheet.png> <kind> <style>   → prints the prompt
kind: item | animal | plant (group color/gray read from the manifest)
"""
import json
import sys
from pathlib import Path

CORE = ("STRICT LAYOUT: keep the exact 5x5 grid; every sprite stays in its exact cell with the same "
        "position, size, silhouette, outline shape, pose and facing direction; do not add, remove, merge, "
        "crop or reorder any sprite; background must stay flat pure magenta #FF00FF everywhere outside the "
        "sprites, no cast shadows on the background, no grid lines, no text, no labels. Each sprite is an "
        "isolated 2D game sprite with one consistent thin DARK outline (near-black brown) all around; never a "
        "white, light or glowing outline, even on white or pale sprites. HOLES: any magenta area INSIDE a sprite "
        "is a transparent hole or opening (face opening, neck hole, gap between parts) and must stay exactly "
        "magenta, never fill it. VIEWS: cells with the same object name and different views (east, north, "
        "south) are ONE identical object seen from different sides: keep the same design, shape language, "
        "materials, colors and details in every view, only the viewing angle changes.")

KIND = {
    "item": "game item icons",
    "animal": ("game animal sprites (east = side view facing right, north = seen from behind, "
               "south = seen from the front)"),
    "plant": "game plant sprites (side view, base at the bottom)",
    "building": "game furniture and building sprites (top-down three-quarter view)",
    "humanlike": ("paper-doll character layers: bodies, heads, hair, beards and worn apparel "
                  "(east = facing right, north = seen from behind, south = facing the viewer)"),
    "mechanoid": "game mechanoid robot sprites (east = facing right, north = from behind, south = facing the viewer)",
}

KIND_RULE = {
    "item": ("Each cell shows exactly what its label says; different dishes/items must look clearly "
             "different from each other, and keep the same number of pieces or portions as the source."),
    "animal": ("BODY STYLE: keep the game's simplified chunky animal anatomy exactly as in the source: legs "
               "are only short rounded stubs where the source shows them, never add longer legs, knees, paws, "
               "toes or extra limbs; head, ears, tail, horns and body proportions stay the same. CONSISTENCY: "
               "every view and animation frame of the same animal (and same sex) must use identical colors, "
               "markings and feather/fur pattern; follow the source colors of each cell."),
    "plant": ("Keep each plant's species shape from the source (trunk, leaf and cap shapes); only re-render "
              "the surface, do not redesign the plant."),
    "building": ("Keep each structure's exact footprint, perspective and proportions; only re-render surfaces "
                 "and materials. Blueprint or designation sprites stay flat and simple."),
    "humanlike": ("LAYERS: these sprites are stacked on top of each other in game, so every sprite must stay "
                  "exactly where it is with the same outline. Apparel and hair sprites show ONLY that item: no "
                  "skin, body, face or head underneath. Keep the game's simple chunky cartoon proportions. "
                  "NO ARMS: game characters have no arms or hands; apparel is only the torso shell exactly "
                  "inside the source outline, never add sleeves, arms, hands or hanging cuffs, keep the "
                  "source's fold lines, seams and pockets where they are. "
                  "HEADS stay cartoon: same outline shape as the source, the same two big black oval eye dots "
                  "with a small white highlight at the same place and size, no nose, no mouth, no ears, no "
                  "cheekbones or eye sockets, soft simple shading only; never realistic or alien-looking faces."),
    "mechanoid": ("Keep each machine's exact silhouette, limbs and facing; only re-render the armor plating and "
                  "mechanical detail."),
}

COLOR = {
    "color": "Keep each sprite's original colors and identity.",
    ("gray", "item"): ("COLOR RULE: render every object in neutral grayscale only (no hue), with a full value "
                       "range from near-white highlights to dark shadows, because the game tints these sprites "
                       "by material color; only keep the small existing colored accents as they are."),
    ("gray", "animal"): ("COLOR RULE: these sprites are tinted in-game by species fur color, so render each "
                         "animal as a light neutral white-to-light-gray base with full shading values and no "
                         "hue; skeletons stay bone gray; keep only small existing colored accents."),
}

STYLES = {  # chosen style (2026-11-22)
    "D2 Grounded Realism": ("grounded semi-realistic painted look, believable natural materials (fur, wood, "
                            "stone, cloth, metal) with fine texture, only light wear (no heavy grime, rust or "
                            "dirt), natural slightly muted palette, soft top-left lighting, thin dark outline."),
}


COLOR[("gray", "building")] = COLOR[("gray", "item")]
COLOR[("gray", "mechanoid")] = COLOR[("gray", "item")]
COLOR[("gray", "humanlike")] = (
    "COLOR RULE: these sprites are tinted in-game by skin, hair or fabric color, so render them in neutral "
    "white-to-gray only (no hue) with full shading values; keep only small existing colored accents.")


def build(sheets_dir, sheet_file, kind, style):
    m = json.loads((Path(sheets_dir) / "manifest.json").read_text())
    s = next(x for x in m["sheets"] if x["file"] == sheet_file)
    color = COLOR["color"] if s["group"] == "color" else COLOR[("gray", kind)]
    seen, lines = set(), []
    for i, c in enumerate(s["cells"]):
        name, _, desc = c["label"].partition(" — ")
        base = name.split(",")[0].split(" (")[0]
        text = name if base in seen or not desc else c["label"]  # describe each thing once
        seen.add(base)
        lines.append(f"R{i // m['cols'] + 1}C{i % m['cols'] + 1}: {text}")
    cells = "\n".join(lines)
    rule = f" {KIND_RULE[kind]}" if KIND_RULE[kind] else ""
    core = CORE.replace("5x5", f"{m['cols']}x{m['cols']}")
    return (f"Restyle the reference sprite sheet of {KIND[kind]}. {core}{rule} {color} "
            f"WHAT EACH CELL IS (use this to draw the correct object, never draw the text):\n{cells}\n"
            f"STYLE: {STYLES[style]}")


if __name__ == "__main__":
    print(build(*sys.argv[1:]))
