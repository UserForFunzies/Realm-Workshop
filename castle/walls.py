"""Ground, moat, the outer and inner curtain walls with towers, the gatehouses and the drawbridge."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, C, CHISELED_SB, COBBLE, D, DIRT, DX, DZ, G, GRASS, GRAVEL, H, IRON_BARS, LANTERN, LANTERN_HANG,
                  LOCKED, N, SPR_P, STONE, STONE_BRICKS, VOID, WATER, Y0, b, fill, log, mix, put, rng, slab, stairs, stone_at,
                  wall_post, BASE_MIX, WALL_MIX, CHAIN, SPR_L, DOAK_P)
from parts import cone_roof, round_tower

# layout (square distances from the centre)
SITE = 168  # everything inside is the castle's land
MOAT_IN, MOAT_OUT = 148, 160
OW_IN, OW_OUT, OW_H = 136, 142, 20  # outer wall
IW_IN, IW_OUT, IW_H = 62, 67, 24  # inner wall
GATE_HALF = 3  # gates and the bridge are 7 wide
CLEAR_TO = 70


def ground():
    """Flat castle land: grass over dirt over stone, old terrain above it cleared away."""
    log("ground")
    site = D <= SITE
    for x in range(N):
        col = site[x]
        if not col.any():
            continue
        zs = np.nonzero(col)[0]
        G[x, :Y0 - 4, zs] = STONE
        G[x, Y0 - 4:Y0, zs] = DIRT
        G[x, Y0, zs] = GRASS
        G[x, Y0 + 1:Y0 + CLEAR_TO, zs] = AIR
    # a soft grass bank around the edge so the site meets the land around it
    for x in range(N):
        for z in range(N):
            d = D[x, z]
            if SITE < d <= SITE + 7:
                top = int(round((SITE + 7 - d) * 0.5)) - 3
                for rel in range(-Y0, top + 1):
                    put(x, rel, z, GRASS if rel == top else DIRT)


def moat():
    log("moat")
    ring = (D >= MOAT_IN) & (D <= MOAT_OUT)
    edge = ring & ((D == MOAT_IN) | (D == MOAT_OUT))
    for (x, z) in np.argwhere(ring):
        for rel in range(-6, 1):
            put(x, rel, z, AIR)
        if edge[x, z]:
            for rel in range(-6, 1):
                put(x, rel, z, mix(WALL_MIX, x, rel, z))
        else:
            put(x, -6, z, GRAVEL)
            for rel in range(-5, 0):
                put(x, rel, z, WATER)


def curtain(d_in, d_out, h, gate_s=True):
    """A square curtain wall between square distances d_in..d_out, h high, with a walkway on top,
    crenellations on the outside, a low parapet on the inside, a sloped plinth and buttresses."""
    ring = (D >= d_in) & (D <= d_out)
    for (x, z) in np.argwhere(ring):
        d = D[x, z]
        for rel in range(-3, h + 1):
            put(x, rel, z, stone_at(x, rel, z, 3))
        if d == d_out:
            put(x, h + 1, z, stone_at(x, h + 1, z))
            along = (x + z) % 2
            if along == 0:
                put(x, h + 2, z, stone_at(x, h + 2, z))
        elif d == d_in:
            put(x, h + 1, z, b("stone_brick_wall", wall_post_bit=True, wall_connection_type_east="none",
                                wall_connection_type_west="none", wall_connection_type_north="none",
                                wall_connection_type_south="none"))
        else:
            put(x, h, z, b("polished_andesite") if (x + z) % 7 else CHISELED_SB)
    # plinth: one sloped course outside the wall at the bottom
    for (x, z) in np.argwhere(D == d_out + 1):
        put(x, 1, z, stone_at(x, 1, z))
        put(x, 2, z, stairs("stone_brick_stairs", side_of(x, z, inward=True)))
    for (x, z) in np.argwhere(D == d_out + 1):
        put(x, 0, z, COBBLE)


def side_of(x, z, inward=False):
    """Which way is outward (or inward) from the centre for a cell on a square ring."""
    dx, dz = x - C, z - C
    if abs(dx) >= abs(dz):
        d = "E" if dx > 0 else "W"
    else:
        d = "S" if dz > 0 else "N"
    if inward:
        return {"E": "W", "W": "E", "N": "S", "S": "N"}[d]
    return d


def gate_cut(z_from, z_to, top=9):
    """Arched passage through a wall along x = C, between z_from..z_to."""
    for z in range(min(z_from, z_to), max(z_from, z_to) + 1):
        for dx in range(-GATE_HALF, GATE_HALF + 1):
            arch = top - (1 if abs(dx) == GATE_HALF else 0) - (1 if abs(dx) == GATE_HALF - 1 and False else 0)
            for rel in range(1, arch + 1):
                put(C + dx, rel, z, AIR)
            put(C + dx, 0, z, mix([(STONE_BRICKS, 0.6), (b("polished_andesite"), 0.4)], C + dx, 0, z))
        put(C - GATE_HALF - 1, top - 1, z, b("stone_brick_stairs", weirdo_direction=1, upside_down_bit=True, **{"minecraft:corner": "none"}))


def portcullis(z, top=9):
    for dx in range(-GATE_HALF, GATE_HALF + 1):
        for rel in range(top - 3, top + 1):
            put(C + dx, rel, z, IRON_BARS)


def wall_towers(d_mid, h, r, positions, skip_s=True):
    for (tx, tz) in positions:
        round_tower(tx, tz, r, h, roof=True, ladder_side="N" if tz > C else "S")
        LOCKED[max(0, tx - r - 2):tx + r + 3, max(0, tz - r - 2):tz + r + 3] = True


def outer_wall():
    log("outer wall")
    curtain(OW_IN, OW_OUT, OW_H)
    m = (OW_IN + OW_OUT) // 2
    pos = []
    for s in (-1, 1):
        for t in (-1, 1):
            pos.append((C + s * m, C + t * m))  # corners
    for t in (-92, -46, 0, 46, 92):
        pos += [(C + t, C - m), (C - m, C + t), (C + m, C + t)]
        if t != 0:
            pos.append((C + t, C + m))
    for (tx, tz) in pos:
        corner = abs(tx - C) == m and abs(tz - C) == m
        round_tower(tx, tz, 9 if corner else 6, OW_H + (12 if corner else 8), roof=True,
                    ladder_side="N" if tz > C else "S")
    # gatehouse on the south side: two big towers, an arched passage, portcullis and murder holes
    gz0, gz1 = C + OW_IN, C + OW_OUT
    for s in (-1, 1):
        round_tower(C + s * 9, C + m, 7, OW_H + 12, roof=True, ladder_side="N")
    fill(C - 6, C + 6, OW_H - 4, OW_H, gz0 - 2, gz1 + 2, STONE_BRICKS)  # the block over the gate
    for dx in range(-6, 7):
        for dz in (gz0 - 2, gz1 + 2):
            if dx % 2 == 0:
                put(C + dx, OW_H + 1, dz, stone_at(C + dx, OW_H + 1, dz))
    gate_cut(gz0 - 2, gz1 + 2, top=10)
    portcullis(gz1 + 1, top=10)
    portcullis(gz0 - 1, top=10)
    for dz in (gz0 - 3, gz1 + 3):
        for s in (-1, 1):
            put(C + s * 5, 6, dz, LANTERN)
            put(C + s * 5, 5, dz, CHISELED_SB)
    # stairs up to the wall walk on the inside, either side of the gate and at the other sides
    for (side, t0, step) in (("S", -16, -1), ("S", 16, 1), ("N", 16, 1), ("E", -20, -1), ("W", 20, 1)):
        wall_stair(side, t0, step, OW_IN, OW_H)
    LOCKED[(np.abs(DX) <= 16) & (DZ > OW_IN - 6)] = True


def wall_stair(side, t0, step, d_in, h):
    """Straight 2-wide stone stair against the inner face of the wall on `side` (N/S/E/W),
    starting at along-coordinate t0 (offset from C) and climbing in direction step (+1/-1)."""
    for k in range(h):
        t = t0 + step * k
        for w in (1, 2):
            if side in ("S", "N"):
                x, z = C + t, (C + d_in - w if side == "S" else C - d_in + w)
                climb = "E" if step > 0 else "W"
            else:
                x, z = (C + d_in - w if side == "E" else C - d_in + w), C + t
                climb = "S" if step > 0 else "N"
            for rel in range(1, k + 1):
                put(x, rel, z, stone_at(x, rel, z))
            put(x, k + 1, z, stairs("stone_brick_stairs", climb))


def inner_wall():
    log("inner wall")
    curtain(IW_IN, IW_OUT, IW_H)
    m = (IW_IN + IW_OUT) // 2
    pos = [(C + s * m, C + t * m) for s in (-1, 1) for t in (-1, 1)] + [(C, C - m), (C - m, C), (C + m, C)]
    for (tx, tz) in pos:
        corner = abs(tx - C) == m and abs(tz - C) == m
        round_tower(tx, tz, 8 if corner else 6, IW_H + (14 if corner else 8), roof=True, ladder_side="N" if tz > C else "S")
    gz0, gz1 = C + IW_IN, C + IW_OUT
    for s in (-1, 1):
        round_tower(C + s * 8, C + m, 6, IW_H + 10, roof=True, ladder_side="N")
    fill(C - 5, C + 5, IW_H - 4, IW_H, gz0 - 1, gz1 + 1, STONE_BRICKS)
    gate_cut(gz0 - 1, gz1 + 1, top=10)
    portcullis(gz1 + 1, top=10)
    for dz in (gz0 - 2, gz1 + 2):
        for s in (-1, 1):
            put(C + s * 5, 6, dz, LANTERN)
            put(C + s * 5, 5, dz, CHISELED_SB)


def bridge():
    """Stone bridge over the moat with a timber drawbridge section by the gate, lamp posts and chains."""
    log("bridge")
    z0, z1 = C + OW_OUT + 3, C + SITE + 4
    for z in range(z0, z1 + 1):
        draw = z <= C + MOAT_IN + 4
        for dx in range(-GATE_HALF - 1, GATE_HALF + 2):
            x = C + dx
            edge = abs(dx) == GATE_HALF + 1
            put(x, 0, z, (SPR_P if not edge else SPR_L) if draw else (STONE_BRICKS if not edge else stone_at(x, 0, z)))
            for rel in range(1, 4):
                put(x, rel, z, AIR)
            if edge:
                put(x, 1, z, b("spruce_fence") if draw else b("stone_brick_wall", wall_post_bit=True,
                                                                  wall_connection_type_east="none", wall_connection_type_west="none",
                                                                  wall_connection_type_north="tall", wall_connection_type_south="tall"))
        # arches and piers under the stone part
        if not draw and (z - z0) % 8 in (0, 1):
            for dx in range(-GATE_HALF - 1, GATE_HALF + 2):
                for rel in range(-6, 0):
                    put(C + dx, rel, z, stone_at(C + dx, rel, z))
        elif not draw:
            for dx in range(-GATE_HALF - 1, GATE_HALF + 2):
                put(C + dx, -1, z, stone_at(C + dx, -1, z))
    for z in range(z0 + 10, z1, 9):
        for s in (-1, 1):
            x = C + s * (GATE_HALF + 1)
            put(x, 1, z, STONE_BRICKS)
            put(x, 2, z, b("dark_oak_fence"))
            put(x, 3, z, b("dark_oak_fence"))
            put(x, 4, z, LANTERN)
    # drawbridge chains up to the gatehouse
    for s in (-1, 1):
        for k in range(1, 10):
            put(C + s * GATE_HALF, k, C + OW_OUT + 2 + k // 3, CHAIN)
