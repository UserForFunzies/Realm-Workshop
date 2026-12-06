"""Hobbit holes: round green doors and round windows set into the hillsides, front yards with
stone walls and flowers, and warm wood-panelled rooms dug into the hill behind."""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage

import terrain
from core import (AIR, BED_DIR, BOOKSHELF, BRICKS, CAMPFIRE, C, CARD, DIRS, FLOWERS, G, GRASS, H, JOBS, LANTERN,
                  LANTERN_HANG, N, OPP, P, VILLAGERS, Y0, b, barrel, chest, fill, get, log, put, rng, slab, stairs)

HOLES = []
OAK_P, SPR_P, BIRCH_P = b("oak_planks"), b("spruce_planks"), b("birch_planks")
BEAM = b("stripped_oak_log", pillar_axis="y")
BEAM_X, BEAM_Z = b("stripped_oak_log", pillar_axis="x"), b("stripped_oak_log", pillar_axis="z")
DOOR_GREEN = b("green_terracotta")
DOOR_FRAME = b("stripped_spruce_log", pillar_axis="y")
KNOB = b("gold_block")
WALL_STONE = [b("mossy_cobblestone"), b("cobblestone"), b("stone_bricks"), b("mossy_stone_bricks")]


def side_of(face):
    fx, fz = DIRS[face]
    return (-fz, fx)  # to the right when looking out of the door


def plan(hx, hz, r, hh, face, grand=False):
    """Find the door face on the hill side facing `face`, raise a mound over the rooms and flatten a yard."""
    fx, fz = DIRS[face]
    t = 0.0
    while t < r * 1.4:
        x, z = int(round(hx + fx * t)), int(round(hz + fz * t))
        if terrain.S[x, z] < 6 + terrain.S[int(round(hx + fx * (r * 1.4))), int(round(hz + fz * (r * 1.4)))]:
            break
        t += 1
    t = max(4, t - 2)
    dx0, dz0 = int(round(hx + fx * t)), int(round(hz + fz * t))  # the door face
    outx, outz = dx0 + fx * 9, dz0 + fz * 9
    h0 = int(round(float(terrain.S[outx, outz])))
    sx, sz = side_of(face)
    depth = 26 if grand else 19
    half = 13 if grand else 11
    cover = 9 if grand else 8
    for a in range(-2, depth + 4):
        for o in range(-half - 4, half + 5):
            x, z = dx0 - fx * a + sx * o, dz0 - fz * a + sz * o
            if not (0 <= x < N and 0 <= z < N):
                continue
            edge = max(0, a - depth, abs(o) - half, 0 - a)
            want = h0 + cover - edge * 1.6
            terrain.S[x, z] = max(terrain.S[x, z], want)
    for a in range(1, 9):  # the yard: flat at h0 out to 8 in front of the door
        for o in range(-6, 7):
            x, z = dx0 + fx * a + sx * o, dz0 + fz * a + sz * o
            if 0 <= x < N and 0 <= z < N:
                terrain.S[x, z] = h0
    hole = {"door": (dx0, dz0), "face": face, "h0": h0, "grand": grand, "depth": depth, "half": half,
            "front": (dx0 + fx * 9, dz0 + fz * 9)}
    HOLES.append(hole)
    return hole


def world(hole, a, o):
    fx, fz = DIRS[hole["face"]]
    sx, sz = side_of(hole["face"])
    x0, z0 = hole["door"]
    return x0 - fx * a + sx * o, z0 - fz * a + sz * o


