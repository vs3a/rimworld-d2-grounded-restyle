"""Generate a test-only scenario mod that starts with (almost) every item and animal of Core + DLCs,
so restyled textures can be checked in game without a downloaded save.

python -I make_showcase.py [--copy]   → Claude/mod_showcase (and <RimWorld>/Mods/D2Restyle_Showcase)
Pure XML defs, no code. Pick "D2 Restyle Showcase" when starting a new game.
"""
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT.parent
OUT = ROOT / "mod_showcase"
PKG = {"Core": None, "Royalty": "Ludeon.RimWorld.Royalty", "Ideology": "Ludeon.RimWorld.Ideology",
       "Biotech": "Ludeon.RimWorld.Biotech", "Anomaly": "Ludeon.RimWorld.Anomaly",
       "Odyssey": "Ludeon.RimWorld.Odyssey"}
STUFF = [("Metallic", "Steel"), ("Woody", "WoodLog"), ("Fabric", "Cloth"),
         ("Leathery", "Leather_Plain"), ("Stony", "BlocksGranite")]
SKIP_CLASS = ("Corpse", "MinifiedThing", "UnfinishedThing", "Blueprint", "Frame")
SKIP_NAME = ("Chunk", "Unfinished", "Corpse_", "Minified", "Mote", "Filth", "Blueprint", "Frame_")


def load_defs():
    """All top-level defs: list of (tag, element, dlc)."""
    defs = []
    for dlc in PKG:
        for f in (GAME / "Data" / dlc / "Defs").rglob("*.xml"):
            try:
                root = ET.parse(f).getroot()
            except ET.ParseError:
                continue
            for d in root:
                if isinstance(d.tag, str):
                    defs.append((d.tag, d, dlc))
    return defs


def resolver(defs, tag):
    by_name = {d.get("Name"): d for t, d, _ in defs if t == tag and d.get("Name")}

    def get(el, field, depth=0):
        v = el.find(field)
        if v is not None:
            return v
        p = el.get("ParentName")
        if p and p in by_name and depth < 20:
            return get(by_name[p], field, depth + 1)
        return None

    def ancestors(el):
        out, p = [], el.get("ParentName")
        while p and p in by_name and len(out) < 20:
            out.append(p)
            p = by_name[p].get("ParentName")
        return out
    return get, ancestors


def main(copy=False):
    defs = load_defs()
    tget, _ = resolver(defs, "ThingDef")
    _, kanc = resolver(defs, "PawnKindDef")
    parts, seen = [], set()

    def mr(dlc):
        return f' MayRequire="{PKG[dlc]}"' if PKG[dlc] else ""

    for tag, d, dlc in defs:  # every item, one stack each, scattered around the landing spot
        if tag != "ThingDef" or d.get("Abstract") == "True":
            continue
        name = d.findtext("defName")
        if not name or name in seen or name.startswith(SKIP_NAME):
            continue
        cat = tget(d, "category")
        if cat is None or cat.text != "Item":
            continue
        cls = tget(d, "thingClass")
        if cls is not None and any(s in (cls.text or "") for s in SKIP_CLASS):
            continue
        if tget(d, "graphicData") is None:
            continue
        stack = tget(d, "stackLimit")
        count = min(int(stack.text), 75) if stack is not None and (stack.text or "").isdigit() else 1
        stuff = ""
        mfs = tget(d, "madeFromStuff")
        if mfs is not None and mfs.text == "true":
            cats = [li.text for li in (tget(d, "stuffCategories") or [])]
            pick = next((s for c, s in STUFF if c in cats), None)
            if not pick:
                continue
            stuff = f"<stuff>{pick}</stuff>"
        seen.add(name)
        parts.append(f'        <li Class="ScenPart_ScatterThingsNearPlayerStart"{mr(dlc)}>'
                     f'<def>ScatterThingsNearPlayerStart</def><thingDef>{escape(name)}</thingDef>'
                     f'{stuff}<count>{count}</count></li>')
    n_items = len(parts)

    for tag, d, dlc in defs:  # one of every animal as a starting pet
        if tag != "PawnKindDef" or d.get("Abstract") == "True":
            continue
        name = d.findtext("defName")
        if name and "AnimalKindBase" in kanc(d) and name not in seen:
            seen.add(name)
            parts.append(f'        <li Class="ScenPart_StartingAnimal"{mr(dlc)}><def>StartingAnimal</def>'
                         f'<animalKind>{escape(name)}</animalKind><count>1</count></li>')
    n_animals = len(parts) - n_items

    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<Defs>
  <ScenarioDef ParentName="ScenarioBase">
    <defName>D2Restyle_Showcase</defName>
    <label>D2 Restyle Showcase (test)</label>
    <description>Test scenario for the D2 Grounded Restyle mods: six colonists land next to one stack of nearly every item and one of every animal from the base game and installed DLCs. Use dev mode / god mode to build furniture.</description>
    <scenario>
      <summary>Every item and animal, for checking textures.</summary>
      <parts>
        <li Class="ScenPart_ConfigPage_ConfigureStartingPawns">
          <def>ConfigPage_ConfigureStartingPawns</def>
          <pawnCount>6</pawnCount>
          <pawnChoiceCount>10</pawnChoiceCount>
        </li>
        <li Class="ScenPart_PlayerPawnsArriveMethod">
          <def>PlayerPawnsArriveMethod</def>
          <method>Standing</method>
          <visible>false</visible>
        </li>
{chr(10).join(parts)}
      </parts>
    </scenario>
  </ScenarioDef>
</Defs>
"""
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "Defs").mkdir(parents=True)
    (OUT / "About").mkdir()
    (OUT / "Defs" / "Scenario_D2Showcase.xml").write_text(xml, encoding="utf-8")
    ET.parse(OUT / "Defs" / "Scenario_D2Showcase.xml")  # well-formed check
    (OUT / "About" / "About.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<ModMetaData>
  <name>D2 Restyle - Showcase scenario (test only)</name>
  <author>D2 Restyle</author>
  <packageId>D2Restyle.Showcase</packageId>
  <supportedVersions><li>1.7</li></supportedVersions>
  <description>Adds the "D2 Restyle Showcase (test)" scenario: start with one of every item and animal to check textures quickly. Not for real play.</description>
</ModMetaData>
""", encoding="utf-8")
    print(f"items: {n_items}  animals: {n_animals}")
    if copy:
        dst = GAME / "Mods" / "D2Restyle_Showcase"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(OUT, dst)
        print("copied to", dst)


if __name__ == "__main__":
    main("--copy" in sys.argv)
