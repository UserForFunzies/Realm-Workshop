"""Everything between the hills: lanes and fences, the inn and the mill by the pond, the party field
with its great tree, fields, a pumpkin patch, an orchard, animal pens and little touches."""
from __future__ import annotations

import math

import numpy as np

import terrain
from core import (AIR, BRICKS, C, CAMPFIRE, CARD, DIRS, FLOWERS, G, GRASS, JOBS, LANTERN, LANTERN_HANG, MOBS, N, OPP, P,
                  VILLAGERS, Y0, b, barrel, chest, fill, get, log, put, rng, slab, stairs)
from parts import house, furnish, lamp_post, tree
import holes

PATH_MIX = None
INN = (C + 20, C + 60)
MILL = (C + 66, C + 70)
PARTY = (C, C - 22)
FIELDS = [(C - 70, C + 56, 18, 12), (C - 40, C + 84, 16, 10), (C - 70, C + 92, 14, 10)]
PENS = (C - 100, C + 50)
ORCHARD = (C + 86, C + 88)


def gh(x, z):
    return terrain.ground_h(x, z)


def lanes():
    log("lanes")
    main = terrain.lane([(C + 6, C + 122), (C + 2, C + 96), (C - 6, C + 60), (C + 4, C + 30), (C - 2, C), (C, C - 20), (C, C - 40)], 1.9)
    terrain.lane([(C - 6, C + 60), (C - 40, C + 70), (C - 80, C + 66), (C - 96, C + 58)], 1.5)
    terrain.lane([(C + 4, C + 30), (C + 30, C + 46), (C + 60, C + 52), (C + 90, C + 40)], 1.5)
    terrain.lane([(C - 2, C), (C - 40, C - 22), (C - 74, C - 24), (C - 100, C - 6)], 1.5)
    terrain.lane([(C - 2, C), (C + 40, C - 22), (C + 74, C - 24), (C + 100, C - 6)], 1.5)
    terrain.lane([(C, C - 40), (C - 30, C - 70), (C - 38, C - 86)], 1.3)
    terrain.lane([(C, C - 40), (C + 30, C - 70), (C + 40, C - 86)], 1.3)
    # a garden path from every hole's gate to the nearest lane
    lane_pts = np.argwhere(terrain.LANES == 1)
    for hole in holes.HOLES:
        fx, fz = hole["front"]
        d = np.hypot(lane_pts[:, 0] - fx, lane_pts[:, 1] - fz)
        tx, tz = lane_pts[int(np.argmin(d))]
        terrain.lane([(fx, fz), ((fx + tx) / 2 + rng.uniform(-2, 2), (fz + tz) / 2 + rng.uniform(-2, 2)), (tx, tz)], 1.0)


def pave_lanes():
    for (x, z) in np.argwhere(terrain.LANES > 0):
        h = gh(x, z)
        if get(x, h, z) != GRASS and P.name(get(x, h, z)) not in ("dirt", "podzol", "coarse_dirt"):
            continue
        r = rng.random()
        put(x, h, z, b("grass_path") if r < 0.6 else (b("coarse_dirt") if r < 0.8 else b("gravel")))
        for rel in range(h + 1, h + 3):
            if P.name(get(x, rel, z)) in ("short_grass", "poppy", "dandelion", "reeds"):
                put(x, rel, z, AIR)
    # low fences and hedges along parts of the main lanes, lamp posts at intervals
    edge = np.zeros((N, N), bool)
    L = terrain.LANES > 0
    edge[1:-1, 1:-1] = ~L[1:-1, 1:-1] & (L[2:, 1:-1] | L[:-2, 1:-1] | L[1:-1, 2:] | L[1:-1, :-2])
    n = 0
    for (x, z) in np.argwhere(edge):
        h = gh(x, z)
        if get(x, h + 1, z) != AIR or P.name(get(x, h, z)) != "grass_block":
            continue
        if (x * 7 + z * 13) % 47 == 0:
            lamp_post(int(x), h + 1, int(z), h=3)
            n += 1
        elif terrain.fbm_edge[x, z] > 0.62:
            put(x, h + 1, z, b("oak_fence"))
        elif terrain.fbm_edge[x, z] < 0.3:
            put(x, h + 1, z, b("azalea_leaves_flowered", persistent_bit=True, update_bit=False) if (x + z) % 4 == 0 else
                b("azalea_leaves", persistent_bit=True, update_bit=False))
    log("lane lamps", n)


def round_window(x, rel, z, along_x):
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            xx, zz = (x + du, z) if along_x else (x, z + du)
            put(xx, rel + dv, zz, b("glass_pane") if abs(du) + abs(dv) < 2 else b("stripped_oak_log", pillar_axis="y"))


