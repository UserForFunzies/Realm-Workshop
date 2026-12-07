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


start = find(C, 0, C + 70)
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
inside = collections.Counter(y - Y0 for (x, y, z) in seen if (x - C) ** 2 + (z - C) ** 2 <= 9.4 ** 2)
names_ = ["entrance hall", "library", "alchemy lab", "summoning chamber", "treasury", "bedchamber", "scrying room", "observatory"]
for i, f in enumerate(info["floors"]):
    print(f"floor {i} {names_[i]:18s} rel {f}: {'REACHED' if inside[f] > 10 else 'not reached'} ({inside[f]} cells)")
balcony = sum(1 for (x, y, z) in seen if y - Y0 == info["floors"][-1] and 12.5 < ((x - C) ** 2 + (z - C) ** 2) ** 0.5 < 16.5)
print("balcony cells", balcony)
mx = max(y for (x, y, z) in seen if (x - C) ** 2 + (z - C) ** 2 <= 9.4 ** 2)
top = [(x - C, y - Y0, z - C) for (x, y, z) in seen if y == mx and (x - C) ** 2 + (z - C) ** 2 <= 9.4 ** 2]
print("highest", mx - Y0, top[:6])
x, z = top[0][0] + C, top[0][2] + C
for dx in (-1, 0, 1):
    for dz in (-1, 0, 1):
        print(dx, dz, [names[G[x + dx, y, z + dz]][:16] for y in range(mx - 1, mx + 4)])
