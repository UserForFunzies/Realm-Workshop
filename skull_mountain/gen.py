"""Skull Mountain generator.

Builds the whole design as a voxel grid, then writes it as 64x64x64 .mcstructure tiles plus a
placement manifest, preview data and a design report.

Grid: G[x, y, z], 448 x 288 x 448. Grid y = Y0 + rel, where rel 0 is the ground surface block
(the block you stand on). The placer puts rel 0 at the ground under the target point.
The road enters from +z (south), so place it with the south side facing spawn.

Usage: python gen.py <out_dir>
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

from lib import AIR, VOID, Palette, fbm, ridged, write_mcstructure

T0 = time.time()
N = 448
H = 312
Y0 = 40  # deep feet: the mountains reach 40 blocks below the ground level they are placed at
C = N // 2
RF = 218  # footprint radius
CLEAR_TO = 60  # inside the ring, clear old trees/hills up to this rel height
rng = np.random.default_rng(20261201)
P = Palette()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# ----------------------------------------------------------------- blocks
B = {
    n: P(n)
    for n in [
        "stone", "andesite", "tuff", "cobblestone", "mossy_cobblestone", "gravel", "dirt", "coarse_dirt",
        "grass_block", "podzol", "moss_block", "snow", "packed_ice", "cobbled_deepslate", "blackstone",
        "calcite", "polished_blackstone", "polished_blackstone_bricks", "chiseled_polished_blackstone",
        "gilded_blackstone", "gold_block", "raw_gold_block", "spruce_planks", "dark_oak_planks",
        "spruce_fence", "dark_oak_fence", "red_carpet", "black_carpet", "bookshelf", "redstone_block",
        "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks", "web", "short_grass", "fern", "deadbush",
        "glowstone", "shroomlight", "iron_bars", "grass_path", "moss_carpet", "enchanting_table",
        "crying_obsidian", "dripstone_block",
    ]
}
DEEPSLATE = P("deepslate", pillar_axis="y")
BASALT = P("basalt", pillar_axis="y")
BONE = P("bone_block", pillar_axis="y", deprecated=0)
BONE_X = P("bone_block", pillar_axis="x", deprecated=0)
BONE_Z = P("bone_block", pillar_axis="z", deprecated=0)
QUARTZ_PILLAR = P("quartz_pillar", pillar_axis="y")
CHISELED_QUARTZ = P("chiseled_quartz_block", pillar_axis="y")
LOG = {a: P("spruce_log", pillar_axis=a) for a in "xyz"}
DARK_LOG = {a: P("dark_oak_log", pillar_axis=a) for a in "xyz"}
LEAVES = P("spruce_leaves", persistent_bit=True, update_bit=False)
HAY = P("hay_block", pillar_axis="y", deprecated=0)
LANTERN = P("lantern", hanging=False)
LANTERN_HANG = P("lantern", hanging=True)
SOUL_LANTERN = P("soul_lantern", hanging=False)
SOUL_LANTERN_HANG = P("soul_lantern", hanging=True)
CHAIN = P("iron_chain", pillar_axis="y")
SNOW_LAYER = P("snow_layer", height=1, covered_bit=False)
LARGE_FERN_LO = P("large_fern", upper_block_bit=False)
LARGE_FERN_HI = P("large_fern", upper_block_bit=True)
CAMPFIRE = P("campfire", extinguished=False, **{"minecraft:cardinal_direction": "south"})
BUTTON_TOP = P("stone_button", button_pressed_bit=False, facing_direction=1)
GOLD_BUTTON_TOP = P("polished_blackstone_button", button_pressed_bit=False, facing_direction=1)
DIRS = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}
STAIR_DIR = {"E": 0, "W": 1, "S": 2, "N": 3}  # weirdo_direction: the side you climb toward


def stairs(kind: str, d: str, upside: bool = False) -> int:
    return P(kind, weirdo_direction=STAIR_DIR[d], upside_down_bit=upside, **{"minecraft:corner": "none"})


def chest(facing: str) -> int:
    return P("chest", **{"minecraft:cardinal_direction": facing})


def barrel() -> int:
    return P("barrel", facing_direction=1, open_bit=False)


# rail_direction values
RAIL_STRAIGHT = {"N": 0, "S": 0, "E": 1, "W": 1}
RAIL_ASC = {"E": 2, "W": 3, "N": 4, "S": 5}
OPP = {"E": "W", "W": "E", "N": "S", "S": "N"}
RAIL_CURVE = {frozenset("SE"): 6, frozenset("SW"): 7, frozenset("NW"): 8, frozenset("NE"): 9}

G = np.zeros((N, H, N), dtype=np.uint16)
yy = np.arange(H, dtype=np.int16)
xs = np.arange(N)
X, Z = np.meshgrid(xs, xs, indexing="ij")
DX, DZ = (X - C).astype(float), (Z - C).astype(float)
R = np.hypot(DX, DZ)
ANG = np.arctan2(DZ, DX)  # radians, +z (south) = +pi/2
INSIDE = R <= RF


def gy(rel):
    return int(rel) + Y0


def inb(x, y, z):
    return 0 <= x < N and 0 <= y < H and 0 <= z < N


def put(x, y_rel, z, b):
    y = y_rel + Y0
    if inb(x, y, z):
        G[x, y, z] = b


def get(x, y_rel, z):
    y = y_rel + Y0
    return int(G[x, y, z]) if inb(x, y, z) else VOID


def solid(b):
    return b not in (VOID, AIR)


# ----------------------------------------------------------------- terrain heightfield
log("terrain")
PEAK_H = 215.0
CORE_R = 114.0
ang_n = fbm((N, N), 60, 3, 11)
r_eff = R / (0.9 + 0.22 * ang_n)
t_ = np.clip(r_eff / CORE_R, 0, 1)
core = PEAK_H * (0.42 * (1 - t_) ** 1.4 + 0.58 * (1 - t_ ** 1.5))  # steep upper slopes, gentle foot
detail = ridged((N, N), 48, 4, 12)
wcore = np.clip(core / 60, 0, 1) * (1 - np.clip((core - 185) / 30, 0, 1))
gully = np.sin(ANG * 11 + fbm((N, N), 40, 3, 13) * 8) * 6 * np.clip(core / 50, 0, 1) * np.clip((200 - core) / 60, 0, 1)
core = core + (detail - 0.45) * 34 * wcore + gully
core = np.where(core > 0, core, 0)

RING_R = 150.0
ring = np.zeros((N, N))
PEAKS = []
for i in range(8):
    a = math.radians(22.5 + 45 * i) + rng.uniform(-0.08, 0.08)
    pr = RING_R + rng.uniform(-10, 10)
    px, pz = C + pr * math.cos(a), C + pr * math.sin(a)
    ph = rng.uniform(88, 128)
    rb = rng.uniform(44, 56)
    PEAKS.append((px, pz, ph, rb))
    d = np.hypot(X - px, Z - pz) / rb
    ring = np.maximum(ring, ph * np.clip(1 - d, 0, None) ** 1.35)
band_n = fbm((N, N), 50, 3, 21)
band = 52 * (0.65 + 0.7 * band_n) * np.clip(1 - ((R - RING_R) / 42) ** 2, 0, None)
ring = np.maximum(ring, band)
ring = ring + (ridged((N, N), 36, 4, 22) - 0.45) * 26 * np.clip(ring / 45, 0, 1)
ring = np.where(ring > 0, ring, 0)

valley = 4.0 * fbm((N, N), 45, 3, 31)
S = np.maximum(np.maximum(core, ring), valley)
# the outer edge follows the mountains' own feet; a ragged safety limit keeps it inside the grid
edge_n = fbm((N, N), 40, 3, 91)
RF_EFF = RF - 6 - 20 * edge_n
_t = np.clip((RF_EFF - R) / 55, 0, 1)
FADE = _t * _t * (3 - 2 * _t)  # smooth: the outer slopes ease down to the ground over ~55 blocks
S = S * FADE
S = np.minimum(S, np.maximum(0, RF_EFF - R) * 2.5)  # never a tall step at the very edge
MASS = np.maximum(core, ring) * FADE

# --- road: from the south edge through the pass to the foot of the central mountain
ROAD_END_Z = C + 103


def road_x(z):
    return C + 9 * math.sin((z - C) / 23.0) * (1 if z > C + 112 else (z - ROAD_END_Z) / 9.0 if z > ROAD_END_Z else 0)


road_pts = [(road_x(z), z) for z in range(N - 1, ROAD_END_Z - 1, -1)]
road_d = np.full((N, N), 1e9)
for rx, rz in road_pts:
    zi = int(rz)
    lo, hi = max(0, int(rx) - 40), min(N, int(rx) + 41)
    for dz in range(-40, 41):
        z2 = zi + dz
        if 0 <= z2 < N:
            seg = np.hypot(xs[lo:hi] - rx, dz)
            road_d[lo:hi, z2] = np.minimum(road_d[lo:hi, z2], seg)
canyon = np.maximum(0, road_d - 3.5) * 1.9 + np.maximum(0, road_d - 14) * 1.5
S = np.minimum(S, np.where(Z > ROAD_END_Z - 6, canyon, 1e9))

# --- base camp clearing at the road end, where the mine-cart track starts
CAMP = (C + 6, C + 101)
camp_d = np.hypot(X - CAMP[0], Z - CAMP[1])
S = np.where(camp_d < 13, 0, np.minimum(S, np.where(camp_d < 40, (camp_d - 13) * 1.3, 1e9)))

# --- skull placement (front faces +z): perched on the summit, with a sheer drop below the mouth
S0 = 138  # rel height of the bottom of the jaw
ZC = C + 10  # skull centre z
sk_d = np.hypot((X - C) / 30.0, (Z - (ZC - 8)) / 34.0)
summit_n = fbm((N, N), 10, 3, 74)
# the summit is cut down to a rocky seat for the skull; the back of the head rests in a low crest
tier_edge = 1.38 + (summit_n - 0.5) * 0.12
# The skull sits in a notch in the mountain: a flat plateau (two garden ledges) around its base,
# the hillside rising behind it so the back of the head is buried, and rock rising around the rim.
plateau = S0 + 12 + np.where(sk_d > tier_edge, 1, 0)  # level with the mouth floor: the jaw is buried
rim = S0 + 8 + np.clip(sk_d - 1.85, 0, None) * 60 + (summit_n - 0.5) * 6
back_r = ridged((N, N), 12, 3, 76)
back = S0 + 4 + np.clip((ZC - 2) - Z, 0, None) * 1.45 + (back_r - 0.5) * 10
target = np.maximum(np.maximum(plateau, rim), np.where(Z < ZC - 2, back, 0))
S = np.where(sk_d < 3.2, np.minimum(S, target), S)
PLATEAU = (sk_d < 1.85) & ~((Z - ZC > 22) & (np.abs(X - C) < 22 + (Z - ZC - 22) * 0.9)) & (Z >= ZC - 2)
S = np.where(PLATEAU, np.maximum(S, plateau), S)  # fill any low spots so the plateau is solid
# below the plateau's edge the mountain falls away as a steep, rocky shoulder instead of a sheer column
shoulder = plateau - np.clip(sk_d - 1.85, 0, None) * 75 - np.clip(sk_d - 1.85, 0, None) ** 2 * 40 + (back_r - 0.5) * 10
_fr = (Z - ZC > 22) & (np.abs(X - C) < 22 + (Z - ZC - 22) * 0.9)
S = np.where((sk_d < 4.5) & ~_fr, np.maximum(S, shoulder), S)
SEAT = sk_d < 1.0
# in front of the face the mountain falls away: a gorge that widens and drops toward the south
front = (Z - ZC > 22) & (np.abs(X - C) < 22 + (Z - ZC - 22) * 0.9)
front_r = ridged((N, N), 14, 3, 75)
S = np.where(front, np.minimum(S, S0 - 34 - (Z - ZC - 22) * 1.25 + (front_r - 0.45) * 26 + (summit_n - 0.5) * 8), S)
COVER = (sk_d < 2.0) & ~front
Sf = S.copy()
S = np.round(S).astype(np.int16)
S[~INSIDE] = 0
gx_, gz_ = np.gradient(Sf)
SLOPE = np.hypot(gx_, gz_)
ZONE_CORE = (core >= ring) & (core > 6)
log("heightfield done; max", int(S.max()))

# ----------------------------------------------------------------- fill columns
log("fill")
off = (fbm((N, N), 30, 2, 41) * 9).astype(np.int16)
mat_n = fbm((N, N), 18, 3, 42)
mat_n2 = fbm((N, N), 9, 2, 43)
top = np.full((N, N), B["grass_block"], dtype=np.uint16)
low = S < 34
# valley / lower slopes
top[low] = np.where(mat_n[low] > 0.66, B["podzol"], np.where(mat_n2[low] > 0.78, B["coarse_dirt"], B["grass_block"]))
steep = SLOPE > 1.25
mid = (S >= 34) & (S < 98)
top[mid & ~steep] = np.where(mat_n2[mid & ~steep] > 0.55, B["coarse_dirt"], np.where(mat_n[mid & ~steep] > 0.5, B["gravel"], B["grass_block"]))
top[mid & steep] = np.where(mat_n2[mid & steep] > 0.5, B["andesite"], B["stone"])
hi = S >= 98
top[hi & ~steep] = B["snow"]
top[hi & steep] = np.where(mat_n2[hi & steep] > 0.6, B["packed_ice"], B["stone"])
# the central mountain is darker
cz = ZONE_CORE & (S >= 22)
ct = np.where(mat_n2 > 0.62, B["tuff"], np.where(mat_n > 0.55, B["cobbled_deepslate"], DEEPSLATE))
ct = np.where((S > 150) & (mat_n2 < 0.35), B["blackstone"], ct)
ct = np.where((~steep) & (S < 70) & (mat_n > 0.45), B["coarse_dirt"], ct)
ct = np.where((~steep) & (S >= 170), B["snow"], ct)
top[cz] = ct[cz]
top[S >= 112] = np.where(steep[S >= 112], top[S >= 112], B["snow"])
# the rock over the skull is overgrown, not snowy
green = COVER & ~steep
top[green] = np.where(mat_n2[green] > 0.55, B["moss_block"], np.where(mat_n[green] > 0.6, B["podzol"], B["grass_block"]))
top[COVER & steep] = np.where(mat_n2[COVER & steep] > 0.5, B["mossy_cobblestone"], B["stone"])
# road surface
road_core = (road_d <= 2.2) & (Z >= ROAD_END_Z - 2)
road_edge = (road_d <= 3.4) & (Z >= ROAD_END_Z - 2) & ~road_core
top[road_core] = B["grass_path"]
top[road_edge] = np.where(mat_n2[road_edge] > 0.5, B["coarse_dirt"], B["gravel"])
S[road_core | road_edge] = 0
top[camp_d < 7] = np.where(mat_n2[camp_d < 7] > 0.45, B["coarse_dirt"], B["grass_path"])

ROCK_RING = np.array([B["stone"], B["andesite"], B["stone"], B["stone"], B["tuff"], B["stone"]], dtype=np.uint16)
ROCK_CORE = np.array([DEEPSLATE, DEEPSLATE, B["tuff"], DEEPSLATE, B["cobbled_deepslate"], BASALT], dtype=np.uint16)
SUB = {B["grass_block"]: B["dirt"], B["podzol"]: B["dirt"], B["coarse_dirt"]: B["dirt"], B["grass_path"]: B["dirt"]}

surf = (S + Y0).astype(np.int16)
INNER = R < RING_R - 25
PASS = (road_d < 16) & (Z > C + 100) & (MASS > 2)  # the road ends at the mountains' outer foot
WRITE = INSIDE & (INNER | (S >= 1) | PASS)
CLEAR_H = np.where(INNER, np.maximum(S + 1, CLEAR_TO), np.where(PASS, S + 30, S)).astype(np.int16)
for x in range(N):
    col_in = WRITE[x]
    if not col_in.any():
        continue
    s = surf[x][None, :]  # (1, N)
    y = yy[:, None]  # (H, 1)
    rel = y - Y0
    depth = s - y
    strata = ((rel + off[x][None, :] + (mat_n2[x][None, :] * 7).astype(np.int16) + (yy[:, None] * 7 // 3 + x) % 3) // 4) % 6
    rock = np.where(ZONE_CORE[x][None, :], ROCK_CORE[strata], ROCK_RING[strata])
    rock = np.where(rel < -2, B["stone"], rock)
    t = top[x][None, :]
    sub = np.vectorize(lambda v: SUB.get(int(v), int(v)), otypes=[np.uint16])(top[x])[None, :]
    col = np.where(depth == 0, t, np.where((depth > 0) & (depth <= 3), np.where(sub == t, rock, sub), rock))
    col = np.where(depth < 0, np.where(rel <= CLEAR_H[x][None, :], AIR, VOID), col)
    col = np.where(col_in[None, :], col, VOID)
    G[x] = col.astype(np.uint16)
log("fill done")

# ----------------------------------------------------------------- overhang, spires and crags
log("overhang")
n_xy = fbm((N, H), 6, 3, 81)
n_zy = fbm((N, H), 6, 3, 82)
n_xz = fbm((N, N), 6, 3, 83)
big_xy = fbm((N, H), 12, 3, 84)
# undercut below the jaw: the face under the skull leans back as it goes down, with a ragged,
# uneven surface (bulges and bays), so jumping out of the mouth is a sheer, overhung drop
uc = 0
for x in range(C - 46, C + 47):
    u = x - C
    for rel in range(S0 - 45, S0 + 2):
        depth = S0 + 2 - rel
        y = gy(rel)
        lean = min(8, depth * 0.15) + (big_xy[x, y] - 0.5) * 8 + (n_xy[x, y] - 0.5) * 3
        half_w = 20 + depth * 0.3 + (n_zy[(x * 7) % N, y] - 0.5) * 10
        if abs(u) >= half_w:
            continue
        z0 = ZC + int(round(30 - lean))
        for z in range(max(z0, ZC + 20), ZC + 75):
            if G[x, y, z] not in (AIR, VOID):
                G[x, y, z] = AIR
                uc += 1
log("undercut", uc)
# rock spires and pinnacles rising out of the drop in front of the skull; the lane straight out of
# the mouth stays clear for dragons
ROCKS = np.array([DEEPSLATE, B["cobbled_deepslate"], B["tuff"], B["andesite"], BASALT, B["stone"]], dtype=np.uint16)
spires = 0
for _ in range(400):
    if spires >= 16:
        break
    sx = C + int(rng.integers(-60, 61))
    sz = ZC + int(rng.integers(24, 92))
    if not (0 <= sx < N and 0 <= sz < N) or not INSIDE[sx, sz] or road_d[sx, sz] < 12 or camp_d[sx, sz] < 24:
        continue
    colm = G[sx, :, sz]
    nzs = np.nonzero((colm != AIR) & (colm != VOID))[0]
    if not len(nzs):
        continue
    base = int(nzs.max()) - Y0  # the real ground under the spire
    lane = abs(sx - C) < 20
    top_lim = S0 - 16 if lane else S0 + 4
    hgt = int(rng.integers(18, 52))
    top_rel = min(base + hgt, top_lim)
    if top_rel - base < 12:
        continue
    r0 = rng.uniform(3.5, 7.0)
    lean_x, lean_z = rng.uniform(-0.12, 0.12), rng.uniform(-0.08, 0.15)
    for rel in range(base - 6, top_rel + 1):
        t = (rel - base) / max(1, top_rel - base)
        r = r0 * max(0.0, 1 - t) ** 0.7 + 0.6
        cx_ = sx + lean_x * (rel - base)
        cz_ = sz + lean_z * (rel - base)
        y = gy(rel)
        for dx in range(-8, 9):
            for dz in range(-8, 9):
                xx, zz = int(round(cx_)) + dx, int(round(cz_)) + dz
                if not (0 <= xx < N and 0 <= zz < N):
                    continue
                if math.hypot(dx, dz) <= r + (n_xy[xx, y] - 0.5) * 2.2:
                    G[xx, y, zz] = ROCKS[(rel // 3 + dx + dz) % len(ROCKS)]
    spires += 1
log("spires", spires)

# crags: pits and knobs on every exposed rock face of the central mountain (fake 3D noise from
# three 2D noise planes), so no cliff is a flat wall
log("crags")
is_rock = np.zeros(len(P.entries) + 64, bool)
for nm in ("deepslate", "cobbled_deepslate", "tuff", "andesite", "basalt", "stone", "blackstone"):
    for i, (n_, st) in enumerate(P.entries):
        if n_ == "minecraft:" + nm:
            is_rock[i] = True
core_zone = ZONE_CORE & (R < 120) & (road_d > 8) & (camp_d > 18)
for x in range(1, N - 1):
    if not core_zone[x].any():
        continue
    n3 = (n_xy[x][:, None] + n_zy[:, :].T + n_xz[x][None, :]) / 3.0  # (H, N)
    col = G[x]
    solid_ = (col != AIR) & (col != VOID)
    air_nb = np.zeros_like(solid_)
    air_nb[1:, :] |= (col[:-1, :] == AIR)
    air_nb[:-1, :] |= (col[1:, :] == AIR)
    air_nb[:, 1:] |= (col[:, :-1] == AIR)
    air_nb[:, :-1] |= (col[:, 1:] == AIR)
    side = (G[x - 1] == AIR) | (G[x + 1] == AIR)
    exposed = solid_ & (air_nb | side) & is_rock[col]
    zone = core_zone[x][None, :] & (yy[:, None] > Y0 + 20)
    pits = exposed & zone & (n3 > 0.56)
    col[pits] = AIR
    knobs = (col == AIR) & zone & (n3 < 0.4) & (np.roll(solid_, 1, axis=1) | np.roll(solid_, -1, axis=1) | side)
    knobs &= ~((yy[:, None] - Y0) > (S[x][None, :] + 3))
    pick = ((n3 * 97).astype(int)) % len(ROCKS)
    col[knobs] = ROCKS[pick[knobs]]
    G[x] = col
log("crags done")
# nothing may float: drop any piece of rock that isn't connected to the ground
from scipy import ndimage as _nd
_solid = (G != AIR) & (G != VOID)
_lab, _n = _nd.label(_solid)
_keep = np.unique(_lab[:, :2, :])
_float = _solid & ~np.isin(_lab, _keep)
G[_float] = AIR
log("removed floating rock:", int(_float.sum()), "blocks")

# ----------------------------------------------------------------- the skull
log("skull")
SX0, SX1 = C - 52, C + 53
SZ0, SZ1 = ZC - 52, ZC + 45
SV0, SV1 = -6, 92
uu = np.arange(SX0, SX1)[:, None, None] - C
vv = np.arange(SV0, SV1)[None, :, None].astype(float)
ww = np.arange(SZ0, SZ1)[None, None, :] - ZC
U, V, W = np.broadcast_arrays(uu.astype(float), vv, ww.astype(float))
AU = np.abs(U)


def sd_ell(c, r, u=None):
    u = U if u is None else u
    px, py, pz = (u - c[0]) / r[0], (V - c[1]) / r[1], (W - c[2]) / r[2]
    k0 = np.sqrt(px * px + py * py + pz * pz)
    k1 = np.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def sd_rbox(c, b, rr):
    qx, qy, qz = np.abs(U - c[0]) - b[0], np.abs(V - c[1]) - b[1], np.abs(W - c[2]) - b[2]
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - rr


def sd_cap(a, b, r, u=None):
    """Capsule from a to b, radius tapering r[0] -> r[1]. u=AU mirrors it to both sides."""
    u = U if u is None else u
    pax, pay, paz = u - a[0], V - a[1], W - a[2]
    bax, bay, baz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    h = np.clip((pax * bax + pay * bay + paz * baz) / (bax * bax + bay * bay + baz * baz), 0, 1)
    d = np.sqrt((pax - bax * h) ** 2 + (pay - bay * h) ** 2 + (paz - baz * h) ** 2)
    return d - (r[0] + (r[1] - r[0]) * h)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


# A low, long cranium, heavy angry brows, sharp cheekbones, sunken cheeks and temples,
# a dropped jaw and swept-back horns. The face points +w (south).
# Base shape (sets the inside): a big round cranium, the skull base behind, the face and jaw in front.
cran = sd_ell((0, 42, -8), (28, 28, 34))
occiput = sd_ell((0, 24, -16), (25, 17, 25))
face = smin(sd_ell((0, 25, 15), (17, 12, 14)), sd_rbox((0, 20, 21), (11, 3, 8), 3), 4)  # tapers to the teeth
cheek = sd_ell((19, 27, 20), (6, 5, 7), AU)
jaw = smin(sd_ell((0, 6, 13), (15.5, 6.5, 15)), sd_rbox((0, 8, 12), (13, 4, 13), 2), 3)
chin = sd_ell((0, 4, 27), (8, 5, 5))
rami = sd_cap((19, 5, 0), (22, 22, -4), (3.5, 3.0), AU)
sdf = smin(cran, occiput, 8)
sdf = smin(sdf, face, 6)
sdf = smin(sdf, cheek, 3)
sdf = smin(sdf, jaw, 3)
sdf = smin(sdf, chin, 3)
sdf = smin(sdf, rami, 3)
# Surface detail (outside only): scowling brow ridges, cheekbone arches with a hollow behind them,
# sunken temples and cheeks, a ridge down the middle of the forehead.
brow = sd_cap((4, 38, 29.5), (20, 43.5, 25.5), (2.8, 2.2), AU)
arch = sd_cap((21, 27, 14), (24.5, 29, -6), (1.8, 1.6), AU)
fossa = sd_ell((24.5, 33, 3), (4.5, 6, 8), AU)
hollow_cheek = sd_ell((18, 17, 24), (5, 4, 6), AU)
crest = sd_cap((0, 46, 26), (0, 62, 6), (1.6, 1.2))
# deep socket bowls around each eye and the nose, so the holes sit far back under the brow
bowl = sd_ell((14.3, 33.0, 24.0), (11.5, 8.5, 7.0), AU)
nbowl = sd_ell((0, 28.5, 27.0), (5.5, 6.5, 4.0))
dsdf = smax(sdf, -bowl, 2.5)
dsdf = smax(dsdf, -nbowl, 2)
dsdf = smax(dsdf, -fossa, 2)
dsdf = smax(dsdf, -hollow_cheek, 2)
# bone surface relief: lumps, plates and grooves 1-2 blocks deep (fake 3D noise from three planes)
_su, _sv, _sw = SX1 - SX0, SV1 - SV0, SZ1 - SZ0
rel_n = (fbm((_su, _sv), 3.5, 2, 61)[:, :, None] + fbm((_sw, _sv), 3.5, 2, 62).T[None, :, :] + fbm((_su, _sw), 3.5, 2, 63)[:, None, :]) / 3
plate = (ridged((_su, _sv), 7, 2, 64)[:, :, None] + ridged((_su, _sw), 7, 2, 65)[:, None, :]) / 2
dsdf = dsdf + (rel_n - 0.5) * 3.2 - (plate - 0.4) * 1.2
# ridges added after the bowls, so they overhang them
dsdf = smin(dsdf, brow, 2)
dsdf = smin(dsdf, arch, 1.5)
dsdf = np.minimum(dsdf, crest)
HOLLOW = sdf < -3.0
# keep a solid wall of at least 1.5 blocks inside every recess
SOLID = (dsdf < 0) | ((sdf < -1.5) & ~HOLLOW)

# floors (rel to S0): F1 walk level 13, F2 walk 27, F3 walk 44
F1, F2, F3 = 13, 27, 44


def in_quad(u, v, pts):
    inside = np.ones(np.broadcast(u, v).shape, bool)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        inside &= (x2 - x1) * (v - y1) - (y2 - y1) * (u - x1) >= 0
    return inside


# eyes: slanted sockets, low at the nose and high at the outside (counterclockwise points)
# big rounded sockets, the inner top corner pulled down a little (a scowl)
eyes = ((np.abs(AU - 14.3) / 8.3) ** 3 + (np.abs(V - 35.0) / 8.0) ** 3 <= 1) & (V >= F2) & (W > 4 + np.clip(AU - 12, 0, None) * 1.2)
eyes &= (V <= 42.0 - np.clip(23.6 - AU, 0, 18) * 0.3) & (AU >= 6.5)
sockets = np.zeros(U.shape, bool)
nose = (V >= 24) & (V <= 33) & (AU <= np.minimum((33 - V) * 0.5 + 0.5, 4.0)) & (W > 12) & ~((AU < 0.6) & (V < 29))
mouth = (AU <= 11.5) & (V >= F1) & (V <= 22) & (W > -2)
OPEN = eyes | nose | mouth
SOLID &= ~OPEN
HOLLOW |= (eyes | nose | mouth) & (dsdf < 0)

# square stairwell around a pillar at the back centre
STW = -9
WELL = np.maximum(AU, np.abs(W - STW)) <= 5


def cheb(du, dw):
    return max(abs(du), abs(dw))


# materials: white bone that is brighter on top and greyer underneath, suture lines on the cranium,
# and dark stone lining every hole so the sockets, nose and mouth read as deep black holes
skull_noise = fbm((SX1 - SX0, SZ1 - SZ0), 7, 3, 51)
sn = skull_noise[:, None, :]
gu_, gy_, gw_ = np.gradient(dsdf)
gl = np.sqrt(gu_ ** 2 + gy_ ** 2 + gw_ ** 2) + 1e-6
NY = gy_ / gl
# shading: how enclosed each block is (creases and recesses are darker), plus light from above
occ_src = (dsdf < 0).astype(np.float32)
cs = np.pad(occ_src, 3).cumsum(0).cumsum(1).cumsum(2)
k_ = 5
occ = (cs[k_:, k_:, k_:] - cs[:-k_, k_:, k_:] - cs[k_:, :-k_, k_:] - cs[k_:, k_:, :-k_]
       + cs[:-k_, :-k_, k_:] + cs[:-k_, k_:, :-k_] + cs[k_:, :-k_, :-k_] - cs[:-k_, :-k_, :-k_])
occ = occ[: _su, : _sv, : _sw] / float(k_ ** 3)
rnd = np.random.default_rng(66).random(U.shape)
shade = occ * 1.6 - NY * 0.35 + rnd * 0.3
TIERS = [
    [P("smooth_quartz"), B["calcite"], B["calcite"]],
    [P("bone_block", pillar_axis="y", deprecated=0), B["calcite"], P("smooth_quartz")],
    [P("bone_block", pillar_axis="y", deprecated=0), P("diorite"), B["calcite"]],
    [P("diorite"), P("polished_diorite"), P("bone_block", pillar_axis="y", deprecated=0)],
    [P("polished_andesite"), P("diorite"), B["tuff"]],
]
cuts = [0.78, 0.92, 1.04, 1.16]
tier = np.digitize(shade, cuts)
pick3 = (rnd * 3).astype(int) % 3
LUT_T = np.array(TIERS, dtype=np.uint16)
skull_mat = LUT_T[tier, pick3]
coronal = (np.abs(W - (5 + 1.4 * np.sin(U * 0.9))) < 0.55) & (V > 46)
sagittal = (np.abs(U - 1.1 * np.sin(W * 0.8)) < 0.55) & (V > 50) & (W < 5)
lambdoid = (np.abs(W - (-30 + 0.35 * AU + 1.2 * np.sin(U * 0.8))) < 0.55) & (V > 30)
sutures = (coronal | sagittal | lambdoid) & (dsdf > -1.2)
skull_mat = np.where(sutures, P("polished_andesite"), skull_mat)
chips = (fbm((SX1 - SX0, SZ1 - SZ0), 3, 2, 52)[:, None, :] > 0.8) & ((V.astype(int) * 7 + U.astype(int) * 3) % 11 == 0)
skull_mat = np.where(chips, B["tuff"], skull_mat)
near_holes = np.zeros(U.shape, bool)
holes = eyes | nose | mouth
for d in range(1, 3):
    for ax in (0, 1, 2):
        near_holes |= np.roll(holes, d, axis=ax) | np.roll(holes, -d, axis=ax)
skull_mat = np.where(near_holes & (dsdf < -1.0), np.where(sn > 0.5, B["blackstone"], P("polished_deepslate")), skull_mat)

shell = SOLID & ~HOLLOW
inner = SOLID & (sdf >= -3.0) & (sdf < -2.0)

sub = G[SX0:SX1, gy(S0 + SV0):gy(S0 + SV1), SZ0:SZ1]
sub[SOLID | HOLLOW] = AIR
sub[shell] = skull_mat[shell]
lining = inner & ~OPEN
pil = lining & (((U.astype(int) % 6) == 0) | ((W.astype(int) % 6) == 0))
sub[lining] = B["polished_blackstone_bricks"]
sub[pil] = QUARTZ_PILLAR
trim = lining & np.isin(V.astype(int), [F1, F1 + 10, F2, F2 + 13, F3, F3 + 9])
sub[trim] = B["gold_block"]
# behind the eyes, nose and mouth everything is dark stone so the holes look deep from outside
DARK_BAY = (W > 4) & (((V >= F2 - 2) & (AU >= 3) & (AU <= 27)) | ((V < F2 - 2) & (AU <= 16) & (W > 12)))
sub[lining & DARK_BAY] = B["blackstone"]

fl1 = HOLLOW & (V < F1)
sub[fl1] = B["polished_blackstone"]
for fv in (F2, F3):
    slab = HOLLOW & ((V == fv - 1) | (V == fv - 2)) & ~WELL
    sub[slab] = B["polished_blackstone_bricks"]
    under = slab & (V == fv - 2) & ((U.astype(int) % 5 == 0) | (W.astype(int) % 5 == 0))
    sub[under] = B["gilded_blackstone"]
FROG = P("ochre_froglight", pillar_axis="y")


def floor_pattern(fv):
    top_mask = HOLLOW & (V == fv - 1) & ~WELL & ~OPEN
    checker = ((U.astype(int) + W.astype(int)) % 2 == 0)
    sub[top_mask & checker] = B["polished_blackstone"]
    sub[top_mask & ~checker] = B["chiseled_polished_blackstone"]
    near_wall = top_mask & (sdf >= -5.0) & (sdf < -4.0)
    sub[near_wall] = B["gold_block"]
    sub[top_mask & DARK_BAY & ((fv == F2) | (W > 12))] = B["polished_blackstone"]
    ring = np.maximum(AU, np.abs(W - STW)) == 6
    sub[top_mask & ring] = B["gold_block"]
    # glowing inlays on a 6-block grid keep every floor lit
    inlay = top_mask & (U.astype(int) % 6 == 3) & (W.astype(int) % 6 == 3) & (sdf < -5.0)
    if fv == F2:
        bay = (AU >= 2) & (AU <= 26) & (W > -2)
        sub[inlay & ~bay] = FROG
        glow = HOLLOW & (V == fv + 4) & bay & (U.astype(int) % 6 == 3) & (W.astype(int) % 6 == 3)
        sub[glow & (sub == AIR)] = P("light_block_8")
    else:
        sub[inlay] = FROG


for fv in (F1, F2, F3):
    floor_pattern(fv)

# Round off the outside with stairs and slabs so the bone reads as curves, not steps.
log("skull smoothing")
NU, NW = gu_ / gl, gw_ / gl
outside = (dsdf >= 0) & (dsdf < 0.95) & ~OPEN & ~near_holes
shell_now = SOLID & ~HOLLOW
below_solid = np.zeros(U.shape, bool); below_solid[:, 1:, :] = shell_now[:, :-1, :]
above_solid = np.zeros(U.shape, bool); above_solid[:, :-1, :] = shell_now[:, 1:, :]


def facing(nu, nw):
    """Direction of the stair's tall side: toward the inside of the skull (against the normal)."""
    if abs(nu) >= abs(nw):
        return "W" if nu > 0 else "E"
    return "N" if nw > 0 else "S"


