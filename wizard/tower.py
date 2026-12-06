"""The wizard's tower: pristine black stone, gilded bands, crying-obsidian veins, purple lancet windows,
six buttress fins, a soul-fire balcony, a spire with a purple beacon beam, floating crystals, a magic
circle at its foot and seven ornate floors joined by a spiral stair along the wall."""
from __future__ import annotations

import math

import numpy as np

from core import (AIR, C, CHAIN, GOLD, LOCKED, N, P, VILLAGERS, b, chest, fill, get, log, put, rng, slab, stairs)
from parts import statue

R = 12  # tower radius
WALL = 2.6
INNER = R - WALL  # ~9.4
FLOORS = [2, 14, 26, 38, 50, 62, 74, 86]  # walk levels; the last is the observatory
TOP = 94  # top of the body
SPIRE = 46  # spire height above TOP
STEPS = 12  # steps per floor
STEP_ANG = math.radians(15)  # 12 steps = 180 degrees

PBB = b("polished_blackstone_bricks")
PB = b("polished_blackstone")
CHPB = b("chiseled_polished_blackstone")
GILD = b("gilded_blackstone")
CRY = b("crying_obsidian")
OBS = b("obsidian")
AMETHYST = b("amethyst_block")
PURPLE_GLASS = b("purple_stained_glass_pane")
SOUL_LANTERN = b("soul_lantern", hanging=False)
SOUL_LANTERN_HANG = b("soul_lantern", hanging=True)
SOUL_FIRE = b("soul_campfire", extinguished=False, **{"minecraft:cardinal_direction": "south"})
PCARPET, BCARPET = b("purple_carpet"), b("black_carpet")
CANDLE = b("purple_candle", candles=3, lit=True)
LIGHT_HIDDEN = b("light_block_13")
STAIR_CELLS = {}  # (x, z) -> list of step heights


