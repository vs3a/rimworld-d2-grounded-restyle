"""Static gallery: every mod texture next to its vanilla original, on a ground-coloured tile.
python -I gallery.py  → Claude/gallery/index.html (+ one page per category)
Open the HTML in a browser; images load lazily from extracted/Core and mod_D2/Textures.
"""
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod_D2" / "Textures"
ORIG = ROOT / "extracted" / "Core"
ORIGS = [ROOT / "extracted" / d for d in ("Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")]
OUT = ROOT / "gallery"
CATS = [("Items", "Things/Item/"), ("Plants", "Things/Plant/"), ("Animals", "Things/Pawn/Animal/"),
        ("Mechanoids", "Things/Pawn/Mechanoid/"), ("Buildings", "Things/Building/"),
        ("Apparel", "Things/Pawn/Humanlike/Apparel/"), ("Hair", "Things/Pawn/Humanlike/Hairs/"),
        ("Beards", "Things/Pawn/Humanlike/Beards/"), ("Bodies", "Things/Pawn/Humanlike/Bodies/")]

CSS = """
:root{--bg:#1e1b17;--fg:#e8e2d6;--muted:#a79f90;--tile:#8f7448;--grass:#6f7a3c;--line:#3a342c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;z-index:2;
display:flex;gap:12px;flex-wrap:wrap;align-items:center}
header a{color:var(--fg);text-decoration:none;padding:4px 10px;border:1px solid var(--line);border-radius:6px}
header a.on{background:#3a342c}label{color:var(--muted)}
main{padding:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.c{background:#26221d;border:1px solid var(--line);border-radius:8px;padding:8px}
.p{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.p div{background:var(--tile);border-radius:4px;aspect-ratio:1;display:flex;align-items:center;justify-content:center}
body.grass .p div{background:var(--grass)}
.p img{width:100%;height:100%;object-fit:contain}
.n{margin-top:6px;font-size:12px;color:var(--muted);word-break:break-all}
.h{font-size:11px;color:var(--muted);display:grid;grid-template-columns:1fr 1fr;text-align:center}
"""


def page(name, prefix, nav):
    files = sorted(f.relative_to(MOD).as_posix() for f in MOD.rglob("*.png")
                   if f.relative_to(MOD).as_posix().startswith(prefix))
    cards = []
    for f in files:
        o = next((f"../extracted/{d.name}/{f}" for d in ORIGS if (d / f).exists()), "")
        cards.append(
            f'<div class="c"><div class="h"><span>vanilla</span><span>mod</span></div><div class="p">'
            f'<div>{f"<img loading=lazy src={html.escape(o)!r}>" if o else ""}</div>'
            f'<div><img loading=lazy src="../mod_D2/Textures/{html.escape(f)}"></div></div>'
            f'<div class="n">{html.escape(f[len(prefix):])}</div></div>')
    links = " ".join(f'<a class="{"on" if n == name else ""}" href="{n.lower()}.html">{n} ({c})</a>'
                     for n, c in nav) + ' <a href="pawns.html">Người ngẫu nhiên</a>'
    body = (f"<!doctype html><html lang=vi><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'><title>D2 Restyle - {name}</title>"
            f"<style>{CSS}</style></head><body><header>{links}"
            f"<label><input type=checkbox onchange=\"document.body.classList.toggle('grass',this.checked)\"> nền cỏ</label>"
            f"</header><main>{''.join(cards)}</main></body></html>")
    (OUT / f"{name.lower()}.html").write_text(body, encoding="utf-8")
    return len(files)


HL = "Things/Pawn/Humanlike/"
LAYERS = {  # apparel folder → layer, drawn in this order (bottom → top)
    "pants": ["Pants", "FlakPants"],
    "shirt": ["ShirtBasic", "ShirtButton", "TribalA"],
    "middle": ["FlakVest", "FlakJacket"],
    "shell": ["Duster", "Parka", "Jacket", "PowerArmor", "PlateArmor", "ReconArmor", "Robe", "Cape"],
    "belt": ["ShieldBelt", "FirefoamPack", "SmokepopPack"],
    "face": ["ClothMask", "Veil", "WarMask"],
    "overhead": ["AdvancedHelmet", "BowlerHat", "CowboyHat", "PowerArmorHelmet", "PsychicFoilHelmet",
                 "ReconArmorHelmet", "SimpleHelmet", "TribalHeaddress", "Tuque", "Hood"],
}
BODIES = ["Male", "Female", "Thin", "Hulk", "Fat"]
HEAD_OFFSET = {"Male": [0.04, 0.34], "Female": [0.10, 0.34], "Thin": [0.09, 0.34],
               "Hulk": [0.10, 0.34], "Fat": [0.09, 0.34]}


def pawn_data():
    """File index for the random-pawn page: exact relative paths (without _facing.png)."""
    base = ORIG / HL
    def stems(folder):
        return sorted({p.name.rsplit("_", 1)[0] for p in (base / folder).glob("*_south.png")})
    app = {}
    for layer, items in LAYERS.items():
        for it in items:
            d = base / "Apparel" / it
            if not d.exists():
                continue
            per_body = {}
            for b in BODIES:
                hit = [s for s in stems(f"Apparel/{it}") if s.lower() == f"{it}_{b}".lower()]
                if hit:
                    per_body[b] = f"{HL}Apparel/{it}/{hit[0]}"
            if not per_body:  # headgear / packs: one texture for every body
                one = [s for s in stems(f"Apparel/{it}") if s == it]
                if one:
                    per_body = {b: f"{HL}Apparel/{it}/{one[0]}" for b in BODIES}
            app.setdefault(layer, []).append(per_body)
    heads = {g: [f"{HL}Heads/{g}/{s}" for s in stems(f"Heads/{g}")] for g in ("Male", "Female")}
    return {"apparel": app, "hair": [f"{HL}Hairs/{s}" for s in stems("Hairs") if "Shaved" not in s],
            "beard": [f"{HL}Beards/{s}" for s in stems("Beards") if "Stubble" not in s],
            "heads": heads, "bodies": {b: f"{HL}Bodies/Naked_{b}" for b in BODIES}, "offset": HEAD_OFFSET}


