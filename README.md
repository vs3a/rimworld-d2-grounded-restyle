# D2 Grounded Restyle (RimWorld 1.7)

AI-assisted repaint of vanilla + DLC sprites in a grounded, semi-realistic painted style (2x resolution).

- `mod_D2_combined/D2GroundedRestyle/` — the finished mod. Copy into `RimWorld/Mods/`. Toggle groups in Options > Mod Settings > D2 Grounded Restyle (restart to apply).
- `tools/` — pipeline: pack sprite sheets, build prompts, split results back to textures, build the mod.
- `prompts/` — prompt texts used per sheet.
- `overrides/` — hand-picked replacement textures applied after splitting.
- `mod_src/` — C# source of the settings DLL.

Vanilla textures are not included; extract them from your own game copy. RimWorld art is © Ludeon Studios.
