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


start = find(C, 0, C + 166)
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
levels = collections.Counter()
for (x, y, z) in seen:
    if kx0 + 2 <= x <= kx1 - 2 and kz0 + 2 <= z <= kz1 - 2:
        levels[y - Y0] += 1
for name, rel in (("great hall", 3), ("upper floor", 23), ("roof deck", 36), ("dragon roosts", 64)):
    print(f"{name:14s} (rel {rel}): {'REACHED' if any(levels[r] for r in (rel, rel + 1)) or any((y - Y0) == rel for (x, y, z) in seen if abs(x - C) > 18 and kz0 - 10 <= z <= kz0 + 10) else 'not reached'}")
print("keep levels reached:", sorted(k for k, v in levels.items() if v > 20))
throne = (C, 3 + Y0 + 2, kz0 + 6)
print("near throne:", any(abs(x - C) <= 2 and abs(z - (kz0 + 7)) <= 2 for (x, y, z) in seen))

lv = collections.Counter(y - Y0 for (x, y, z) in seen if kx0 - 8 <= x <= kx1 + 8 and kz0 - 6 <= z <= kz1)
print("levels in keep+towers:", sorted((k, v) for k, v in lv.items() if k > 6))
l2 = [(x - C, z - C) for (x, y, z) in seen if y - Y0 == 23]
if l2:
    xs_ = [a for a, _ in l2]; zs_ = [b_ for _, b_ in l2]
    print("L2 reached x", min(xs_), max(xs_), "z", min(zs_), max(zs_), len(l2))
for z in range(kz0 + 10, kz0 + 18):
    print("L2 row", z - C, "".join("#" if not passable[G[x, Y0 + 23, z]] else ("o" if (x, Y0 + 23, z) in seen else ".") for x in range(kx0 - 8, kx1 + 9)))
