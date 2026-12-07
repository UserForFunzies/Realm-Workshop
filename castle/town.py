"""The outer ward: streets and alleys, the aqueduct ring, and the lots the town is built on."""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from core import (AIR, ALLEY_MIX, AVENUE_MIX, C, CHISELED_SB, D, DX, DZ, G, GRASS, LANTERN, LANTERN_HANG, LOCKED, N,
                  ROAD_MIX, STONE_BRICKS, WATER, Y0, b, fill, get, log, mix, put, rng, slab, stairs, stone_at)
from walls import IW_OUT, OW_IN

RING_A = (128, 133)  # road just inside the outer wall
RING_B = (IW_OUT + 2, IW_OUT + 7)  # road just outside the inner wall (69..74)
RING_M = (99, 103)  # middle street, under the aqueduct
AVE_HALF = 3  # main avenue: 7 wide
STREET_HALF = 2  # cross streets: 5 wide
GRID = (-108, -72, -36, 36, 72, 108)

OUTER_WARD = (D > IW_OUT) & (D < OW_IN)
ROAD = np.zeros((N, N), np.uint8)  # 0 none, 1 alley, 2 street, 3 avenue


def streets():
    log("streets")
    for lo, hi in (RING_A, RING_B, RING_M):
        ROAD[(D >= lo) & (D <= hi)] = 2
    ns_side = np.abs(DZ) >= np.abs(DX)  # the north and south sides of the ward
    ew_side = ~ns_side
    band = (D > RING_B[1]) & (D < RING_A[0])
    for t in GRID:
        ROAD[(np.abs(DX - t) <= STREET_HALF) & ns_side & band] = 2
        ROAD[(np.abs(DZ - t) <= STREET_HALF) & ew_side & band] = 2
    # east, west and north main streets on the axes, the south one is the avenue from the gate
    ROAD[(np.abs(DZ) <= STREET_HALF) & ew_side & band] = 2
    ROAD[(np.abs(DX) <= STREET_HALF) & (DZ < 0) & ns_side & band] = 2
    ROAD[(np.abs(DX) <= AVE_HALF) & (DZ > IW_OUT) & (DZ <= OW_IN + 8)] = 3
    ROAD[~OUTER_WARD & (ROAD != 3)] = 0


def pave():
    for (x, z) in np.argwhere(ROAD > 0):
        kind = ROAD[x, z]
        m = AVENUE_MIX if kind == 3 else (ROAD_MIX if kind == 2 else ALLEY_MIX)
        put(x, 0, z, mix(m, x, 0, z))
        for rel in range(1, 4):
            if get(x, rel, z) not in (AIR,):
                put(x, rel, z, AIR)
    # avenue edging: a gold-trimmed chiseled border every few blocks
    for (x, z) in np.argwhere((ROAD == 3) & (np.abs(DX) == AVE_HALF)):
        if z % 4 == 0:
            put(x, 0, z, CHISELED_SB)


def aqueduct_segment(cells, along_axis):
    """Elevated aqueduct over a 5-wide street. cells: list of (x, z) on the centre line.
    along_axis 'x' or 'z' is the direction of flow. Deck at rel 12, water at rel 13 (3 wide)."""
    for i, (x, z) in enumerate(cells):
        for o in range(-3, 4):
            xx, zz = (x, z + o) if along_axis == "x" else (x + o, z)
            put(xx, 12, zz, stone_at(xx, 12, zz))
            if abs(o) >= 2:
                put(xx, 13, zz, stone_at(xx, 13, zz))
                if abs(o) == 3 and (x + z) % 2 == 0:
                    put(xx, 14, zz, slab("stone_brick_slab"))
            else:
                put(xx, 13, zz, WATER)
            # arch underneath: piers every 9 blocks, a round arch between them
            pos = (x if along_axis == "x" else z) % 9
            if abs(o) == 3:
                if pos in (0, 1) and ROAD[xx, zz] == 0:
                    for rel in range(1, 12):
                        put(xx, rel, zz, stone_at(xx, rel, zz, 2))
            if pos in (0, 1):
                bottom = 9
            else:
                s = (pos - 1) / 7.0
                bottom = 9 + int(round(2.0 * np.sin(np.pi * s)))
            for rel in range(bottom, 12):
                if abs(o) == 3 or rel >= 11:
                    put(xx, rel, zz, stone_at(xx, rel, zz))
        if i % 9 == 4:
            put(x, 11, z, STONE_BRICKS)
            put(x, 10, z, LANTERN_HANG)


def aqueducts():
    log("aqueducts")
    m = (RING_M[0] + RING_M[1]) // 2  # 101
    ring = []
    for t in range(-m, m + 1):
        ring.append(((C + t, C - m), "x"))
        ring.append(((C + t, C + m), "x"))
        ring.append(((C - m, C + t), "z"))
        ring.append(((C + m, C + t), "z"))
    for ax in ("x", "z"):
        aqueduct_segment([p for p, a in ring if a == ax], ax)
    # feeders from the ring to the inner wall on the east and west, over the main cross street
    feeders = []
    for s in (-1, 1):
        cells = [(C + s * t, C + 36) for t in range(IW_OUT + 1, m)]
        aqueduct_segment(cells, "x")
        feeders.append(s)
    return feeders


def lots():
    """Connected areas of the outer ward that aren't road or already used."""
    free = OUTER_WARD & (ROAD == 0) & ~LOCKED
    lab, n = ndimage.label(free)
    out = []
    for i in range(1, n + 1):
        pts = np.argwhere(lab == i)
        if len(pts) < 60:
            continue
        x0, z0 = pts.min(axis=0)
        x1, z1 = pts.max(axis=0)
        out.append({"x0": int(x0), "x1": int(x1), "z0": int(z0), "z1": int(z1), "n": len(pts),
                    "cx": int((x0 + x1) // 2), "cz": int((z0 + z1) // 2), "mask": lab == i})
    return out


def side(lot):
    dx, dz = lot["cx"] - C, lot["cz"] - C
    if abs(dz) >= abs(dx):
        return "S" if dz > 0 else "N"
    return "E" if dx > 0 else "W"


def facing_road(lot):
    """Which side of the lot has the most road along it: the side buildings face."""
    best, bd = None, -1
    x0, x1, z0, z1 = lot["x0"], lot["x1"], lot["z0"], lot["z1"]
    for d, cells in (("N", [(x, z0 - 1) for x in range(x0, x1 + 1)]), ("S", [(x, z1 + 1) for x in range(x0, x1 + 1)]),
                     ("W", [(x0 - 1, z) for z in range(z0, z1 + 1)]), ("E", [(x1 + 1, z) for z in range(z0, z1 + 1)])):
        score = sum(ROAD[x, z] for x, z in cells if 0 <= x < N and 0 <= z < N)
        if score > bd:
            best, bd = d, score
    return best
