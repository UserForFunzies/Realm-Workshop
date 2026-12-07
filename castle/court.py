"""The royal courtyard inside the inner wall: promenade, canals fed by the aqueduct waterfalls,
decorative bridges, fountains, gardens, trees, hedges and statues."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, C, CHISELED_SB, D, DX, DZ, FLOWERS, GOLD, GRASS, LANTERN, LOCKED, N, P, QPILLAR, QUARTZ, SMOOTH_Q,
                  STONE_BRICKS, WATER, AZALEA_FLOWER, AZALEA_LEAVES, b, fill, get, log, put, rng, slab, stairs, stone_at)
from keep import KX0, KX1, KZ0, KZ1
from parts import lamp_post, statue, tree
from walls import IW_IN, IW_OUT

CANAL_Z = C + 36  # east-west canal, fed from the feeder aqueducts on both sides
CANAL_X = (C - 24, C + 24)  # north-south canals
PROM = 3  # promenade half width


def culverts():
    """Water from the feeder aqueducts passes through the inner wall and falls into basins."""
    for s in (-1, 1):
        for t in range(IW_IN, IW_OUT + 2):
            x = C + s * t
            for o in (-1, 0, 1):
                put(x, 13, CANAL_Z + o, WATER)
                put(x, 14, CANAL_Z + o, AIR)
            put(x, 12, CANAL_Z, stone_at(x, 12, CANAL_Z))
        # basin at the foot of the wall
        bx = C + s * (IW_IN - 3)
        for dx in range(-2, 3):
            for dz in range(-3, 4):
                x, z = bx + dx, CANAL_Z + dz
                edge = abs(dz) == 3 or abs(dx) == 2 and dx * s < 0
                for rel in range(-3, 1):
                    put(x, rel, z, STONE_BRICKS if (edge or rel == -3) else WATER)
                put(x, 1, z, slab("stone_brick_slab") if edge else AIR)
        # spout: a chiseled lip under the outflow
        put(C + s * (IW_IN - 1), 12, CANAL_Z, CHISELED_SB)


def canals():
    log("canals")
    cells = []
    for x in range(C - IW_IN + 4, C + IW_IN - 3):
        cells.append((x, CANAL_Z, "x"))
    for cxn in CANAL_X:
        for z in range(KZ1 + 8, C + IW_IN - 4):
            cells.append((cxn, z, "z"))
    for (x, z, ax) in cells:
        for o in range(-2, 3):
            xx, zz = (x, z + o) if ax == "x" else (x + o, z)
            if abs(o) <= 1:
                put(xx, 0, zz, WATER)
                put(xx, -1, zz, WATER)
                put(xx, -2, zz, STONE_BRICKS)
                put(xx, 1, zz, AIR)
            else:
                if get(xx, 0, zz) != WATER:
                    put(xx, 0, zz, STONE_BRICKS if (xx + zz) % 4 else CHISELED_SB)
                    put(xx, -1, zz, STONE_BRICKS)
                    put(xx, 1, zz, slab("stone_brick_slab") if (xx + zz) % 2 == 0 else AIR)
    # fountains where the canals cross
    for cxn in CANAL_X:
        fountain(cxn, CANAL_Z)


def fountain(cx, cz):
    r = 5
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = math.hypot(dx, dz)
            if d > r + 0.4:
                continue
            x, z = cx + dx, cz + dz
            if d > r - 0.8:
                put(x, 0, z, QUARTZ)
                put(x, 1, z, slab("quartz_slab"))
            else:
                put(x, 0, z, WATER)
                put(x, -1, z, WATER)
                put(x, -2, z, b("prismarine"))
                put(x, 1, z, AIR)
    for rel in range(-1, 5):
        put(cx, rel, cz, QPILLAR)
    put(cx, 5, cz, GOLD)
    put(cx, 6, cz, WATER)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        put(cx + dx, 3, cz + dz, slab("quartz_slab", top=True))
    for dx, dz in ((2, 2), (-2, 2), (2, -2), (-2, -2)):
        put(cx + dx, -1, cz + dz, b("sea_lantern"))


def arch_bridge(cx, cz, half_w, along, length=9, rise=2, stone=True):
    """A small arched bridge over a canal: `along` is the direction you walk (x or z)."""
    for t in range(-(length // 2), length // 2 + 1):
        h = int(round(rise * math.cos(math.pi * t / (length + 1))))
        for o in range(-half_w, half_w + 1):
            x, z = (cx + t, cz + o) if along == "x" else (cx + o, cz + t)
            edge = abs(o) == half_w
            deck = SMOOTH_Q if stone else b("spruce_planks")
            put(x, h, z, deck if not edge else (QUARTZ if stone else b("stripped_spruce_log", pillar_axis="x" if along == "x" else "z")))
            for rel in range(h + 1, h + 4):
                put(x, rel, z, AIR)
            if edge:
                put(x, h + 1, z, b("quartz_slab", **{"minecraft:vertical_half": "bottom"}) if stone else b("spruce_fence"))
            if h > 0:
                for rel in range(1, h):
                    if get(x, rel, z) in (AIR, WATER) and not (abs(t) <= 1):
                        put(x, rel, z, QUARTZ if stone else b("spruce_planks"))
        if stone and abs(t) == length // 2:
            for o in (-half_w, half_w):
                x, z = (cx + t, cz + o) if along == "x" else (cx + o, cz + t)
                put(x, h + 1, z, QPILLAR)
                put(x, h + 2, z, LANTERN)


def promenade():
    for z in range(KZ1 + 4, C + IW_IN):
        for dx in range(-PROM, PROM + 1):
            x = C + dx
            if get(x, 0, z) == WATER:
                continue
            put(x, 0, z, GOLD if abs(dx) == PROM and z % 6 == 0 else (SMOOTH_Q if abs(dx) == PROM else b("polished_andesite")))
            put(x, 1, z, AIR)
    for z in range(KZ1 + 8, C + IW_IN - 2, 8):
        if abs(z - CANAL_Z) > 4:
            lamp_post(C - PROM - 1, 1, z, h=3)
            lamp_post(C + PROM + 1, 1, z, h=3)
    arch_bridge(C, CANAL_Z, PROM + 1, "z", length=9, rise=2, stone=True)
    for cxn in CANAL_X:
        for (bx, ax) in ((cxn, "z"),):
            pass
    # garden footbridges over the north-south canals and the east-west canal
    for cxn in CANAL_X:
        arch_bridge(cxn, CANAL_Z - 14, 1, "x", length=7, rise=1, stone=False)
        arch_bridge(cxn, CANAL_Z + 14, 1, "x", length=7, rise=1, stone=False)
    for xx in (C - 44, C + 44):
        arch_bridge(xx, CANAL_Z, 1, "z", length=7, rise=1, stone=False)


def gardens():
    log("gardens")
    inside = (D < IW_IN - 1)
    keep_zone = np.zeros((N, N), bool)
    keep_zone[KX0 - 9:KX1 + 10, KZ0 - 6:KZ1 + 6] = True
    trees_at = []
    for (x, z) in np.argwhere(inside & ~keep_zone):
        if get(x, 0, z) != GRASS or get(x, 1, z) != AIR:
            continue
        dxp, dzc = abs(x - C), abs(z - CANAL_Z)
        near_canal = dzc <= 3 or any(abs(x - cx) <= 3 for cx in CANAL_X)
        if near_canal or dxp <= PROM + 1:
            continue
        # hedge borders along the promenade and canals, gravel garden paths in a grid
        if dxp == PROM + 3 or dzc == 5 or any(abs(x - cx) == 5 for cx in CANAL_X):
            put(x, 1, z, AZALEA_FLOWER if (x + z) % 5 == 0 else AZALEA_LEAVES)
        elif (x - C) % 12 == 6 or (z - CANAL_Z) % 12 == 6:
            put(x, 0, z, b("gravel") if (x + z) % 3 else b("grass_path"))
        elif (x % 12 in (2, 3, 4) and z % 12 in (2, 3, 4)):
            put(x, 1, z, FLOWERS[(x // 12 + z // 12) % len(FLOWERS)])
        elif (x % 12 == 9 and z % 12 == 9):
            trees_at.append((x, z))
        elif rng.random() < 0.06:
            put(x, 1, z, b("short_grass"))
    for (x, z) in trees_at:
        tree(int(x), 1, int(z), kind="cherry" if (x + z) % 2 else "oak", h=int(rng.integers(5, 7)))
    # statues and lamp posts at the centre of each garden square
    for gx in range(C - 54, C + 55, 24):
        for gz in range(KZ1 + 14, C + IW_IN - 6, 24):
            if abs(gx - C) < 8 or abs(gz - CANAL_Z) < 8 or any(abs(gx - cx) < 7 for cx in CANAL_X):
                continue
            if get(gx, 1, gz) == AIR and get(gx, 0, gz) == GRASS:
                statue(gx, 1, gz, face="S" if gz < CANAL_Z else "N", kind="knight" if (gx + gz) % 2 else "dragon")
    # side gardens beside the keep: cherry groves and benches
    for s in (-1, 1):
        for x in range(C + s * 42, C + s * 58, s * 5):
            for z in range(KZ0, KZ1 + 4, 6):
                if D[x, z] < IW_IN - 3 and get(x, 1, z) == AIR:
                    tree(x, 1, z, kind="cherry", h=int(rng.integers(5, 8)))
    # a ring of grand benches around the keep stairs
    for dx in (-10, -8, 8, 10):
        put(C + dx, 1, KZ1 + 6, stairs("quartz_stairs", "N"))


def courtyard():
    culverts()
    canals()
    promenade()
    gardens()
