#!/usr/bin/env bash
# Pack DLC textures into sheets/<dlc>_<group>. Run from D:\GAMES\RimWorld\Claude.
# Output lines: "<group dir> <kind> <sheet count>" — feed group:kind pairs to batch.py jobs.
set -e
for dlc in royalty ideology biotech anomaly odyssey; do
  D="extracted/${dlc^}"
  pk() {  # subdir group kind gray exclude
    [ -d "$D/$1" ] || return 0
    n=$(python -I tools/sheets.py pack "$D" "$1" "sheets/${dlc}_$2" 5 "$4" "$5" | wc -l)
    echo "${dlc}_$2 $3 $n"
  }
  pk Things/Pawn/Animal    animal    animal    auto ""
  pk Things/Pawn/Humanlike humanlike humanlike auto "Silhouettes,UI,Heads"
  pk Things/Pawn/Mechanoid mechanoid mechanoid auto ""
  pk Things/Building       building  building  auto "Linked,FloorCoverings"
  pk Things/Item           item      item      auto ""
  pk Things/Plant          plant     plant     no   ""
done
# Anomaly creatures and Odyssey drones/insects live directly under Things/Pawn
python -I tools/sheets.py pack extracted/Anomaly Things/Pawn sheets/anomaly_creature 5 auto "Humanlike,Overlays" | wc -l | xargs echo "anomaly_creature animal"
python -I tools/sheets.py pack extracted/Odyssey Things/Pawn sheets/odyssey_creature 5 auto "Animal,Humanlike,Mechanoid,Wounds" | wc -l | xargs echo "odyssey_creature animal"
