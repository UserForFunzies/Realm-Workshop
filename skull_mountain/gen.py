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
H = 288
Y0 = 16
C = N // 2
RF = 218  # footprint radius
CLEAR_TO = 34  # above the new surface, clear old trees/hills up to this rel height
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
# outer skirt down to the surrounding ground
S = S * np.clip((RF - 6 - R) / 22, 0, 1)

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

# --- skull placement (front faces +z)
S0 = 138  # rel height of the bottom of the jaw
ZC = C + 22  # skull centre z
front = (Z - ZC > 18) & (np.abs(X - C) < 38)
S = np.where(front, np.minimum(S, S0 - 2 - np.clip((Z - ZC - 18) * 0.15, 0, 6)), S)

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
for x in range(N):
    col_in = INSIDE[x]
    if not col_in.any():
        continue
    s = surf[x][None, :]  # (1, N)
    y = yy[:, None]  # (H, 1)
    rel = y - Y0
    depth = s - y
    strata = ((rel + off[x][None, :]) // 5) % 6
    rock = np.where(ZONE_CORE[x][None, :], ROCK_CORE[strata], ROCK_RING[strata])
    rock = np.where(rel < -2, B["stone"], rock)
    t = top[x][None, :]
    sub = np.vectorize(lambda v: SUB.get(int(v), int(v)), otypes=[np.uint16])(top[x])[None, :]
    col = np.where(depth == 0, t, np.where((depth > 0) & (depth <= 3), np.where(sub == t, rock, sub), rock))
    col = np.where(depth < 0, np.where(rel <= np.maximum(S[x][None, :] + 1, CLEAR_TO), AIR, VOID), col)
    col = np.where(col_in[None, :], col, VOID)
    G[x] = col.astype(np.uint16)
log("fill done")

# ----------------------------------------------------------------- the skull
log("skull")
SX0, SX1 = C - 40, C + 41
SZ0, SZ1 = ZC - 40, ZC + 45
SV0, SV1 = -6, 82
uu = np.arange(SX0, SX1)[:, None, None] - C
vv = np.arange(SV0, SV1)[None, :, None].astype(float)
ww = np.arange(SZ0, SZ1)[None, None, :] - ZC
U, V, W = np.broadcast_arrays(uu.astype(float), vv, ww.astype(float))


def sd_ell(c, r):
    px, py, pz = (U - c[0]) / r[0], (V - c[1]) / r[1], (W - c[2]) / r[2]
    k0 = np.sqrt(px * px + py * py + pz * pz)
    k1 = np.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def sd_rbox(c, b, rr):
    qx, qy, qz = np.abs(U - c[0]) - b[0], np.abs(V - c[1]) - b[1], np.abs(W - c[2]) - b[2]
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - rr


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


cran = sd_ell((0, 46, -4), (31, 28, 31))
face = sd_rbox((0, 21, 6), (21, 13, 19), 6)
cheeks = np.minimum(sd_ell((25, 30, 10), (7, 6, 16)), sd_ell((-25, 30, 10), (7, 6, 16)))
brow = sd_ell((0, 40, 20), (29, 5, 9))
jaw = sd_rbox((0, 6, 7), (20, 4, 18), 4)
chin = sd_ell((0, 4, 23), (14, 6, 8))
rami = np.minimum(sd_rbox((24, 14, -6), (3, 9, 6), 2), sd_rbox((-24, 14, -6), (3, 9, 6), 2))
sdf = smin(cran, face, 8)
sdf = smin(sdf, cheeks, 3)
sdf = smin(sdf, brow, 3)
sdf = smin(sdf, jaw, 4)
sdf = smin(sdf, chin, 3)
sdf = smin(sdf, rami, 3)
SOLID = sdf < 0
HOLLOW = sdf < -3.0

# floors (rel to S0): F1 walk level 13, F2 walk 27, F3 walk 44
F1, F2, F3 = 13, 27, 44
# openings
EYE_U = 15
eyes = np.zeros(U.shape, bool)
sockets = np.zeros(U.shape, bool)
for su in (-EYE_U, EYE_U):
    eyes |= ((np.abs(U - su) / 7.0) ** 4 + (np.abs(V - 32.5) / 6.0) ** 4 <= 1) & (V >= F2) & (W > 2)
    sockets |= ((U - su) ** 2 / 10.5**2 + (V - 32) ** 2 / 8.5**2 <= 1) & (W > 8) & (sdf > -2.5)
nose = (V >= F2) & (V <= 36) & (np.abs(U) <= 1 + (36 - V) * 0.38) & (W > 10)
mouth = (np.abs(U) <= 12.5) & (V >= F1) & (V <= 23) & (W > -2)
lips = (np.abs(U) <= 17.5) & (V >= 15) & (V <= 21) & (W > 14)
OPEN = eyes | nose | mouth | lips | (sockets & ~eyes & (V > F2 - 1))
SOLID &= ~OPEN
HOLLOW |= OPEN & (sdf < 0)

# stairwell (spiral staircase) at the back centre
STW = -9  # w of the stair axis
STR = 6.2
rst = np.hypot(U, W - STW)
ust, wst = U, W - STW

skull_noise = fbm((SX1 - SX0, SZ1 - SZ0), 7, 3, 51)
calc_mask = (skull_noise[:, None, :] > 0.62)
skull_mat = np.where(calc_mask, B["calcite"], BONE).astype(np.uint16)
crack = (fbm((SX1 - SX0, SZ1 - SZ0), 4, 2, 52)[:, None, :] > 0.8) & (V % 7 == 3)
skull_mat = np.where(crack, B["tuff"], skull_mat)

shell = SOLID & ~HOLLOW
inner = SOLID & (sdf >= -3.0) & (sdf < -2.0)  # the interior face of the wall

sub = G[SX0:SX1, gy(S0 + SV0):gy(S0 + SV1), SZ0:SZ1]
# remove mountain rock inside the skull, then lay the shell
sub[SOLID | HOLLOW] = AIR
sub[shell] = skull_mat[shell]
# interior wall lining: polished blackstone bricks, quartz pilasters, gold trim lines
lining = inner & ~OPEN
pil = lining & (((U.astype(int) % 6) == 0) | ((W.astype(int) % 6) == 0))
sub[lining] = B["polished_blackstone_bricks"]
sub[pil] = QUARTZ_PILLAR
trim = lining & np.isin(V.astype(int), [F1, F1 + 10, F2, F2 + 13, F3, F3 + 9])
sub[trim] = B["gold_block"]

# floors: solid below F1; slabs for F2 and F3
fl1 = HOLLOW & (V < F1)
sub[fl1] = B["polished_blackstone"]
for fv in (F2, F3):
    slab = HOLLOW & ((V == fv - 1) | (V == fv - 2)) & ~(rst <= STR + 0.4)
    sub[slab] = B["polished_blackstone_bricks"]
    under = slab & (V == fv - 2) & ((U.astype(int) % 5 == 0) | (W.astype(int) % 5 == 0))
    sub[under] = B["gilded_blackstone"]


def floor_pattern(fv):
    top_mask = HOLLOW & (V == fv - 1) & ~(rst <= STR + 0.4) & ~OPEN
    checker = ((U.astype(int) + W.astype(int)) % 2 == 0)
    sub[top_mask & checker] = B["polished_blackstone"]
    sub[top_mask & ~checker] = B["chiseled_polished_blackstone"]
    # gold border one block in from the walls
    near_wall = top_mask & (sdf >= -5.0) & (sdf < -4.0)
    sub[near_wall] = B["gold_block"]
    # gold ring around the stairwell
    sub[top_mask & (rst > STR + 0.4) & (rst <= STR + 1.4)] = B["gold_block"]


for fv in (F1, F2, F3):
    floor_pattern(fv)
G[SX0:SX1, gy(S0 + SV0):gy(S0 + SV1), SZ0:SZ1] = sub


# helpers in skull-local coordinates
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
        return float(sdf[i, j, k])
    return 99.0


# teeth along the mouth
def front_w(u, v):
    for w in range(44, -10, -1):
        if sdf_at(u, v, w) < 0:
            return w
    return None


for u in range(-18, 19):
    au = abs(u)
    if au < 8:
        continue
    fw = front_w(u, 24) or front_w(u, 25)
    if fw is None:
        continue
    if au in (10, 11):  # upper fangs
        for v in range(19, 24):
            for w in (fw - 1, fw - 2):
                sput(u, v, w, BONE)
    elif au % 3 == 0:
        for w in (fw - 1, fw - 2):
            sput(u, 23, w, B["calcite"])
    fwl = front_w(u, 12) or fw
    if au in (13, 14):  # lower fangs
        for v in (13, 14, 15):
            sput(u, v, fwl - 1, BONE)
    elif au % 3 == 1:
        sput(u, 13, fwl - 1, B["calcite"])

# ----------------------------------------------------------------- spiral staircase
log("staircase")
STEPS_PER_TURN = 16
n_steps = F3 - F1  # 31 rises: from F1 walk level to F3 floor
for t in range(1, n_steps + 1):
    a0 = 2 * math.pi * (t - 1) / STEPS_PER_TURN
    a1 = 2 * math.pi * t / STEPS_PER_TURN
    v_top = F1 - 1 + t  # the step block; you stand at v_top + 1
    amid = (a0 + a1) / 2
    tx, tz = -math.sin(amid), math.cos(amid)  # direction of travel (counterclockwise in u, w)
    d = ("E" if tx > 0 else "W") if abs(tx) >= abs(tz) else ("S" if tz > 0 else "N")
    for du in range(-7, 8):
        for dw in range(-7, 8):
            r = math.hypot(du, dw)
            if r < 1.6 or r > STR:
                continue
            aa = (math.atan2(dw, du) - a0) % (2 * math.pi)
            if aa >= (a1 - a0):
                continue
            sput(du, v_top, STW + dw, stairs("polished_blackstone_brick_stairs", d))
            sput(du, v_top - 1, STW + dw, B["polished_blackstone_bricks"])
            if r > STR - 1.0:
                sput(du, v_top - 1, STW + dw, B["gold_block"])
# central column from F1 floor to the top of F3
top_v = F3
while is_hollow(0, top_v, STW):
    top_v += 1
for v in range(F1 - 1, top_v):
    for du in (-1, 0, 1):
        for dw in (-1, 0, 1):
            b = B["gold_block"] if (v - F1) % 8 == 0 else (QUARTZ_PILLAR if du == 0 and dw == 0 else CHISELED_QUARTZ)
            if abs(du) + abs(dw) == 2:
                continue
            sput(du, v, STW + dw, b)
# balustrade around the stairwell openings on F2 and F3 (leave the step that meets the floor open)
for fv in (F2, F3):
    t_join = fv - F1  # this step lands on the floor
    a_join = 2 * math.pi * (t_join - 0.5) / STEPS_PER_TURN
    for du in range(-8, 9):
        for dw in range(-8, 9):
            r = math.hypot(du, dw)
            if not (STR + 0.4 < r <= STR + 1.4):
                continue
            a = math.atan2(dw, du)
            gap = abs((a - a_join + math.pi) % (2 * math.pi) - math.pi)
            if gap < 0.55:
                continue
            if is_hollow(du, fv, STW + dw) and sget(du, fv, STW + dw) == AIR:
                sput(du, fv, STW + dw, B["dark_oak_fence"])


# ----------------------------------------------------------------- interior furnishing
log("furnishing")


def walk_air(u, v, w):
    return is_hollow(u, v, w) and sget(u, v, w) == AIR


def ceiling(u, v, w):
    while walk_air(u, v, w):
        v += 1
    return v


def chandelier(u, w, v_floor):
    vc = ceiling(u, v_floor, w)
    if vc - v_floor < 7:
        return
    hub = vc - 4
    for v in range(hub + 1, vc):
        sput(u, v, w, CHAIN)
    sput(u, hub, w, B["gold_block"])
    for du, dw in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        sput(u + du, hub, w + dw, B["gilded_blackstone"])
        sput(u + du * 2, hub, w + dw * 2, B["gold_block"])
        sput(u + du * 2, hub - 1, w + dw * 2, LANTERN_HANG)
    sput(u, hub - 1, w, LANTERN_HANG)


def column(u, w, v_floor):
    vc = ceiling(u, v_floor, w)
    for v in range(v_floor, vc):
        sput(u, v, w, QUARTZ_PILLAR)
    sput(u, v_floor, w, B["gold_block"])
    sput(u, vc - 1, w, B["gold_block"])
    for du, dw in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        if walk_air(u + du, v_floor, w + dw):
            sput(u + du, v_floor, w + dw, LANTERN)


# F1: the mouth hall and dragon landing
for w in range(-2, 40):
    for u in range(-2, 3):
        if walk_air(u, F1, w) and sget(u, F1 - 1, w) not in (AIR, VOID):
            sput(u, F1, w, B["red_carpet"])
for (u, w) in ((-14, 2), (14, 2), (-14, 14), (14, 14)):
    if walk_air(u, F1, w):
        column(u, w, F1)
for (u, w) in ((0, 6), (0, 18)):
    chandelier(u, w, F1)
# dragon nest corner: hay and gold
for u in range(14, 21):
    for w in range(-8, -1):
        if walk_air(u, F1, w):
            sput(u, F1, w, HAY)
            if (u + w) % 3 == 0 and walk_air(u, F1 + 1, w):
                sput(u, F1 + 1, w, B["raw_gold_block"])
# F2: library between the eyes
for w in range(-14, 6):
    for u in (-20, -19, 19, 20):
        for v in (F2, F2 + 1, F2 + 2):
            if walk_air(u, v, w) and not walk_air(u + (1 if u > 0 else -1), v, w):
                sput(u, v, w, B["bookshelf"])
def wall_ring(fv, block, height, w_max, every_lantern=4):
    """Line the inner wall of a floor with `block`, `height` high, behind w_max (keeps the face open)."""
    k = 0
    for w in range(-44, w_max):
        for u in range(-42, 43):
            if not walk_air(u, fv, w) or math.hypot(u, w - STW) < STR + 3:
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
            if walk_air(u, fv, w) and math.hypot(u, w - STW) > STR + 1.5:
                edge = u in (u0, u1) or w in (w0, w1)
                sput(u, fv, w, B["red_carpet"] if edge else B["black_carpet"])


# F2: library around the walls, a reading room in the middle, the eye bays left clear for dragons
wall_ring(F2, B["bookshelf"], 3, 12)
if walk_air(0, F2, 7):
    sput(0, F2, 7, B["enchanting_table"])
for (u, w) in ((-11, -1), (11, -1), (-11, 15), (11, 15)):
    if walk_air(u, F2, w):
        column(u, w, F2)
rug(F2, -9, 9, 1, 13)
# F1 and F3 get gilded wall panels too
wall_ring(F1, B["gilded_blackstone"], 1, 2, every_lantern=3)
wall_ring(F3, B["bookshelf"], 2, 40, every_lantern=3)
for (u, w) in ((-EYE_U, 8), (EYE_U, 8), (0, 0)):
    chandelier(u, w, F2)
for su in (-EYE_U, EYE_U):  # soul lanterns flank each eye bay
    for du in (-8, 8):
        for w in range(30, 0, -1):
            if walk_air(su + du, F2, w):
                sput(su + du, F2, w, SOUL_LANTERN)
                break
# F3: the treasure vault and throne
for w in range(-10, 16):
    for u in range(-22, 23):
        if not walk_air(u, F3, w):
            continue
        r = math.hypot(u, w - STW)
        if r <= STR + 1.5:
            continue
        if math.hypot(u, w - 3) < 5:
            sput(u, F3, w, B["red_carpet"])
gold_spots = [(-14, -4), (13, -6), (-10, 10), (11, 9)]
for (gu, gw) in gold_spots:
    for du in range(-3, 4):
        for dw in range(-3, 4):
            h = 3 - int(math.hypot(du, dw) + 0.5)
            for v in range(F3, F3 + max(0, h)):
                if walk_air(gu + du, v, gw + dw):
                    sput(gu + du, v, gw + dw, B["gold_block"] if (du + dw) % 2 else B["raw_gold_block"])
# throne at the front, facing back toward the stairs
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
chandelier(0, 4, F3)
chandelier(-12, -6, F3)
chandelier(12, -6, F3)

# ----------------------------------------------------------------- mine-cart track
log("track")
START = (C + 2, C + 100)
F1_REL = S0 + F1  # rail rel height on the F1 floor
END_Z = ZC + 4
END_X = C - 12
S_orig = S.copy()

# contour radius table: for each direction, how far out the mountain is at least h tall
ANGS = np.radians(np.arange(0, 360, 1.0))
RS = np.arange(0, 140, 0.5)
ray_h = np.zeros((len(ANGS), len(RS)))
for ai, a in enumerate(ANGS):
    px = np.clip(np.round(C + RS * math.cos(a)).astype(int), 0, N - 1)
    pz = np.clip(np.round(C + RS * math.sin(a)).astype(int), 0, N - 1)
    ray_h[ai] = np.minimum.accumulate(np.where(ZONE_CORE[px, pz] | (RS < 30), Sf[px, pz], 0))


def contour_r(theta, h):
    ai = int(round(math.degrees(theta))) % 360
    below = np.nonzero(ray_h[ai] < h)[0]
    return RS[below[0]] if len(below) else RS[-1]


# The curve: start at the camp (south, theta = +90deg), spiral counterclockwise on the map
# (theta decreasing: east, north, west, south, east, north, west) and finish on the west side
# just north of END_Z, then go south and turn east into the skull.
TH0 = math.radians(90)
x_end_guess = C - 44
TH1 = math.atan2(END_Z - 8 - C, x_end_guess - C) - 2 * math.pi * 2  # about -215deg - 360deg
SWEEP = TH0 - TH1
PLAN_TOP = F1_REL


def plan_h(frac):
    return 1 + (PLAN_TOP - 1) * min(1.0, max(0.0, (frac - 0.02) / 0.9))


def offset(theta, frac):
    if frac > 0.93:
        return -8.0
    if frac < 0.03:
        return 3.0
    return -3.0 - 5.0 * math.sin(4.5 * theta)


pts = []
M = 6000
for k in range(M + 1):
    frac = k / M
    th = TH0 - SWEEP * frac
    h = plan_h(frac)
    r = contour_r(th, h) + offset(th, frac)
    pts.append((C + r * math.cos(th), C + r * math.sin(th), frac))

# turn the smooth curve into a 4-connected rail path with long straight runs
JOG = 3


def axis_dir(dx, dz):
    if abs(dx) >= abs(dz):
        return "E" if dx > 0 else "W"
    return "S" if dz > 0 else "N"


cells = []  # (x, z, out_dir, frac)
x, z = START
d = "E"
k = 0
while k < len(pts) - 1:
    tx, tz, frac = pts[k]
    nx_, nz_, _ = pts[min(len(pts) - 1, k + 30)]
    want = axis_dir(nx_ - tx, nz_ - tz)
    if want != d and want != OPP[d]:
        d = want
    ddx, ddz = DIRS[d]
    along = (tx - x) * ddx + (tz - z) * ddz
    perp_x, perp_z = (tx - x) * (1 - abs(ddx)), (tz - z) * (1 - abs(ddz))
    perp = perp_x + perp_z
    if abs(perp) >= JOG:
        pd = axis_dir(perp_x, perp_z)
        for _ in range(int(abs(perp))):
            cells.append((x, z, pd, frac))
            px_, pz_ = DIRS[pd]
            x += px_
            z += pz_
        continue
    if along >= 1:
        cells.append((x, z, d, frac))
        x += ddx
        z += ddz
        continue
    k += 1
# finish: south to END_Z, then east into the skull
while z < END_Z:
    cells.append((x, z, "S", 1.0))
    z += 1
while x <= END_X:
    cells.append((x, z, "E", 1.0))
    x += 1
# drop accidental repeats (a cell visited twice)
seen = {}
for i, c in enumerate(cells):
    if (c[0], c[1]) in seen:
        raise RuntimeError(f"track crosses itself at {c[:2]}")
    seen[(c[0], c[1])] = i
n = len(cells)
out_dir = [c[2] for c in cells]
in_dir = [out_dir[0]] + out_dir[:-1]
corner = [in_dir[i] != out_dir[i] for i in range(n)]
final_leg_start = n - (END_X - cells[-1][0] + 1) - sum(1 for c in cells if c[3] == 1.0 and c[2] == "E")
last_curve = max(i for i in range(n) if cells[i][3] < 1.0)
allowed = [False] * n
for i in range(14, last_curve + 6):
    if i + 2 >= n:
        break
    if any(corner[j] for j in range(max(0, i - 2), min(n, i + 3))):
        continue
    allowed[i] = True
asc = [0] * n
y = 1
i = 0
while i < n:
    tgt = plan_h(cells[i][3])
    if allowed[i] and y < round(tgt) and y < F1_REL:
        asc[i] = 1
        y += 1
    i += 1
if y < F1_REL:
    # catch up on any remaining allowed cells, latest first
    for i in range(n - 1, -1, -1):
        if y >= F1_REL:
            break
        if allowed[i] and not asc[i]:
            asc[i] = 1
            y += 1
assert y == F1_REL, f"track only reaches {y}, needs {F1_REL}"
ys = [1]
for i in range(n - 1):
    ys.append(ys[-1] + asc[i])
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
flat_run = 0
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
        flat_run = 0
    elif 1 <= i <= 5 and not any(corner[1:7]):
        # launch boosters right after the base station
        rb = P("golden_rail", rail_direction=RAIL_STRAIGHT[d], rail_data_bit=True)
        if i == 3:
            power_cells.append(i)
    elif asc[i]:
        rb = P("golden_rail", rail_direction=RAIL_ASC[d], rail_data_bit=True)
        if not asc[i - 1] or (i % 6 == 0):
            power_cells.append(i)
        flat_run = 0
    else:
        flat_run += 1
        straight = RAIL_STRAIGHT[d]
        if flat_run % 6 == 0 and 7 < i < n - 3 and not corner[i - 1] and not corner[i + 1]:
            rb = P("golden_rail", rail_direction=straight, rail_data_bit=True)
            power_cells.append(i)
        else:
            rb = P("rail", rail_direction=straight)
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
            if kind == "tunnel" and i % 12 == 0:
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

# cobwebs in the eye sockets and on the skull's brow
for su in (-EYE_U, EYE_U):
    for _ in range(14):
        u = su + int(rng.integers(-9, 10))
        v = int(rng.integers(F2, F2 + 11))
        w = front_w(u, v)
        if w is not None and sget(u, v, w + 1) == AIR and sdf_at(u, v, w + 1) > 0:
            sput(u, v, w + 1, B["web"])

# road lantern posts and base camp
for k, (rx, rz) in enumerate(road_pts[::14]):
    side = 1 if k % 2 else -1
    x, z = int(round(rx)) + side * 4, int(rz)
    g = ground_y(x, z)
    if g is None or not INSIDE[x, z]:
        continue
    put(x, g + 1, z, B["spruce_fence"])
    put(x, g + 2, z, B["spruce_fence"])
    put(x, g + 3, z, LANTERN)
cx_, cz_ = CAMP
put(cx_ + 2, 1, cz_ + 4, CAMPFIRE)
for (dx, dz, b) in ((0, 4, LOG["x"]), (4, 4, LOG["x"]), (2, 6, LOG["z"]), (2, 2, LOG["z"])):
    put(cx_ + dx, 1, cz_ + dz, b)
for (dx, dz) in ((-4, 4), (-4, 5), (-3, 5)):
    put(cx_ + dx, 1, cz_ + dz, barrel())
put(cx_ - 4, 2, cz_ + 4, LANTERN)
for (dx, dz) in ((7, 4), (8, 4), (7, 5)):
    put(cx_ + dx, 1, cz_ + dz, HAY)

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
            tiles.append({"id": f"skullmtn:{name}", "dx": tx, "dy": ty, "dz": tz, "sx": blk.shape[0], "sy": blk.shape[1], "sz": blk.shape[2]})
manifest = {"size": [N, H, N], "center": [C, Y0, C], "tiles": tiles}
json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), indent=1)
np.save(os.path.join(out, "grid.npy"), G)
json.dump({"palette": [[n, s] for n, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
json.dump({"cells": track_cells, "start": [START[0], 1, START[1]], "end": [cells[-1][0], F1_REL, cells[-1][1]]}, open(os.path.join(out, "track.json"), "w"))
info = {
    "S0": S0, "ZC": ZC, "F": [F1, F2, F3], "EYE_U": EYE_U, "STW": STW, "STR": STR, "C": C, "Y0": Y0,
    "peaks": PEAKS, "track_len": n, "kinds": {k: sum(1 for c in track_cells if c["kind"] == k) for k in ("tunnel", "ledge", "skull")},
    "blocks": int(np.count_nonzero(G > AIR)), "palette_size": len(P.entries), "tiles": len(tiles),
    "max_rel": int(np.nonzero(G.any(axis=(0, 2)))[0].max()) - Y0,
}
json.dump(info, open(os.path.join(out, "info.json"), "w"), indent=1)
log("done", json.dumps(info)[:600])