# ---------------------------------------------------------------- the rooms
def room_cells(hole):
    """Interior (air) cells in local coordinates (a, o, v) where v is height above the floor (1 = walk)."""
    g = hole["grand"]
    cells = {}

    def box(a0, a1, o0, o1, hgt, kind):
        for a in range(a0, a1 + 1):
            for o in range(o0, o1 + 1):
                for v in range(1, hgt + 1):
                    # an arched ceiling: the top row is trimmed at the side walls
                    if v == hgt and o in (o0, o1):
                        continue
                    cells[(a, o, v)] = kind

    hall_len = 14 if g else 10
    box(0, hall_len, -2, 2, 4, "hall")
    # side rooms sit behind a wall (o = +-3) with a doorway into the hall
    box(1, 8, 4, 10, 4, "bed")
    box(1, 8, -10, -4, 4, "kitchen")
    for o in (3, -3):
        for v in (1, 2, 3):
            cells[(4, o, v)] = "door"
            cells[(5, o, v)] = "door"
    box(hall_len + 2, hall_len + 9, -6, 6, 5, "living")
    for o in (-1, 0, 1):
        for v in (1, 2, 3):
            cells[(hall_len + 1, o, v)] = "door"
    if g:
        box(10, 15, 4, 11, 4, "study")
        box(10, 15, -11, -4, 4, "pantry")
        for o in (3, -3):
            for v in (1, 2, 3):
                cells[(12, o, v)] = "door"
    else:
        box(10, hall_len, 4, 8, 4, "pantry")
        for v in (1, 2, 3):
            cells[(10, 3, v)] = "door"
    return cells


def carve(hole, job):
    """Dig the rooms, line them with warm wood and furnish them."""
    h0 = hole["h0"]
    cells = room_cells(hole)
    mask_pts = {}
    for (a, o, v), kind in cells.items():
        x, z = world(hole, a, o)
        mask_pts[(x, h0 + v, z)] = kind
    xs = [p[0] for p in mask_pts]
    zs = [p[2] for p in mask_pts]
    x0, x1, z0, z1 = min(xs) - 2, max(xs) + 2, min(zs) - 2, max(zs) + 2
    r0, r1 = h0 - 1, h0 + 8
    m = np.zeros((x1 - x0 + 1, r1 - r0 + 1, z1 - z0 + 1), bool)
    for (x, rel, z) in mask_pts:
        m[x - x0, rel - r0, z - z0] = True
    shell = ndimage.binary_dilation(m, structure=np.ones((3, 3, 3), bool)) & ~m
    fx, fz = DIRS[hole["face"]]
    for (i, j, k) in np.argwhere(shell):
        x, rel, z = x0 + i, r0 + j, z0 + k
        below_air = j + 1 < m.shape[1] and m[i, j + 1, k]
        above_air = j - 1 >= 0 and m[i, j - 1, k]
        a_along = (x - hole["door"][0]) * -fx + (z - hole["door"][1]) * -fz
        if below_air:  # this is the floor under an interior cell
            put(x, rel, z, OAK_P if (x + z) % 2 else SPR_P)
        elif above_air:  # ceiling
            put(x, rel, z, BEAM_X if fz != 0 and a_along % 3 == 0 else (BEAM_Z if fx != 0 and a_along % 3 == 0 else BIRCH_P))
        else:  # walls: wood panelling with beams every 3 blocks
            put(x, rel, z, BEAM if a_along % 3 == 0 else (OAK_P if rel <= h0 + 1 else b("white_terracotta")))
    for (x, rel, z) in mask_pts:
        put(x, rel, z, AIR)
    front_door(hole)
    furnish(hole, cells, job)
    yard(hole)