def inn():
    """The Green Dragon: a stone and timber inn with round windows, a bar, hearth, tables and rooms."""
    log("inn")
    x0, z0 = INN[0] - 10, INN[1] - 7
    hs = [gh(x0 + dx, z0 + dz) for dx in range(0, 21) for dz in range(0, 15)]
    h = int(np.median(hs))
    for dx in range(-2, 23):
        for dz in range(-2, 17):
            x, z = x0 + dx, z0 + dz
            for rel in range(h - 3, h):
                put(x, rel, z, b("dirt"))
            put(x, h, z, GRASS if not (0 <= dx < 21 and 0 <= dz < 15) else b("cobblestone"))
            for rel in range(h + 1, h + 20):
                put(x, rel, z, AIR)
    G_base = h
    # build with the shared timber house builder, offset to the inn's ground height
    import core
    saved = core.Y0
    core.Y0 = Y0 + G_base
    try:
        style = ("cobble", b("white_terracotta"), b("dark_oak_log", pillar_axis="y"), "spruce_stairs", b("spruce_planks"), b("oak_planks"))
        info = house(x0, z0, 21, 15, floors=2, door_side="S", style=style)
        ix0, ix1, iz0, iz1 = info["inner"]
        for k in range(2, ix1 - ix0 - 1):  # the bar along the back wall
            put(ix0 + k, 1, iz0 + 2, slab("spruce_slab", top=True) if k % 5 else b("spruce_planks"))
            put(ix0 + k, 1, iz0, barrel(False) if k % 3 else b("brewing_stand", brewing_stand_slot_a_bit=True,
                                                               brewing_stand_slot_b_bit=False, brewing_stand_slot_c_bit=False))
            put(ix0 + k, 2, iz0, barrel(False))
        for tx in range(ix0 + 2, ix1 - 1, 4):
            for tz in (iz0 + 6, iz0 + 9):
                put(tx, 1, tz, b("oak_fence"))
                put(tx, 2, tz, b("wooden_pressure_plate", redstone_signal=0))
                put(tx - 1, 1, tz, stairs("oak_stairs", "E"))
                put(tx + 1, 1, tz, stairs("oak_stairs", "W"))
        put(ix1, 1, iz1 - 1, b("cauldron", cauldron_liquid="water", fill_level=6))
        VILLAGERS.extend([])  # beds are added by furnish
        nbeds = furnish(info, "inn", job=JOBS["cleric"], beds=4)
        sx, sz = info["door"]
        put(sx, 5, sz + 1, b("oak_fence"))
        put(sx, 4, sz + 1, LANTERN_HANG)
        for wx in (x0 + 4, x0 + 16):
            round_window(wx, 2, z0 + 14, True)
    finally:
        core.Y0 = saved
    # the beer garden: tables and benches outside, under lanterns
    for tx in range(x0 + 2, x0 + 20, 5):
        tz = z0 + 18
        hh = gh(tx, tz)
        put(tx, hh + 1, tz, b("oak_fence"))
        put(tx, hh + 2, tz, b("oak_pressure_plate") if False else b("wooden_pressure_plate", redstone_signal=0))
        put(tx - 1, hh + 1, tz, stairs("oak_stairs", "E"))
        put(tx + 1, hh + 1, tz, stairs("oak_stairs", "W"))
    for tx in (x0 + 1, x0 + 20):
        lamp_post(tx, gh(tx, z0 + 19) + 1, z0 + 19, 3)