def wall_block(x, rel, z, a):
    """The tower's skin: courses of polished blackstone bricks, gilded bands, crying-obsidian veins."""
    if rel % 12 == 0:
        return GILD
    if rel % 12 == 1:
        return CHPB
    veins = (int(round(math.degrees(a))) % 45) in (0, 1)
    if veins and (rel // 3) % 2 == 0:
        return CRY
    return PBB if (x * 7 + rel * 3 + z * 5) % 11 else b("cracked_polished_blackstone_bricks") if False else PB


def body():
    log("tower body")
    LOCKED[C - 26:C + 27, C - 26:C + 27] = True
    for dx in range(-R - 5, R + 6):
        for dz in range(-R - 5, R + 6):
            d = math.hypot(dx, dz)
            x, z = C + dx, C + dz
            a = math.atan2(dz, dx)
            # stepped plinth
            for k, rr in enumerate((R + 4.5, R + 3, R + 1.5)):
                if d <= rr:
                    put(x, k, z, PB if k < 2 else PBB)
            if d > R + 0.5:
                continue
            for rel in range(-3, TOP + 1):
                if d > INNER:
                    put(x, rel, z, wall_block(x, rel, z, a))
                elif rel < FLOORS[0]:
                    put(x, rel, z, PB)
                else:
                    put(x, rel, z, AIR)
    # floors (with ceilings of polished blackstone and amethyst trim at the wall)
    for f in FLOORS[1:]:
        for dx in range(-R, R + 1):
            for dz in range(-R, R + 1):
                d = math.hypot(dx, dz)
                if d <= INNER:
                    put(C + dx, f - 1, C + dz, PB)
                    put(C + dx, f - 2, C + dz, b("deepslate_tiles"))
    # buttress fins at six angles, tapering as they rise, tipped with end rods
    for i in range(6):
        a = math.radians(30 + 60 * i)
        for rel in range(0, TOP - 8):
            reach = R + 4.0 - 3.0 * rel / (TOP - 8)
            for t in np.arange(R - 0.5, reach + 0.01, 0.5):
                x, z = int(round(C + t * math.cos(a))), int(round(C + t * math.sin(a)))
                put(x, rel, z, PBB if rel % 12 else GILD)
        tx, tz = int(round(C + (R + 1) * math.cos(a))), int(round(C + (R + 1) * math.sin(a)))
        put(tx, TOP - 7, tz, CRY)
        put(tx, TOP - 6, tz, b("end_rod", facing_direction=1))


def windows():
    """Tall lancet windows of purple glass on every floor, glowing from hidden lights inside."""
    for f in FLOORS[:-1]:
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            for rel in range(f + 2, f + 8):
                top_narrow = rel >= f + 7
                for t in (-0.6, 0, 0.6):
                    if top_narrow and t != 0:
                        continue
                    for rr in np.arange(INNER - 0.2, R + 0.6, 0.5):
                        x = int(round(C + rr * math.cos(a) - t * math.sin(a)))
                        z = int(round(C + rr * math.sin(a) + t * math.cos(a)))
                        put(x, rel, z, PURPLE_GLASS)
            ix, iz = int(round(C + (INNER - 1.5) * math.cos(a))), int(round(C + (INNER - 1.5) * math.sin(a)))
            put(ix, f + 5, iz, LIGHT_HIDDEN)


def spiral_stair():
    """Three-wide steps along the inside of the wall, 12 per floor (half a turn each)."""
    log("spiral stair")
    total = (FLOORS[-1] - FLOORS[0])
    a0 = math.radians(120)
    for i in range(total):
        h = FLOORS[0] + i  # the step block's height; you stand on it at h + 1 ... top step lands at the floor
        amid = a0 + (i + 0.5) * STEP_ANG
        tx, tz = -math.sin(amid), math.cos(amid)
        d = ("E" if tx > 0 else "W") if abs(tx) >= abs(tz) else ("S" if tz > 0 else "N")
        for dx in range(-R, R + 1):
            for dz in range(-R, R + 1):
                r = math.hypot(dx, dz)
                if not (INNER - 3.2 <= r <= INNER):
                    continue
                aa = (math.atan2(dz, dx) - (a0 + i * STEP_ANG)) % (2 * math.pi)
                if aa >= STEP_ANG:
                    continue
                x, z = C + dx, C + dz
                put(x, h, z, stairs("polished_blackstone_brick_stairs", d))
                put(x, h - 1, z, PBB if r < INNER - 2.4 else GILD)
                for rel in range(h + 1, h + 4):
                    put(x, rel, z, AIR)
                STAIR_CELLS.setdefault((x, z), []).append(h)
    # a railing on the open side of the steps: blackstone wall posts with soul lanterns now and then
    for (x, z), hs in STAIR_CELLS.items():
        r = math.hypot(x - C, z - C)
        if r < INNER - 2.6:
            for h in hs:
                if get(x, h + 1, z) == AIR and h + 1 not in FLOORS:
                    put(x, h + 1, z, b("polished_blackstone_wall", wall_post_bit=True, wall_connection_type_east="none",
                                       wall_connection_type_west="none", wall_connection_type_north="none", wall_connection_type_south="none"))


def stair_near(x, z, f):
    """Is there a step at this cell that matters for the floor walked at f?"""
    return any(f - 5 <= h <= f + 3 for h in STAIR_CELLS.get((x, z), ()))


def free(x, rel, z):
    return get(x, rel, z) == AIR and get(x, rel + 1, z) == AIR and not stair_near(x, z, rel)


def ring_spots(f, r_lo, r_hi, step_deg=8):
    out = []
    for deg in range(0, 360, step_deg):
        a = math.radians(deg)
        for rr in np.arange(r_lo, r_hi + 0.01, 0.5):
            x, z = int(round(C + rr * math.cos(a))), int(round(C + rr * math.sin(a)))
            if free(x, f, z):
                out.append((x, z, a))
                break
    return out


def magic_circle(f, r_out=7, ring_b=CRY, fill_b=PB, spoke_b=b("purple_concrete")):
    for dx in range(-r_out, r_out + 1):
        for dz in range(-r_out, r_out + 1):
            r = math.hypot(dx, dz)
            if r > r_out + 0.3:
                continue
            x, z = C + dx, C + dz
            if stair_near(x, z, f):
                continue
            a = math.degrees(math.atan2(dz, dx)) % 72
            if abs(r - r_out) < 0.6 or abs(r - r_out * 0.55) < 0.5:
                put(x, f - 1, z, ring_b)
            elif a < 6 or a > 66:
                put(x, f - 1, z, spoke_b)
            else:
                put(x, f - 1, z, fill_b)


def chandelier_soul(f_ceil, drop=3):
    hub = f_ceil - drop
    for rel in range(hub + 1, f_ceil):
        put(C, rel, C, CHAIN)
    put(C, hub, C, GOLD)
    put(C, hub - 1, C, SOUL_LANTERN_HANG)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
        put(C + dx, hub, C + dz, GILD if abs(dx) + abs(dz) == 1 else GOLD)
        if abs(dx) + abs(dz) == 2:
            put(C + dx, hub - 1, C + dz, SOUL_LANTERN_HANG)


def floor_entrance():
    f = FLOORS[0]
    # the great door on the south: a pointed arch 4 wide, 7 tall, with iron-bar gates folded open
    for dx in range(-2, 3):
        top = f + 6 - (1 if abs(dx) == 2 else 0)
        for rel in range(f, top + 1):
            for rr in range(int(INNER) - 1, R + 2):
                put(C + dx, rel, C + rr, AIR)
    for rel in range(f, f + 8):
        put(C - 3, rel, C + R, GILD if rel % 2 else CHPB)
        put(C + 3, rel, C + R, GILD if rel % 2 else CHPB)
    for dx in range(-3, 4):
        put(C + dx, f + 7, C + R, CRY if dx == 0 else GILD)
    for s in (-1, 1):  # gargoyles either side of the door outside
        statue(C + s * 6, 3, C + R + 3, face="S", kind="dragon")
    magic_circle(f, 7)
    for (x, z, a) in ring_spots(f, INNER - 2.5, INNER - 0.5, 30):
        put(x, f, z, SOUL_LANTERN)
    chandelier_soul(FLOORS[1] - 2, drop=4)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        x, z = int(round(C + 5 * math.cos(a))), int(round(C + 5 * math.sin(a)))
        for rel in range(f, FLOORS[1] - 2):
            put(x, rel, z, b("purpur_pillar", pillar_axis="y") if rel % 4 else CRY)


def floor_library():
    f = FLOORS[1]
    for (x, z, a) in ring_spots(f, INNER - 1.2, INNER - 0.4, 6):
        for rel in range(f, f + 4):
            if get(x, rel, z) == AIR and not stair_near(x, z, f):
                put(x, rel, z, b("bookshelf") if rel < f + 3 else b("chiseled_bookshelf", books_stored=3, direction=0))
    # level-30 enchanting table: 15 bookshelves around it (one gap)
    put(C, f, C, b("enchanting_table"))
    for du in range(-2, 3):
        for dw in range(-2, 3):
            if max(abs(du), abs(dw)) == 2 and (du, dw) != (0, 2):
                put(C + du, f, C + dw, b("bookshelf"))
    for (du, dw) in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        put(C + du, f + 1, C + dw, CANDLE)
    for (x, z) in ((C - 5, C), (C + 5, C), (C, C - 5)):
        if free(x, f, z):
            put(x, f, z, b("lectern", powered_bit=False, **{"minecraft:cardinal_direction": "south"}))
    for dx in range(-6, 7):
        for dz in range(-6, 7):
            if 3 <= math.hypot(dx, dz) <= 6.5 and get(C + dx, f, C + dz) == AIR and not stair_near(C + dx, C + dz, f):
                put(C + dx, f, C + dz, PCARPET if (dx + dz) % 2 else BCARPET)
    chandelier_soul(FLOORS[2] - 2)


def floor_alchemy():
    f = FLOORS[2]
    spots = ring_spots(f, INNER - 1.5, INNER - 0.4, 12)
    items = [b("brewing_stand", brewing_stand_slot_a_bit=True, brewing_stand_slot_b_bit=True, brewing_stand_slot_c_bit=False),
             b("cauldron", cauldron_liquid="water", fill_level=6), b("barrel", facing_direction=1, open_bit=False),
             b("decorated_pot", direction=0), chest("S"), b("brewing_stand", brewing_stand_slot_a_bit=False,
                                                              brewing_stand_slot_b_bit=True, brewing_stand_slot_c_bit=True),
             AMETHYST, b("cauldron", cauldron_liquid="lava", fill_level=6), b("crafting_table"), b("decorated_pot", direction=1)]
    for i, (x, z, a) in enumerate(spots):
        put(x, f, z, items[i % len(items)])
        if items[i % len(items)] == AMETHYST:
            put(x, f + 1, z, b("amethyst_cluster", **{"minecraft:block_face": "up"}))
    # a central work table of blackstone slabs with a cauldron over soul fire
    for dx in range(-2, 3):
        for dz in range(-1, 2):
            put(C + dx, f, C + dz, slab("polished_blackstone_slab", top=True))
    put(C, f, C, SOUL_FIRE)
    put(C, f + 1, C, b("cauldron", cauldron_liquid="water", fill_level=6))
    put(C - 2, f + 1, C, b("brewing_stand", brewing_stand_slot_a_bit=True, brewing_stand_slot_b_bit=False, brewing_stand_slot_c_bit=False))
    put(C + 2, f + 1, C, CANDLE)
    chandelier_soul(FLOORS[3] - 2)


def floor_summoning():
    f = FLOORS[3]
    magic_circle(f, 8, ring_b=CRY, fill_b=b("soul_sand"), spoke_b=b("sculk"))
    for i in range(5):  # soul fire at the five points, on soul sand
        a = math.radians(90 + 72 * i)
        x, z = int(round(C + 6 * math.cos(a))), int(round(C + 6 * math.sin(a)))
        put(x, f - 1, z, b("soul_sand"))
        put(x, f, z, b("soul_fire", age=0))
    # the altar: crying obsidian with a charged respawn anchor and a wither skull, candles
    fill(C - 1, C + 1, f, f, C - 1, C + 1, CRY)
    put(C, f + 1, C, b("respawn_anchor", respawn_anchor_charge=4))
    put(C, f + 2, C, b("wither_skeleton_skull", facing_direction=1))
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        put(C + dx, f + 1, C + dz, b("black_candle", candles=3, lit=True))
    # chains hanging from the ceiling, iron-bar cages against the wall
    for i in range(8):
        a = math.radians(22.5 + 45 * i)
        x, z = int(round(C + 4 * math.cos(a))), int(round(C + 4 * math.sin(a)))
        for rel in range(f + 5, FLOORS[4] - 2):
            put(x, rel, z, CHAIN)
        put(x, f + 4, z, SOUL_LANTERN_HANG)
    for (x, z, a) in ring_spots(f, INNER - 1.5, INNER - 0.4, 40)[:4]:
        for rel in range(f, f + 3):
            put(x, rel, z, b("iron_bars"))
        put(x, f + 3, z, PB)
        put(x, f, z, b("skeleton_skull", facing_direction=1))


def floor_treasury():
    f = FLOORS[4]
    for (x, z, a) in ring_spots(f, INNER - 1.4, INNER - 0.4, 10):
        put(x, f, z, chest("S") if rng.random() < 0.5 else b("barrel", facing_direction=1, open_bit=False))
        put(x, f + 1, z, GOLD if rng.random() < 0.3 else AIR)
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            hh = 3 - int(math.hypot(dx, dz) + 0.5)
            for rel in range(f, f + max(0, hh)):
                put(C + dx, rel, C + dz, GOLD if (dx + dz) % 2 else b("raw_gold_block"))
    put(C, f + 3, C, b("ender_chest", **{"minecraft:cardinal_direction": "south"}))
    for (dx, dz) in ((-5, 0), (5, 0)):
        put(C + dx, f, C + dz, b("lodestone"))
        put(C + dx, f + 1, C + dz, AMETHYST)
        put(C + dx, f + 2, C + dz, b("amethyst_cluster", **{"minecraft:block_face": "up"}))
    chandelier_soul(FLOORS[5] - 2)


def floor_bedchamber():
    f = FLOORS[5]
    # a bed against the north wall, nightstands with soul lanterns, a wardrobe, a desk
    bx, bz = C, C - int(INNER) + 1
    for (cx_, cz_) in ((C, C - 6), (C - 6, C), (C + 6, C), (C, C + 5), (C - 4, C - 4), (C + 3, C - 4)):
        cells = [(cx_ + dx, cz_ + dz) for dx in (-1, 0, 1, 2) for dz in (0, 1)]
        if all(free(x, f, z) for x, z in cells):
            bx, bz = cx_, cz_
            break
    for dx in (0, 1):
        put(bx + dx, f, bz, P("bed", direction=2, head_piece_bit=True, occupied_bit=False))
        put(bx + dx, f, bz + 1, P("bed", direction=2, head_piece_bit=False, occupied_bit=False))
    for dx in (-1, 2):
        put(bx + dx, f, bz, b("barrel", facing_direction=1, open_bit=False))
        put(bx + dx, f + 1, bz, SOUL_LANTERN)
    for (x, z, a) in ring_spots(f, INNER - 1.4, INNER - 0.4, 14)[:6]:
        put(x, f, z, chest("S") if a > 0 else b("bookshelf"))
    put(C + 4, f, C + 3, b("lectern", powered_bit=False, **{"minecraft:cardinal_direction": "west"}))
    put(C + 4, f, C + 4, CANDLE)
    put(C - 4, f, C + 3, b("skeleton_skull", facing_direction=1))
    for dx in range(-7, 8):
        for dz in range(-7, 8):
            if math.hypot(dx, dz) <= 7 and get(C + dx, f, C + dz) == AIR and not stair_near(C + dx, C + dz, f):
                put(C + dx, f, C + dz, PCARPET if math.hypot(dx, dz) < 5 else BCARPET)
    chandelier_soul(FLOORS[6] - 2)


def floor_scrying():
    """A geode of amethyst around a crystal ball of tinted glass and a sea of candles."""
    f = FLOORS[6]
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            for dy in range(0, 6):
                r = math.sqrt(dx * dx + dz * dz + (dy - 2.5) ** 2)
                if 2.6 < r <= 3.4:
                    put(C + dx, f + dy, C + dz, AMETHYST if (dx + dz + dy) % 3 else b("budding_amethyst"))
    put(C, f + 2, C, b("tinted_glass"))
    put(C, f + 1, C, b("respawn_anchor", respawn_anchor_charge=4))
    for (dx, dz) in ((0, 3), (0, -3), (3, 0), (-3, 0)):
        for dy in (1, 2, 3):
            put(C + dx, f + dy, C + dz, AIR)  # windows into the geode
    for (x, z, a) in ring_spots(f, 4.5, INNER - 0.5, 9):
        put(x, f, z, CANDLE if rng.random() < 0.6 else b("amethyst_cluster", **{"minecraft:block_face": "up"}))
    chandelier_soul(FLOORS[7] - 2)


def observatory():
    """The top floor opens onto a balcony ring with soul-fire braziers and a railing."""
    f = FLOORS[7]
    for dx in range(-R - 5, R + 6):
        for dz in range(-R - 5, R + 6):
            d = math.hypot(dx, dz)
            x, z = C + dx, C + dz
            if R - 0.5 < d <= R + 4.5:
                put(x, f - 1, z, PBB if d < R + 4 else GILD)
                put(x, f - 2, z, stairs("polished_blackstone_brick_stairs", "N", upside=True) if d > R + 3.5 else PB)
                if d > R + 3.6:
                    put(x, f, z, b("polished_blackstone_wall", wall_post_bit=True, wall_connection_type_east="none",
                                   wall_connection_type_west="none", wall_connection_type_north="none", wall_connection_type_south="none"))
    for i in range(8):  # arched openings out to the balcony
        a = math.radians(45 * i)
        for rel in range(f, f + 5):
            for t in (-1, 0, 1):
                for rr in np.arange(INNER - 0.3, R + 0.6, 0.5):
                    x = int(round(C + rr * math.cos(a) - t * math.sin(a)))
                    z = int(round(C + rr * math.sin(a) + t * math.cos(a)))
                    put(x, rel, z, AIR)
        bx, bz = int(round(C + (R + 3) * math.cos(a + math.radians(22.5)))), int(round(C + (R + 3) * math.sin(a + math.radians(22.5))))
        put(bx, f, bz, PB)
        put(bx, f + 1, bz, SOUL_FIRE)
    # a telescope (lightning rod on a lodestone) and a star map floor
    magic_circle(f, 6, ring_b=GOLD, fill_b=b("black_concrete"), spoke_b=b("purple_concrete"))
    put(C + 3, f, C - 3, b("lodestone"))
    put(C + 3, f + 1, C - 3, b("lightning_rod", facing_direction=2, powered_bit=False))
    chandelier_soul(TOP - 1, drop=3)


def spire():
    """Cone of deepslate tiles with ribs and purple windows; a beacon at the tip shines purple."""
    log("spire")
    for k in range(SPIRE):
        rr = (R + 0.5) * (1 - k / SPIRE) ** 1.15
        rel = TOP + 1 + k
        for dx in range(-R - 1, R + 2):
            for dz in range(-R - 1, R + 2):
                d = math.hypot(dx, dz)
                if rr - 1.6 < d <= rr:
                    a = math.degrees(math.atan2(dz, dx)) % 60
                    blk = PBB if a < 5 or a > 55 else b("deepslate_tiles")
                    if 25 < a < 35 and k % 6 in (2, 3, 4) and k < SPIRE - 10:
                        blk = b("purple_stained_glass")
                    put(C + dx, rel, C + dz, blk)
                elif d <= rr - 1.6 and k == 0:
                    put(C + dx, rel, C + dz, PB)
    tip = TOP + SPIRE - 6
    fill(C - 1, C + 1, tip - 1, tip - 1, C - 1, C + 1, b("iron_block"))
    put(C, tip, C, b("beacon"))
    for rel in range(tip + 1, tip + 4):
        put(C, rel, C, b("purple_stained_glass"))
    for rel in range(tip + 4, TOP + SPIRE + 8):
        put(C, rel, C, AIR)
    for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        put(C + dx, tip + 1, C + dz, b("end_rod", facing_direction=1))
        put(C + dx * 2, tip, C + dz * 2, CRY)


def floating_crystals():
    """Shards of amethyst and crying obsidian hanging in the air around the spire."""
    for i in range(8):
        a = math.radians(i * 45 + 10)
        r = 24 + (i % 2) * 4
        cx, cz = int(round(C + r * math.cos(a))), int(round(C + r * math.sin(a)))
        cy = TOP + 6 + (i * 7) % 22
        for dy in range(-4, 5):
            w = 2 - abs(dy) // 2
            for dx in range(-w, w + 1):
                for dz in range(-w, w + 1):
                    if abs(dx) + abs(dz) <= w:
                        put(cx + dx, cy + dy, cz + dz, AMETHYST if (dx + dz + dy) % 3 else CRY)
        put(cx, cy + 5, cz, b("end_rod", facing_direction=1))
        put(cx, cy - 5, cz, b("end_rod", facing_direction=0))
        put(cx, cy, cz, b("respawn_anchor", respawn_anchor_charge=4))


def magic_ring_ground():
    """A rune circle at the tower's foot with obsidian spikes and soul fire."""
    for dx in range(-30, 31):
        for dz in range(-30, 31):
            r = math.hypot(dx, dz)
            x, z = C + dx, C + dz
            if 19 <= r <= 21 or 26 <= r <= 27:
                put(x, 0, z, CRY if (dx + dz) % 5 == 0 else PB)
            elif 21 < r < 26:
                a = math.degrees(math.atan2(dz, dx)) % 30
                put(x, 0, z, b("purple_concrete") if a < 3 else (b("sculk") if rng.random() < 0.4 else b("soul_soil")))
    for i in range(6):
        a = math.radians(i * 60)
        sx, sz = int(round(C + 23.5 * math.cos(a))), int(round(C + 23.5 * math.sin(a)))
        h = int(rng.integers(9, 15))
        for rel in range(1, h + 1):
            w = 1.6 * (1 - rel / (h + 1))
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    if math.hypot(dx, dz) <= w + 0.3:
                        put(sx + dx, rel, sz + dz, OBS if rel < h - 2 else CRY)
        put(sx, h + 1, sz, b("soul_campfire", extinguished=False, **{"minecraft:cardinal_direction": "south"}))


def tower():
    body()
    windows()
    spiral_stair()
    floor_entrance()
    floor_library()
    floor_alchemy()
    floor_summoning()
    floor_treasury()
    floor_bedchamber()
    floor_scrying()
    observatory()
    spire()
    floating_crystals()
    magic_ring_ground()