def front_door(hole):
    """A round green double door with a gold knob, round windows either side, a lamp over the step."""
    h0 = hole["h0"]
    fx, fz = DIRS[hole["face"]]
    for o in range(-4, 5):
        for v in range(0, 7):
            x, z = world(hole, -1, o)
            d = math.hypot(o - 0.0, v - 2.6)
            if d <= 3.2:
                put(x, h0 + v, z, DOOR_FRAME if d > 2.4 else AIR)
    for o in range(-2, 3):  # the round door itself, flush with the face
        for v in range(0, 6):
            x, z = world(hole, 0, o)
            d = math.hypot(o, v - 2.6)
            if v >= 1 and d <= 2.4:
                put(x, h0 + v, z, DOOR_GREEN)
    for o, hinge in ((0, False),):
        x, z = world(hole, 0, o)
        put(x, h0 + 1, z, P("wooden_door", door_hinge_bit=hinge, open_bit=False, upper_block_bit=False,
                            **{"minecraft:cardinal_direction": CARD[OPP[hole["face"]]]}))
        put(x, h0 + 2, z, P("wooden_door", door_hinge_bit=hinge, open_bit=False, upper_block_bit=True,
                            **{"minecraft:cardinal_direction": CARD[OPP[hole["face"]]]}))
    for s in (-1, 1):  # round windows into the side rooms
        for o in range(4, 9):
            for v in range(1, 5):
                oo = o * s
                d = math.hypot(o - 6, v - 2.5)
                x, z = world(hole, 0, oo)
                if d <= 1.4:
                    put(x, h0 + v, z, b("glass_pane"))
                elif d <= 2.1:
                    put(x, h0 + v, z, DOOR_FRAME)
                xo, zo = world(hole, -1, oo)
                if d <= 2.1 and v == 1:
                    put(xo, h0 + v, zo, b("trapdoor", direction={"N": 2, "S": 3, "E": 0, "W": 1}.get(hole["face"], 0), open_bit=False, upper_block_bit=False) if False else b("spruce_slab", **{"minecraft:vertical_half": "top"}))
                if d <= 1.4 and v == 1:
                    put(xo, h0 + v + 1, zo, FLOWERS[int(rng.integers(len(FLOWERS)))]) if False else None
    lx, lz = world(hole, -2, 3)
    put(lx, h0 + 1, lz, b("oak_fence"))
    put(lx, h0 + 2, lz, b("oak_fence"))
    put(lx, h0 + 3, lz, LANTERN)


def yard(hole):
    """Flat front garden: a stepping-stone path, stone walls with flowers along the sides, a gate,
    a vegetable bed, a bench and a mailbox barrel."""
    h0 = hole["h0"]
    for a in range(-8, 0):
        for o in range(-6, 7):
            x, z = world(hole, a, o)
            if not (0 <= x < N and 0 <= z < N):
                continue
            for rel in range(h0 + 1, h0 + 12):
                if get(x, rel, z) not in (AIR,):
                    nm = P.name(get(x, rel, z))
                    if nm in ("grass_block", "dirt", "stone", "short_grass"):
                        put(x, rel, z, AIR)
            if abs(o) == 6:
                put(x, h0, z, b("dirt"))
                put(x, h0 + 1, z, WALL_STONE[(x + z) % 4])
                put(x, h0 + 2, z, b("moss_carpet") if (x + z) % 3 == 0 else FLOWERS[(x * 3 + z) % len(FLOWERS)])
            elif abs(o) <= 1:
                put(x, h0, z, b("grass_path") if (a % 2 == 0) else b("cobblestone"))
            elif a in (-6, -5, -4) and o in (3, 4, 5):
                put(x, h0, z, b("farmland", moisturized_amount=7))
                put(x, h0 + 1, z, [b("carrots", growth=7), b("potatoes", growth=7), b("beetroot", growth=7)][(x + z) % 3])
            else:
                put(x, h0, z, GRASS)
                if rng.random() < 0.1:
                    put(x, h0 + 1, z, FLOWERS[int(rng.integers(len(FLOWERS)))])
    wx, wz = world(hole, -5, 4)
    put(wx, h0, wz, b("water", liquid_depth=0))  # water for the vegetable bed
    put(*world(hole, -5, 3)[:1], h0, world(hole, -5, 3)[1], b("farmland", moisturized_amount=7)) if False else None
    gx, gz = world(hole, -8, 0)
    put(gx, h0 + 1, gz, b("fence_gate", in_wall_bit=False, open_bit=False,
                          **{"minecraft:cardinal_direction": "north" if hole["face"] in ("N", "S") else "east"}))
    for o in (-1, 1, -2, 2, -3, 3, -4, 4, -5, 5):
        x, z = world(hole, -8, o)
        put(x, h0 + 1, z, b("oak_fence"))
    bx, bz = world(hole, -3, -4)
    put(bx, h0 + 1, bz, stairs("oak_stairs", hole["face"] if False else OPP[side_name(hole, -1)]))
    put(*bench_side(hole))
    mx, mz = world(hole, -9, 2)
    put(mx, h0 + 1, mz, b("oak_fence"))
    put(mx, h0 + 2, mz, barrel(False))


