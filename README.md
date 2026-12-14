# D2 Grounded Restyle (RimWorld 1.7)

AI-assisted repaint of vanilla + DLC sprites in a grounded, semi-realistic painted style (2x resolution).

## Before / after

Left: vanilla. Right: D2 Grounded Restyle. Grayscale textures (hair, bodies, mechanoids) are tinted here the way the game colours them.

![items](docs/preview_items.png)

![plants](docs/preview_plants.png)

![animals](docs/preview_animals.png)

![buildings](docs/preview_buildings.png)

![mechanoids](docs/preview_mechanoids.png)

![apparel](docs/preview_apparel.png)

![hairbeards](docs/preview_hairbeards.png)

![bodies](docs/preview_bodies.png)

## Contents

- `mod_D2_combined/D2GroundedRestyle/` — the finished mod. Copy into `RimWorld/Mods/`. Toggle groups in Options > Mod Settings > D2 Grounded Restyle (restart to apply).
- `tools/` — pipeline: pack sprite sheets, build prompts, split results back to textures, build the mod.
- `prompts/` — prompt texts used per sheet.
- `overrides/` — hand-picked replacement textures applied after splitting.
- `mod_src/` — C# source of the settings DLL.
- `tools/preview.py` — regenerates the before/after boards in `docs/`.

Vanilla textures are not included; extract them from your own game copy. RimWorld art is © Ludeon Studios.
