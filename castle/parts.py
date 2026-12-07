"""Reusable pieces: towers, roofs, walls, stairs, chandeliers, trees and the timber house builder."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, BOOKSHELF, BRICKS, CAMPFIRE, CARD, CHAIN, CHISELED_SB, COBBLE, DEEP_TILES,  # noqa: F401
                  DIRS, DOAK_L, DOAK_P, GLASS_PANE, GOLD, LANTERN, LANTERN_HANG, OAK_L, OAK_LEAVES, OAK_P, OPP, P, PLASTER,
                  PLASTER2, SPR_L, SPR_P, STONE_BRICKS, VILLAGERS, BED_DIR, b, chest, door, fill, get, log_, mix, put, rng,
                  slab, stairs, stone_at, WALL_MIX, QPILLAR, QUARTZ, barrel)

# ---------------------------------------------------------------- towers and roofs


def cone_roof(cx, cz, r, base, height, mat="deepslate_tile", spire=True):
    """Conical roof: rings shrinking to a point, stairs on the rim of each ring for a smooth edge."""
    block = b("deepslate_tiles") if mat == "deepslate_tile" else b(mat)
    for k in range(height):
        rr = (r + 1.5) * (1 - k / height)
        rel = base + k
        for dx in range(-r - 2, r + 3):
            for dz in range(-r - 2, r + 3):
                dd = math.hypot(dx, dz)
                if rr - 1.2 < dd <= rr:
                    put(cx + dx, rel, cz + dz, block)
                elif dd <= rr - 1.2 and k == 0:
                    put(cx + dx, rel, cz + dz, block)
    if spire:
        put(cx, base + height, cz, b("lightning_rod", facing_direction=1, powered_bit=False))


def round_tower(cx, cz, r, h, roof=True, floors=7, ladder_side="N", windows=True):
    """Round stone tower: 2-thick wall, plank floors every `floors` blocks with a ladder, arrow slits,
    a crenellated top and (optionally) a conical roof."""
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            dd = math.hypot(dx, dz)
            if dd > r + 0.5:
                continue
            x, z = cx + dx, cz + dz
            for rel in range(-2, h + 1):
                if dd > r - 1.6:
                    put(x, rel, z, stone_at(x, rel, z, 2))
                elif rel <= 0:
                    put(x, rel, z, COBBLE)
                elif rel % floors == 0:
                    put(x, rel, z, SPR_P)
                else:
                    put(x, rel, z, AIR)
            if dd > r - 0.6 and ((dx + dz) % 2 == 0):
                put(x, h + 1, z, stone_at(x, h + 1, z))
    # ladder up the inside of the wall, through every floor
    lx, lz = cx + DIRS[ladder_side][0] * (r - 2), cz + DIRS[ladder_side][1] * (r - 2)
    face = {"N": 3, "S": 2, "E": 4, "W": 5}[ladder_side]  # ladder faces away from the wall it's on
    for rel in range(1, h + 1):
        put(lx, rel, lz, b("ladder", facing_direction=face))
    # arrow slits and lanterns on each floor
    for rel in range(floors // 2, h, floors):
        for a in range(0, 360, 60):
            if not windows:
                break
            ax, az = int(round(cx + (r - 0.3) * math.cos(math.radians(a)))), int(round(cz + (r - 0.3) * math.sin(math.radians(a))))
            put(ax, rel, az, AIR)
            put(ax, rel + 1, az, AIR)
        put(cx, rel + 2, cz, LANTERN_HANG) if rel + 3 < h else None
        put(cx, rel + 3, cz, SPR_P) if rel + 3 < h else None
    if roof:
        cone_roof(cx, cz, r, h + 1, max(8, int(r * 1.8)))


def square_tower(x0, z0, w, h, floors=7):
    """Square stone tower x0..x0+w-1, z0..z0+w-1, hollow with plank floors and a crenellated top."""
    for dx in range(w):
        for dz in range(w):
            x, z = x0 + dx, z0 + dz
            edge = dx in (0, w - 1) or dz in (0, w - 1)
            for rel in range(-2, h + 1):
                if edge or rel <= 0:
                    put(x, rel, z, stone_at(x, rel, z, 2))
                elif rel % floors == 0:
                    put(x, rel, z, SPR_P)
                else:
                    put(x, rel, z, AIR)
            if edge and (dx + dz) % 2 == 0:
                put(x, h + 1, z, stone_at(x, h + 1, z))


# ---------------------------------------------------------------- stairs inside towers


def square_stair(cx, cz, v_from, v_to, half=5, mat="stone_brick_stairs", core=None, start=0):
    """Square staircase climbing around a central pillar. Flights of up to (2*half-1) steps run
    along each side; every corner is a 3x3 landing. Returns the corner index of the top landing."""
    corners = [(half - 1, half - 1), (half - 1, -half + 1), (-half + 1, -half + 1), (-half + 1, half - 1)]
    pil = half - 3
    core = core or b("polished_andesite")
    for rel in range(v_from - 1, v_to + 4):
        fill(cx - pil, cx + pil, rel, rel, cz - pil, cz + pil, core)
    hgt, k = v_from, start
    while hgt < v_to:
        (u0, w0), (u1, w1) = corners[k % 4], corners[(k + 1) % 4]
        du, dw = int(np.sign(u1 - u0)), int(np.sign(w1 - w0))
        d = "E" if du > 0 else "W" if du < 0 else ("S" if dw > 0 else "N")
        n_ = abs(u1 - u0) + abs(w1 - w0) - 1  # cells between the two corner landings
        steps = min(n_, v_to - hgt)
        for j in range(1, n_ + 1):
            cu, cw = u0 + du * j, w0 + dw * j
            for wd in (-1, 0, 1):  # 3 wide: across the flight
                ou, ow = (0, wd) if du else (wd, 0)
                x, z = cx + cu + ou, cz + cw + ow
                if j <= steps:
                    v = hgt + j - 1
                    put(x, v, z, stairs(mat, d))
                    put(x, v - 1, z, STONE_BRICKS)
                    for vv in range(v + 1, v + 4):
                        put(x, vv, z, AIR)
                else:
                    put(x, hgt + steps - 1, z, STONE_BRICKS)
        hgt += steps
        k += 1
        lu, lw = corners[k % 4]
        for ou in (-1, 0, 1):
            for ow in (-1, 0, 1):
                put(cx + lu + ou, hgt - 1, cz + lw + ow, STONE_BRICKS)
                for vv in range(hgt, hgt + 3):
                    put(cx + lu + ou, vv, cz + lw + ow, AIR)
    return k % 4


def stair_corners(half):
    return [(half - 1, half - 1), (half - 1, -half + 1), (-half + 1, -half + 1), (-half + 1, half - 1)]


def flat_walk(cx, cz, half, k_from, hgt):
    """A level 3-wide walkway from corner k_from to the next corner at walk height hgt."""
    corners = stair_corners(half)
    (u0, w0), (u1, w1) = corners[k_from % 4], corners[(k_from + 1) % 4]
    du, dw = int(np.sign(u1 - u0)), int(np.sign(w1 - w0))
    for j in range(0, abs(u1 - u0) + abs(w1 - w0) + 1):
        cu, cw = u0 + du * j, w0 + dw * j
        for wd in (-1, 0, 1):
            ou, ow = (0, wd) if du else (wd, 0)
            put(cx + cu + ou, hgt - 1, cz + cw + ow, STONE_BRICKS)
            for vv in range(hgt, hgt + 3):
                put(cx + cu + ou, vv, cz + cw + ow, AIR)
    return (k_from + 1) % 4


# ---------------------------------------------------------------- lights and decorations


def chandelier(x, z, ceil_rel, drop=4, grand=False):
    """Gold chandelier hanging `drop` blocks under the ceiling block at ceil_rel."""
    hub = ceil_rel - drop
    for v in range(hub + 1, ceil_rel):
        put(x, v, z, CHAIN)
    put(x, hub, z, GOLD)
    put(x, hub - 1, z, LANTERN_HANG)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        put(x + dx, hub, z + dz, b("gilded_blackstone"))
        put(x + 2 * dx, hub, z + 2 * dz, GOLD)
        put(x + 2 * dx, hub - 1, z + 2 * dz, LANTERN_HANG)
    if grand:
        for dx, dz in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            put(x + dx, hub, z + dz, GOLD)
            put(x + 2 * dx, hub + 1, z + 2 * dz, GOLD)
            put(x + 2 * dx, hub, z + 2 * dz, LANTERN_HANG)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put(x + 3 * dx, hub + 1, z + 3 * dz, b("gilded_blackstone"))
            put(x + 4 * dx, hub + 1, z + 4 * dz, GOLD)
            put(x + 4 * dx, hub, z + 4 * dz, LANTERN_HANG)
        for v in range(hub + 2, ceil_rel):
            for dx, dz in ((2, 2), (-2, 2), (2, -2), (-2, -2)):
                put(x + dx, v, z + dz, CHAIN)


def lamp_post(x, rel, z, h=3):
    for v in range(rel, rel + h):
        put(x, v, z, b("dark_oak_fence"))
    put(x, rel + h, z, LANTERN)


def tree(x, rel, z, kind="oak", h=None):
    """Round-crowned tree; kind oak, cherry or birch."""
    log_b = {"oak": OAK_L, "cherry": log_("cherry_log"), "birch": log_("birch_log")}[kind]
    leaf = {"oak": OAK_LEAVES, "cherry": b("cherry_leaves", persistent_bit=True, update_bit=False),
            "birch": b("birch_leaves", persistent_bit=True, update_bit=False)}[kind]
    h = h or int(rng.integers(5, 8))
    for v in range(rel, rel + h):
        put(x, v, z, log_b)
    r = 2.6 if kind != "birch" else 2.0
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            for dv in range(-2, 3):
                if dx * dx + dz * dz + (dv * 1.3) ** 2 <= r * r + 0.5 * rng.random():
                    if get(x + dx, rel + h - 1 + dv, z + dz) == AIR:
                        put(x + dx, rel + h - 1 + dv, z + dz, leaf)


def statue(x, rel, z, face="S", kind="knight"):
    """A block sculpture on a quartz plinth: a knight with a sword, or a rearing dragon."""
    fill(x - 1, x + 1, rel, rel + 1, z - 1, z + 1, QPILLAR)
    fill(x - 1, x + 1, rel + 2, rel + 2, z - 1, z + 1, b("chiseled_quartz_block", pillar_axis="y"))
    r0 = rel + 3
    if kind == "knight":
        put(x, r0, z, b("polished_andesite"))
        put(x, r0 + 1, z, b("polished_andesite"))
        put(x, r0 + 2, z, b("iron_block"))  # chest plate
        put(x, r0 + 3, z, b("iron_block"))
        put(x, r0 + 4, z, b("polished_andesite"))  # head
        put(x, r0 + 5, z, b("iron_chain", pillar_axis="y"))
        fx, fz = DIRS[face]
        sx, sz = -fz, fx
        put(x + sx, r0 + 2, z + sz, b("polished_andesite_stairs" if False else "polished_andesite"))
        put(x - sx, r0 + 2, z - sz, b("polished_andesite"))
        for v in range(r0, r0 + 4):  # sword held in front, point down
            put(x + fx, v, z + fz, b("iron_bars") if v < r0 + 3 else GOLD)
        put(x - sx, r0 + 3, z - sz, b("shield") if False else b("polished_andesite"))
    else:  # dragon: body, raised neck and head, spread wings, tail
        fx, fz = DIRS[face]
        sx, sz = -fz, fx
        for k in range(3):
            put(x - fx * k, r0, z - fz * k, b("polished_blackstone"))
        for v in range(1, 4):
            put(x + fx, r0 + v, z + fz, b("polished_blackstone"))
        put(x + fx * 2, r0 + 3, z + fz * 2, b("polished_blackstone"))
        put(x + fx * 2, r0 + 4, z + fz * 2, b("crying_obsidian"))
        for s in (-1, 1):
            for k in range(1, 4):
                put(x + sx * s * k, r0 + 1 + k // 2, z + sz * s * k, b("blackstone_wall") if k == 3 else b("polished_blackstone"))
        put(x - fx * 3, r0 + 1, z - fz * 3, b("blackstone_wall"))


# ---------------------------------------------------------------- the timber house builder
STYLES = [
    # (lower walls, upper walls, frame, roof stairs, roof block, floor)
    ("stone", PLASTER, DOAK_L, "dark_oak_stairs", DOAK_P, SPR_P),
    ("cobble", PLASTER2, SPR_L, "spruce_stairs", SPR_P, OAK_P),
    ("brick", PLASTER, OAK_L, "deepslate_tile_stairs", DEEP_TILES, SPR_P),
    ("stone", OAK_P, DOAK_L, "stone_brick_stairs", STONE_BRICKS, DOAK_P),
    ("cobble", b("birch_planks"), SPR_L, "dark_oak_stairs", DOAK_P, SPR_P),
]


def house(x0, z0, w, d, floors=2, door_side="S", style=None, chimney=True, windows=True):
    """Timber-framed house on x0..x0+w-1, z0..z0+d-1 with its door on `door_side`.
    Ground floor walk level rel 1. Each storey is 4 high plus a floor; gable roof along the long side.
    Returns dict with storeys (walk levels), interior bounds and the door cell."""
    style = style if style is not None else STYLES[int(rng.integers(len(STYLES)))]
    low, up, frame, roof_st, roof_b, floor_b = style
    low_b = {"stone": None, "cobble": COBBLE, "brick": BRICKS}[low]
    top_rel = floors * 5  # the top of the walls
    for dx in range(w):
        for dz in range(d):
            x, z = x0 + dx, z0 + dz
            edge = dx in (0, w - 1) or dz in (0, d - 1)
            corner = dx in (0, w - 1) and dz in (0, d - 1)
            put(x, 0, z, COBBLE if edge else floor_b)
            put(x, -1, z, COBBLE)
            for rel in range(1, top_rel + 1):
                storey, k = divmod(rel - 1, 5)
                if k == 4:  # the floor of the storey above, or the top beam
                    put(x, rel, z, frame if edge else floor_b)
                    continue
                if not edge:
                    put(x, rel, z, AIR)
                    continue
                frame_here = corner or (dx % 4 == 0 if dz in (0, d - 1) else dz % 4 == 0)
                if frame_here:
                    put(x, rel, z, frame)
                elif storey == 0:
                    put(x, rel, z, low_b if low_b is not None else stone_at(x, rel, z, 9))
                else:
                    put(x, rel, z, up)
                if windows and not frame_here and k in (1, 2) and not corner:
                    along = dx if dz in (0, d - 1) else dz
                    if along % 4 == 2:
                        put(x, rel, z, GLASS_PANE)
    # gable roof along the longer axis, 1 block overhang on every side
    along_x = w >= d
    span = d if along_x else w
    length = w if along_x else d
    ridge_rel = top_rel + 1
    for k in range(span // 2 + 2):
        rel = top_rel + 1 + k
        o0, o1 = k - 1, span - k  # the two roof rows at this height (across the span, from -1 to span)
        if o0 > o1:
            break
        for a in range(-1, length + 1):
            for o, dd in ((o0, "S" if along_x else "E"), (o1, "N" if along_x else "W")):
                x, z = (x0 + a, z0 + o) if along_x else (x0 + o, z0 + a)
                put(x, rel, z, roof_b if o0 == o1 else stairs(roof_st, dd))
        for o in range(o0 + 1, o1):  # gable ends
            for end in (0, length - 1):
                x, z = (x0 + end, z0 + o) if along_x else (x0 + o, z0 + end)
                put(x, rel, z, up)
        ridge_rel = rel
    if chimney:
        cx_ = x0 + 1 if along_x else x0 + w // 2
        cz_ = z0 + d // 2 if along_x else z0 + 1
        for rel in range(1, ridge_rel + 2):
            put(cx_, rel, cz_, BRICKS)
        put(cx_, ridge_rel + 2, cz_, CAMPFIRE)
        put(cx_, 1, cz_, b("furnace", **{"minecraft:cardinal_direction": "south"}))
    # door
    dx_, dz_ = DIRS[door_side]
    if door_side in ("S", "N"):
        dxx, dzz = x0 + w // 2, (z0 + d - 1 if door_side == "S" else z0)
    else:
        dxx, dzz = (x0 + w - 1 if door_side == "E" else x0), z0 + d // 2
    put(dxx, 1, dzz, door("spruce_door", door_side, False))
    put(dxx, 2, dzz, door("spruce_door", door_side, True))
    put(dxx + dx_, 0, dzz + dz_, COBBLE)
    put(dxx + dx_, 1, dzz + dz_, AIR)
    # ladders between storeys, in the corner next to the back wall
    lx, lz = (x0 + w - 2, z0 + 1) if door_side != "N" else (x0 + w - 2, z0 + d - 2)
    for rel in range(1, top_rel):
        put(lx, rel, lz, b("ladder", facing_direction=3 if door_side != "N" else 2))  # face away from the wall behind
    return {"storeys": [1 + 5 * s for s in range(floors)], "inner": (x0 + 1, x0 + w - 2, z0 + 1, z0 + d - 2),
            "door": (dxx, dzz), "ladder": (lx, lz), "top": top_rel, "ridge": ridge_rel}


def furnish(info, kind, job=None, beds=1):
    """Put the bits a villager needs inside: beds upstairs (or on the ground floor of a one-storey
    house), the job block downstairs, a lantern on every storey, a chest and a flower pot."""
    x0, x1, z0, z1 = info["inner"]
    st = info["storeys"]
    lx, lz = info["ladder"]
    dxx, dzz = info["door"]

    def free(x, rel, z):
        return get(x, rel, z) == AIR and (x, z) != (lx, lz) and abs(x - dxx) + abs(z - dzz) > 1

    bed_rel = st[-1]
    placed = 0
    for z in range(z0, z1 + 1, 3):
        for x in (x0, x1):
            if placed >= beds:
                break
            if free(x, bed_rel, z) and free(x, bed_rel, z + 1) and z + 1 <= z1:
                put(x, bed_rel, z, P("bed", direction=0, head_piece_bit=False, occupied_bit=False))
                put(x, bed_rel, z + 1, P("bed", direction=0, head_piece_bit=True, occupied_bit=False))
                VILLAGERS.append((x, bed_rel, z))
                placed += 1
    for rel in st:
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        if get(cx, rel + 3, cz) == AIR:
            put(cx, rel + 3, cz, LANTERN_HANG)
    gr = st[0]
    spots = [(x, z) for x in (x0, x1) for z in range(z0, z1 + 1)] + [(x, z) for z in (z0, z1) for x in range(x0, x1 + 1)]
    items = ([job] if job is not None else []) + [chest("S"), b("crafting_table"), b("flower_pot", update_bit=False), barrel()]
    for it in items:
        for (x, z) in spots:
            if free(x, gr, z):
                put(x, gr, z, it)
                break
    return placed
