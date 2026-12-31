"""Build the no-server online demo of FeederFlex.
Usage: build_static.py PROTOTYPE_DIR OUT_DIR [--base http://127.0.0.1:8000]
Needs the app running at --base and the frontend built (frontend/dist). Asks the real model for
every one-setting change on each kind of evening, and each battery size with every other change, and saves the answers."""
import argparse, itertools, json, re, shutil, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ap = argparse.ArgumentParser(); ap.add_argument("proto"); ap.add_argument("out"); ap.add_argument("--base", default="http://127.0.0.1:8000", help="one address, or several with commas to work faster")
ap.add_argument("--opts", default=str(Path(__file__).with_name("options.json"))); ap.add_argument("--with-each", default="storage_kwh", help="also combine every value of this setting with every other change")
ap.add_argument("--screens-only", action="store_true", help="keep OUT_DIR/data and demo.js, replace only the built screens (use when the model has not changed)")
a = ap.parse_args()
O = json.load(open(a.opts)); DEF, BUD, ALT, SKIP = O["defaults"], O["budgets"], O["alternatives"], O.get("skip", {})
out = Path(a.out)

def wire():
    h = (out / "index.html").read_text(); h = re.sub(r'(src|href)="/', r'\1="./', h)
    (out / "index.html").write_text(h.replace("<head>", '<head>\n    <script src="./demo.js"></script>', 1))

if a.screens_only:
    shutil.rmtree(out / "assets"); shutil.copytree(Path(a.proto) / "frontend/dist", out, dirs_exist_ok=True); wire()
    raise SystemExit("screens replaced, saved answers kept")
shutil.rmtree(out, ignore_errors=True); shutil.copytree(Path(a.proto) / "frontend/dist", out); (out / "data").mkdir()

BASES = a.base.split(",")
def get(path, i=0):
    with urllib.request.urlopen(BASES[i % len(BASES)] + path, timeout=300) as r: return json.loads(r.read())

def slim(x):
    if isinstance(x, float): return round(x, 3)
    if isinstance(x, dict): return {k: slim(v) for k, v in x.items()}
    if isinstance(x, list): return [slim(v) for v in x]
    return x

jobs = []
for b in BUD:
    alts = [(k, v) for k, vs in ALT.items() for v in vs if k not in SKIP.get(str(b), [])]
    combos = [()] + [(x,) for x in alts] + [c for c in itertools.combinations(alts, 2) if [k for k, _ in c].count(a.with_each) == 1]
    for c in combos:
        jobs.append({**({} if str(b) == str(DEF.get("budget_pct")) else {"budget_pct": b}), **dict(c)})
keys = {("&".join(sorted(f"{k}={v}" for k, v in j.items())) or "default"): j for j in jobs}
print(len(keys), "settings"); t0 = time.time(); files = {}

def one(i, k, j):
    d = slim(get("/api/feeder?" + urllib.parse.urlencode({**DEF, **j}), i)); f = f"f{i:03d}.json"
    (out / "data" / f).write_text(json.dumps(d, separators=(",", ":"))); return k, f

with ThreadPoolExecutor(4) as ex:
    for k, f in ex.map(lambda t: one(t[0], *t[1]), enumerate(keys.items())): files[k] = f
const = {"meta": "/api/meta", "sim/state": "/api/sim/state"}
for k, p in const.items(): (out / "data" / (k.replace("/", "_") + ".json")).write_text(json.dumps(slim(get(p)), separators=(",", ":")))
(out / "data/households.json").write_text(json.dumps([slim(get(f"/api/household/{i}")) for i in range(150)], separators=(",", ":")))
shim = Path(__file__).with_name("shim.js").read_text()
for a_, b_ in (("__DEFAULTS__", DEF), ("__KEYS__", files), ("__CONST__", {k: k.replace("/", "_") + ".json" for k in const})): shim = shim.replace(a_, json.dumps(b_))
(out / "demo.js").write_text(shim)
wire()
(out / ".nojekyll").write_text("")
print(f"done in {time.time()-t0:.0f} s, {sum(f.stat().st_size for f in out.rglob('*') if f.is_file())/1e6:.1f} MB")
