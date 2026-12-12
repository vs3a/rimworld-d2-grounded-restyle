"""Verify a Space built from a jobs file.
python -I check_space.py <jobs.json> <seen.json>
seen.json = {generator node_name: {"trunc": N from spaces_state "[truncated+N]", "source_creation": creationIdentifier of the
source node wired into it}}. Stored prompt is LF-only and spaces_state shows its first 30 chars + N more."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
seen = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
bad = 0
for j in jobs:
    s = seen.get(j["node_name"])
    if not s:
        print("MISSING node", j["node_name"]); bad += 1; continue
    text = (ROOT / j["prompt_file"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    exp = len(text) - 30
    if s["trunc"] not in (exp, len(text.strip()) - 30):
        print(f"PROMPT LEN {j['node_name']}: space {s['trunc']} file {exp}"); bad += 1
    if s["source_creation"] != j["creation_id"]:
        print(f"SOURCE {j['node_name']}: wired {s['source_creation']} job {j['creation_id']}"); bad += 1
extra = set(seen) - {j["node_name"] for j in jobs}
for e in extra:
    print("EXTRA node", e); bad += 1
print(f"{len(jobs)} jobs, {bad} problems")
