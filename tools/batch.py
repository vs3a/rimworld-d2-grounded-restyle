"""Batch helpers so a cheap agent can push sheets to Magnific without composing anything.

jobs   : python -I batch.py jobs <batch_name> <group:kind> [...]   e.g. item:item animal:animal plant:plant
         → prompts/<batch>/<sheet>.txt + prompts/<batch>/jobs.json
upload : python -I batch.py upload <targets.json>   [{"file": "...png", "url": "<proxyUploadUrl>"}]
download: python -I batch.py download <batch_name> <items.json>  [{"node_name": "...", "url": "..."}]
          → restyled/D2/<group>/<sheet>.png  (node_name is mapped back via jobs.json)
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # D:\GAMES\RimWorld\Claude
sys.path.insert(0, str(Path(__file__).parent))
STYLE = "D2 Grounded Realism"
SKIP = {  # already in the style-test Space (Core groups only)
    "item/things_item_color_01.png", "item/things_item_gray_01.png", "animal/things_pawn_animal_color_01.png",
    "animal/things_pawn_animal_gray_01.png", "plant/things_plant_color_01.png",
}


def jobs(batch, *specs):
    from prompts import build
    out_dir = ROOT / "prompts" / batch
    out_dir.mkdir(parents=True, exist_ok=True)
    old = out_dir / "jobs.json"  # keep creation ids already uploaded
    known = {j["sheet"]: j.get("creation_id") for j in json.loads(old.read_text(encoding="utf-8"))} if old.exists() else {}
    jobs = []
    for spec in specs:
        group, kind = spec.split(":")
        m = json.loads((ROOT / "sheets" / group / "manifest.json").read_text())
        for s in m["sheets"]:
            if f"{group}/{s['file']}" in SKIP:
                continue
            stem = f"{group}_{s['file'][:-4]}" if "_" in group else s["file"][:-4]  # DLC groups share sheet names
            (out_dir / f"{stem}.txt").write_text(build(ROOT / "sheets" / group, s["file"], kind, STYLE),
                                                 encoding="utf-8")
            num = stem.rsplit("_", 1)[1]
            label = {"color": "Color", "gray": "Tinted"}[s["group"]]
            jobs.append({"sheet": f"sheets/{group}/{s['file']}", "panel": group.title(),
                         "node_name": f"{group.title()} {label} {num} - D2",
                         "prompt_file": f"prompts/{batch}/{stem}.txt",
                         "creation_id": known.get(f"sheets/{group}/{s['file']}")})
    (out_dir / "jobs.json").write_text(json.dumps(jobs, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(jobs), "jobs ->", out_dir / "jobs.json")


def upload(targets):
    for t in json.loads(Path(targets).read_text()):
        code = subprocess.run(["curl", "-s", "-o", "NUL", "-w", "%{http_code}", "-X", "PUT",
                               "-H", "Content-Type: image/png", "--data-binary", f"@{ROOT / t['file']}",
                               t["url"]], capture_output=True, text=True).stdout
        print(code, t["file"])


def download(batch, items):
    jobs = {j["node_name"]: j for j in json.loads((ROOT / "prompts" / batch / "jobs.json").read_text(encoding="utf-8"))}
    for it in json.loads(Path(items).read_text(encoding="utf-8")):
        sheet = it.get("sheet") or (jobs.get(it["node_name"]) or {}).get("sheet")  # explicit sheet wins
        if not sheet:
            print("unknown node:", it["node_name"])
            continue
        dst = ROOT / "restyled" / "D2" / Path(sheet).relative_to("sheets")
        dst.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["curl", "-sf", "-o", str(dst), it["url"]])
        ok = r.returncode == 0 and dst.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        print("ok" if ok else "FAILED (bad url or not a PNG)", dst.relative_to(ROOT))


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    {"jobs": jobs, "upload": upload, "download": download}[cmd](*a)