def side_name(hole, s):
    sx, sz = side_of(hole["face"])
    sx, sz = sx * s, sz * s
    return {(1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[(sx, sz)]


def bench_side(hole):
    x, z = world(hole, -3, -5)
    return (x, hole["h0"] + 1, z, stairs("oak_stairs", OPP[side_name(hole, -1)]))


# ---------------------------------------------------------------- furniture
def hang(x, rel, z):
    """Hang a lantern from the ceiling above (rel, x, z), whatever the room's height."""
    r = rel
    while get(x, r + 1, z) == AIR and r < rel + 6:
        r += 1
    if get(x, r + 1, z) != AIR:
        put(x, r, z, LANTERN_HANG)


def furnish(hole, cells, job):
    h0 = hole["h0"]
    by_kind = {}
    for (a, o, v), kind in cells.items():
        if v == 1:
            by_kind.setdefault(kind, []).append((a, o))
    occupied = set()

    def wall_spots(kind):
        pts = by_kind.get(kind, [])
        s = set(pts)
        out = []
        for (a, o) in pts:
            if (a, o) in occupied:
                continue
            n_open = sum((a + da, o + do) in s or (a + da, o + do, 1) in cells for da, do in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if n_open <= 3 and not (cells.get((a, o, 1)) == "hall"):
                out.append((a, o))
        return out

    def place(kind, blk, rel=1, n=1, prefer_back=True):
        spots = wall_spots(kind)
        spots.sort(key=lambda p: (-p[0] if prefer_back else p[0], abs(p[1])))
        done = 0
        for (a, o) in spots:
            if done >= n:
                break
            if (a, o) in occupied or abs(o) <= 2 and kind != "living":
                continue
            x, z = world(hole, a, o)
            if get(x, h0 + rel, z) != AIR:
                continue
            put(x, h0 + rel, z, blk)
            occupied.add((a, o))
            done += 1
        return done

    # hall: runner carpet, lanterns from the beams, coat pegs (fences) and flower pots
    for (a, o) in by_kind.get("hall", []):
        x, z = world(hole, a, o)
        if o == 0:
            put(x, h0 + 1, z, b("green_carpet") if a % 2 else b("lime_carpet"))
            if a % 4 == 2:
                hang(x, h0 + 3, z)
    # bedroom: a bed, a chest, a bookshelf, a lantern and a rug
    beds = by_kind.get("bed", [])
    if beds:
        a_mid = max(a for a, o in beds) - 1
        o_wall = max(o for a, o in beds)
        for k, (aa, oo) in enumerate(((a_mid, o_wall), (a_mid - 3, o_wall))):
            if k == 1 and not hole["grand"] and rng.random() < 0.5:
                break
            x, z = world(hole, aa, oo)
            x2, z2 = world(hole, aa, oo - 1)
            d = side_name(hole, 1)
            put(x, h0 + 1, z, P("bed", direction=BED_DIR[d], head_piece_bit=True, occupied_bit=False))
            put(x2, h0 + 1, z2, P("bed", direction=BED_DIR[d], head_piece_bit=False, occupied_bit=False))
            occupied.update({(aa, oo), (aa, oo - 1)})
            VILLAGERS.append((x2, h0 + 1, z2))
        place("bed", chest(hole["face"]))
        place("bed", BOOKSHELF)
        place("bed", b("flower_pot", update_bit=False))
        for (a, o) in beds:
            if (a, o) not in occupied and 4 <= abs(o) <= 7 and 3 <= a <= 7:
                x, z = world(hole, a, o)
                if get(x, h0 + 1, z) == AIR:
                    put(x, h0 + 1, z, b("orange_carpet") if (a + o) % 2 else b("yellow_carpet"))
        cx, cz = world(hole, 5, 6)
        hang(cx, h0 + 3, cz)
    # kitchen: furnace, smoker, barrels, a cauldron, a crafting table, a table with a cake
    for blk in (b("furnace", **{"minecraft:cardinal_direction": CARD[hole["face"]]}), b("smoker", **{"minecraft:cardinal_direction": CARD[hole["face"]]}),
                barrel(), barrel(False), b("crafting_table"), b("cauldron", cauldron_liquid="water", fill_level=6), barrel()):
        place("kitchen", blk)
    tx, tz = world(hole, 5, -6)
    put(tx, h0 + 1, tz, b("oak_fence"))
    put(tx, h0 + 2, tz, b("cake", bite_counter=0))
    put(*world(hole, 5, -5)[:1], h0 + 1, world(hole, 5, -5)[1], stairs("oak_stairs", side_name(hole, -1)))
    kx, kz = world(hole, 5, -6)
    hang(kx, h0 + 3, kz)
    # living room: a brick fireplace, armchairs, bookshelves, a big rug, the job block
    liv = by_kind.get("living", [])
    if liv:
        a_back = max(a for a, o in liv)
        fx, fz = world(hole, a_back, 0)
        for o in (-1, 0, 1):
            x, z = world(hole, a_back, o)
            for rel in range(h0 + 1, h0 + 5):
                put(x, rel, z, BRICKS if not (o == 0 and rel == h0 + 1) else CAMPFIRE)
        bx, bz = world(hole, a_back + 1, 0)
        for rel in range(h0 + 1, h0 + 14):
            if get(bx, rel, bz) in (AIR,) and rel > h0 + 8:
                break
            put(bx, rel, bz, BRICKS)
        put(bx, h0 + 14, bz, CAMPFIRE)  # chimney smoke above the hill
        for o in (-3, 3):
            x, z = world(hole, a_back - 3, o)
            put(x, h0 + 1, z, stairs("spruce_stairs", OPP[hole["face"]]))
        for (a, o) in liv:
            if 2 <= a_back - a <= 6 and abs(o) <= 4 and (a, o) not in occupied:
                x, z = world(hole, a, o)
                if get(x, h0 + 1, z) == AIR:
                    put(x, h0 + 1, z, b("red_carpet") if abs(o) == 4 or a_back - a in (2, 6) else b("brown_carpet"))
        place("living", BOOKSHELF, n=6)
        place("living", BOOKSHELF, rel=2, n=6)
        place("living", job if job is not None else b("lectern", powered_bit=False, **{"minecraft:cardinal_direction": "south"}))
        place("living", b("flower_pot", update_bit=False), n=2)
        mx, mz = world(hole, a_back - 4, 0)
        hang(mx, h0 + 4, mz)
    # pantry: barrels, hay, composter, cheese wheels (yellow candles on barrels)
    for blk in (barrel(), barrel(), b("hay_block", pillar_axis="y", deprecated=0), b("composter", composter_fill_level=4),
                barrel(False), b("hay_block", pillar_axis="y", deprecated=0)):
        place("pantry", blk)
    place("pantry", b("yellow_candle", candles=2, lit=True), rel=2)
    # study (Bag End): desk, maps and books
    for blk in (b("cartography_table"), BOOKSHELF, BOOKSHELF, b("lectern", powered_bit=False, **{"minecraft:cardinal_direction": "south"}),
                BOOKSHELF, chest(hole["face"])):
        place("study", blk)
    place("study", b("white_candle", candles=3, lit=True), rel=2)
