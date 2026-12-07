"""The royal keep: great hall with throne, statues, murals and stained glass; royal chambers,
banquet hall and library above; a roof deck; two dragon towers with open roosts at the top."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, BOOKSHELF, C, CHAIN, CHISELED_SB, CHQ, DOAK_L, DOAK_P, GOLD, GOLD_CARPET, HAY, JOBS, LANTERN,
                  LANTERN_HANG, LOCKED, P, QPILLAR, QUARTZ, RED_CARPET, SMOOTH_Q, SPR_P, STONE_BRICKS, VILLAGERS, b, barrel,
                  chest, fill, get, log, log_, put, rng, slab, stairs, stone_at)
from parts import chandelier, cone_roof, flat_walk, round_tower, square_stair, stair_corners, statue

KX0, KX1 = C - 30, C + 30  # keep body
KZ0, KZ1 = C - 56, C - 18
L1, L2, ROOF = 3, 23, 35  # walk levels
DT = 9  # dragon towers: half size (19 x 19)
DT_TOP = 80
ROOST = 64
DRAGON_TOWERS = [(C - 28, C - 52), (C + 28, C - 52)]
GLASS = ["red", "blue", "yellow", "purple", "magenta", "light_blue"]


def body():
    log("keep body")
    LOCKED[KX0 - 10:KX1 + 11, KZ0 - 12:KZ1 + 8] = True
    for x in range(KX0, KX1 + 1):
        for z in range(KZ0, KZ1 + 1):
            edge = x in (KX0, KX0 + 1, KX1 - 1, KX1) or z in (KZ0, KZ0 + 1, KZ1 - 1, KZ1)
            for rel in range(-3, 3):
                put(x, rel, z, stone_at(x, rel, z, 3))
            for rel in range(3, ROOF + 1):
                if edge:
                    put(x, rel, z, stone_at(x, rel, z, 6))
                elif rel in (L2 - 2, L2 - 1, ROOF - 1, ROOF):
                    put(x, rel, z, DOAK_P if rel in (L2 - 2, ROOF - 1) else SMOOTH_Q)  # ceilings dark oak, floors quartz
                else:
                    put(x, rel, z, AIR)
            if edge and x in (KX0, KX1) or edge and z in (KZ0, KZ1):
                put(x, ROOF + 1, z, stone_at(x, ROOF + 1, z))
                if (x + z) % 2 == 0:
                    put(x, ROOF + 2, z, stone_at(x, ROOF + 2, z))
    # floors: gold-bordered checker of quartz and polished blackstone on L1, quartz on L2
    for x in range(KX0 + 2, KX1 - 1):
        for z in range(KZ0 + 2, KZ1 - 1):
            border = x in (KX0 + 2, KX1 - 2) or z in (KZ0 + 2, KZ1 - 2)
            put(x, L1 - 1, z, GOLD if border else (SMOOTH_Q if (x + z) % 2 else b("polished_blackstone")))
            # gold beams across the ceiling every 6
            if (x - C) % 6 == 0:
                put(x, L2 - 2, z, GOLD if (z % 2) else DOAK_L)
    # buttresses on the long sides, tall stained-glass windows between them
    for z in range(KZ0 + 4, KZ1 - 2, 6):
        for xo, out in ((KX0, -1), (KX1, 1)):
            for rel in range(0, 30):
                put(xo + out, rel, z, stone_at(xo + out, rel, z))
            put(xo + out, 30, z, stairs("stone_brick_stairs", "E" if out < 0 else "W"))
            # window between this buttress and the next
            wz = z + 3
            if wz < KZ1 - 2:
                colour = GLASS[(wz // 6) % len(GLASS)]
                for rel in list(range(L1 + 4, L1 + 14)) + list(range(L2 + 2, L2 + 7)):
                    for dz in (-1, 0, 1):
                        for t in (0, 1):
                            put(xo - out * t, rel, wz + dz, b(f"{colour}_stained_glass_pane"))
    # roof deck: walkable stone over the whole keep, a gable roof over the middle
    for x in range(KX0 + 2, KX1 - 1):
        for z in range(KZ0 + 2, KZ1 - 1):
            put(x, ROOF, z, STONE_BRICKS if (x + z) % 5 else CHISELED_SB)
    gx0, gx1, gz0, gz1 = C - 16, C + 16, KZ0 + 14, KZ1 - 4
    span = gx1 - gx0 + 1
    for k in range(span // 2 + 1):
        o0, o1 = k, span - 1 - k
        if o0 > o1:
            break
        for z in range(gz0, gz1 + 1):
            for o, dd in ((o0, "E"), (o1, "W")):
                put(gx0 + o, ROOF + 1 + k, z, b("deepslate_tiles") if o0 == o1 else stairs("deepslate_tile_stairs", dd))
        for o in range(o0 + 1, o1):
            for z in (gz0, gz1):
                put(gx0 + o, ROOF + 1 + k, z, stone_at(gx0 + o, ROOF + 1 + k, z))
    for z in range(gz0, gz1 + 1, 4):
        put(C, ROOF + 2 + span // 2, z, GOLD)


def entrance():
    # the doorway: a 5-wide arch, 8 tall, gold and quartz frame
    for x in range(C - 2, C + 3):
        for z in (KZ1 - 1, KZ1):
            for rel in range(L1, L1 + 8):
                put(x, rel, z, AIR)
    for rel in range(L1, L1 + 9):
        for x in (C - 3, C + 3):
            put(x, rel, KZ1, QPILLAR)
    for x in range(C - 3, C + 4):
        put(x, L1 + 8, KZ1, GOLD if x == C else CHQ)
    # grand stairs from the courtyard up to the door, flanked by dragon statues
    for k in range(3):
        for x in range(C - 6 - k, C + 7 + k):
            put(x, L1 - 1 - k, KZ1 + 1 + k, stairs("quartz_stairs", "N"))
            for rel in range(L1 - 2 - k, -1, -1):
                put(x, rel, KZ1 + 1 + k, QUARTZ)
    for x in range(C - 6, C + 7):
        put(x, L1 - 1, KZ1 + 1, SMOOTH_Q)
    # front facade: buttresses, tall windows either side of the door, red and gold banners
    for x in range(KX0 + 8, KX1 - 7, 8):
        if abs(x - C) < 6:
            continue
        for rel in range(0, 32):
            put(x, rel, KZ1 + 1, stone_at(x, rel, KZ1 + 1))
        put(x, 32, KZ1 + 1, stairs("stone_brick_stairs", "N"))
    for x in range(KX0 + 12, KX1 - 11, 8):
        if abs(x - C) < 6:
            continue
        colour = GLASS[(x // 8) % len(GLASS)]
        for rel in list(range(L1 + 3, L1 + 14)) + list(range(L2 + 2, L2 + 8)):
            for dx in (-1, 0, 1):
                put(x + dx, rel, KZ1, b(f"{colour}_stained_glass_pane"))
                put(x + dx, rel, KZ1 - 1, AIR)
        put(x, L1 + 14, KZ1, CHQ)
    for x in (C - 8, C + 8):
        for rel in range(L2 - 4, ROOF - 1):
            put(x, rel, KZ1 + 1, b("red_wool") if abs(x - C) else GOLD)
            put(x, rel, KZ1 + 2, AIR)
        put(x, ROOF - 1, KZ1 + 1, GOLD)
        put(x, L2 - 5, KZ1 + 1, b("yellow_wool"))
    # a balcony over the door in front of the rose window
    for x in range(C - 5, C + 6):
        for dz in (1, 2, 3):
            put(x, L2 - 1, KZ1 + dz, SMOOTH_Q)
            put(x, L2 - 2, KZ1 + dz, stairs("quartz_stairs", "N", upside=True) if dz == 3 else QUARTZ)
        put(x, L2, KZ1 + 3, b("quartz_slab", **{"minecraft:vertical_half": "bottom"}) if x % 2 else QPILLAR)
    for dz in (1, 2):
        for x in (C - 5, C + 5):
            put(x, L2, KZ1 + dz, QPILLAR)
    for x in range(C - 1, C + 2):
        for rel in (L2, L2 + 1):
            put(x, rel, KZ1, AIR)
            put(x, rel, KZ1 - 1, AIR)
    put(C - 5, L2 + 1, KZ1 + 3, LANTERN)
    put(C + 5, L2 + 1, KZ1 + 3, LANTERN)
    statue(C - 9, 1, KZ1 + 3, face="S", kind="dragon")
    statue(C + 9, 1, KZ1 + 3, face="S", kind="dragon")
    # a rose window over the door on the L2 level
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            r = math.hypot(dx, dy)
            if r <= 4.3:
                colour = "yellow" if r < 1.5 else ("red" if r < 3 else "blue")
                put(C + dx, L2 + 5 + dy, KZ1, b(f"{colour}_stained_glass_pane") if r < 3.8 else GOLD)
                put(C + dx, L2 + 5 + dy, KZ1 - 1, AIR if r < 3.8 else STONE_BRICKS)


def great_hall():
    log("great hall")
    # columns: two rows of quartz pillars with gold capitals and bases
    for z in range(KZ0 + 8, KZ1 - 2, 6):
        for x in (C - 9, C + 9):
            for rel in range(L1, L2 - 2):
                put(x, rel, z, QPILLAR)
            put(x, L1, z, GOLD)
            put(x, L2 - 3, z, GOLD)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                put(x + dx, L2 - 3, z + dz, stairs("quartz_stairs", {(1, 0): "W", (-1, 0): "E", (0, 1): "N", (0, -1): "S"}[(dx, dz)], upside=True))
    # the red carpet with gold edges from the door to the dais
    for z in range(KZ0 + 10, KZ1 - 1):
        for x in range(C - 2, C + 3):
            put(x, L1, z, GOLD_CARPET if abs(x - C) == 2 else RED_CARPET)
    # dais and throne at the north end
    dz0 = KZ0 + 3
    for k, rel in ((0, L1), (1, L1 + 1)):
        for x in range(C - 9 + k, C + 10 - k):
            for z in range(dz0, dz0 + 7 - k):
                put(x, rel, z, SMOOTH_Q if (x + z) % 2 else QUARTZ)
        for x in range(C - 9 + k, C + 10 - k):
            put(x, rel, dz0 + 7 - k, stairs("quartz_stairs", "N"))
    tz = dz0 + 2
    put(C, L1 + 2, tz, GOLD)
    put(C, L1 + 3, tz, stairs("quartz_stairs", "N"))  # the seat, facing south
    for rel in range(L1 + 3, L1 + 9):
        put(C, rel, tz - 1, GOLD if rel % 2 else CHQ)
    put(C - 1, L1 + 3, tz, stairs("quartz_stairs", "E", upside=True))
    put(C + 1, L1 + 3, tz, stairs("quartz_stairs", "W", upside=True))
    put(C, L1 + 9, tz - 1, b("lightning_rod", facing_direction=1, powered_bit=False))
    for s in (-1, 1):
        put(C + s * 3, L1 + 2, tz, b("gilded_blackstone"))
        put(C + s * 3, L1 + 3, tz, b("white_candle", candles=3, lit=True))
    mosaic(C, KZ0 + 2, L1 + 4)
    # statues of knights along the carpet, between the columns
    for z in range(KZ0 + 14, KZ1 - 4, 8):
        for s in (-1, 1):
            statue(C + s * 5, L1, z, face="W" if s > 0 else "E", kind="knight")
    # tapestries between the windows on both side walls
    for z in range(KZ0 + 4, KZ1 - 2, 6):
        for xin, s in ((KX0 + 2, 1), (KX1 - 2, -1)):
            colour = ["red", "blue", "purple"][(z // 6) % 3]
            for rel in range(L1 + 6, L1 + 14):
                put(xin, rel, z, b(f"{colour}_wool") if rel != L1 + 13 else GOLD)
            put(xin, L1 + 5, z, b("yellow_wool"))
    for z in range(KZ0 + 12, KZ1 - 2, 8):
        chandelier(C, z, L2 - 2, drop=5, grand=True)
        for s in (-1, 1):
            chandelier(C + s * 18, z, L2 - 2, drop=4)


def mosaic(cx, z, rel0):
    """A dragon emblem on the wall behind the throne: glazed terracotta and concrete in a gold frame."""
    art = [
        "....GGG.....GGG....",
        "...GRRRG...GRRRG...",
        "..GRRRRRGGGRRRRRG..",
        "..GRRBBRRRRRBBRRG..",
        "...GRRRRYYYRRRRG...",
        "....GRRYYKYYRRG....",
        ".....GRRYYYRRG.....",
        "......GRRRRRG......",
        ".......GRRRG.......",
        "........GRG........",
        ".........G.........",
    ]
    pal = {"G": GOLD, "R": b("red_concrete"), "B": b("black_concrete"), "Y": b("yellow_glazed_terracotta"),
           "K": b("crying_obsidian"), ".": b("purple_concrete")}
    w = len(art[0])
    for i, row in enumerate(art):
        for j, ch in enumerate(row):
            put(cx - w // 2 + j, rel0 + len(art) - i, z, pal[ch])
    for j in range(-w // 2 - 1, w // 2 + 2):
        put(cx + j, rel0, z, GOLD)
        put(cx + j, rel0 + len(art) + 1, z, GOLD)
    for i in range(len(art) + 2):
        put(cx - w // 2 - 1, rel0 + i, z, GOLD)
        put(cx + w // 2 + 1, rel0 + i, z, GOLD)


def upper_floor():
    log("upper floor")
    # corridor between the dragon towers, library behind it, bedrooms and banquet hall in front
    cz0, cz1 = KZ0 + 13, KZ0 + 15
    for x in range(KX0 + 2, KX1 - 1):
        for z in range(KZ0 + 2, KZ1 - 1):
            put(x, L2 - 1, z, SMOOTH_Q)
    for x in range(KX0 + 2, KX1 - 1):
        put(x, L2, cz0 - 1, DOAK_P if x % 4 else log_("stripped_dark_oak_log"))
        put(x, L2, cz1 + 1, DOAK_P if x % 4 else log_("stripped_dark_oak_log"))
        for rel in range(L2 + 1, ROOF - 1):
            put(x, rel, cz0 - 1, DOAK_P if x % 4 else log_("stripped_dark_oak_log"))
            put(x, rel, cz1 + 1, DOAK_P if x % 4 else log_("stripped_dark_oak_log"))
    for xw in (C - 10, C + 10):
        for z in range(cz1 + 1, KZ1 - 1):
            for rel in range(L2, ROOF - 1):
                put(xw, rel, z, DOAK_P if z % 4 else log_("stripped_dark_oak_log"))
    for x in range(KX0 + 2, KX1 - 1):
        for z in range(cz0, cz1 + 1):
            put(x, L2 - 1, z, b("polished_blackstone") if x % 2 else SMOOTH_Q)
            put(x, L2, z, RED_CARPET if z == (cz0 + cz1) // 2 else AIR)
    for (dx, dz) in ((C, cz0 - 1), (C - 18, cz1 + 1), (C, cz1 + 1), (C + 18, cz1 + 1)):
        put(dx, L2, dz, b("dark_oak_door", door_hinge_bit=False, open_bit=False, upper_block_bit=False, **{"minecraft:cardinal_direction": "south"}))
        put(dx, L2 + 1, dz, b("dark_oak_door", door_hinge_bit=False, open_bit=False, upper_block_bit=True, **{"minecraft:cardinal_direction": "south"}))
    # library (north of the corridor, between the towers): shelves, lecterns and a level-30 enchanting table
    lx0, lx1, lz0, lz1 = C - 18, C + 18, KZ0 + 2, cz0 - 2
    for x in range(lx0, lx1 + 1):
        for rel in range(L2, L2 + 5):
            put(x, rel, lz0, BOOKSHELF)
    for z in range(lz0, lz1 + 1):
        for rel in range(L2, L2 + 5):
            put(lx0, rel, z, BOOKSHELF)
            put(lx1, rel, z, BOOKSHELF)
    ex, ez = C, (lz0 + lz1) // 2 + 1
    put(ex, L2, ez, b("enchanting_table"))
    for du in range(-2, 3):
        for dw in range(-2, 3):
            if max(abs(du), abs(dw)) == 2 and (du, dw) != (0, 2):
                put(ex + du, L2, ez + dw, BOOKSHELF)
    for x in (C - 10, C + 10):
        put(x, L2, ez, JOBS["librarian"])
        put(x, L2, ez - 2, b("chiseled_bookshelf", direction=0, books_stored=0)) if False else None
    chandelier(C, ez, ROOF - 1, drop=3)
    # banquet hall: a long table of dark oak slabs with candles and chairs, a fireplace
    bx0, bx1, bz0, bz1 = C - 9, C + 9, cz1 + 2, KZ1 - 2
    for z in range(bz0 + 2, bz1 - 1):
        for x in (C - 1, C, C + 1):
            put(x, L2, z, b("dark_oak_fence") if x != C else b("dark_oak_fence"))
            put(x, L2 + 1, z, slab("dark_oak_slab", top=False) if False else b("dark_oak_planks"))
        if z % 2 == 0:
            put(C, L2 + 2, z, b("white_candle", candles=3, lit=True))
        put(C - 3, L2, z, stairs("dark_oak_stairs", "W"))
        put(C + 3, L2, z, stairs("dark_oak_stairs", "E"))
    chandelier(C, (bz0 + bz1) // 2, ROOF - 1, drop=3, grand=True)
    # two royal bedchambers
    for (rx0, rx1, s) in ((KX0 + 2, C - 11, -1), (C + 11, KX1 - 2, 1)):
        rz0, rz1 = cz1 + 2, KZ1 - 2
        for x in range(rx0, rx1 + 1):
            for z in range(rz0, rz1 + 1):
                if get(x, L2, z) == AIR:
                    put(x, L2, z, RED_CARPET if (x in (rx0, rx1) or z in (rz0, rz1)) else b("purple_carpet"))
        bx = rx1 - 1 if s < 0 else rx0 + 1
        bz = (rz0 + rz1) // 2
        for dz in (0, 1):
            head_x = rx0 if s < 0 else rx1
            put(head_x, L2, bz + dz, P("bed", direction=1 if s < 0 else 3, head_piece_bit=True, occupied_bit=False))
            put(head_x - (1 if s > 0 else -1), L2, bz + dz, P("bed", direction=1 if s < 0 else 3, head_piece_bit=False, occupied_bit=False))
        for dz in (-1, 2):
            hx = rx0 if s < 0 else rx1
            put(hx, L2, bz + dz, barrel())
            put(hx, L2 + 1, bz + dz, LANTERN)
        for z in range(rz0, rz0 + 3):
            put(bx, L2, z, chest("S"))
        put(bx, L2, rz1, b("flower_pot", update_bit=False))
        for x in range(rx0 + 2, rx1 - 1, 3):
            put(x, L2, rz0, BOOKSHELF)
        chandelier((rx0 + rx1) // 2, bz, ROOF - 1, drop=3)
        statue((rx0 + rx1) // 2, L2, rz1 - 2, face="N", kind="knight") if False else None


def dragon_tower(cx, cz, outward):
    """Square tower 19x19 rising to DT_TOP with a staircase inside and an open roost at the top:
    big arches (11 wide, 13 tall) on three sides for dragons to fly in and out."""
    x0, x1, z0, z1 = cx - DT, cx + DT, cz - DT, cz + DT
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x0 + 1, x1 - 1, x1) or z in (z0, z0 + 1, z1 - 1, z1)
            for rel in range(-3, DT_TOP + 1):
                if edge:
                    put(x, rel, z, stone_at(x, rel, z, 4))
                elif rel < L1:
                    put(x, rel, z, stone_at(x, rel, z))
                else:
                    put(x, rel, z, AIR)
            if edge and (x in (x0, x1) or z in (z0, z1)) and (x + z) % 2 == 0:
                put(x, DT_TOP + 1, z, stone_at(x, DT_TOP + 1, z))
    # the stair climbs in stages so that each keep level is reached at a corner landing next to a
    # wall that faces into the keep, where a doorway is cut
    sx = 1 if cx < C else -1  # toward the keep in x; the keep is also toward +z (south)
    corners = stair_corners(7)
    k = 0 if sx > 0 else 3
    open_door(cx, cz, corners[k], sx, L1)
    prev = L1
    for target in (L2, ROOF + 1, ROOST):
        k = square_stair(cx, cz, prev, target, half=7, mat="stone_brick_stairs", start=k)
        prev = target
        if target == ROOST:
            break
        while not (corners[k][0] * sx > 0 and corners[k][1] > 0):  # the one corner that touches the keep
            k = flat_walk(cx, cz, 7, k, target)
        open_door(cx, cz, corners[k], sx, target)
    # roost floor, arches, a hay nest and gold
    for x in range(x0 + 2, x1 - 1):
        for z in range(z0 + 2, z1 - 1):
            under_stairs = any(P.name(get(x, r, z)).endswith("stairs") for r in range(ROOST - 5, ROOST - 1))
            if get(x, ROOST - 1, z) == AIR and not under_stairs:
                put(x, ROOST - 1, z, SPR_P if (x + z) % 3 else STONE_BRICKS)
            elif under_stairs and max(abs(x - cx), abs(z - cz)) == 4 and get(x, ROOST, z) == AIR:
                pass
    for (axis, at) in (("z", z0), ("z", z1), ("x", x1 if outward > 0 else x0)):
        for t in range(-5, 6):
            top = ROOST + 12 - (1 if abs(t) == 5 else 0) - (1 if abs(t) >= 4 else 0)
            for rel in range(ROOST, top + 1):
                for th in (0, 1):
                    if axis == "z":
                        put(cx + t, rel, at + (th if at == z0 else -th), AIR)
                    else:
                        put(at + (-th if at == x1 else th), rel, cz + t, AIR)
    for x in range(cx - 3, cx + 4):
        for z in range(cz + 3, cz + 8):
            put(x, ROOST, z, HAY)
            if (x + z) % 4 == 0:
                put(x, ROOST + 1, z, b("raw_gold_block"))
    chandelier(cx, cz, DT_TOP, drop=5, grand=True)
    # pyramid roof and spire
    for k in range(0, 14):
        rr = DT + 1 - k * (DT + 1) / 14
        for x in range(x0 - 1, x1 + 2):
            for z in range(z0 - 1, z1 + 2):
                if max(abs(x - cx), abs(z - cz)) <= rr and max(abs(x - cx), abs(z - cz)) > rr - 1.5:
                    put(x, DT_TOP + 2 + k, z, b("deepslate_tiles"))
    for rel in range(DT_TOP + 16, DT_TOP + 20):
        put(cx, rel, cz, GOLD if rel < DT_TOP + 19 else b("lightning_rod", facing_direction=1, powered_bit=False))
    # doorways from the stair into the keep on each level the stair passes
    return (x0, x1, z0, z1)


def open_door(cx, cz, corner, sx, lvl):
    """Cut a 3-wide, 3-tall doorway through the tower wall beside a corner landing, into the keep."""
    cu, cw = corner
    if cu * sx > 0:  # the wall on the keep side in x
        wx = cx + sx * DT
        for t in (-1, 0, 1):
            for th in (-1, 0, 1, 2):
                for rel in range(lvl, lvl + 3):
                    put(wx - sx * th, rel, cz + cw + t, AIR)
                put(wx - sx * th, lvl - 1, cz + cw + t, STONE_BRICKS)
    else:  # the south wall
        wz = cz + DT
        for t in (-1, 0, 1):
            for th in (-1, 0, 1, 2):
                for rel in range(lvl, lvl + 3):
                    put(cx + cu + t, rel, wz - th, AIR)
                put(cx + cu + t, lvl - 1, wz - th, STONE_BRICKS)


def connect_towers():
    """Open the dragon-tower walls into the keep wherever a stair step meets a keep level."""
    for (cx, cz) in DRAGON_TOWERS:
        for target in (L1, L2, ROOF):
            done = False
            # the tower's inner faces: toward the keep's centre in x and toward the front in z
            sx = 1 if cx < C else -1
            for t in range(-6, 7):
                if done:
                    break
                for (wx, wz, ox, oz) in ((cx + sx * DT, cz + t, sx, 0), (cx + t, cz + DT, 0, 1)):
                    ix, iz = wx - ox * 2, wz - oz * 2  # the stair cell just inside the wall
                    nm = P.name(get(ix, target - 1, iz))
                    if target == L1 or nm.endswith("stairs") or nm == "stone_bricks":
                        if get(ix, target, iz) == AIR or target == L1:
                            for th in range(0, 3):
                                for rel in range(target, target + 3):
                                    put(wx - ox * (th - 1), rel, wz - oz * (th - 1), AIR)
                                put(wx - ox * (th - 1), target - 1, wz - oz * (th - 1), STONE_BRICKS)
                            done = True
                            break


def keep():
    body()
    entrance()
    great_hall()
    upper_floor()
    for (cx, cz) in DRAGON_TOWERS:
        dragon_tower(cx, cz, -1 if cx < C else 1)
    for (tx, tz) in ((KX0, KZ1), (KX1, KZ1)):
        round_tower(tx, tz, 7, 48, roof=True, ladder_side="N")
