"""Build the Realm Builds add-on: every build's structures plus one placer script.

Usage: python build_addon.py <work dir> <release dir> [--reuse]
  --reuse   use a build's existing generator output in <work dir>/<build> if it's there
"""
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VERSION = [2, 3, 2]
work, rel = sys.argv[1], sys.argv[2]
reuse = "--reuse" in sys.argv

BUILDS = {
    "skullmtn": {"label": "Skull Mountain", "gen": os.path.join(ROOT, "skull_mountain", "gen.py"), "startLabel": "Mine-cart station"},
    "castle": {"label": "Royal Castle", "gen": os.path.join(ROOT, "castle", "gen.py"), "startLabel": "Bridge"},
    "wizard": {"label": "Wizard's Tower", "gen": os.path.join(ROOT, "wizard", "gen.py"), "startLabel": "Broken bridge"},
    "shire": {"label": "Hobbit Village", "gen": os.path.join(ROOT, "hobbit", "gen.py"), "startLabel": "Village lane"},
    "mobfarm": {"label": "Mob Farm", "gen": os.path.join(ROOT, "mobfarm", "gen.py"), "startLabel": "Tower door"},
}

pack = os.path.join(work, "RealmBuilds_BP")
shutil.rmtree(pack, ignore_errors=True)
shutil.copytree(os.path.join(HERE, "pack"), pack)
os.makedirs(os.path.join(pack, "structures"), exist_ok=True)
manifests = {}
for key, bd in BUILDS.items():
    out = os.path.join(work, key)
    if not (reuse and os.path.exists(os.path.join(out, "manifest.json"))):
        subprocess.run([sys.executable, bd["gen"], out], check=True, cwd=os.path.dirname(bd["gen"]))
    shutil.copytree(os.path.join(out, "structures", key), os.path.join(pack, "structures", key))
    man = json.load(open(os.path.join(out, "manifest.json")))
    track = os.path.join(out, "track.json")
    if os.path.exists(track):  # skull mountain keeps these in track.json
        t = json.load(open(track))
        man["start"] = t["start"]
        man["power"] = t["power"]
        man["villagers"] = t["villagers"]
    man["label"] = bd["label"]
    man["startLabel"] = bd["startLabel"]
    manifests[key] = man
with open(os.path.join(pack, "scripts", "builds.js"), "w") as f:
    f.write("export const BUILDS = " + json.dumps(manifests) + ";\n")
v = ".".join(map(str, VERSION))
json.dump({
    "format_version": 2,
    "header": {
        "name": "Realm Builds",
        "description": f"Skull Mountain (skullmtn:place), Royal Castle (castle:place), Wizard's Tower (wizard:place). v{v}",
        "uuid": "9d3c6a1e-2b7f-4e58-8a90-1c2d3e4f5a61",
        "version": VERSION,
        "min_engine_version": [1, 26, 60],
    },
    "modules": [
        {"type": "data", "uuid": "9d3c6a1e-2b7f-4e58-8a90-1c2d3e4f5a62", "version": VERSION},
        {"type": "script", "language": "javascript", "uuid": "9d3c6a1e-2b7f-4e58-8a90-1c2d3e4f5a63", "version": VERSION, "entry": "scripts/main.js"},
    ],
    "dependencies": [{"module_name": "@minecraft/server", "version": "2.11.0"}],
}, open(os.path.join(pack, "manifest.json"), "w"), indent=2)
os.makedirs(rel, exist_ok=True)
for f in os.listdir(rel):
    if f.endswith(".mcpack"):
        os.remove(os.path.join(rel, f))
outp = os.path.join(rel, f"RealmBuilds-v{v}.mcpack")
with zipfile.ZipFile(outp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, _, files in os.walk(pack):
        for fn in files:
            p = os.path.join(root, fn)
            z.write(p, os.path.relpath(p, pack))
print("pack:", outp, os.path.getsize(outp) // 1024, "KB;", {k: len(m["tiles"]) for k, m in manifests.items()}, "pieces")