smooth_n = 0
for (i, j, k) in np.argwhere(outside & (below_solid | above_solid)):
    if sub[i, j, k] != AIR:
        continue
    ny, nu, nw = NY[i, j, k], NU[i, j, k], NW[i, j, k]
    light_side = ny > 0
    kind = "smooth_quartz" if light_side else "polished_diorite"
    if ny > 0.8 and below_solid[i, j, k]:
        sub[i, j, k] = P(kind + "_slab", **{"minecraft:vertical_half": "bottom"})
    elif ny > 0.25 and below_solid[i, j, k]:
        sub[i, j, k] = stairs(kind + "_stairs", facing(nu, nw))
    elif ny < -0.8 and above_solid[i, j, k]:
        sub[i, j, k] = P(kind + "_slab", **{"minecraft:vertical_half": "top"})
    elif ny < -0.25 and above_solid[i, j, k]:
        sub[i, j, k] = stairs(kind + "_stairs", facing(nu, nw), upside=True)
    else:
        continue
    smooth_n += 1
log("skull smoothing:", smooth_n, "stairs and slabs")
G[SX0:SX1, gy(S0 + SV0):gy(S0 + SV1), SZ0:SZ1] = sub


def sk(u, v, w):
    return (C + u, S0 + v, ZC + w)


