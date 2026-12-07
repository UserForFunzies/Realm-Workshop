"""Writes dev/WorkshopDev_BP/scripts/testdata.js: sample blocks and track cells in world coordinates.
Usage: python make_testdata.py <gen out dir> <centre x> <ground y> <centre z>"""
import json, os, sys
import numpy as np
o, CX, GY, CZ = sys.argv[1], *map(int, sys.argv[2:5])
G = np.load(os.path.join(o, "grid.npy")); pal = json.load(open(os.path.join(o, "palette.json")))["palette"]
tp = os.path.join(o, "track.json")
t = json.load(open(tp)) if os.path.exists(tp) else {"cells": [], "start": [0, 1, 0]}
info = json.load(open(os.path.join(o, "info.json")))
C, Y0 = info["C"], info["Y0"]
rng = np.random.default_rng(1)
solid, air = np.argwhere(G > 1), np.argwhere(G == 1)
pick = np.concatenate([solid[rng.choice(len(solid), 2500, replace=False)], air[rng.choice(len(air), 500, replace=False)]])
samples = [[int(x) - C + CX, int(y) - Y0 + GY, int(z) - C + CZ, pal[G[x, y, z]][0]] for x, y, z in pick]
cells = [[c["x"] - C + CX, c["y"] + GY, c["z"] - C + CZ] for c in t["cells"]]
start = [t["start"][0] - C + CX, t["start"][1] + GY, t["start"][2] - C + CZ]
spots_all = json.load(open(os.path.join(o, "spots.json")))
pick_s = rng.choice(len(spots_all), min(4000, len(spots_all)), replace=False)
spots = [[spots_all[i][0] - C + CX, spots_all[i][1] - Y0 + GY, spots_all[i][2] - C + CZ] for i in pick_s]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dev", "WorkshopDev_BP", "scripts", "testdata.js")
open(out, "w").write(f"export const SAMPLES={json.dumps(samples)};\nexport const TRACK={json.dumps(cells)};\nexport const START={json.dumps(start)};\nexport const SPOTS={json.dumps(spots)};\n")
print("start", start, "end", cells[-1] if cells else None, "cells", len(cells), "spots", len(spots_all))
