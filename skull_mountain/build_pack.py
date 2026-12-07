"""Generate Skull Mountain and package it as a behavior pack (.mcpack).

Usage: python build_pack.py <work dir> <release dir>
"""
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = [1, 5, 0]
work, rel = sys.argv[1], sys.argv[2]
gen_out = os.path.join(work, "gen")
subprocess.run([sys.executable, os.path.join(HERE, "gen.py"), gen_out], check=True)

pack = os.path.join(work, "SkullMountain_BP")
shutil.rmtree(pack, ignore_errors=True)
shutil.copytree(os.path.join(HERE, "pack"), pack)
shutil.copytree(os.path.join(gen_out, "structures"), os.path.join(pack, "structures"))
man = json.load(open(os.path.join(gen_out, "manifest.json")))
track = json.load(open(os.path.join(gen_out, "track.json")))
man["start"] = track["start"]
man["power"] = track["power"]
man["villagers"] = track["villagers"]
with open(os.path.join(pack, "scripts", "manifest.js"), "w") as f:
    f.write("export const MANIFEST = " + json.dumps(man) + ";\n")
v = ".".join(map(str, VERSION))
json.dump({
    "format_version": 2,
    "header": {
        "name": "Skull Mountain",
        "description": f"Places the Skull Mountain build: /scriptevent skullmtn:place. v{v}",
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
out = os.path.join(rel, f"SkullMountain-v{v}.mcpack")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, _, files in os.walk(pack):
        for fn in files:
            p = os.path.join(root, fn)
            z.write(p, os.path.relpath(p, pack))
print("pack:", out, os.path.getsize(out) // 1024, "KB")