def mill():
    """A stone mill by the pond with a timber water wheel."""
    log("mill")
    x0, z0 = MILL[0] - 4, MILL[1] - 4
    h = max(1, gh(x0 + 4, z0 + 4))
    for dx in range(9):
        for dz in range(9):
            x, z = x0 + dx, z0 + dz
            for rel in range(-3, h):
                put(x, rel, z, b("cobblestone"))
            edge = dx in (0, 8) or dz in (0, 8)
            for rel in range(h, h + 10):
                put(x, rel, z, (b("mossy_cobblestone") if (x + rel) % 3 == 0 else b("cobblestone")) if edge and rel < h + 5 else
                    (b("spruce_planks") if edge else AIR))
            put(x, h, z, b("spruce_planks") if not edge else b("cobblestone"))
    for k in range(6):  # roof
        for dx in range(-1, 10):
            put(x0 + dx, h + 10 + k, z0 - 1 + k, stairs("dark_oak_stairs", "S"))
            put(x0 + dx, h + 10 + k, z0 + 9 - k, stairs("dark_oak_stairs", "N"))
        for dz in range(k, 9 - k):
            put(x0, h + 10 + k, z0 + dz, b("spruce_planks"))
            put(x0 + 8, h + 10 + k, z0 + dz, b("spruce_planks"))
    put(x0 + 4, h + 1, z0 + 8, P("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=False, **{"minecraft:cardinal_direction": "north"}))
    put(x0 + 4, h + 2, z0 + 8, P("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=True, **{"minecraft:cardinal_direction": "north"}))
    put(x0 + 2, h + 1, z0 + 2, b("grindstone", attachment="standing", direction=0))
    put(x0 + 6, h + 1, z0 + 2, JOBS["farmer"])
    put(x0 + 2, h + 1, z0 + 6, b("hay_block", pillar_axis="y", deprecated=0))
    put(x0 + 4, h + 4, z0 + 4, LANTERN_HANG)
    put(x0 + 4, h + 5, z0 + 4, b("spruce_planks"))
    put(x0 + 6, h + 1, z0 + 6, P("bed", direction=0, head_piece_bit=False, occupied_bit=False))
    put(x0 + 6, h + 1, z0 + 7, P("bed", direction=0, head_piece_bit=True, occupied_bit=False))
    VILLAGERS.append((x0 + 6, h + 1, z0 + 6))
    # the wheel on the west side, dipping into the pond
    wx = x0 - 1
    for dy in range(-5, 6):
        for dz in range(-5, 6):
            r = math.hypot(dy, dz)
            if 4.2 <= r <= 5.2 or (dy == 0 or dz == 0) and r <= 5:
                put(wx, h + 3 + dy, z0 + 4 + dz, b("stripped_spruce_log", pillar_axis="x") if r > 4 else b("spruce_planks"))
    put(wx + 1, h + 3, z0 + 4, b("spruce_log", pillar_axis="x"))


def party_field():
    """A wide green with a huge old party tree, long tables, benches and a dance floor."""
    log("party field")
    px, pz = PARTY
    h = gh(px, pz)
    for dx in range(-20, 21):
        for dz in range(-14, 15):
            x, z = px + dx, pz + dz
            if terrain.LANES[x, z]:
                continue
            for rel in range(gh(x, z) + 1, h + 1):
                put(x, rel, z, b("dirt"))
            put(x, h, z, GRASS)
            for rel in range(h + 1, h + 30):
                if P.name(get(x, rel, z)) not in ("air",) and rel > h:
                    put(x, rel, z, AIR)
    # the great tree: a 2x2 trunk, big boughs and a wide crown
    tx, tz = px + 10, pz + 4
    for rel in range(h + 1, h + 13):
        for dx in (0, 1):
            for dz in (0, 1):
                put(tx + dx, rel, tz + dz, b("oak_log", pillar_axis="y"))
    for a in range(0, 360, 45):
        for k in range(1, 7):
            bx = int(round(tx + 0.5 + k * math.cos(math.radians(a))))
            bz = int(round(tz + 0.5 + k * math.sin(math.radians(a))))
            put(bx, h + 9 + k // 2, bz, b("oak_log", pillar_axis="x" if abs(math.cos(math.radians(a))) > 0.7 else "z"))
    for dx in range(-11, 13):
        for dz in range(-11, 13):
            for dv in range(-4, 6):
                r = math.sqrt((dx - 0.5) ** 2 + (dz - 0.5) ** 2 + (dv * 1.6) ** 2)
                if r <= 10.5 - rng.random() * 1.5 and get(tx + dx, h + 13 + dv, tz + dz) == AIR:
                    put(tx + dx, h + 13 + dv, tz + dz, b("oak_leaves", persistent_bit=True, update_bit=False))
    for k in range(10):  # lanterns hanging from the boughs
        a = math.radians(k * 36)
        lx, lz = int(round(tx + 6 * math.cos(a))), int(round(tz + 6 * math.sin(a)))
        put(lx, h + 8, lz, LANTERN_HANG)
        put(lx, h + 9, lz, b("oak_fence"))
    # long tables with benches and cakes, a dance floor of planks
    for (ox, oz) in ((-14, 4), (10, 4)):
        for k in range(8):
            x, z = px + ox + k, pz + oz
            put(x, h + 1, z, b("oak_fence"))
            put(x, h + 2, z, b("spruce_slab", **{"minecraft:vertical_half": "bottom"}) if k % 3 else b("cake", bite_counter=0))
            put(x, h + 1, z - 1, stairs("oak_stairs", "S"))
            put(x, h + 1, z + 1, stairs("oak_stairs", "N"))
    for dx in range(-4, 5):
        for dz in range(6, 12):
            put(px + dx, h, pz + dz, b("oak_planks") if (dx + dz) % 2 else b("birch_planks"))
    # bunting: coloured wool on fence posts around the dance floor
    cols = ["red", "yellow", "lime", "light_blue", "orange", "pink"]
    for i, (dx, dz) in enumerate(((-5, 5), (5, 5), (-5, 12), (5, 12))):
        for rel in range(h + 1, h + 5):
            put(px + dx, rel, pz + dz, b("oak_fence"))
        put(px + dx, h + 5, pz + dz, LANTERN)
    for dx in range(-5, 6):
        put(px + dx, h + 4, pz + 5, b(f"{cols[dx % 6]}_carpet") if False else b(f"{cols[dx % 6]}_wool"))
        put(px + dx, h + 4, pz + 12, b(f"{cols[(dx + 2) % 6]}_wool"))


def flat_patch(x0, z0, w, d):
    hs = [gh(x0 + dx, z0 + dz) for dx in range(w) for dz in range(d)]
    h = int(np.median(hs))
    for dx in range(-1, w + 1):
        for dz in range(-1, d + 1):
            x, z = x0 + dx, z0 + dz
            for rel in range(min(gh(x, z), h) - 2, h):
                put(x, rel, z, b("dirt"))
            put(x, h, z, GRASS)
            for rel in range(h + 1, h + 8):
                put(x, rel, z, AIR)
    return h


def fields():
    log("fields")
    crops = [b("wheat", growth=7), b("carrots", growth=7), b("potatoes", growth=7), b("beetroot", growth=7)]
    for i, (cx, cz, w, d) in enumerate(FIELDS):
        x0, z0 = cx - w // 2, cz - d // 2
        h = flat_patch(x0 - 1, z0 - 1, w + 2, d + 2)
        for dx in range(w):
            for dz in range(d):
                x, z = x0 + dx, z0 + dz
                if dz == d // 2:
                    put(x, h, z, b("water", liquid_depth=0))
                else:
                    put(x, h, z, b("farmland", moisturized_amount=7))
                    put(x, h + 1, z, crops[(i + dx // 6) % 4])
        for dx in range(-1, w + 1):
            for dz in (-1, d):
                put(x0 + dx, h + 1, z0 + dz, b("azalea_leaves", persistent_bit=True, update_bit=False) if (dx % 7) else b("oak_fence"))
        for dz in range(-1, d + 1):
            for dx in (-1, w):
                put(x0 + dx, h + 1, z0 + dz, b("azalea_leaves", persistent_bit=True, update_bit=False) if (dz % 7) else b("oak_fence"))
        put(x0 + w // 2, h + 1, z0 - 1, b("fence_gate", in_wall_bit=False, open_bit=False, **{"minecraft:cardinal_direction": "north"}))
        sx, sz = x0 + w // 3, z0 + 1
        put(sx, h + 1, sz, b("oak_fence"))
        put(sx, h + 2, sz, b("hay_block", pillar_axis="y", deprecated=0))
        put(sx, h + 3, sz, b("carved_pumpkin", **{"minecraft:cardinal_direction": "south"}))
        put(x0 + w // 2 + 2, h + 1, z0 - 2, JOBS["farmer"])
    # pumpkin and melon patch
    px, pz = C - 30, C + 104
    h = flat_patch(px, pz, 10, 6)
    for dx in range(10):
        for dz in range(6):
            r = rng.random()
            if r < 0.3:
                put(px + dx, h + 1, pz + dz, b("pumpkin", **{"minecraft:cardinal_direction": "south"}) if r < 0.18 else b("melon_block"))
            elif r < 0.5:
                put(px + dx, h + 1, pz + dz, b("leaf_litter", growth=3, **{"minecraft:cardinal_direction": "south"}))


def pens():
    """A fenced paddock split into four pens with troughs, hay and a shelter."""
    log("pens")
    x0, z0 = PENS[0], PENS[1]
    w, d = 30, 26
    h = flat_patch(x0, z0, w, d)
    animals = ["cow", "sheep", "pig", "chicken"]
    for i, (ax, az) in enumerate(((0, 0), (15, 0), (0, 13), (15, 13))):
        a0, c0 = x0 + ax, z0 + az
        for dx in range(15):
            for dz in range(13):
                if dx in (0, 14) or dz in (0, 12):
                    put(a0 + dx, h + 1, c0 + dz, b("oak_fence"))
                elif rng.random() < 0.08:
                    put(a0 + dx, h + 1, c0 + dz, b("short_grass"))
        put(a0 + 7, h + 1, c0 + 12, b("fence_gate", in_wall_bit=False, open_bit=False, **{"minecraft:cardinal_direction": "north"}))
        put(a0 + 2, h + 1, c0 + 2, b("cauldron", cauldron_liquid="water", fill_level=6))
        put(a0 + 12, h + 1, c0 + 2, b("hay_block", pillar_axis="y", deprecated=0))
        for dx in range(10, 14):  # a little lean-to shelter
            for dz in range(8, 12):
                put(a0 + dx, h + 4, c0 + dz, slab("spruce_slab"))
            put(a0 + dx, h + 1, c0 + 8, b("oak_fence"))
            put(a0 + dx, h + 2, c0 + 8, b("oak_fence"))
            put(a0 + dx, h + 3, c0 + 8, b("oak_fence"))
        kind = animals[i]
        for n in range(5 if kind != "chicken" else 8):
            MOBS.append((int(a0 + 2 + rng.integers(0, 9)), h + 1, int(c0 + 3 + rng.integers(0, 6)), "minecraft:" + kind))
    put(x0 + w + 1, h + 1, z0 + 1, JOBS["shepherd"])
    put(x0 + w + 1, h + 1, z0 + 3, JOBS["butcher"])
    put(x0 + w + 1, h + 1, z0 + 5, JOBS["leatherworker"])


def orchard():
    log("orchard")
    for i in range(4):
        for j in range(4):
            x, z = ORCHARD[0] - 12 + i * 7, ORCHARD[1] - 12 + j * 7
            h = gh(x, z)
            if terrain.LANES[x, z]:
                continue
            tree(x, h + 1, z, kind="oak" if (i + j) % 2 else "birch", h=int(rng.integers(4, 6)))
            if (i + j) % 3 == 0:
                put(x + 2, h + 1, z, b("beehive", direction=0, honey_level=2))


def sprinkle():
    """Flowers, tall grass, berry bushes, logs, wells and benches in the open meadow."""
    log("sprinkle")
    for x in range(N):
        for z in range(N):
            if terrain.RR[x, z] > terrain.R_EDGE[x, z] - 3 or terrain.LANES[x, z]:
                continue
            h = gh(x, z)
            if P.name(get(x, h, z)) != "grass_block" or get(x, h + 1, z) != AIR:
                continue
            r = rng.random()
            if r < 0.16:
                put(x, h + 1, z, b("short_grass"))
            elif r < 0.2 and terrain.fbm_edge[x, z] > 0.6:  # flowers grow in drifts
                put(x, h + 1, z, FLOWERS[(x // 9 + z // 7) % len(FLOWERS)])
            elif r < 0.203:
                put(x, h + 1, z, b("sweet_berry_bush", growth=3))
            elif r < 0.205 and get(x, h + 2, z) == AIR:
                put(x, h + 1, z, b("rose_bush", upper_block_bit=False))
                put(x, h + 2, z, b("rose_bush", upper_block_bit=True))
            elif r < 0.2065:
                put(x, h + 1, z, b("pink_petals", growth=3, **{"minecraft:cardinal_direction": "south"}))
    # a few trees on the hill tops and in the meadows
    for _ in range(60):
        x, z = int(rng.integers(12, N - 12)), int(rng.integers(12, N - 12))
        if terrain.RR[x, z] > terrain.R_EDGE[x, z] - 10 or terrain.LANES[max(0, x - 3):x + 4, max(0, z - 3):z + 4].any():
            continue
        if any(abs(x - hh["door"][0]) < 14 and abs(z - hh["door"][1]) < 14 for hh in holes.HOLES):
            continue
        h = gh(x, z)
        if P.name(get(x, h, z)) == "grass_block" and get(x, h + 1, z) == AIR:
            tree(x, h + 1, z, kind=["oak", "birch", "cherry"][int(rng.integers(3))], h=int(rng.integers(5, 8)))
    # a well on the green
    wx, wz = C - 12, C + 30
    h = flat_patch(wx - 2, wz - 2, 5, 5)
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            if dx == 0 and dz == 0:
                for rel in range(h - 3, h + 1):
                    put(wx, rel, wz, b("water", liquid_depth=0))
            else:
                put(wx + dx, h + 1, wz + dz, b("mossy_cobblestone"))
    for (dx, dz) in ((-1, -1), (1, 1)):
        put(wx + dx, h + 2, wz + dz, b("oak_fence"))
        put(wx + dx, h + 3, wz + dz, b("oak_fence"))
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            put(wx + dx, h + 4, wz + dz, slab("spruce_slab"))
    put(wx, h + 3, wz, b("bell", attachment="hanging", direction=0, toggle_bit=False))
    put(wx + 3, h + 1, wz, JOBS["fisherman"])
