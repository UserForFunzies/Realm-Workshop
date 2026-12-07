"""Rolling green hills, the pond and stream, winding lanes, and the heightfield the holes are dug into."""
from __future__ import annotations

import math

import numpy as np

from core import AIR, C, DIRT, DX, DZ, G, GRASS, N, STONE, WATER, Y0, b, fbm, log, put, rng

RR = np.hypot(DX, DZ)
R_EDGE = 120 + (fbm((N, N), 24, 2, 401) - 0.5) * 14
S = 2.2 * (fbm((N, N), 30, 3, 402) - 0.5) + 1.0  # gentle meadow
HILLS = [  # (x, z, radius, height, holes facing)
    (C, C - 72, 36, 24, ["S"]),  # the Hill with Bag End
    (C - 72, C - 46, 26, 16, ["S", "E"]),
    (C + 72, C - 46, 26, 16, ["S", "W"]),
    (C - 92, C + 18, 22, 14, ["E", "S"]),
    (C + 94, C + 16, 22, 14, ["W", "S"]),
    (C - 44, C + 2, 18, 12, ["S", "E"]),
    (C + 46, C + 4, 18, 12, ["S", "W"]),
    (C - 38, C - 100, 18, 13, ["S"]),
    (C + 40, C - 100, 18, 13, ["S"]),
    (C - 84, C + 74, 20, 12, ["E"]),  # the barn hill by the pens
]
POND = (C + 46, C + 74, 15)
fbm_edge = fbm((N, N), 5, 2, 404)
YARDS = []  # (x0, x1, z0, z1, h) flattened yards in front of holes
LANES = np.zeros((N, N), np.uint8)  # 1 lane, 2 yard path


def hills():
    log("hills")
    global S
    for (hx, hz, r, h, _) in HILLS:
        d = np.hypot((X_ - hx) / r, (Z_ - hz) / (r * 0.85))
        bump = 1.3 * h * np.clip(np.cos(np.clip(d, 0, 1) * math.pi / 2), 0, None) ** 1.4
        S = np.maximum(S, S * 0 + bump + 1.0)
    # small hummocks between the hills
    S = S + 1.5 * np.clip(fbm((N, N), 12, 2, 403) - 0.55, 0, None) * 6


X_, Z_ = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")


def pond():
    px, pz, pr = POND
    d = np.hypot(X_ - px, Z_ - pz) / pr
    global S
    S = np.where(d < 1.0, np.minimum(S, 1.0 - 3.5 * (1 - d)), S)


def lane(points, width=1.6):
    """A winding lane through the given waypoints (Catmull-Rom between them)."""
    pts = [np.array(p, float) for p in points]
    path = []
    for i in range(len(pts) - 1):
        p0 = pts[max(0, i - 1)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        n = int(np.linalg.norm(p2 - p1) * 2) + 2
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            path.append(q)
    path.append(pts[-1])
    for q in path:
        x0, z0 = int(q[0]), int(q[1])
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                x, z = x0 + dx, z0 + dz
                if 0 <= x < N and 0 <= z < N and math.hypot(x - q[0], z - q[1]) <= width:
                    LANES[x, z] = max(LANES[x, z], 1)
    return path


def fill():
    """Write the terrain: grass over dirt over stone, a ragged edge fading into the land around."""
    log("fill terrain")
    fade = np.clip((R_EDGE - RR) / 14, 0, 1)
    Sh = np.round(S * fade).astype(np.int16)
    inside = RR <= R_EDGE
    for x in range(N):
        for z in range(N):
            if not inside[x, z]:
                continue
            h = int(Sh[x, z])
            G[x, :Y0 + h - 3, z] = STONE
            G[x, max(0, Y0 + h - 3):Y0 + h, z] = DIRT
            G[x, Y0 + h, z] = GRASS
            G[x, Y0 + h + 1:Y0 + 44, z] = AIR
    # the pond: water up to rel 0, sand and clay at the edge
    px, pz, pr = POND
    for x in range(px - pr - 2, px + pr + 3):
        for z in range(pz - pr - 2, pz + pr + 3):
            d = math.hypot(x - px, z - pz) / pr
            h = int(Sh[x, z])
            if d < 1.0 and h < 1:
                for rel in range(h + 1, 1):
                    put(x, rel, z, WATER)
                put(x, h, z, b("sand") if d > 0.75 else b("clay"))
                if 0.3 < d < 0.8 and rng.random() < 0.08:
                    put(x, 1, z, b("waterlily"))
            elif d < 1.25 and rng.random() < 0.15 and h >= 1:
                put(x, h + 1, z, b("reeds", age=0))
                put(x, h + 2, z, b("reeds", age=0))
    return Sh


def ground_h(x, z):
    """Current top of solid ground (rel) at a column."""
    col = G[x, :, z]
    nz = np.nonzero((col != AIR) & (col != 0) & (col != WATER))[0]
    return int(nz[-1]) - Y0 if len(nz) else 0