def sput(u, v, w, b):
    x, y, z = sk(u, v, w)
    put(x, y, z, b)


def sget(u, v, w):
    x, y, z = sk(u, v, w)
    return get(x, y, z)


def is_hollow(u, v, w):
    i, j, k = u + C - SX0, v - SV0, w + ZC - SZ0
    if 0 <= i < SX1 - SX0 and 0 <= j < SV1 - SV0 and 0 <= k < SZ1 - SZ0:
        return bool(HOLLOW[i, j, k])
    return False


def sdf_at(u, v, w):
    i, j, k = u + C - SX0, v - SV0, w + ZC - SZ0
    if 0 <= i < SX1 - SX0 and 0 <= j < SV1 - SV0 and 0 <= k < SZ1 - SZ0:
        return float(dsdf[i, j, k])
    return 99.0


def front_w(u, v):
    for w in range(44, -10, -1):
        if sdf_at(u, v, w) < 0 and not (sget(u, v, w) == AIR):
            return w
    return None


# teeth: separate teeth with gaps; fangs are 2 wide and taper to a wall-post point.
# The middle 15 blocks of the mouth stay clear enough for a dragon.
TOOTH = P("diorite_wall", wall_post_bit=True, wall_connection_type_east="none", wall_connection_type_west="none",
          wall_connection_type_north="none", wall_connection_type_south="none")