PAWN_JS = r"""
const D = __DATA__, S = 200, FACINGS = ['south','east','north'];
const pick = a => a[Math.floor(Math.random()*a.length)];
const cache = {};
function load(src){ if(!cache[src]) cache[src]=new Promise(r=>{const i=new Image();i.onload=()=>r(i);i.onerror=()=>r(null);i.src=src;}); return cache[src]; }
async function tex(root, stem, f){ // mod first, vanilla fallback (heads/stubble stay vanilla in the mod)
  if(root==='mod'){ const m = await load('../mod_D2/Textures/'+stem+'_'+f+'.png'); if(m) return m; }
  return load('../extracted/Core/'+stem+'_'+f+'.png');
}
function roll(){
  const body = pick(Object.keys(D.bodies)), fem = body==='Female';
  const p = {body, layers:[]}, chance = {pants:.6, shirt:.8, middle:.3, shell:.5, belt:.2, face:.15, overhead:.5};
  p.head = pick(D.heads[fem?'Female':'Male']);
  for(const L of ['pants','shirt','middle','shell','belt']) if(Math.random()<chance[L]){const it=pick(D.apparel[L]); if(it[body]) p.layers.push({stem:it[body], head:false});}
  p.top = [];
  if(!fem && Math.random()<.4) p.top.push(pick(D.beard));
  p.top.push(pick(D.hair));
  for(const L of ['face','overhead']) if(Math.random()<chance[L]){const it=pick(D.apparel[L]); if(it[body]) p.top.push(it[body]);}
  return p;
}
async function draw(cv, p, root, f){
  const g = cv.getContext('2d'); g.clearRect(0,0,S,S);
  const [hx,hy] = D.offset[p.body], ox = S*0.0, oy = S*0.12;
  const dx = f==='east' ? hx/1.5*S : 0, dy = -hy/1.5*S;
  const put = async (stem, isHead) => { const im = await tex(root, stem, f); if(im) g.drawImage(im, ox+(isHead?dx:0), oy+(isHead?dy:0), S, S); };
  await put(D.bodies[p.body], false);
  for(const l of p.layers) await put(l.stem, false);
  await put(p.head, true);
  for(const t of p.top) await put(t, true);
}
async function run(){
  const box = document.getElementById('pawns'); box.innerHTML='';
  for(let i=0;i<10;i++){
    const p = roll(), card = document.createElement('div'); card.className='pc';
    const names = [p.body, ...p.layers.map(l=>l.stem.split('/').pop()), ...p.top.map(t=>t.split('/').pop())].join(', ');
    card.innerHTML = '<div class=pr><span>vanilla</span></div><div class=pr><span>mod</span></div><div class=pn>'+names+'</div>';
    const rows = card.querySelectorAll('.pr');
    for(const [ri, root] of [[0,'vanilla'],[1,'mod']]) for(const f of FACINGS){ const cv=document.createElement('canvas'); cv.width=cv.height=S; rows[ri].appendChild(cv); draw(cv,p,root,f); }
    box.appendChild(card);
  }
}
document.getElementById('again').onclick = run; run();
"""


def pawn_page(nav):
    import json
    links = " ".join(f'<a href="{n.lower()}.html">{n} ({c})</a>' for n, c in nav)
    css = CSS + """
#pawns{padding:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(640px,1fr));gap:12px}
.pc{background:#26221d;border:1px solid var(--line);border-radius:8px;padding:8px}
.pr{display:flex;align-items:center;gap:6px;margin-bottom:6px}.pr span{width:56px;color:var(--muted);font-size:12px}
.pr canvas{width:180px;height:180px;background:var(--tile);border-radius:4px}
body.grass .pr canvas{background:var(--grass)}.pn{font-size:12px;color:var(--muted)}
button{background:#3a342c;color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px 14px;font:inherit;cursor:pointer}
"""
    body = (f"<!doctype html><html lang=vi><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'><title>D2 Restyle - Pawns</title>"
            f"<style>{css}</style></head><body><header>{links} <a class=on href=pawns.html>Người ngẫu nhiên</a>"
            f"<button id=again>Ghép 10 người khác</button>"
            f"<label><input type=checkbox onchange=\"document.body.classList.toggle('grass',this.checked)\"> nền cỏ</label>"
            f"</header><div id=pawns></div><script>{PAWN_JS.replace('__DATA__', json.dumps(pawn_data()))}</script>"
            f"</body></html>")
    (OUT / "pawns.html").write_text(body, encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    nav = [(n, sum(1 for f in MOD.rglob("*.png") if f.relative_to(MOD).as_posix().startswith(p))) for n, p in CATS]
    for n, p in CATS:
        page(n, p, nav)
    pawn_page(nav)
    (OUT / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><meta http-equiv=refresh content='0;url=items.html'>", encoding="utf-8")
    print("pages:", [f"{n}:{c}" for n, c in nav])


if __name__ == "__main__":
    main()
