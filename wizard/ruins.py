"""The ruined fortification around the wizard's tower: rough ground, a dry moat with a broken bridge,
a broken curtain wall with collapsed towers, roofless buildings, a graveyard, a ceremonial path
and the corruption spreading from the tower."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, C, COBBLE, D, DX, DZ, G, GRAVEL, LOCKED, MOSSY_COBBLE, MOSSY_SB, CRACKED_SB, N, STONE_BRICKS,
                  VOID, WATER, Y0, ANDESITE, DIRT, STONE, b, fbm, fill, get, log, mix, put, rng, slab, stairs)

R_SITE = 104
R_MOAT = (88, 96)
R_WALL = 80
SIDES = 10
RR = np.hypot(DX, DZ)
ANG = np.arctan2(DZ, DX)
ROUGH = (fbm((N, N), 18, 3, 301) - 0.5) * 5 + (fbm((N, N), 6, 2, 302) - 0.5) * 2
GROUND_H = np.zeros((N, N), np.int16)

RUIN_MIX = [(MOSSY_SB, 0.25), (CRACKED_SB, 0.25), (STONE_BRICKS, 0.2), (MOSSY_COBBLE, 0.12), (COBBLE, 0.1), (ANDESITE, 0.08)]
RUBBLE = [MOSSY_COBBLE, COBBLE, GRAVEL, CRACKED_SB, MOSSY_SB, ANDESITE]


def ruin(x, rel, z):
    return mix(RUIN_MIX, x, rel, z)


def poly_r(a):
    """Radius of the regular wall polygon (SIDES sides) at angle a, flat sides facing the axes."""
    seg = 2 * math.pi / SIDES
    t = (a + seg / 2) % seg - seg / 2
    return R_WALL * math.cos(math.pi / SIDES) / math.cos(t)


def ground():
    log("ground")
    edge = R_SITE + (fbm((N, N), 20, 2, 303) - 0.5) * 16
    for x in range(N):
        for z in range(N):
            r = RR[x, z]
            if r > edge[x, z]:
                continue
            flat = 1 - np.clip((34 - r) / 10, 0, 1)  # flat around the tower
            fade = np.clip((edge[x, z] - r) / 10, 0, 1)
            h = int(round(ROUGH[x, z] * flat * fade))
            GROUND_H[x, z] = h
            for rel in range(-Y0, h - 3):
                put(x, rel, z, STONE)
            for rel in range(max(-Y0, h - 3), h):
                put(x, rel, z, DIRT)
            n_ = float(fbm_cache[x, z])
            if r < 30:
                top = b("soul_soil") if n_ > 0.55 else (b("soul_sand") if n_ > 0.45 else b("coarse_dirt"))
            else:
                top = b("podzol") if n_ > 0.62 else (b("coarse_dirt") if n_ > 0.5 else (GRAVEL if n_ < 0.25 else b("grass_block")))
            put(x, h, z, top)
            for rel in range(h + 1, 50):
                put(x, rel, z, AIR)


fbm_cache = fbm((N, N), 7, 3, 304)


def dry_moat():
    log("dry moat")
    for x in range(N):
        for z in range(N):
            r = RR[x, z]
            if not (R_MOAT[0] <= r <= R_MOAT[1]):
                continue
            mid = (R_MOAT[0] + R_MOAT[1]) / 2
            depth = int(round(5 * (1 - ((r - mid) / ((R_MOAT[1] - R_MOAT[0]) / 2)) ** 2)))
            h = GROUND_H[x, z]
            for rel in range(h - depth + 1, h + 1):
                put(x, rel, z, AIR)
            bottom = h - depth
            put(x, bottom, z, b("mud") if fbm_cache[x, z] > 0.4 else GRAVEL)
            if depth >= 4 and fbm_cache[x, z] > 0.62:
                put(x, bottom, z, WATER)
                put(x, bottom - 1, z, b("mud"))
            GROUND_H[x, z] = bottom
    # the broken bridge on the south: two stone piers and half a deck
    for z in range(C + R_MOAT[0] - 1, C + R_MOAT[1] + 2):
        broken = C + 91 <= z <= C + 93
        for dx in range(-3, 4):
            x = C + dx
            if not broken:
                put(x, 0, z, ruin(x, 0, z) if abs(dx) < 3 else ruin(x, 1, z))
                if abs(dx) == 3 and rng.random() < 0.6:
                    put(x, 1, z, b("mossy_stone_brick_wall", wall_post_bit=True, wall_connection_type_east="none",
                                    wall_connection_type_west="none", wall_connection_type_north="tall", wall_connection_type_south="tall"))
            if z in (C + R_MOAT[0] + 1, C + R_MOAT[1] - 1):
                for rel in range(-6, 0):
                    put(x, rel, z, ruin(x, rel, z))
    for k in range(8):  # rubble from the fallen span
        put(C + int(rng.integers(-3, 4)), int(GROUND_H[C, C + 92]) + 1, C + 91 + int(rng.integers(0, 3)), RUBBLE[k % len(RUBBLE)])


def wall_height(a):
    """Broken top: mostly 6..14 high, with collapsed stretches."""
    n = 0.5 + 0.5 * math.sin(a * 3.1 + 1.3) * math.cos(a * 7.3) + 0.25 * math.sin(a * 17.0)
    if n < 0.3:
        return int(1 + n * 6)  # a collapsed gap
    return int(6 + n * 9)


def curtain():
    log("ruined wall")
    for x in range(N):
        for z in range(N):
            a = ANG[x, z]
            pr = poly_r(a)
            r = RR[x, z]
            if not (pr - 2 <= r <= pr + 2):
                continue
            h = wall_height(a) + int((fbm_cache[x, z] - 0.5) * 3)
            if abs(DX[x, z]) <= 4 and DZ[x, z] > 0:
                h = 0  # the broken gateway
            g0 = int(GROUND_H[x, z])
            for rel in range(g0 - 2, g0 + h + 1):
                put(x, rel, z, ruin(x, rel, z))
            if h > 8 and r > pr + 1 and (x + z) % 2 == 0 and fbm_cache[x, z] > 0.45:
                put(x, g0 + h + 1, z, ruin(x, g0 + h + 1, z))  # crenel stumps
            if h > 2 and rng.random() < 0.05:
                put(x, g0 + h + 1, z, b("moss_carpet"))
    # rubble spread on both sides of the wall, heavier at the gaps
    for _ in range(4500):
        a = rng.uniform(-math.pi, math.pi)
        pr = poly_r(a)
        rad = pr + rng.normal(0, 5)
        x, z = int(round(C + rad * math.cos(a))), int(round(C + rad * math.sin(a)))
        if not (0 <= x < N and 0 <= z < N) or abs(rad - pr) < 2.5:
            continue
        if wall_height(a) > 5 and rng.random() < 0.6:
            continue
        g0 = int(GROUND_H[x, z])
        k = int(rng.integers(len(RUBBLE)))
        if get(x, g0 + 1, z) == AIR:
            put(x, g0 + 1, z, RUBBLE[k] if rng.random() < 0.7 else
                stairs("mossy_stone_brick_stairs", ["N", "S", "E", "W"][int(rng.integers(4))]))
            if rng.random() < 0.25 and get(x, g0 + 2, z) == AIR:
                put(x, g0 + 2, z, slab("stone_brick_slab"))


def broken_tower(cx, cz, r=6, top=None):
    """A round tower with a jagged, partly fallen top; no roof, no floors, cobwebs inside."""
    top = top or int(rng.integers(10, 26))
    fall = rng.uniform(-math.pi, math.pi)
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = math.hypot(dx, dz)
            if d > r + 0.5:
                continue
            x, z = cx + dx, cz + dz
            g0 = int(GROUND_H[x, z])
            a = math.atan2(dz, dx)
            gap = abs((a - fall + math.pi) % (2 * math.pi) - math.pi)
            h = top - (int((1.2 - gap) * 14) if gap < 1.2 else 0) + int((fbm_cache[x, z] - 0.5) * 6)
            for rel in range(g0 - 2, g0 + max(1, h) + 1):
                put(x, rel, z, ruin(x, rel, z) if d > r - 1.6 else (AIR if rel > g0 else ruin(x, rel, z)))
            if d <= r - 1.6 and rng.random() < 0.03:
                put(x, g0 + int(rng.integers(2, max(3, h))), z, b("web"))
    LOCKED[max(0, cx - r - 1):cx + r + 2, max(0, cz - r - 1):cz + r + 2] = True


def towers():
    log("broken towers")
    for i in range(SIDES):
        a = -math.pi / 2 + (i + 0.5) * 2 * math.pi / SIDES
        pr = R_WALL / math.cos(math.pi / SIDES)
        broken_tower(int(round(C + pr * math.cos(a))), int(round(C + pr * math.sin(a))))
    for s in (-1, 1):  # the gatehouse stumps
        broken_tower(C + s * 8, C + int(R_WALL * math.cos(math.pi / SIDES)), r=5, top=int(rng.integers(12, 18)))


def roofless(x0, z0, w, d):
    """A roofless ruined building: jagged walls 1..5 high, a doorway, debris and maybe a chest."""
    for dx in range(w):
        for dz in range(d):
            x, z = x0 + dx, z0 + dz
            g0 = int(GROUND_H[x, z])
            edge = dx in (0, w - 1) or dz in (0, d - 1)
            put(x, g0, z, ruin(x, g0, z) if edge else (b("cobblestone") if rng.random() < 0.4 else b("coarse_dirt")))
            if edge:
                h = max(0, int(1 + fbm_cache[x, z] * 6 - (2 if rng.random() < 0.2 else 0)))
                if (dx == w // 2 and dz == d - 1):
                    h = 0
                for rel in range(g0 + 1, g0 + h + 1):
                    put(x, rel, z, ruin(x, rel, z))
            elif rng.random() < 0.06:
                put(x, g0 + 1, z, RUBBLE[int(rng.integers(len(RUBBLE)))])
            elif rng.random() < 0.02:
                put(x, g0 + 1, z, b("web"))
    if rng.random() < 0.5:
        put(x0 + 1, int(GROUND_H[x0 + 1, z0 + 1]) + 1, z0 + 1, b("chest", **{"minecraft:cardinal_direction": "south"}))
    LOCKED[x0 - 1:x0 + w + 1, z0 - 1:z0 + d + 1] = True


def free_area(x0, z0, w, d):
    return 0 <= x0 and 0 <= z0 and x0 + w < N and z0 + d < N and not LOCKED[x0 - 2:x0 + w + 2, z0 - 2:z0 + d + 2].any()


def buildings():
    log("ruined buildings")
    made = 0
    for _ in range(400):
        if made >= 14:
            break
        a = rng.uniform(-math.pi, math.pi)
        r = rng.uniform(36, 68)
        w, d = int(rng.integers(7, 13)), int(rng.integers(6, 11))
        x0, z0 = int(C + r * math.cos(a)) - w // 2, int(C + r * math.sin(a)) - d // 2
        if abs(x0 + w // 2 - C) < 8 and z0 > C:  # keep the path clear
            continue
        if free_area(x0, z0, w, d):
            roofless(x0, z0, w, d)
            made += 1
    log("ruined buildings:", made)


def chapel():
    """A ruined chapel: broken arcades on both sides, a collapsed end wall, an altar with wither roses."""
    x0, z0, w, d = C - 62, C - 20, 13, 26
    if not free_area(x0, z0, w, d):
        return
    for dx in range(w):
        for dz in range(d):
            x, z = x0 + dx, z0 + dz
            g0 = int(GROUND_H[x, z])
            put(x, g0, z, b("polished_andesite") if (dx + dz) % 2 else ruin(x, g0, z))
            side = dx in (0, w - 1)
            if side and dz % 4 == 0:
                h = int(4 + fbm_cache[x, z] * 10)
                for rel in range(g0 + 1, g0 + h):
                    put(x, rel, z, ruin(x, rel, z))
            elif side and dz % 4 == 2 and fbm_cache[x, z] > 0.45:
                put(x, g0 + 9, z, stairs("stone_brick_stairs", "S", upside=True))
    ax, az = x0 + w // 2, z0 + 2
    g0 = int(GROUND_H[ax, az])
    fill(ax - 1, ax + 1, g0 + 1, g0 + 1, az, az, b("chiseled_stone_bricks"))
    put(ax, g0 + 2, az, b("wither_skeleton_skull", facing_direction=1))
    for dx in (-2, 2):
        put(ax + dx, g0 + 1, az, b("black_candle", candles=3, lit=False))
    for k in range(6):
        put(ax + int(rng.integers(-4, 5)), g0 + 1, az + int(rng.integers(2, 6)), b("wither_rose"))
    LOCKED[x0 - 1:x0 + w + 1, z0 - 1:z0 + d + 1] = True


def graveyard():
    """Rows of crooked gravestones with dead trees, bones and skulls."""
    gx0, gz0 = C + 42, C - 40
    for i in range(5):
        for j in range(6):
            x, z = gx0 + j * 3 + int(rng.integers(0, 2)), gz0 + i * 4
            if LOCKED[x, z]:
                continue
            g0 = int(GROUND_H[x, z])
            put(x, g0 + 1, z, b("cobblestone_wall", wall_post_bit=True, wall_connection_type_east="none", wall_connection_type_west="none",
                                 wall_connection_type_north="none", wall_connection_type_south="none") if rng.random() < 0.5 else b("stone_bricks"))
            if rng.random() < 0.5:
                put(x, g0 + 2, z, slab("stone_brick_slab"))
            put(x, g0, z + 1, b("coarse_dirt"))
            if rng.random() < 0.15:
                put(x, g0 + 1, z + 1, b("skeleton_skull", facing_direction=1))
    for (x, z) in ((gx0 - 3, gz0 + 2), (gx0 + 20, gz0 + 10), (gx0 + 6, gz0 + 22)):
        dead_tree(x, z)
    LOCKED[gx0 - 3:gx0 + 22, gz0 - 2:gz0 + 24] = True


def dead_tree(x, z, h=None):
    h = h or int(rng.integers(6, 11))
    g0 = int(GROUND_H[x, z])
    for rel in range(g0 + 1, g0 + h + 1):
        put(x, rel, z, b("dark_oak_log", pillar_axis="y"))
    for _ in range(3):
        dx, dz = [(1, 0), (-1, 0), (0, 1), (0, -1)][int(rng.integers(4))]
        by = g0 + int(rng.integers(h // 2, h + 1))
        for k in range(1, int(rng.integers(2, 5))):
            put(x + dx * k, by + k // 2, z + dz * k, b("dark_oak_log", pillar_axis="x" if dx else "z"))
        if rng.random() < 0.5:
            put(x + dx * 2, by - 1, z + dz * 2, b("web"))


def scatter():
    """Dead bushes, bones, skulls, cobwebs on the ruins, dead trees, corruption near the tower."""
    log("scatter")
    for _ in range(26):
        a, r = rng.uniform(-math.pi, math.pi), rng.uniform(32, 86)
        x, z = int(C + r * math.cos(a)), int(C + r * math.sin(a))
        if 0 < x < N - 1 and 0 < z < N - 1 and not LOCKED[x, z]:
            dead_tree(x, z)
    for x in range(N):
        for z in range(N):
            r = RR[x, z]
            if r > R_MOAT[1] or LOCKED[x, z]:
                continue
            g0 = int(GROUND_H[x, z])
            if get(x, g0 + 1, z) != AIR or get(x, g0, z) in (AIR, WATER):
                continue
            q = rng.random()
            if r < 34 and q < 0.05:
                put(x, g0 + 1, z, b("wither_rose"))
            elif r < 40 and q < 0.12:
                put(x, g0, z, b("sculk") if q < 0.09 else b("soul_soil"))
            elif q < 0.02:
                put(x, g0 + 1, z, b("deadbush"))
            elif q < 0.023:
                put(x, g0 + 1, z, b("bone_block", pillar_axis="x" if q < 0.0215 else "z", deprecated=0))
            elif q < 0.0235:
                put(x, g0 + 1, z, b("skeleton_skull", facing_direction=1))
            elif q < 0.05 and get(x, g0, z) == b("grass_block"):
                put(x, g0 + 1, z, b("short_grass"))


def ceremonial_path():
    """From the broken gate to the tower door: polished blackstone with chiseled inlays, lined with
    soul-fire braziers and obsidian spikes."""
    log("path")
    z_start, z_end = C + int(R_WALL * math.cos(math.pi / SIDES)) + 2, C + 17
    for z in range(z_end, z_start + 1):
        for dx in range(-2, 3):
            x = C + dx
            g0 = int(GROUND_H[x, z])
            for rel in range(g0 + 1, g0 + 4):
                put(x, rel, z, AIR)
            put(x, g0, z, b("chiseled_polished_blackstone") if (abs(dx) == 2 and z % 4 == 0) else
                (b("polished_blackstone_bricks") if rng.random() > 0.15 else b("cracked_polished_blackstone_bricks")))
        if z % 8 == 0:
            for s in (-1, 1):
                x = C + s * 4
                g0 = int(GROUND_H[x, z])
                put(x, g0 + 1, z, b("polished_blackstone"))
                put(x, g0 + 2, z, b("polished_blackstone_brick_wall", wall_post_bit=True, wall_connection_type_east="none",
                                     wall_connection_type_west="none", wall_connection_type_north="none", wall_connection_type_south="none"))
                put(x, g0 + 3, z, b("soul_campfire", extinguished=False, **{"minecraft:cardinal_direction": "south"}))
        LOCKED[C - 5:C + 6, z] = True