TOOTH_Q = P("smooth_quartz")
for u in range(-11, 12):
    au = abs(u)
    fw = front_w(u, 23)
    if fw is None:
        continue
    if au in (8, 9):
        length, body = 7, 5  # fangs
    elif au == 10 or au == 11:
        length, body = 4, 2
    elif au % 2 == 0:
        length, body = 2, 1  # incisors, with a gap between each
    else:
        continue
    for k in range(length):
        v = 22 - k
        b = TOOTH_Q if k < body else TOOTH
        sput(u, v, fw - 1, b)
        if au in (8, 9) and k < body - 1:
            sput(u, v, fw - 2, TOOTH_Q)
for u in (-11, -10, 10, 11):
    fwl = front_w(u, 11)
    if fwl is None:
        continue
    for k in range(3):
        sput(u, F1 + k, fwl, TOOTH_Q if k < 2 else TOOTH)

# ----------------------------------------------------------------- square staircase
log("staircase")
CORNERS = [(4, 4), (4, -4), (-4, -4), (-4, 4)]


def side_cells(k):
    """Cells of side k (between corner k and k+1): list of (along index 0..4, [(du, dw) x3]), travel dir."""
    (u0, w0), (u1, w1) = CORNERS[k], CORNERS[(k + 1) % 4]
    du, dw = int(np.sign(u1 - u0)), int(np.sign(w1 - w0))
    d = "E" if du > 0 else "W" if du < 0 else ("S" if dw > 0 else "N")
    out = []
    for j in range(5):
        a = -2 + j  # along coordinate from -2..2 in travel order
        if du:
            cu = a * du
            cells_ = [(cu, int(np.sign(w0)) * p) for p in (3, 4, 5)]
        else:
            cw = a * dw
            cells_ = [(int(np.sign(u0)) * p, cw) for p in (3, 4, 5)]
        out.append(cells_)
    return out, d


def landing_cells(k):
    su, sw = int(np.sign(CORNERS[k][0])), int(np.sign(CORNERS[k][1]))
    return [(su * a, sw * b) for a in (3, 4, 5) for b in (3, 4, 5)]


def outer_rail(cells_):
    """Railing cells one block outside the stair band."""
    res = set()
    for (du, dw) in cells_:
        for (eu, ew) in ((du + 1, dw), (du - 1, dw), (du, dw + 1), (du, dw - 1), (du + 1, dw + 1), (du - 1, dw - 1), (du + 1, dw - 1), (du - 1, dw + 1)):
            if cheb(eu, ew) == 6:
                res.add((eu, ew))
    return res


walked = []  # (cells, walk level) for railings
exits = {}  # floor walk level -> corner index where the stairs arrive
h = F1
k = 0
for target in (F2, F3):
    while h < target:
        side, d = side_cells(k % 4)
        steps = min(5, target - h)
        for j, cells_ in enumerate(side):
            if j < steps:
                v = h + j
                for (du, dw) in cells_:
                    sput(du, v, STW + dw, stairs("polished_blackstone_brick_stairs", d))
                    edge = abs(du) == 5 or abs(dw) == 5
                    sput(du, v - 1, STW + dw, B["gold_block"] if edge else B["polished_blackstone_bricks"])
                walked.append((cells_, v + 1))
            else:
                v = h + steps - 1
                for (du, dw) in cells_:
                    sput(du, v, STW + dw, B["polished_blackstone_bricks"])
                walked.append((cells_, v + 1))
        h += steps
        k += 1
        lc = landing_cells(k % 4)
        cu, cw = CORNERS[k % 4]
        for (du, dw) in lc:
            sput(du, h - 1, STW + dw, FROG if (du, dw) == (cu, cw) else B["polished_blackstone"])
        walked.append((lc, h))
    exits[target] = k % 4
# pillar from the F1 floor to the ceiling
top_v = F3
while is_hollow(0, top_v, STW + 3) or is_hollow(0, top_v, STW):
    top_v += 1
    if top_v > SV1 - 2:
        break
for v in range(F1 - 1, top_v + 1):
    for du in range(-2, 3):
        for dw in range(-2, 3):
            if not is_hollow(du, v, STW + dw) and v > F3 + 2:
                continue
            band = (v - F1) % 6 == 0
            if abs(du) == 2 and abs(dw) == 2:
                b = CHISELED_QUARTZ
            elif band:
                b = B["gold_block"]
            elif (du == 0 or dw == 0) and (abs(du) == 2 or abs(dw) == 2) and (v - F1) % 6 == 3:
                b = B["gilded_blackstone"]
            else:
                b = QUARTZ_PILLAR
            sput(du, v, STW + dw, b)
# railings beside the flights and landings between floors
for cells_, wv in walked:
    if wv in (F1, F2, F3):
        continue
    for (eu, ew) in outer_rail(cells_):
        if sget(eu, wv, STW + ew) == AIR:
            sput(eu, wv, STW + ew, B["dark_oak_fence"])
# balustrade around the stair hole on F2 and F3, open at the corner where the stairs arrive
for fv in (F2, F3):
    cu, cw = CORNERS[exits[fv]]
    su, sw = int(np.sign(cu)), int(np.sign(cw))
    for du in range(-6, 7):
        for dw in range(-6, 7):
            if cheb(du, dw) != 6:
                continue
            if du * su >= 3 and dw * sw >= 3:
                continue  # the way out onto the floor
            if is_hollow(du, fv, STW + dw) and sget(du, fv, STW + dw) == AIR:
                sput(du, fv, STW + dw, B["dark_oak_fence"])
    # lanterns on the balustrade corners
    for (du, dw) in ((6, 6), (6, -6), (-6, -6), (-6, 6)):
        if sget(du, fv, STW + dw) == B["dark_oak_fence"]:
            sput(du, fv + 1, STW + dw, LANTERN)


# ----------------------------------------------------------------- interior furnishing
log("furnishing")


def walk_air(u, v, w):
    return is_hollow(u, v, w) and sget(u, v, w) == AIR


def ceiling(u, v, w):
    while walk_air(u, v, w):
        v += 1
    return v


CHANDELIERS = []


def chandelier(u, w, v_floor, grand=False, drop=4):
    """Gold chandelier hanging from the ceiling. grand=True: a wider two-ring one."""
    vc = ceiling(u, v_floor, w)
    if vc - v_floor < (9 if grand else 7):
        return False
    if any(abs(u - cu) + abs(w - cw) < 6 and cv == v_floor for cu, cw, cv in CHANDELIERS):
        return False
    hub = vc - drop
    for v in range(hub + 1, vc):
        sput(u, v, w, CHAIN)
    sput(u, hub, w, B["gold_block"])
    sput(u, hub - 1, w, LANTERN_HANG)
    arms = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for du, dw in arms:
        sput(u + du, hub, w + dw, B["gilded_blackstone"])
        sput(u + du * 2, hub, w + dw * 2, B["gold_block"])
        sput(u + du * 2, hub - 1, w + dw * 2, LANTERN_HANG)
    if grand:
        for du, dw in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            sput(u + du, hub, w + dw, B["gold_block"])
            sput(u + du * 2, hub + 1, w + dw * 2, B["gold_block"])
            sput(u + du * 2, hub, w + dw * 2, LANTERN_HANG)
        for du, dw in arms:
            sput(u + du * 3, hub + 1, w + dw * 3, B["gilded_blackstone"])
            sput(u + du * 4, hub + 1, w + dw * 4, B["gold_block"])
            sput(u + du * 4, hub, w + dw * 4, LANTERN_HANG)
        for v in range(hub + 2, vc):
            for du, dw in ((2, 2), (-2, 2), (2, -2), (-2, -2)):
                sput(u + du, v, w + dw, CHAIN)
    CHANDELIERS.append((u, w, v_floor))
    return True


def column(u, w, v_floor):
    vc = ceiling(u, v_floor, w)
    for v in range(v_floor, vc):
        sput(u, v, w, QUARTZ_PILLAR)
    sput(u, v_floor, w, B["gold_block"])
    sput(u, vc - 1, w, B["gold_block"])
    for du, dw in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        if walk_air(u + du, v_floor, w + dw):
            sput(u + du, v_floor, w + dw, LANTERN)


