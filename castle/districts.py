"""Fill the outer ward's lots: market, pub, inn, smithy, church, shops, houses, farms, barns, pens."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, BOOKSHELF, BRICKS, C, CAMPFIRE, CHISELED_SB, COBBLE, D, DIRS, DOAK_L, DOAK_P, FARMLAND, FLOWERS,
                  GLASS_PANE, GOLD, GRASS, GRAVEL, HAY, JOBS, LANTERN, LANTERN_HANG, MOBS, N, OAK_L, OAK_P, OPP, P, PATH,
                  SPR_L, SPR_P, STONE_BRICKS, VILLAGERS, WATER, b, barrel, chest, door, fill, get, log, log_, mix, put, rng,
                  slab, stairs, stone_at, ROAD_MIX)
from parts import STYLES, chandelier, furnish, house, lamp_post, tree
import town
from town import ROAD, facing_road, side

PROFESSIONS = list(JOBS.keys())
BUILT = {"houses": 0, "shops": {}, "beds": 0, "special": []}


def rect_ok(lot, x0, x1, z0, z1):
    m = lot["mask"]
    if x0 < 0 or z0 < 0 or x1 >= N or z1 >= N:
        return False
    return bool(m[x0:x1 + 1, z0:z1 + 1].all())


def mark_alley(lot, x0, x1, z0, z1):
    m = lot["mask"]
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if 0 <= x < N and 0 <= z < N and m[x, z]:
                ROAD[x, z] = 1
                m[x, z] = False


def door_toward_road(x0, x1, z0, z1):
    best, bd = "S", -1
    for d, cells in (("N", [(x, z0 - 2) for x in range(x0, x1 + 1)]), ("S", [(x, z1 + 2) for x in range(x0, x1 + 1)]),
                     ("W", [(x0 - 2, z) for z in range(z0, z1 + 1)]), ("E", [(x1 + 2, z) for z in range(z0, z1 + 1)])):
        score = sum(1 for x, z in cells if 0 <= x < N and 0 <= z < N and ROAD[x, z] > 0)
        if score > bd:
            best, bd = d, score
    return best


def yard(x0, x1, z0, z1):
    """Grass with small touches around a building."""
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if get(x, 1, z) != AIR or get(x, 0, z) != P("grass_block"):
                continue
            r = rng.random()
            if r < 0.05:
                put(x, 1, z, FLOWERS[int(rng.integers(len(FLOWERS)))])
            elif r < 0.12:
                put(x, 1, z, b("short_grass"))
            elif r < 0.125:
                put(x, 1, z, barrel())
            elif r < 0.13:
                put(x, 1, z, HAY)


# ---------------------------------------------------------------- ordinary parcels
def parcels(lot):
    """Split a lot into parcels with 3-wide alleys between them."""
    x0, x1, z0, z1 = lot["x0"], lot["x1"], lot["z0"], lot["z1"]
    w, d = x1 - x0 + 1, z1 - z0 + 1
    xs_ = [(x0, x1)]
    zs_ = [(z0, z1)]
    if w >= 24:
        mx = (x0 + x1) // 2
        mark_alley(lot, mx - 1, mx + 1, z0, z1)
        xs_ = [(x0, mx - 2), (mx + 2, x1)]
    if d >= 22:
        mz = (z0 + z1) // 2
        mark_alley(lot, x0, x1, mz - 1, mz + 1)
        zs_ = [(z0, mz - 2), (mz + 2, z1)]
    out = []
    for a0, a1 in xs_:
        for c0, c1 in zs_:
            out.append((a0, a1, c0, c1))
    return out


def building_in(lot, px0, px1, pz0, pz1, kind, job=None):
    """Put a house or shop in the parcel; returns True if built."""
    w = min(14, px1 - px0 - 1)
    d = min(12, pz1 - pz0 - 1)
    if w < 7 or d < 7:
        return False
    bx0 = (px0 + px1 - w + 1) // 2
    bz0 = (pz0 + pz1 - d + 1) // 2
    bx1, bz1 = bx0 + w - 1, bz0 + d - 1
    if not rect_ok(lot, bx0, bx1, bz0, bz1):
        return False
    face = door_toward_road(bx0, bx1, bz0, bz1)
    floors = 2 if (w * d >= 80 or rng.random() < 0.5) else 1
    info = house(bx0, bz0, w, d, floors=floors, door_side=face, style=STYLES[int(rng.integers(len(STYLES)))])
    beds = 1 if kind == "shop" else int(rng.integers(1, 3))
    BUILT["beds"] += furnish(info, kind, job=job, beds=beds)
    if kind == "shop":
        awning(info, face, bx0, bx1, bz0, bz1)
        BUILT["shops"][job_name(job)] = BUILT["shops"].get(job_name(job), 0) + 1
    else:
        BUILT["houses"] += 1
    yard(px0, px1, pz0, pz1)
    return True


def job_name(job):
    for k, v in JOBS.items():
        if v == job:
            return k
    return "?"


def awning(info, face, x0, x1, z0, z1):
    """Striped wool awning over a shop door, with a display barrel and a hanging lantern."""
    dxx, dzz = info["door"]
    fx, fz = DIRS[face]
    sx, sz = -fz, fx
    colours = [b("red_wool"), b("white_wool")] if rng.random() < 0.5 else [b("blue_wool"), b("yellow_wool")]
    for s in range(-3, 4):
        for k in (1, 2):
            put(dxx + sx * s + fx * k, 4 - (k - 1), dzz + sz * s + fz * k, colours[(s + 3) % 2])
    put(dxx + fx * 2 + sx * 3, 1, dzz + fz * 2 + sz * 3, b("spruce_fence"))
    put(dxx + fx * 2 + sx * 3, 2, dzz + fz * 2 + sz * 3, b("spruce_fence"))
    put(dxx + fx * 2 - sx * 3, 1, dzz + fz * 2 - sz * 3, b("spruce_fence"))
    put(dxx + fx * 2 - sx * 3, 2, dzz + fz * 2 - sz * 3, b("spruce_fence"))
    put(dxx + fx * 1 + sx * 2, 1, dzz + fz * 1 + sz * 2, barrel())
    put(dxx + fx * 1 - sx * 2, 1, dzz + fz * 1 - sz * 2, HAY if rng.random() < 0.5 else barrel())
    put(dxx + fx * 2, 2, dzz + fz * 2, LANTERN_HANG)


# ---------------------------------------------------------------- special buildings
def paved(x0, x1, z0, z1, m=ROAD_MIX):
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            put(x, 0, z, mix(m, x, 0, z))
            for rel in range(1, 6):
                put(x, rel, z, AIR)


def fountain(cx, cz, r=3, top=4):
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            edge = max(abs(dx), abs(dz)) == r
            put(cx + dx, 0, cz + dz, STONE_BRICKS)
            put(cx + dx, -1, cz + dz, STONE_BRICKS)
            if edge:
                put(cx + dx, 1, cz + dz, b("stone_brick_slab", **{"minecraft:vertical_half": "bottom"}) if False else STONE_BRICKS)
            else:
                put(cx + dx, 0, cz + dz, WATER)
                put(cx + dx, 1, cz + dz, AIR)
    for rel in range(0, top):
        put(cx, rel, cz, CHISELED_SB if rel % 2 else STONE_BRICKS)
    put(cx, top, cz, WATER)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        put(cx + dx, top - 1, cz + dz, slab("stone_brick_slab", top=True))


def market(lot):
    x0, x1, z0, z1 = lot["x0"], lot["x1"], lot["z0"], lot["z1"]
    paved(x0, x1, z0, z1)
    cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
    fountain(cx, cz)
    jobs = ["fletcher", "cartographer", "butcher", "fisherman", "farmer", "shepherd", "leatherworker", "mason"]
    stalls = []
    for zz in (z0 + 2, z1 - 4):
        for xx in range(x0 + 2, x1 - 4, 7):
            if abs(xx + 2 - cx) < 6 and abs(zz + 1 - cz) < 6:
                continue
            stalls.append((xx, zz))
    for i, (sx, sz) in enumerate(stalls):
        job = JOBS[jobs[i % len(jobs)]]
        col = [b("red_wool"), b("white_wool")] if i % 2 else [b("green_wool"), b("yellow_wool")]
        for dx in range(5):
            for dz in range(3):
                put(sx + dx, 4, sz + dz, col[dx % 2])
            for dz in (0, 2):
                if dx in (0, 4):
                    for rel in (1, 2, 3):
                        put(sx + dx, rel, sz + dz, b("spruce_fence"))
        for dx in range(1, 4):
            put(sx + dx, 1, sz + 1, slab("spruce_slab", top=True))
        put(sx + 2, 1, sz + (2 if sz < cz else 0), job)
        put(sx + 1, 1, sz + (2 if sz < cz else 0), barrel())
        put(sx + 2, 3, sz + 1, LANTERN_HANG)
        BUILT["shops"][jobs[i % len(jobs)]] = BUILT["shops"].get(jobs[i % len(jobs)], 0) + 1
    put(cx + 5, 1, cz + 5, b("spruce_fence"))
    put(cx + 5, 2, cz + 5, b("spruce_fence"))
    put(cx + 5, 3, cz + 5, b("bell", attachment="standing", direction=0, toggle_bit=False))
    for (dx, dz) in ((-6, 0), (6, 0), (0, -6)):
        put(cx + dx, 1, cz + dz, stairs("spruce_stairs", "S" if dz == 0 else "N"))
    BUILT["special"].append("market")


def pub(lot, name="pub"):
    x0, x1, z0, z1 = lot["x0"] + 1, lot["x1"] - 1, lot["z0"] + 1, lot["z1"] - 1
    w, d = min(22, x1 - x0 + 1), min(16, z1 - z0 + 1)
    bx0, bz0 = (x0 + x1 - w + 1) // 2, (z0 + z1 - d + 1) // 2
    face = door_toward_road(bx0, bx0 + w - 1, bz0, bz0 + d - 1)
    info = house(bx0, bz0, w, d, floors=2, door_side=face, style=STYLES[0])
    ix0, ix1, iz0, iz1 = info["inner"]
    if name == "pub":
        # the bar along the back wall: counter of slabs, barrels behind, a brewing stand and cauldrons
        back = {"S": iz0, "N": iz1, "E": ix0, "W": ix1}[face]
        for k in range(2, (ix1 - ix0) - 1):
            if face in ("S", "N"):
                x = ix0 + k
                put(x, 1, back + (2 if face == "S" else -2), slab("spruce_slab", top=True) if k % 5 else b("spruce_planks"))
                put(x, 1, back, barrel(False) if k % 3 else b("brewing_stand", brewing_stand_slot_a_bit=True,
                                                              brewing_stand_slot_b_bit=False, brewing_stand_slot_c_bit=False))
                put(x, 2, back, barrel(False) if k % 2 else b("flower_pot", update_bit=False))
            else:
                z = iz0 + k
                put(back + (2 if face == "E" else -2), 1, z, slab("spruce_slab", top=True) if k % 5 else b("spruce_planks"))
                put(back, 1, z, barrel(False))
                put(back, 2, z, barrel(False) if k % 2 else b("flower_pot", update_bit=False))
        # tables with stools
        for tx in range(ix0 + 2, ix1 - 1, 4):
            for tz in range(iz0 + (5 if face == "S" else 2), iz1 - (1 if face == "S" else 4), 4):
                if get(tx, 1, tz) != AIR:
                    continue
                put(tx, 1, tz, b("spruce_fence"))
                put(tx, 2, tz, b("wooden_pressure_plate", redstone_signal=0))
                for dx, dz, dd in ((1, 0, "W"), (-1, 0, "E")):
                    if get(tx + dx, 1, tz + dz) == AIR:
                        put(tx + dx, 1, tz + dz, stairs("spruce_stairs", dd))
        chandelier((ix0 + ix1) // 2, (iz0 + iz1) // 2, 5, drop=2)
        put(ix0 + 1, 1, iz1 - 1, b("cauldron", cauldron_liquid="water", fill_level=6))
    beds = 4 if name == "pub" else 6
    BUILT["beds"] += furnish(info, "inn", job=JOBS["cleric"] if name == "inn" else None, beds=beds)
    hang_sign = (info["door"][0] + DIRS[face][0], info["door"][1] + DIRS[face][1])
    put(hang_sign[0], 4, hang_sign[1], b("dark_oak_fence"))
    put(hang_sign[0], 3, hang_sign[1], LANTERN_HANG)
    BUILT["special"].append(name)


def smithy(lot):
    x0, x1, z0, z1 = lot["x0"] + 1, lot["x1"] - 1, lot["z0"] + 1, lot["z1"] - 1
    w, d = min(20, x1 - x0 + 1), min(14, z1 - z0 + 1)
    bx0, bz0 = (x0 + x1 - w + 1) // 2, (z0 + z1 - d + 1) // 2
    face = door_toward_road(bx0, bx0 + w - 1, bz0, bz0 + d - 1)
    info = house(bx0, bz0, w, d, floors=2, door_side=face, style=STYLES[2])
    ix0, ix1, iz0, iz1 = info["inner"]
    # open the front of the ground floor like a forge, keep the corner posts
    fz = {"S": iz1 + 1, "N": iz0 - 1}.get(face)
    fx = {"E": ix1 + 1, "W": ix0 - 1}.get(face)
    for rel in (1, 2, 3):
        if fz is not None:
            for x in range(ix0 + 1, ix1):
                if x % 4:
                    put(x, rel, fz, AIR)
        if fx is not None:
            for z in range(iz0 + 1, iz1):
                if z % 4:
                    put(fx, rel, z, AIR)
    # the forge: a lava cauldron in a brick hearth with a hood, blast furnaces, anvils, tables
    hx, hz = ix0 + 1, iz0 + 1
    fill(hx, hx + 2, 1, 1, hz, hz + 2, BRICKS)
    put(hx + 1, 1, hz + 1, b("cauldron", cauldron_liquid="lava", fill_level=6))
    for rel in range(2, info["ridge"] + 2):
        put(hx + 1, rel, hz, BRICKS)
    put(hx + 1, info["ridge"] + 2, hz, CAMPFIRE)
    items = [JOBS["armorer"], JOBS["toolsmith"], JOBS["weaponsmith"], b("anvil", **{"minecraft:cardinal_direction": "south"}),
             b("anvil", **{"minecraft:cardinal_direction": "east"}), b("blast_furnace", **{"minecraft:cardinal_direction": "east"}),
             b("furnace", **{"minecraft:cardinal_direction": "east"}), barrel(), chest("S")]
    k = 0
    for x in range(ix0 + 4, ix1):
        if k < len(items) and get(x, 1, iz0) == AIR:
            put(x, 1, iz0, items[k])
            k += 1
    for z in range(iz0 + 4, iz1):
        if k < len(items) and get(ix0, 1, z) == AIR:
            put(ix0, 1, z, items[k])
            k += 1
    for nm in ("armorer", "toolsmith", "weaponsmith"):
        BUILT["shops"][nm] = BUILT["shops"].get(nm, 0) + 1
    BUILT["beds"] += furnish(info, "smithy", beds=3)
    BUILT["special"].append("smithy")


def church(lot):
    x0, x1, z0, z1 = lot["x0"] + 1, lot["x1"] - 1, lot["z0"] + 1, lot["z1"] - 1
    face = facing_road(lot)
    along_z = face in ("N", "S")
    w, d = (11, min(23, z1 - z0 - 6)) if along_z else (min(23, x1 - x0 - 6), 11)
    bx0, bz0 = (x0 + x1 - w + 1) // 2, (z0 + z1 - d + 1) // 2
    hgt = 11
    for dx in range(w):
        for dz in range(d):
            x, z = bx0 + dx, bz0 + dz
            edge = dx in (0, w - 1) or dz in (0, d - 1)
            put(x, 0, z, STONE_BRICKS if edge else b("polished_andesite"))
            for rel in range(1, hgt + 1):
                put(x, rel, z, stone_at(x, rel, z, 2) if edge else AIR)
            if edge and not (dx in (0, w - 1) and dz in (0, d - 1)):
                along = dz if dx in (0, w - 1) else dx
                if along % 3 == 1 and 3 <= along <= (d if dx in (0, w - 1) else w) - 4:
                    colour = ["red", "blue", "yellow", "purple"][(along // 3) % 4]
                    for rel in range(3, 9):
                        put(x, rel, z, b(f"{colour}_stained_glass_pane"))
    # steep stone roof
    span = w if along_z else d
    for k in range(span // 2 + 2):
        o0, o1 = k - 1, span - k
        if o0 > o1:
            break
        for a in range(-1, (d if along_z else w) + 1):
            for o, dd in ((o0, "E" if along_z else "S"), (o1, "W" if along_z else "N")):
                for lift in (0, 1):
                    xx, zz = (bx0 + o, bz0 + a) if along_z else (bx0 + a, bz0 + o)
                    put(xx, hgt + 1 + 2 * k + lift, zz, b("deepslate_tiles") if (lift == 0 or o0 == o1) else stairs("deepslate_tile_stairs", dd))
        for o in range(o0 + 1, o1):
            for end in (0, (d if along_z else w) - 1):
                for lift in (0, 1):
                    xx, zz = (bx0 + o, bz0 + end) if along_z else (bx0 + end, bz0 + o)
                    put(xx, hgt + 1 + 2 * k + lift, zz, stone_at(xx, hgt, zz))
    # bell tower at the front
    fx, fz = DIRS[face]
    tx0 = bx0 + w // 2 - 2 if along_z else (bx0 + w if face == "E" else bx0 - 5)
    tz0 = (bz0 + d if face == "S" else bz0 - 5) if along_z else bz0 + d // 2 - 2
    for dx in range(5):
        for dz in range(5):
            edge = dx in (0, 4) or dz in (0, 4)
            for rel in range(0, 24):
                put(tx0 + dx, rel, tz0 + dz, stone_at(tx0 + dx, rel, tz0 + dz) if edge else (AIR if rel else STONE_BRICKS))
            for rel in range(16, 21):
                if edge and dx in (1, 2, 3) and dz in (0, 4) or edge and dz in (1, 2, 3) and dx in (0, 4):
                    put(tx0 + dx, rel, tz0 + dz, AIR)
    put(tx0 + 2, 20, tz0 + 2, b("bell", attachment="hanging", direction=0, toggle_bit=False))
    put(tx0 + 2, 21, tz0 + 2, STONE_BRICKS)
    for rel in range(24, 34):
        r_ = 2.5 * (1 - (rel - 24) / 10)
        for dx in range(5):
            for dz in range(5):
                if math.hypot(dx - 2, dz - 2) <= r_ + 0.4:
                    put(tx0 + dx, rel, tz0 + dz, b("deepslate_tiles"))
    put(tx0 + 2, 34, tz0 + 2, GOLD)
    # door through the tower, pews, altar with a brewing stand (the cleric's job block)
    dx_, dz_ = (tx0 + 2, tz0 + (4 if face == "N" else 0)) if along_z else (tx0 + (4 if face == "W" else 0), tz0 + 2)
    for rel in (1, 2, 3):
        put(dx_, rel, dz_, AIR)
        put(tx0 + 2 - fx * 2, rel, tz0 + 2 - fz * 2, AIR) if True else None
    for (xx, zz) in ((tx0 + 2 + fx * 2, tz0 + 2 + fz * 2), (tx0 + 2 - fx * 2, tz0 + 2 - fz * 2)):
        for rel in (1, 2, 3):
            put(xx, rel, zz, AIR)
    ix0, ix1, iz0, iz1 = bx0 + 1, bx0 + w - 2, bz0 + 1, bz0 + d - 2
    toward_altar = OPP[face]
    for k in range(3, (iz1 - iz0 if along_z else ix1 - ix0) - 3, 2):
        for s in range(1, 4):
            if along_z:
                zz = (iz1 - k) if face == "S" else (iz0 + k)
                put(ix0 + s, 1, zz, stairs("spruce_stairs", face))
                put(ix1 - s, 1, zz, stairs("spruce_stairs", face))
            else:
                xx = (ix1 - k) if face == "E" else (ix0 + k)
                put(xx, 1, iz0 + s, stairs("spruce_stairs", face))
                put(xx, 1, iz1 - s, stairs("spruce_stairs", face))
    ax, az = ((ix0 + ix1) // 2, iz0 + 1 if face == "S" else iz1 - 1) if along_z else (ix0 + 1 if face == "E" else ix1 - 1, (iz0 + iz1) // 2)
    put(ax, 1, az, JOBS["cleric"])
    put(ax - 1 if along_z else ax, 1, az if along_z else az - 1, b("white_candle", candles=3, lit=True))
    put(ax + 1 if along_z else ax, 1, az if along_z else az + 1, b("white_candle", candles=3, lit=True))
    chandelier((ix0 + ix1) // 2, (iz0 + iz1) // 2, hgt, drop=3, grand=True)
    BUILT["shops"]["cleric"] = BUILT["shops"].get("cleric", 0) + 1
    BUILT["special"].append("church")
    return (bx0, bx0 + w - 1, bz0, bz0 + d - 1)


def fields(lot):
    """Fenced crop field: rows of crops with a water channel every 9 rows, scarecrows and composters."""
    x0, x1, z0, z1 = lot["x0"] + 1, lot["x1"] - 1, lot["z0"] + 1, lot["z1"] - 1
    crops = [b("wheat", growth=7), b("carrots", growth=7), b("potatoes", growth=7), b("beetroot", growth=7)]
    along_x = (x1 - x0) >= (z1 - z0)
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            if not lot["mask"][x, z]:
                continue
            k = (z - z0) if along_x else (x - x0)
            if k % 9 == 4:
                put(x, 0, z, WATER)
                put(x, -1, z, b("dirt"))
            else:
                put(x, 0, z, FARMLAND)
                strip = ((x - x0) // 9) if along_x else ((z - z0) // 9)
                put(x, 1, z, crops[strip % 4])
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if (x in (x0, x1) or z in (z0, z1)) and lot["mask"][x, z]:
                put(x, 0, z, b("coarse_dirt"))
                put(x, 1, z, b("spruce_fence"))
    face = facing_road(lot)
    gx, gz = {"S": ((x0 + x1) // 2, z1), "N": ((x0 + x1) // 2, z0), "E": (x1, (z0 + z1) // 2), "W": (x0, (z0 + z1) // 2)}[face]
    put(gx, 1, gz, b("spruce_fence_gate", in_wall_bit=False, open_bit=False,
                     **{"minecraft:cardinal_direction": "north" if face in ("N", "S") else "east"}))
    # scarecrow
    sx, sz = (x0 + x1) // 2 + 3, (z0 + z1) // 2 + 2
    put(sx, 1, sz, b("spruce_fence"))
    put(sx, 2, sz, HAY)
    put(sx, 3, sz, b("carved_pumpkin", **{"minecraft:cardinal_direction": "south"}))
    fx, fz = DIRS[face]
    put(gx + fx + 1, 1, gz + fz + 1, JOBS["farmer"])
    put(gx + fx - 1, 1, gz + fz - 1, HAY)
    BUILT["special"].append("fields")


def pens(lot):
    """Barn with a hay loft and animal pens around it."""
    x0, x1, z0, z1 = lot["x0"] + 1, lot["x1"] - 1, lot["z0"] + 1, lot["z1"] - 1
    face = facing_road(lot)
    bw, bd = 11, 9
    bx0, bz0 = x0 + 1, z0 + 1
    info = house(bx0, bz0, bw, bd, floors=1, door_side=face, style=("stone", SPR_P, b("stripped_spruce_log", pillar_axis="y"),
                                                                    "dark_oak_stairs", DOAK_P, SPR_P), chimney=False)
    ix0, ix1, iz0, iz1 = info["inner"]
    for x in range(ix0, ix1 + 1, 2):
        put(x, 1, iz0, HAY)
        put(x, 2, iz0, HAY)
    put(ix1, 1, iz1, JOBS["butcher"])
    put(ix1 - 1, 1, iz1, JOBS["shepherd"])
    BUILT["beds"] += furnish(info, "barn", job=JOBS["farmer"], beds=1)
    # pens in the rest of the lot
    px0 = bx0 + bw + 2
    animals = ["cow", "sheep", "pig", "chicken"]
    pen_w = max(7, (x1 - px0) // 2)
    k = 0
    pen_d = max(7, (z1 - z0) // 2)
    for a0 in range(px0, x1 - 5, pen_w + 1):
        for c0 in range(z0, z1 - 5, pen_d + 1):
            a1, c1 = min(x1, a0 + pen_w - 1), min(z1, c0 + pen_d - 1)
            if not rect_ok(lot, a0, a1, c0, c1):
                continue
            for x in range(a0, a1 + 1):
                for z in range(c0, c1 + 1):
                    if x in (a0, a1) or z in (c0, c1):
                        put(x, 1, z, b("oak_fence"))
                    elif rng.random() < 0.1:
                        put(x, 1, z, b("short_grass"))
            put((a0 + a1) // 2, 1, c1, b("spruce_fence_gate", in_wall_bit=False, open_bit=False, **{"minecraft:cardinal_direction": "north"}))
            put(a0 + 1, 1, c0 + 1, b("cauldron", cauldron_liquid="water", fill_level=6))
            put(a1 - 1, 1, c0 + 1, HAY)
            kind = animals[k % 4]
            for n_ in range(5 if kind != "chicken" else 8):
                MOBS.append((int(rng.integers(a0 + 2, a1 - 1)), 1, int(rng.integers(c0 + 2, c1 - 1)), "minecraft:" + kind))
            k += 1
    BUILT["special"].append("pens")


def orchard(lot):
    x0, x1, z0, z1 = lot["x0"] + 2, lot["x1"] - 2, lot["z0"] + 2, lot["z1"] - 2
    for x in range(x0, x1 + 1, 5):
        for z in range(z0, z1 + 1, 5):
            if lot["mask"][x, z]:
                tree(x, 1, z, kind="oak" if (x + z) % 3 else "birch", h=int(rng.integers(4, 6)))
    for _ in range(4):
        x, z = int(rng.integers(x0, x1)), int(rng.integers(z0, z1))
        if get(x, 1, z) == AIR:
            put(x, 1, z, b("beehive", direction=0, honey_level=0))
    yard(x0, x1, z0, z1)
    BUILT["special"].append("orchard")


# ---------------------------------------------------------------- deciding what goes where
def build_town(lots):
    log("town:", len(lots), "lots")
    band = lambda lot: "inner" if D[lot["cx"], lot["cz"]] < 101 else "outer"  # noqa: E731
    specials = {}
    for lot in sorted(lots, key=lambda l_: -l_["n"]):
        sd, bd = side(lot), band(lot)
        near_axis = abs(lot["cx"] - C) < 40 if sd in ("N", "S") else abs(lot["cz"] - C) < 40
        if sd == "S" and bd == "outer" and near_axis and specials.get("market", 0) < 2:
            specials["market"] = specials.get("market", 0) + 1
            lot["kind"] = "market"
        elif sd == "S" and bd == "inner" and near_axis and "pub" not in specials:
            specials["pub"] = 1
            lot["kind"] = "pub"
        elif sd == "S" and bd == "inner" and near_axis and "inn" not in specials:
            specials["inn"] = 1
            lot["kind"] = "inn"
        elif sd == "E" and bd == "inner" and "smithy" not in specials:
            specials["smithy"] = 1
            lot["kind"] = "smithy"
        elif sd == "W" and bd == "outer" and near_axis and "church" not in specials:
            specials["church"] = 1
            lot["kind"] = "church"
        elif sd == "N" and bd == "outer":
            lot["kind"] = "fields" if specials.get("fields", 0) < 5 else "orchard"
            specials["fields"] = specials.get("fields", 0) + 1
        elif sd == "N" and bd == "inner" and specials.get("pens", 0) < 2 and lot["n"] > 500:
            specials["pens"] = specials.get("pens", 0) + 1
            lot["kind"] = "pens"
        elif sd == "N" and bd == "inner" and specials.get("orchard", 0) < 2:
            specials["orchard"] = specials.get("orchard", 0) + 1
            lot["kind"] = "orchard"
        else:
            lot["kind"] = "parcels"
    prof_i = 0
    for lot in lots:
        k = lot["kind"]
        if k == "market":
            market(lot)
        elif k in ("pub", "inn"):
            pub(lot, k)
        elif k == "smithy":
            smithy(lot)
        elif k == "church":
            church(lot)
        elif k == "fields":
            fields(lot)
        elif k == "pens":
            pens(lot)
        elif k == "orchard":
            orchard(lot)
        else:
            sd = side(lot)
            shop_share = {"S": 0.6, "E": 0.6, "W": 0.25, "N": 0.2}[sd]
            for (a0, a1, c0, c1) in parcels(lot):
                if rng.random() < shop_share:
                    job = JOBS[PROFESSIONS[prof_i % len(PROFESSIONS)]]
                    prof_i += 1
                    if not building_in(lot, a0, a1, c0, c1, "shop", job):
                        yard(a0, a1, c0, c1)
                else:
                    if not building_in(lot, a0, a1, c0, c1, "house"):
                        yard(a0, a1, c0, c1)
    log("town built:", BUILT["houses"], "houses,", sum(BUILT["shops"].values()), "shops", BUILT["shops"], "beds", BUILT["beds"],
        "specials", BUILT["special"])
