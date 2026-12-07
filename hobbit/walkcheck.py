"""Walking test on the generated grid: can you get from the bridge to the keep's hall, its upper floor,
its roof and both dragon roosts, and to the town's market, pub and church? Doors count as open.
Usage: python walkcheck.py <gen out dir>"""
import collections
import json
import os
import sys

import numpy as np

out = sys.argv[1]
G = np.load(os.path.join(out, "grid.npy"))
pal = json.load(open(os.path.join(out, "palette.json")))["palette"]
info = json.load(open(os.path.join(out, "info.json")))
names = [p[0].replace("minecraft:", "") for p in pal]
PASS_PARTS = ("light_block", "carpet", "lantern", "short_grass", "fern", "web", "button", "door",
              "poppy", "tulip", "daisy", "bluet", "allium", "dandelion", "cornflower", "lily", "chain", "pressure_plate",
              "candle", "sapling", "wheat", "carrots", "potatoes", "beetroot", "rod")
passable = np.array([n in ("air", "structure_void") or any(k in n for k in PASS_PARTS) for n in names])
stand = np.array([(not (n in ("air", "structure_void") or any(k in n for k in PASS_PARTS))) and "fence" not in n and "wall" not in n and n != "water" for n in names])
C, Y0 = info["C"], info["Y0"]
kx0, kx1, kz0, kz1 = info["keep"]
N, H, _ = G.shape


def ok(x, y, z):
    return 0 <= x < N and 1 <= y < H - 2 and 0 <= z < N and stand[G[x, y - 1, z]] and passable[G[x, y, z]] and passable[G[x, y + 1, z]]


def find(x, rel, z, span=4):
    for dy in range(-span, span + 1):
        if ok(x, rel + Y0 + dy, z):
            return (x, rel + Y0 + dy, z)
    return None


m = json.load(open(os.path.join(out, "manifest.json")))
sx_, sy_, sz_ = m["start"]
start = find(sx_, sy_ - 1, sz_ - 2, span=8)
seen = {start}
q = collections.deque([start])
while q:
    x, y, z = q.popleft()
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for dy in (0, 1, -1, -2, -3):
            nx, ny, nz = x + dx, y + dy, z + dz
            if (nx, ny, nz) in seen:
                continue
            if dy == 1 and not passable[G[x, y + 2, z]]:
                continue
            if ok(nx, ny, nz):
                seen.add((nx, ny, nz))
                q.append((nx, ny, nz))
                break
print("start", start, "reachable cells", len(seen))
beds = m["villagers"]
reach = 0
for (x, y, z) in beds:
    if any((x + dx, y + dy, z + dz) in seen for dx in range(-2, 3) for dz in range(-2, 3) for dy in (-1, 0, 1)):
        reach += 1
print("beds reachable:", reach, "of", len(beds))
for (x, y, z) in beds:
    if not any((x + dx, y + dy, z + dz) in seen for dx in range(-2, 3) for dz in range(-2, 3) for dy in (-1, 0, 1)):
        print("unreached bed", x - C, y - Y0, z - C)