def wall_ring(fv, block, height, w_max, every_lantern=4):
    """Line the inner wall of a floor with `block`, `height` high, behind w_max (keeps the face open)."""
    k = 0
    for w in range(-46, w_max):
        for u in range(-44, 45):
            if not walk_air(u, fv, w) or cheb(u, w - STW) <= 8:
                continue
            if all(is_hollow(u + du, fv, w + dw) for du, dw in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            for v in range(fv, fv + height):
                if walk_air(u, v, w):
                    sput(u, v, w, block)
            k += 1
            if k % every_lantern == 0 and walk_air(u, fv + height, w):
                sput(u, fv + height, w, LANTERN)


def rug(fv, u0, u1, w0, w1):
    for u in range(u0, u1 + 1):
        for w in range(w0, w1 + 1):
            if walk_air(u, fv, w) and cheb(u, w - STW) > 6:
                edge = u in (u0, u1) or w in (w0, w1)
                sput(u, fv, w, B["red_carpet"] if edge else B["black_carpet"])


def lane_clear(fv, u, w):
    """Keep chandeliers out of the dragons' flight paths: the mouth on F1 and the eye bays on F2."""
    if fv == F1:
        return abs(u) <= 11 and w > -6
    if fv == F2:
        return 2 <= abs(u) <= 27 and w > -2
    return False


# F1: the mouth hall and dragon landing
for w in range(-2, 40):
    for u in range(-2, 3):
        if walk_air(u, F1, w) and sget(u, F1 - 1, w) not in (AIR, VOID):
            sput(u, F1, w, B["red_carpet"])
for (u, w) in ((-14, 2), (14, 2), (-14, 14), (14, 14)):
    if walk_air(u, F1, w):
        column(u, w, F1)
for u in range(14, 21):  # dragon nest corner: hay and gold
    for w in range(-8, -1):
        if walk_air(u, F1, w):
            sput(u, F1, w, HAY)
            if (u + w) % 3 == 0 and walk_air(u, F1 + 1, w):
                sput(u, F1 + 1, w, B["raw_gold_block"])
wall_ring(F1, B["gilded_blackstone"], 1, 2, every_lantern=3)
# F2: library around the walls, a reading room in the middle, the eye bays left clear for dragons
wall_ring(F2, B["bookshelf"], 3, 12)
if walk_air(0, F2, 7):
    sput(0, F2, 7, B["enchanting_table"])
for (u, w) in ((-11, -1), (11, -1), (-11, 15), (11, 15)):
    if walk_air(u, F2, w):
        column(u, w, F2)
rug(F2, -9, 9, 1, 13)
# F3: the treasure vault and throne
wall_ring(F3, B["bookshelf"], 2, 40, every_lantern=3)
for w in range(-2, 9):
    for u in range(-5, 6):
        if walk_air(u, F3, w) and cheb(u, w - STW) > 7 and math.hypot(u, w - 3) < 5:
            sput(u, F3, w, B["red_carpet"])
for (gu, gw) in [(-14, -4), (13, -6), (-10, 10), (11, 9)]:
    for du in range(-3, 4):
        for dw in range(-3, 4):
            hh = 3 - int(math.hypot(du, dw) + 0.5)
            for v in range(F3, F3 + max(0, hh)):
                if walk_air(gu + du, v, gw + dw):
                    sput(gu + du, v, gw + dw, B["gold_block"] if (du + dw) % 2 else B["raw_gold_block"])
tw = 14
while walk_air(0, F3, tw + 1):
    tw += 1
tw -= 1
for du in (-1, 0, 1):
    sput(du, F3, tw, B["gold_block"])
    sput(du, F3 + 1, tw, B["gold_block"])
sput(0, F3, tw - 1, stairs("polished_blackstone_brick_stairs", "S"))
for du in (-1, 1):
    sput(du, F3, tw - 1, B["gold_block"])
for v in range(F3 + 2, F3 + 5):
    sput(0, v, tw, B["gilded_blackstone"])
sput(0, F3 + 5, tw, B["gold_block"])
for (u, w) in ((-12, 2), (12, 2), (0, -1)):
    if walk_air(u, F3, w):
        sput(u, F3, w, chest("north" if w > 0 else "south"))
# chandeliers: grand ones in the middle of each hall, then a grid of smaller ones
chandelier(0, 10, F1, grand=True, drop=5) if not lane_clear(F1, 0, 10) else None
for (fv, pts) in ((F1, [(-18, 8), (18, 8), (-18, -12), (18, -20), (0, -24)]),
                  (F2, [(0, 7), (0, -24), (-16, -18), (16, -18)]),
                  (F3, [(0, 4), (-14, -18), (14, -18), (0, -26)])):
    for (u, w) in pts:
        if not lane_clear(fv, u, w):
            chandelier(u, w, fv, grand=True, drop=5)
for fv in (F1, F2, F3):
    for u in range(-30, 31, 10):
        for w in range(-40, 36, 10):
            if walk_air(u, fv, w) and cheb(u, w - STW) > 9 and not lane_clear(fv, u, w):
                chandelier(u, w, fv)

# ----------------------------------------------------------------- mine-cart track
# Five long straight legs around the mountain (east, north, west, south, then east into the skull).
# Straights cut through the mountain as tunnels and come out on ledges near the corners.
log("track")
START = (C + 2, C + 100)
F1_REL = S0 + F1  # rail rel height on the F1 floor
END_Z = ZC + 4
END_X = C - 12
S_orig = S.copy()
X1, X3 = C + 46, C - 46


def leg(cells, x, z, d, n):
    dx, dz = DIRS[d]
    for _ in range(n):
        cells.append((x, z, d, 0.0))
        x += dx
        z += dz
    return x, z


def build_cells(rate):
    cells = []
    x, z = leg(cells, START[0], START[1], "E", X1 - START[0])
    # north until the track comes out of the far side of the mountain
    zz = z
    while zz > C - 95:
        h_here = 1 + rate * (len(cells) + (z - zz))
        if zz < C - 40 and S_orig[x, zz] < h_here - 1:
            break
        zz -= 1
    x, z = leg(cells, x, z, "N", z - zz)
    x, z = leg(cells, x, z, "W", x - X3)
    x, z = leg(cells, x, z, "S", END_Z - z)
    x, z = leg(cells, x, z, "E", END_X - x + 1)
    return cells


rate = 0.35
for _ in range(5):
    cells = build_cells(rate)
    rate = (F1_REL - 1) / (len(cells) - 40)
n = len(cells)
out_dir = [c[2] for c in cells]
in_dir = [out_dir[0]] + out_dir[:-1]
corner = [in_dir[i] != out_dir[i] for i in range(n)]
allowed = [False] * n
for i in range(8, n - 14):
    if any(corner[j] for j in range(max(0, i - 3), min(n, i + 4))):
        continue
    allowed[i] = True
# climb in runs of up to 4 rails, spread evenly over the allowed cells
asc = [0] * n
need = F1_REL - 1
idx = [i for i in range(n) if allowed[i]]
assert len(idx) >= need, (len(idx), need)
acc = 0.0
placed = 0
step = need / len(idx)
run = 0
for i in idx:
    acc += step
    if (acc >= 1 or run > 0) and placed < need and run < 4:
        asc[i] = 1
        placed += 1
        acc -= 1
        run += 1
    else:
        run = 0
for i in reversed(idx):
    if placed >= need:
        break
    if not asc[i]:
        asc[i] = 1
        placed += 1
assert placed == need
ys = [1]
for i in range(n - 1):
    ys.append(ys[-1] + asc[i])
assert ys[-1] == F1_REL, ys[-1]
log(f"track: {n} cells, {sum(corner)} corners, rate {(F1_REL - 1) / n:.3f}, top rel {ys[-1]}")


def lateral(d):
    dx, dz = DIRS[d]
    return (-dz, dx)


def rock_at(x, z):
    return DEEPSLATE if ZONE_CORE[x, z] else B["stone"]


def surf_at(x, z):
    return int(S_orig[min(N - 1, max(0, x)), min(N - 1, max(0, z))])


track_cells = []
power_cells = []
chain = 0
info_cells = []
# pass 1: cut passages, ledges and shelves for every cell
for i, (x, z, d, frac) in enumerate(cells):
    y = ys[i]
    lx, lz = lateral(d)
    h_pos, h_neg = surf_at(x + lx * 3, z + lz * 3), surf_at(x - lx * 3, z - lz * 3)
    outer = 1 if h_pos < h_neg else -1
    inside_skull = sdf_at(x - C, y - S0, z - ZC) < 2
    tunnel = (min(h_pos, h_neg) > y + 4) and not inside_skull
    kind = "skull" if inside_skull else ("tunnel" if tunnel else "ledge")
    for L in (-1, 0, 1):
        for dy in range(0, 4):
            put(x + lx * L, y + dy, z + lz * L, AIR)
    if corner[i]:  # corners need the outside cell cleared too
        ox, oz = DIRS[in_dir[i]]
        for dy in range(0, 4):
            put(x + ox, y + dy, z + oz, AIR)
    drop = y - 1 - surf_at(x, z)
    trestle = False
    if kind == "ledge":
        for L in (2, 3, 4):
            px, pz = x + lx * L * outer, z + lz * L * outer
            if 0 <= px < N and 0 <= pz < N:
                for yy_ in range(y, surf_at(px, pz) + 1):
                    put(px, yy_, pz, AIR)
        if drop <= 10:
            for L, dd_ in ((-1, 1), (0, 1), (1, 1), (2, 2), (3, 4), (4, 7)):
                px, pz = x + lx * L * outer, z + lz * L * outer
                if 0 <= px < N and 0 <= pz < N:
                    for yy_ in range(surf_at(px, pz) + 1, y - dd_ + 1):
                        put(px, yy_, pz, rock_at(px, pz))
        else:
            trestle = True
    info_cells.append((lx, lz, outer, kind, trestle))

# every rail, the block under it and its headroom stay as the track needs them
PROTECT = set()
for i, (x, z, d, frac) in enumerate(cells):
    for dy in (-1, 0, 1, 2):
        PROTECT.add((x, ys[i] + dy, z))


def dput(x, y, z, b):
    if (x, y, z) not in PROTECT:
        put(x, y, z, b)


# pass 2: beds, supports, rails and mine-shaft trim
for i, (x, z, d, frac) in enumerate(cells):
    y = ys[i]
    lx, lz, outer, kind, trestle = info_cells[i]
    for L in (-1, 0, 1):
        under = get(x + lx * L, y - 1, z + lz * L)
        if kind == "skull":
            if under in (AIR, VOID):
                put(x + lx * L, y - 1, z + lz * L, B["polished_blackstone_bricks"])
        elif L == 0:
            put(x, y - 1, z, B["spruce_planks"])
        else:
            dput(x + lx * L, y - 1, z + lz * L, B["spruce_planks"] if kind == "ledge" else B["coarse_dirt"])
    if trestle and i % 4 == 0:
        axis = "x" if lx != 0 else "z"
        for L in (-1, 0, 1):
            dput(x + lx * L, y - 2, z + lz * L, LOG[axis])
        for L in (-1, 1):
            for yy_ in range(surf_at(x + lx * L, z + lz * L) + 1, y - 2):
                dput(x + lx * L, yy_, z + lz * L, LOG["y"])
    if corner[i]:
        rb = P("rail", rail_direction=RAIL_CURVE[frozenset([OPP[in_dir[i]], out_dir[i]])])
        chain = 0
    elif i in (1, n - 2):
        rb = P("rail", rail_direction=RAIL_STRAIGHT[d])
        chain = 0
    else:
        rdir = RAIL_ASC[d] if asc[i] else RAIL_STRAIGHT[d]
        rb = P("golden_rail", rail_direction=rdir, rail_data_bit=True)
        if 1 < i < n - 2:
            if chain % 5 == 0:
                power_cells.append(i)
            chain += 1
    put(x, y, z, rb)
    for dy in (1, 2):
        put(x, y + dy, z, AIR)
    track_cells.append({"i": i, "x": x, "y": y, "z": z, "d": d, "kind": kind, "asc": asc[i], "corner": corner[i], "trestle": trestle})
    if kind != "skull" and not corner[i] and not (i > 0 and corner[i - 1]) and not (i + 1 < n and corner[i + 1]):
        if i % 4 == 0:
            for L in (-1, 1):
                for dy in (0, 1, 2):
                    dput(x + lx * L, y + dy, z + lz * L, B["spruce_fence"])
            axis = "x" if lx != 0 else "z"
            for L in (-1, 0, 1):
                dput(x + lx * L, y + 3, z + lz * L, LOG[axis])
            if kind == "tunnel" and i % 8 == 0:
                dput(x - lx * outer, y + 2, z - lz * outer, LANTERN_HANG)
        elif kind == "ledge":
            dput(x + lx * outer, y, z + lz * outer, B["spruce_fence"])
        elif kind == "tunnel" and rng.random() < 0.08:
            L = int(rng.choice([-1, 1]))
            dput(x + lx * L, y + 3, z + lz * L, B["web"])
for i in power_cells:
    t = track_cells[i]
    put(t["x"], t["y"] - 1, t["z"], B["redstone_block"])
# stations: stopper blocks with a button on top; unpowered powered rails act as brakes
d0 = cells[0][2]
sx_, sz_ = START[0] - DIRS[d0][0], START[1] - DIRS[d0][1]
for dy in range(1, 4):
    put(sx_, dy, sz_, AIR)
put(sx_, 0, sz_, B["stone_bricks"])
put(sx_, 1, sz_, B["stone_bricks"])
put(sx_, 2, sz_, BUTTON_TOP)
put(START[0], 1, START[1], P("golden_rail", rail_direction=RAIL_STRAIGHT[d0], rail_data_bit=False))
put(START[0], 0, START[1], B["stone_bricks"])
ex_, ez_ = cells[-1][0] + 1, cells[-1][1]
put(ex_, F1_REL, ez_, B["gold_block"])
put(ex_, F1_REL + 1, ez_, GOLD_BUTTON_TOP)
put(cells[-1][0], F1_REL, ez_, P("golden_rail", rail_direction=RAIL_STRAIGHT[cells[-1][2]], rail_data_bit=False))
for (x, z, d, _) in cells[-10:]:
    for L in (-2, -1, 1, 2):
        if get(x, F1_REL, z + L) == AIR:
            put(x, F1_REL - 1, z + L, B["gold_block"] if abs(L) == 2 else B["polished_blackstone_bricks"])
# ----------------------------------------------------------------- exterior accents
log("accents")


def ground_y(x, z):
    """rel height of the topmost solid block in the column, or None."""
    if not (0 <= x < N and 0 <= z < N):
        return None
    col = G[x, :, z]
    nz = np.nonzero((col != AIR) & (col != VOID))[0]
    return int(nz[-1]) - Y0 if len(nz) else None


track_xy = {(c["x"], c["z"]) for c in track_cells}
near_track = np.zeros((N, N), bool)
for (x, z) in track_xy:
    near_track[max(0, x - 5):x + 6, max(0, z - 5):z + 6] = True
skull_zone = (np.abs(X - C) < 44) & (Z > ZC - 44) & (Z < ZC + 50)
keep_out = near_track | (road_d < 6) | (camp_d < 15) | skull_zone | ~(R < RF - 10)


def spruce(x, z, h):
    g = ground_y(x, z)
    if g is None:
        return
    for dy in range(1, h + 1):
        put(x, g + dy, z, LOG["y"])
    top_ = g + h + 1
    put(x, top_, z, LEAVES)
    put(x, top_ + 1, z, LEAVES)
    for layer in range(h - 2):
        yv = top_ - 1 - layer
        rad = 1 + layer // 2 if layer % 2 == 0 else max(1, layer // 2)
        rad = min(rad, 4)
        for dx in range(-rad, rad + 1):
            for dz in range(-rad, rad + 1):
                if abs(dx) + abs(dz) <= rad + (1 if rad > 2 else 0) and (dx or dz):
                    if get(x + dx, yv, z + dz) in (AIR, VOID):
                        put(x + dx, yv, z + dz, LEAVES)


def dead_tree(x, z, h):
    g = ground_y(x, z)
    if g is None:
        return
    for dy in range(1, h + 1):
        put(x, g + dy, z, DARK_LOG["y"])
    for _ in range(3):
        dx, dz = [(1, 0), (-1, 0), (0, 1), (0, -1)][rng.integers(4)]
        by = g + rng.integers(h // 2, h)
        ln = rng.integers(2, 4)
        for k in range(1, ln + 1):
            put(x + dx * k, by + (k // 2), z + dz * k, DARK_LOG["x" if dx else "z"])
        if rng.random() < 0.5:
            put(x + dx * ln, by + ln // 2 - 1, z + dz * ln, B["web"])


forest = fbm((N, N), 40, 2, 61)
trees = 0
for gx in range(4, N - 4, 7):
    for gz in range(4, N - 4, 7):
        x = gx + int(rng.integers(-3, 4))
        z = gz + int(rng.integers(-3, 4))
        if keep_out[x, z] or SLOPE[x, z] > 1.0:
            continue
        s = S[x, z]
        tb = int(G[x, gy(s), z])
        if tb not in (B["grass_block"], B["podzol"], B["coarse_dirt"]):
            continue
        if ZONE_CORE[x, z] and s > 4:
            if rng.random() < 0.12:
                dead_tree(x, z, int(rng.integers(5, 10)))
                trees += 1
            continue
        if s < 80 and forest[x, z] > 0.42 and rng.random() < 0.55:
            spruce(x, z, int(rng.integers(7, 15)))
            trees += 1
log("trees", trees)

# ground cover, snow layers, cobwebs on the skull
plants = 0
for x in range(N):
    for z in range(N):
        if not INSIDE[x, z] or near_track[x, z] or road_d[x, z] < 3.6:
            continue
        g = ground_y(x, z)
        if g is None:
            continue
        tb = int(G[x, gy(g), z])
        above = get(x, g + 1, z)
        if above != AIR:
            continue
        rnd = rng.random()
        if tb == B["grass_block"]:
            if rnd < 0.22:
                put(x, g + 1, z, B["short_grass"])
            elif rnd < 0.28:
                put(x, g + 1, z, B["fern"])
            elif rnd < 0.30 and get(x, g + 2, z) == AIR:
                put(x, g + 1, z, LARGE_FERN_LO)
                put(x, g + 2, z, LARGE_FERN_HI)
            else:
                continue
            plants += 1
        elif tb == B["podzol"] and rnd < 0.15:
            put(x, g + 1, z, B["fern"] if rnd < 0.1 else B["moss_carpet"])
        elif tb == B["coarse_dirt"] and rnd < 0.06:
            put(x, g + 1, z, B["deadbush"])
        elif tb in (B["stone"], B["andesite"], B["packed_ice"]) and g >= 100 and SLOPE[x, z] < 1.6 and rnd < 0.7:
            put(x, g + 1, z, SNOW_LAYER)
log("plants", plants)


# giant ribcages half buried in the valley (a dragon graveyard)
def ribcage(cx, cz, angle, length):
    ax, az = math.cos(angle), math.sin(angle)
    px, pz = -az, ax
    g0 = ground_y(int(cx), int(cz)) or 0
    for k in range(length):
        sx_ = int(round(cx + ax * k))
        sz_ = int(round(cz + az * k))
        sy_ = g0 + 1 + int(2 * math.sin(k / length * math.pi))
        put(sx_, sy_, sz_, BONE_X if abs(ax) > abs(az) else BONE_Z)
        if k % 3 == 1 and 2 < k < length - 2:
            rib_r = 7 * math.sin(k / length * math.pi) + 2
            for side in (-1, 1):
                for st in range(0, 40):
                    th = st / 40 * math.pi * 0.85
                    rx = sx_ + px * side * rib_r * math.sin(th)
                    rz = sz_ + pz * side * rib_r * math.sin(th)
                    ry = sy_ - rib_r * (1 - math.cos(th)) * 0.9 + 0.5 * rib_r * math.sin(th) * 0.0
                    put(int(round(rx)), int(round(ry)), int(round(rz)), BONE)


for (a_deg, rr, ln) in ((200, 122, 26), (330, 118, 20)):
    a = math.radians(a_deg)
    ribcage(C + rr * math.cos(a), C + rr * math.sin(a), a + 1.2, ln)

# cobwebs hanging under the cheekbones and brows (kept away from the eye and mouth openings)
for s in (-1, 1):
    for _ in range(18):
        u = s * int(rng.integers(18, 31))
        v = int(rng.integers(20, 27))
        w = front_w(u, v)
        if w is not None and sget(u, v, w + 1) == AIR and sdf_at(u, v, w + 1) > 0 and abs(u) > 16:
            sput(u, v, w + 1, B["web"])

# ----------------------------------------------------------------- road and base station
log("road and station")
SB = B["stone_bricks"]
STR_LOG = {a_: P("stripped_spruce_log", pillar_axis=a_) for a_ in "xyz"}
DOAK_STAIR = lambda d: stairs("dark_oak_stairs", d)
SPRUCE_STAIR = lambda d: stairs("spruce_stairs", d)
SKULL_BLOCK = P("skeleton_skull", facing_direction=1)
WOOL = P("white_wool")


def deco(x, y, z, b):
    """Place a decoration unless it would block the track."""
    if (x, y, z) not in PROTECT:
        put(x, y, z, b)


# road: cobblestone curbs, taller lamp posts with a hanging lantern on an arm, boulders, a wagon
for x in range(N):
    for z in range(ROAD_END_Z - 2, N):
        if 3.4 < road_d[x, z] <= 4.4 and INSIDE[x, z]:
            g0 = ground_y(x, z)
            if g0 is not None:
                put(x, g0, z, B["mossy_cobblestone"] if mat_n2[x, z] > 0.55 else B["cobblestone"])
                if get(x, g0 + 1, z) not in (AIR, VOID) and P.name(int(G[x, gy(g0 + 1), z])) in ("short_grass", "fern", "large_fern"):
                    put(x, g0 + 1, z, AIR)
for k, (rx, rz) in enumerate(road_pts[::7]):
    side = 1 if k % 2 else -1
    x, z = int(round(rx)) + side * 5, int(rz)
    g0 = ground_y(x, z)
    if g0 is None or not INSIDE[x, z] or camp_d[x, z] < 15:
        continue
    for dy in range(1, 5):
        put(x, g0 + dy, z, B["dark_oak_fence"])
    put(x - side, g0 + 4, z, B["dark_oak_fence"])
    put(x - side, g0 + 3, z, LANTERN_HANG)
    put(x, g0 + 5, z, B["polished_blackstone_button"] if False else B["dark_oak_fence"])
for k in range(0, len(road_pts), 23):
    rx, rz = road_pts[k]
    side = -1 if (k // 23) % 2 else 1
    bx, bz = int(round(rx)) + side * int(rng.integers(7, 10)), int(rz) + int(rng.integers(-3, 4))
    g0 = ground_y(bx, bz)
    if g0 is None or not INSIDE[bx, bz] or camp_d[bx, bz] < 16:
        continue
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            for dy in range(0, 3):
                if dx * dx + dz * dz + dy * dy <= 2 + rng.random() * 2:
                    put(bx + dx, g0 + 1 + dy, bz + dz, B["mossy_cobblestone"] if rng.random() < 0.5 else B["andesite"])
# gate arches over the road where it enters the ring and where it reaches the camp
_outer = [int(rz) for rx, rz in road_pts
          if all(WRITE[int(round(rx)) + s * 7, int(rz)] and MASS[int(round(rx)) + s * 7, int(rz)] > 14 for s in (-1, 1))]
OUTER_GATE = max(_outer) - 2 if _outer else C + 160
for gz in (OUTER_GATE, C + 124):
    rx = int(round(road_x(gz)))
    base = ground_y(rx, gz)
    if base is None:
        continue
    top_ = base + 9
    for side in (-1, 1):
        px = rx + side * 6
        g0 = ground_y(px, gz)
        if g0 is None:
            continue
        for y_ in range(g0 + 1, top_):
            for (dx, dz) in ((0, 0), (side, 0), (0, 1), (side, 1)):
                b_ = SB if rng.random() < 0.7 else (B["cracked_stone_bricks"] if rng.random() < 0.5 else B["mossy_stone_bricks"])
                put(px + dx, y_, gz + dz, b_)
        put(px, top_ + 1, gz, SKULL_BLOCK)
        put(px + side, top_ + 1, gz + 1, LANTERN)
    for x_ in range(rx - 7, rx + 8):
        put(x_, top_, gz, LOG["x"])
        put(x_, top_, gz + 1, LOG["x"])
        if x_ % 3 == 0 and abs(x_ - rx) <= 4:
            put(x_, top_ - 1, gz, CHAIN)
            put(x_, top_ - 2, gz, LANTERN_HANG)
    put(rx, top_ + 1, gz, BONE)
    put(rx, top_ + 2, gz, SKULL_BLOCK)
    for x_ in range(rx - 7, rx + 8):
        for zz_ in (gz, gz + 1):
            if get(x_, top_ + 1, zz_) == AIR or get(x_, top_ + 1, zz_) == VOID:
                put(x_, top_ + 1, zz_, P("spruce_slab", **{"minecraft:vertical_half": "bottom"}))
    for x_ in range(rx - 6, rx + 7, 4):
        if x_ != rx:
            put(x_, top_ + 1, gz + 1, LANTERN)
# an abandoned wagon by the road
wz = C + 160
wx = int(round(road_x(wz))) - 9
g0 = ground_y(wx, wz)
if g0 is not None:
    for dx in range(3):
        for dz in range(5):
            put(wx + dx, g0 + 2, wz + dz, B["spruce_planks"])
    for (dx, dz) in ((-1, 0), (3, 0), (-1, 4), (3, 4)):
        put(wx + dx, g0 + 1, wz + dz, DARK_LOG["x"])
    for (dx, dz, b_) in ((0, 0, barrel()), (1, 1, HAY), (2, 1, HAY), (1, 3, barrel()), (0, 4, chest("east"))):
        put(wx + dx, g0 + 3, wz + dz, b_)
    for dz in range(5):
        put(wx - 1 if dz % 4 == 0 else wx, g0 + 3, wz + dz, B["spruce_fence"]) if dz in (2,) else None

# base station: a timber shed over the track's first rails, with a platform, benches, storage,
# a crane and a mine portal where the track leaves the camp
X0s, X1s = C - 3, C + 13
ZT = START[1]  # track row
for x in range(X0s, X1s + 1):
    for z in range(ZT - 4, ZT + 5):
        if (x, 0, z) in PROTECT or z == ZT:
            continue
        put(x, 0, z, STR_LOG["x"] if z in (ZT + 1, ZT - 1) else B["spruce_planks"])
        for dy in range(1, 4):
            if get(x, dy, z) not in (AIR, VOID) and (x, dy, z) not in PROTECT:
                put(x, dy, z, AIR)
for px in (X0s, C + 3, C + 8, X1s):
    for pz in (ZT - 4, ZT + 4):
        for dy in range(1, 6):
            deco(px, dy, pz, LOG["y"])
for x in range(X0s, X1s + 1):
    deco(x, 6, ZT - 4, LOG["x"])
    deco(x, 6, ZT + 4, LOG["x"])
for px in (X0s, C + 3, C + 8, X1s):
    for z in range(ZT - 4, ZT + 5):
        deco(px, 6, z, LOG["z"])
for x in range(X0s - 1, X1s + 2):
    for i_, (zz, r_) in enumerate(((ZT - 5, 6), (ZT - 4, 7), (ZT - 3, 8), (ZT - 2, 9), (ZT - 1, 10), (ZT, 11))):
        deco(x, r_, zz, DOAK_STAIR("S"))
    for i_, (zz, r_) in enumerate(((ZT + 5, 6), (ZT + 4, 7), (ZT + 3, 8), (ZT + 2, 9), (ZT + 1, 10))):
        deco(x, r_, zz, DOAK_STAIR("N"))
    deco(x, 11, ZT + 1, B["dark_oak_planks"])
for x in range(X0s + 1, X1s, 3):
    for z in (ZT - 3, ZT + 3):
        deco(x, 5, z, LANTERN_HANG)
    deco(x, 10, ZT, CHAIN)
    for dy in (9, 8, 7):
        deco(x, dy, ZT, CHAIN)
    deco(x, 6, ZT, LANTERN_HANG)
# benches on the platform, facing the track
for x in (C - 1, C, C + 1, C + 5, C + 6, C + 7):
    deco(x, 1, ZT + 3, SPRUCE_STAIR("S"))
# storage on the far side: barrels, chests, hay and an ore cart
for (dx, dz, b_) in ((-2, -3, barrel()), (-2, -2, barrel()), (-1, -3, barrel()), (-2, -3 + 0, barrel()),
                     (0, -3, HAY), (1, -3, HAY), (0, -3 + 0, HAY), (5, -3, chest("south")), (6, -3, chest("south")),
                     (9, -3, P("crafting_table")), (10, -3, P("anvil", **{"minecraft:cardinal_direction": "south"})),
                     (11, -3, P("grindstone", attachment="standing", direction=0))):
    deco(C + dx, 1, ZT + dz, b_)
deco(C - 2, 2, ZT - 3, barrel())
deco(C + 0, 2, ZT - 3, HAY)
for (dx, b_) in ((2, P("raw_iron_block")), (3, P("coal_block")), (4, P("raw_gold_block"))):
    deco(C + dx, 1, ZT - 3, b_)
    deco(C + dx, 1, ZT - 4, P("spruce_trapdoor", direction=2, open_bit=True, upside_down_bit=False))
# crane at the east end, its arm over the track
for dy in range(1, 9):
    deco(X1s + 2, dy, ZT - 3, LOG["y"])
for z in range(ZT - 3, ZT + 1):
    deco(X1s + 2, 9, z, LOG["z"])
deco(X1s + 2, 8, ZT, CHAIN)
deco(X1s + 2, 7, ZT, CHAIN)
deco(X1s + 2, 6, ZT, LANTERN_HANG)
# mine portal where the track leaves the camp
PX = C + 19
for pz in (ZT - 2, ZT + 2):
    for dy in range(1, 6):
        deco(PX, dy, pz, DARK_LOG["y"])
        deco(PX + 1, dy, pz, DARK_LOG["y"])
for z in range(ZT - 3, ZT + 4):
    deco(PX, 6, z, DARK_LOG["z"])
    deco(PX + 1, 6, z, DARK_LOG["z"])
deco(PX, 5, ZT - 1, LANTERN_HANG)
deco(PX, 5, ZT + 1, LANTERN_HANG)
deco(PX, 7, ZT, SKULL_BLOCK)
for (dz, dy) in ((-1, 5), (1, 5)):
    deco(PX + 1, dy, ZT + dz, B["web"])
# camp south of the station: campfire with log seats, two canvas tents, lamp posts
cfx, cfz = C + 8, ZT + 10
put(cfx, 1, cfz, CAMPFIRE)
for (dx, dz, b_) in ((-2, 0, LOG["z"]), (2, 0, LOG["z"]), (0, 2, LOG["x"]), (0, -2, LOG["x"])):
    put(cfx + dx, 1, cfz + dz, b_)
for (tx, tz) in ((C - 8, ZT + 7), (C - 8, ZT + 12)):
    for dx in range(0, 5):
        put(tx + dx, 1, tz - 1, WOOL)
        put(tx + dx, 1, tz + 1, WOOL)
        put(tx + dx, 2, tz, WOOL)
        put(tx + dx, 1, tz, AIR)
    put(tx + 2, 1, tz, P("red_carpet"))
for (lx_, lz_) in ((C - 10, ZT - 6), (C + 18, ZT + 8), (C - 10, ZT + 16), (C + 14, ZT + 15)):
    g0 = ground_y(lx_, lz_)
    if g0 is None:
        continue
    for dy in range(1, 4):
        put(lx_, g0 + dy, lz_, B["dark_oak_fence"])
    put(lx_, g0 + 4, lz_, LANTERN)

# ----------------------------------------------------------------- overgrowth on and around the skull
log("overgrowth")
AZ = P("azalea_leaves", persistent_bit=True, update_bit=False)
AZF = P("azalea_leaves_flowered", persistent_bit=True, update_bit=False)
OAK = P("oak_log", pillar_axis="y")
MOSS_C = B["moss_carpet"]
grow = 0


def azalea_tree(x, z):
    g0 = ground_y(x, z)
    if g0 is None:
        return
    h = int(rng.integers(3, 6))
    for dy in range(1, h + 1):
        put(x, g0 + dy, z, OAK)
    r = int(rng.integers(2, 4))
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            for dy in range(-1, 3):
                if dx * dx + dz * dz + dy * dy * 2 <= r * r + 1 and get(x + dx, g0 + h + dy, z + dz) in (AIR, VOID):
                    put(x + dx, g0 + h + dy, z + dz, AZF if rng.random() < 0.3 else AZ)


cover_cols = np.argwhere((sk_d > 1.76) & (sk_d < 2.3) & INSIDE)
for (x, z) in cover_cols[rng.permutation(len(cover_cols))[: len(cover_cols) // 55]]:
    if near_track[x, z] or not (1.76 < sk_d[x, z] < 2.3) or front[x, z]:
        continue  # trees around the seat, never on the skull or in front of it
    tb = int(G[x, gy(S[x, z]), z])
    if tb in (B["grass_block"], B["moss_block"], B["podzol"]) and SLOPE[x, z] < 1.2:
        if rng.random() < 0.6:
            azalea_tree(int(x), int(z))
        else:
            spruce(int(x), int(z), int(rng.integers(6, 11)))
        grow += 1
# moss and leaf clumps on the top of the skull where it sticks out of the cliff
for u in range(-34, 35):
    for w in range(22 - 4, 32):
        x, z = C + u, ZC + w
        g0 = ground_y(x, z)
        if g0 is None or g0 < S0 + 36:
            continue
        if sdf_at(u, g0 - S0, w) > 0.5:
            continue  # not the skull
        r_ = rng.random()
        if r_ < 0.10:
            put(x, g0 + 1, z, MOSS_C)
        elif r_ < 0.13:
            put(x, g0 + 1, z, AZ if r_ < 0.42 else AZF)
# leaves hanging over the cliff edge and the skull's brow, kept clear of the eyes and mouth
for x in range(C - 48, C + 49):
    for z in range(ZC + 22 - 6, ZC + 34):
        if rng.random() > 0.08:
            continue
        g0 = ground_y(x, z)
        g1 = ground_y(x, z + 1)
        if g0 is None or g1 is None or g0 - g1 < 4 or g0 < S0 + 20:
            continue
        u = x - C
        length = int(rng.integers(2, 9))
        for k in range(length):
            y_ = g0 - k
            v_ = y_ - S0
            if 3 <= abs(u) <= 23 and 25 <= v_ <= 42:
                break  # in front of an eye
            if abs(u) <= 15 and v_ <= 24:
                break  # in front of the mouth
            if get(x, y_, z + 1) != AIR:
                break
            put(x, y_, z + 1, AZF if rng.random() < 0.25 else AZ)
log("overgrowth", grow, "trees on the cliff")

# ----------------------------------------------------------------- garden around the skull
log("garden")
GARDEN = (sk_d > 1.03) & (sk_d < 1.74) & ~front & INSIDE & (SLOPE < 1.2)
for (x, z) in np.argwhere(GARDEN):
    if near_track[x, z]:
        GARDEN[x, z] = False
OAKP, OAKL, COB = P("oak_planks"), P("oak_log", pillar_axis="y"), B["cobblestone"]
PANE = P("glass_pane")
FLOWERS = [P(f) for f in ("poppy", "cornflower", "dandelion", "allium", "azure_bluet", "oxeye_daisy", "lily_of_the_valley", "red_tulip", "pink_tulip")]
HEDGE = P("azalea_leaves", persistent_bit=True, update_bit=False)
HEDGE_F = P("azalea_leaves_flowered", persistent_bit=True, update_bit=False)


def surface_y(x, z):
    """rel height of the top block that isn't a plant or decoration."""
    if not (0 <= x < N and 0 <= z < N):
        return None
    col = G[x, :, z]
    for y in range(H - 1, 0, -1):
        b_ = int(col[y])
        if b_ in (AIR, VOID):
            continue
        nm = P.name(b_)
        if nm in ("short_grass", "fern", "large_fern", "deadbush", "moss_carpet", "snow_layer") or "leaves" in nm or "flower" in nm:
            continue
        return y - Y0
    return None


def lamp(x, z, h=3):
    s_ = surface_y(x, z)
    if s_ is None:
        return
    for dy in range(1, h + 1):
        put(x, s_ + dy, z, B["dark_oak_fence"])
    put(x, s_ + h + 1, z, LANTERN)


def hut(cx, cz, face):
    """A small villager-style cottage, door toward `face` (E/W/N/S)."""
    hs = [surface_y(cx + dx, cz + dz) for dx in range(-5, 6) for dz in range(-5, 6)]
    if any(v is None for v in hs):
        return False
    h = int(np.median(hs))
    if max(hs) - min(hs) > 10:
        return False  # too uneven for a pad
    # skip spots that would cut into the skull
    for dx in range(-5, 6):
        for dz in range(-5, 6):
            if sdf_at(cx + dx - C, h + 1 - S0, cz + dz - ZC) < 0.8 or sdf_at(cx + dx - C, h + 6 - S0, cz + dz - ZC) < 0.8:
                return False
    # level pad: fill up or cut down to h, grass on top, clear the air above
    for dx in range(-5, 6):
        for dz in range(-5, 6):
            x, z = cx + dx, cz + dz
            s_ = surface_y(x, z)
            for rel in range(min(s_, h) - 3, h):
                if get(x, rel, z) in (AIR, VOID):
                    put(x, rel, z, B["dirt"] if rel > h - 3 else B["stone"])
            put(x, h, z, B["grass_block"])
            for rel in range(h + 1, h + 14):
                put(x, rel, z, AIR)
    x0, z0 = cx - 3, cz - 3
    for dx in range(7):
        for dz in range(7):
            put(x0 + dx, h, z0 + dz, COB)
    for dy in range(1, 4):
        for dx in range(7):
            for dz in range(7):
                edge = dx in (0, 6) or dz in (0, 6)
                if not edge:
                    continue
                corner_ = dx in (0, 6) and dz in (0, 6)
                b_ = OAKL if corner_ else OAKP
                if dy == 2 and not corner_ and (dx == 3 or dz == 3):
                    b_ = PANE
                put(x0 + dx, h + dy, z0 + dz, b_)
    # gable roof along x with overhang, ridge planks, gable walls
    for k in range(4):
        for dx in range(-1, 8):
            put(x0 + dx, h + 4 + k, z0 - 1 + k, stairs("spruce_stairs", "S"))
            put(x0 + dx, h + 4 + k, z0 + 7 - k, stairs("spruce_stairs", "N"))
        for dz in range(k, 7 - k):
            put(x0, h + 4 + k, z0 + dz, OAKP)
            put(x0 + 6, h + 4 + k, z0 + dz, OAKP)
    for dx in range(-1, 8):
        put(x0 + dx, h + 7, z0 + 3, P("spruce_slab", **{"minecraft:vertical_half": "bottom"}))
    for dx in range(1, 6):
        put(x0 + dx, h + 4, z0 + 3, OAKP)  # beam
    # door in the middle of the side facing `face`, with lanterns on posts either side
    ddx, ddz = DIRS[face]
    door = (cx + ddx * 3, cz + ddz * 3)
    card = {"E": "west", "W": "east", "N": "south", "S": "north"}[face]
    put(door[0], h + 1, door[1], P("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=False, **{"minecraft:cardinal_direction": card}))
    put(door[0], h + 2, door[1], P("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=True, **{"minecraft:cardinal_direction": card}))
    lx_, lz_ = -ddz, ddx
    for s in (-2, 2):
        px, pz = door[0] + ddx + lx_ * s, door[1] + ddz + lz_ * s
        put(px, h + 1, pz, B["dark_oak_fence"])
        put(px, h + 2, pz, LANTERN)
    # inside: a lantern hanging from the beam, a bed-roll, a table and a barrel
    put(cx, h + 3, cz, LANTERN_HANG)
    put(x0 + 1, h + 1, z0 + 1, P("crafting_table"))
    put(x0 + 5, h + 1, z0 + 1, barrel())
    put(x0 + 1, h + 1, z0 + 5, P("red_carpet"))
    put(x0 + 2, h + 1, z0 + 5, P("red_carpet"))
    put(x0 + 5, h + 1, z0 + 5, P("flower_pot", update_bit=False))
    # a gravel path from the door toward the skull
    px, pz = door[0] + ddx, door[1] + ddz
    for _ in range(40):
        if not (0 <= px < N and 0 <= pz < N) or sk_d[px, pz] < 1.03 or front[px, pz]:
            break
        s_ = surface_y(px, pz)
        if s_ is not None and P.name(int(G[px, gy(s_), pz])) in ("grass_block", "podzol", "moss_block", "coarse_dirt", "dirt"):
            put(px, s_, pz, B["grass_path"])
            if get(px, s_ + 1, pz) != AIR and P.name(int(G[px, gy(s_ + 1), pz])) in ("short_grass", "fern", "moss_carpet"):
                put(px, s_ + 1, pz, AIR)
        tx, tz = C - px, ZC - 8 - pz
        if abs(tx) > abs(tz):
            px += 1 if tx > 0 else -1
        else:
            pz += 1 if tz > 0 else -1
    HUTS.append((cx, cz, h))
    return True


HUTS = []
cands = []
for (cx, cz) in np.argwhere(GARDEN & (sk_d > 1.12) & (sk_d < 1.72)):
    if cx % 2 or cz % 2 or not (8 <= cx < N - 8 and 8 <= cz < N - 8):
        continue
    win = S[cx - 5:cx + 6, cz - 5:cz + 6]
    if GARDEN[cx - 4:cx + 5, cz - 4:cz + 5].mean() < 0.9 or near_track[cx - 5:cx + 6, cz - 5:cz + 6].any():
        continue
    cands.append((int(win.max() - win.min()), rng.random(), int(cx), int(cz)))
cands.sort()
for spread, _, cx, cz in cands:
    if len(HUTS) >= 4 or spread > 9:
        break
    if any(abs(cx - hx) < 13 and abs(cz - hz) < 13 for hx, hz, _ in HUTS):
        continue
    tx, tz = C - cx, ZC - 8 - cz
    face = ("E" if tx > 0 else "W") if abs(tx) > abs(tz) else ("S" if tz > 0 else "N")
    hut(cx, cz, face)
log("huts", len(HUTS))
# flower beds, hedges and lamp posts on the garden ground
bed_n = fbm((N, N), 5, 2, 95)
lamps = 0
for (x, z) in np.argwhere(GARDEN):
    if any(abs(x - hx) <= 6 and abs(z - hz) <= 6 for hx, hz, _ in HUTS):
        continue
    s_ = surface_y(x, z)
    if s_ is None:
        continue
    top_b = P.name(int(G[x, gy(s_), z]))
    if top_b not in ("grass_block", "podzol", "moss_block"):
        continue
    above = get(x, s_ + 1, z)
    if above not in (AIR,) and P.name(int(G[x, gy(s_ + 1), z])) not in ("short_grass", "fern", "moss_carpet"):
        continue
    if x % 7 == 0 and z % 7 == (x // 7) % 2 * 3:
        lamp(x, z)
        lamps += 1
    elif bed_n[x, z] > 0.62:
        put(x, s_ + 1, z, FLOWERS[int(rng.integers(len(FLOWERS)))])
    elif 0.56 < bed_n[x, z] <= 0.6:
        put(x, s_ + 1, z, HEDGE_F if rng.random() < 0.3 else HEDGE)
log("garden lamps", lamps)

# ----------------------------------------------------------------- lighting
# Light every indoor spot a monster could spawn on (block light 0 with no sky above):
# simulate block light, then set glowing blocks into the floor at the dark spots until none are left.
log("lighting")
LIGHT_OF = {**{f"light_block_{k}": k for k in range(16)}, "lantern": 15, "soul_lantern": 10, "glowstone": 15, "shroomlight": 15, "sea_lantern": 15,
            "campfire": 15, "ochre_froglight": 15, "pearlescent_froglight": 15, "verdant_froglight": 15}
SEE_THROUGH = ("air", "structure_void", "light_block", "azalea_leaves", "carpet", "fence", "rail", "lantern", "chain", "iron_bars", "glass", "leaves",
               "web", "short_grass", "fern", "deadbush", "snow_layer", "button", "chest", "enchanting_table", "campfire",
               "moss_carpet", "candle", "sapling", "flower")
NO_SPAWN_ON = ("stairs", "slab", "leaves", "glass", "fence", "carpet", "rail", "chest", "enchanting_table", "lantern",
               "bars", "chain", "campfire", "barrel", "hay_block", "froglight", "glowstone", "shroomlight", "redstone_block")


def name_has(nm, parts):
    return any(p in nm for p in parts)


def light_tables():
    names = [P.name(i) for i in range(len(P.entries))]
    emit = np.array([LIGHT_OF.get(nm, 0) for nm in names], dtype=np.uint8)
    clear = np.array([name_has(nm, SEE_THROUGH) for nm in names])
    standable = np.array([not name_has(nm, SEE_THROUGH) and not name_has(nm, NO_SPAWN_ON) for nm in names])
    plants = ("short_grass", "fern", "large_fern", "deadbush", "poppy", "cornflower", "dandelion", "allium", "azure_bluet",
              "oxeye_daisy", "lily_of_the_valley", "tulip", "snow_layer")
    empty = np.array([nm in ("air", "structure_void") or name_has(nm, plants) for nm in names])
    return names, emit, clear, standable, empty


# only the skull and the track matter (the open country is outdoors)
LX0, LX1 = C - 150, C + 151
LZ0, LZ1 = C - 150, N
track_near = np.zeros((LX1 - LX0, H, LZ1 - LZ0), bool)
for c in track_cells:
    x, y, z = c["x"] - LX0, c["y"] + Y0, c["z"] - LZ0
    track_near[max(0, x - 3):x + 4, max(0, y - 1):y + 4, max(0, z - 3):z + 4] = True
skull_box = np.zeros_like(track_near)
skull_box[SX0 - LX0:SX1 - LX0, gy(S0 + SV0):gy(S0 + SV1), SZ0 - LZ0:SZ1 - LZ0] = HOLLOW
CARE = track_near | skull_box
OUT2 = GARDEN | ((road_d < 9) & (Z >= ROAD_END_Z - 6) & WRITE) | (camp_d < 28)
CARE_OUT = np.zeros_like(track_near)
CARE_OUT[:] = OUT2[LX0:LX1, None, LZ0:LZ1]


def simulate():
    names, emit, clear, standable, empty = light_tables()
    sub = G[LX0:LX1, :, LZ0:LZ1]
    L = emit[sub].copy()
    cl = clear[sub]
    for _ in range(15):
        nb = L.copy()
        for ax in (0, 1, 2):
            for d in (1, -1):
                sh = np.roll(L, d, axis=ax)
                if d == 1:
                    sl = [slice(None)] * 3; sl[ax] = slice(0, 1); sh[tuple(sl)] = 0
                else:
                    sl = [slice(None)] * 3; sl[ax] = slice(-1, None); sh[tuple(sl)] = 0
                nb = np.maximum(nb, np.where(sh > 0, sh - 1, 0).astype(np.uint8))
        L = np.where(cl, nb, np.maximum(L, 0)).astype(np.uint8)
        L = np.maximum(L, emit[sub])
    # sky: anything below the first light-blocking block of its column has no sky
    blocks_sky = ~cl
    sky = np.cumsum(blocks_sky[:, ::-1, :], axis=1)[:, ::-1, :] == 0
    em = empty[sub]
    spot = np.zeros(sub.shape, bool)
    spot[:, 1:-1, :] = em[:, 1:-1, :] & em[:, 2:, :] & standable[sub[:, :-2, :]]
    dark = spot & (L == 0) & ((~sky & CARE) | CARE_OUT)
    return dark, L


fixes = 0
empty_tab = light_tables()[4]
for rnd in range(24):
    dark, _ = simulate()
    pts = np.argwhere(dark)
    log(f"lighting round {rnd}: {len(pts)} dark spots")
    if len(pts) == 0:
        break
    placed_pts = []
    for (x, y, z) in pts:
        if any(abs(x - a) + abs(y - b) + abs(z - c) < 7 for a, b, c in placed_pts[-400:]):
            continue
        wx, wz = x + LX0, z + LZ0
        if (wx, y - 1 - Y0 + 0, wz) in PROTECT or (wx, y - 1 - Y0, wz) in PROTECT:
            # never touch a rail's own bed: light the wall beside it instead
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if P.name(int(G[wx + dx, y + 1, wz + dz])) not in ("air", "structure_void"):
                    G[wx + dx, y + 1, wz + dz] = B["shroomlight"]
                    break
        elif CARE_OUT[x, y, z] and not CARE[x, y, z] and all(G[wx, y + k, wz] in (AIR, VOID) or empty_tab[G[wx, y + k, wz]] for k in range(3)):
            G[wx, y, wz] = B["dark_oak_fence"]
            G[wx, y + 1, wz] = B["dark_oak_fence"]
            G[wx, y + 2, wz] = LANTERN
        else:
            G[wx, y - 1, wz] = FROG
        placed_pts.append((x, y, z))
        fixes += 1
log(f"lighting: {fixes} glowing blocks added")
# every indoor spot, for the in-game light check
names_, emit_, clear_, standable_, empty_ = light_tables()
_sub = G[LX0:LX1, :, LZ0:LZ1]
_cl = clear_[_sub]
_sky = np.cumsum((~_cl)[:, ::-1, :], axis=1)[:, ::-1, :] == 0
_em = empty_[_sub]
_spot = np.zeros(_sub.shape, bool)
_spot[:, 1:-1, :] = _em[:, 1:-1, :] & _em[:, 2:, :] & standable_[_sub[:, :-2, :]]
INDOOR_SPOTS = [(int(x) + LX0, int(y), int(z) + LZ0) for x, y, z in np.argwhere(_spot & ((~_sky & CARE) | CARE_OUT))]
log(f"indoor spots: {len(INDOOR_SPOTS)}")

# ----------------------------------------------------------------- output
out = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(out, exist_ok=True)
sdir = os.path.join(out, "structures", "skullmtn")
os.makedirs(sdir, exist_ok=True)
for f in os.listdir(sdir):
    os.remove(os.path.join(sdir, f))
# trim empty layers at the top so the structure stays under the build limit
top_y = int(np.nonzero(G.any(axis=(0, 2)))[0].max()) + 1
G = G[:, :top_y, :]
H = top_y
HANGING_IDS = [i for i, (nm, st) in enumerate(P.entries) if st.get("hanging") is True or nm.endswith("cave_vines")]
HANG_FIX = []
tiles = []
T = 64
for tx in range(0, N, T):
    for tz in range(0, N, T):
        for ty in range(0, H, T):
            blk = G[tx:tx + T, ty:ty + T, tz:tz + T]
            if not blk.any():
                continue
            name = f"t{tx // T}_{ty // T}_{tz // T}"
            write_mcstructure(os.path.join(sdir, name + ".mcstructure"), blk, P)
            # hanging blocks in a piece's top layer hang from the piece above, which is placed later:
            # the placer puts these pieces down a second time at the end
            if blk.shape[1] == T:
                for (i, k) in np.argwhere(np.isin(blk[:, -1, :], HANGING_IDS)):
                    nm, st = P.entries[int(blk[i, -1, k])]
                    HANG_FIX.append([tx + int(i), ty + T - 1, tz + int(k), nm, st])
            tiles.append({"id": f"skullmtn:{name}", "dx": tx, "dy": ty, "dz": tz, "sx": blk.shape[0], "sy": blk.shape[1], "sz": blk.shape[2]})
manifest = {"size": [N, H, N], "center": [C, Y0, C], "tiles": tiles, "hang": HANG_FIX}
json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), indent=1)
np.save(os.path.join(out, "grid.npy"), G)
json.dump({"palette": [[n, s] for n, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
json.dump({"power": [[track_cells[i]["x"], track_cells[i]["y"] - 1 + Y0, track_cells[i]["z"]] for i in power_cells], "cells": track_cells, "start": [START[0], 1, START[1]], "end": [cells[-1][0], F1_REL, cells[-1][1]]}, open(os.path.join(out, "track.json"), "w"))
info = {
    "S0": S0, "ZC": ZC, "F": [F1, F2, F3], "STW": STW, "C": C, "Y0": Y0,
    "peaks": PEAKS, "track_len": n, "kinds": {k: sum(1 for c in track_cells if c["kind"] == k) for k in ("tunnel", "ledge", "skull")},
    "blocks": int(np.count_nonzero(G > AIR)), "palette_size": len(P.entries), "tiles": len(tiles),
    "max_rel": int(np.nonzero(G.any(axis=(0, 2)))[0].max()) - Y0,
}
json.dump(info, open(os.path.join(out, "info.json"), "w"), indent=1)
json.dump(INDOOR_SPOTS, open(os.path.join(out, "spots.json"), "w"))
log("done", json.dumps(info)[:600])

