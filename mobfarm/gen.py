"""Mob farm generator.

Layout (rel heights above the ground you place it on, centre column = the drop shaft):
  - Spawning platform: 4 dark layers (floor blocks at 71, 76, 81, 86), 18x18 inside, 2 blocks of air
    per layer (no endermen) and 2 solid blocks between layers. Four 2-wide water channels run from the
    walls to a 2x2 drop shaft in the middle. Each channel cell has its water one block down and an open
    trapdoor hanging against the side of the floor block next to it, so mobs walk off and drop in.
    A carpet checkerboard leaves no 2x2 space for spiders (mobs won't cross closed trapdoors in Bedrock).
  - Vines on the shaft walls under the bottom layer reset the fall, so every mob falls 21 blocks from
    there and lands on a few HP. One hit kills them.
  - Kill room (floor 46): the mobs land on 4 hoppers in a 2x2 pit; you hit them through a slit at
    head height. The hoppers pass the loot into 2 chests in front of you.
  - Sealed bubble columns up (soul sand) and down (magma), in a tower.
The roof and every outside top surface are slabs, so nothing spawns outside.

Usage: python gen.py <out dir>
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skull_mountain"))
from lib import AIR, VOID, Palette, write_mcstructure  # noqa: E402

N, H, Y0, C = 32, 100, 4, 16
P = Palette()
G = np.zeros((N, H, N), dtype=np.uint16)
LQ = np.zeros((N, H, N), dtype=np.uint16)  # waterlogged layer (bubble columns sit in water)
B = lambda n, **s: P(n, **s)  # noqa: E731

F_LAYERS = [71, 76, 81, 86]  # 4 layers, 5 apart, all inside the 24-44 block spawning shell around the AFK spot
ROOF = F_LAYERS[-1] + 3
F0 = F_LAYERS[0]
K = F0 - 24  # hopper level: mobs land with their feet at K + 1, 21 blocks under the vines (at F0 - 2)
ROOM = K - 1  # kill room floor
R_IN = 9  # platform inside half-size
SB, MSB, CSB = B("stone_bricks"), B("mossy_stone_bricks"), B("cracked_stone_bricks")
DSB, DT = B("deepslate_bricks"), B("deepslate_tiles")
SLAB = B("smooth_stone_slab", **{"minecraft:vertical_half": "bottom"})
GLASS = B("glass")
LANTERN = B("lantern", hanging=False)
LANTERN_HANG = B("lantern", hanging=True)


def put(x, rel, z, blk):
    y = rel + Y0
    if 0 <= x < N and 0 <= y < H and 0 <= z < N:
        G[x, y, z] = blk


def get(x, rel, z):
    return int(G[x, rel + Y0, z])


def box(x0, x1, r0, r1, z0, z1, blk):
    G[C + x0:C + x1 + 1, r0 + Y0:r1 + Y0 + 1, C + z0:C + z1 + 1] = blk


def wallmix(x, rel, z):
    return [SB, SB, SB, MSB, CSB][(x * 7 + rel * 3 + z * 5) % 5]


def d(dx, dz):
    return max(abs(dx), abs(dz))


# ---------------------------------------------------------------- spawning platform
# Grid offsets: the 2x2 drop shaft is at dx, dz in {-1, 0}; the floor runs from -9 to 8 (18 x 18).
LO, HI = -9, 8
TRAP = {d: B("trapdoor", direction=v, open_bit=True, upside_down_bit=False) for d, v in (("W", 0), ("E", 1), ("N", 2), ("S", 3))}
CARPET = B("gray_carpet")  # checkerboard: mobs walk over carpet (they won't cross closed trapdoors in Bedrock)


def channel(dx, dz):
    """For a channel cell: (distance from the wall end, the side the floor is on), else None.
    Channels are 2 wide on the four arms. The trapdoor in each cell hangs off the floor block beside it."""
    if dz in (-1, 0) and (dx >= 1 or dx <= -2):
        dist = (HI - dx) if dx >= 1 else (dx - LO)
        return dist, ("N" if dz == -1 else "S")
    if dx in (-1, 0) and (dz >= 1 or dz <= -2):
        dist = (HI - dz) if dz >= 1 else (dz - LO)
        return dist, ("W" if dx == -1 else "E")
    return None


def platform():
    """Each layer: floor block at f (mobs walk at f + 1), 2 blocks of air, then 2 solid blocks before the
    next layer. Channel cells have the water one block down (f - 1) and, at floor level (f), an open
    trapdoor hanging down against the side of the floor block next to it: mobs take it for floor, step
    on and drop into the water, which carries them to the shaft."""
    for dx in range(LO - 1, HI + 2):
        for dz in range(LO - 1, HI + 2):
            x, z = C + dx, C + dz
            wall = dx in (LO - 1, HI + 1) or dz in (LO - 1, HI + 1)
            for rel in range(F0 - 2, ROOF + 1):
                if wall:
                    put(x, rel, z, DSB)
                elif any(rel == f + 1 or rel == f + 2 for f in F_LAYERS):
                    put(x, rel, z, AIR)
                else:
                    put(x, rel, z, DT)
            put(x, ROOF + 1, z, SLAB)  # nothing spawns on the roof
    for f in F_LAYERS:
        for dx in range(LO, HI + 1):
            for dz in range(LO, HI + 1):
                x, z = C + dx, C + dz
                ch = channel(dx, dz)
                if ch:
                    dist, side = ch
                    put(x, f - 1, z, B("water", liquid_depth=min(7, dist)))
                    put(x, f, z, TRAP[side])
                    put(x, f - 2, z, DT)
                elif not (dx in (-1, 0) and dz in (-1, 0)) and (dx + dz) % 2 == 0:
                    put(x, f + 1, z, CARPET)  # checkerboard: no 2x2 space, so far fewer spiders
    # the shaft: open from the top layer down to the vines, then down to the pit
    for dx in (-1, 0):
        for dz in (-1, 0):
            for rel in range(F0 - 1, F_LAYERS[-1] + 3):
                put(C + dx, rel, C + dz, AIR)
            for rel in range(K + 1, F0 - 1):
                put(C + dx, rel, C + dz, AIR)
            # vines on the shaft walls: falling through them resets the fall (a cobweb did too, but held mobs ~30 s)
            bits = (2 if dx == -1 else 8) | (4 if dz == -1 else 1)
            put(C + dx, F0 - 2, C + dz, B("vine", vine_direction_bits=bits))
    for dx in range(-2, 2):
        for dz in range(-2, 2):
            if dx in (-2, 1) or dz in (-2, 1):
                for rel in range(K, F0 - 2):
                    put(C + dx, rel, C + dz, DSB if rel % 6 else SB)


# ---------------------------------------------------------------- kill room, hoppers and chests
def kill_room():
    x0, x1, z0, z1 = -7, 7, -3, 10
    for dx in range(x0, x1 + 1):
        for dz in range(z0, z1 + 1):
            x, z = C + dx, C + dz
            edge = dx in (x0, x1) or dz in (z0, z1)
            for rel in range(ROOM, ROOM + 5):
                if rel in (ROOM, ROOM + 4) or edge:
                    put(x, rel, z, wallmix(x, rel, z) if edge else (B("spruce_planks") if rel == ROOM else SB))
                else:
                    put(x, rel, z, AIR)
            if not (-2 <= dx <= 1 and -2 <= dz <= 1):
                put(x, ROOM + 5, z, SLAB)
    # the pit: 2x2 hoppers under the shaft, with walls round it
    for dx in range(-2, 2):
        for dz in range(-2, 2):
            x, z = C + dx, C + dz
            if dx in (-2, 1) or dz in (-2, 1):
                for rel in range(ROOM, ROOM + 5):
                    put(x, rel, z, DSB)
            else:
                put(x, K, z, B("hopper", facing_direction=3, toggle_bit=False))  # all feed south
                put(x, ROOM, z, DSB)
                for rel in range(K + 1, ROOM + 5):
                    put(x, rel, z, AIR)
    # front of the pit: chests take the loot, a slit above them at head height to hit through
    for dx in (-1, 0):
        x, z = C + dx, C + 1
        put(x, K, z, B("chest", **{"minecraft:cardinal_direction": "south"}))
        put(x, K + 1, z, AIR)
        put(x, K + 2, z, DSB)
    # lanterns, a bench and a crafting corner for the player
    for (dx, dz) in ((-6, 3), (6, 3), (-6, 9), (6, 9), (0, 9)):
        put(C + dx, ROOM + 1, C + dz, LANTERN)
    for (dx, dz) in ((-4, 5), (4, 5), (0, 6)):
        put(C + dx, ROOM + 3, C + dz, LANTERN_HANG)
    put(C - 6, ROOM + 1, C + 6, B("crafting_table"))
    put(C - 6, ROOM + 1, C + 5, B("anvil", **{"minecraft:cardinal_direction": "south"}))
    put(C + 6, ROOM + 1, C + 6, B("enchanting_table"))
    put(C + 6, ROOM + 1, C + 5, B("grindstone", attachment="standing", direction=0))
    put(C - 3, ROOM + 1, C + 9, B("chest", **{"minecraft:cardinal_direction": "north"}))
    put(C + 3, ROOM + 1, C + 9, B("barrel", facing_direction=1, open_bit=False))


# ---------------------------------------------------------------- elevator tower
def door(x, rel, z, face):
    for k, up in ((0, False), (1, True)):
        put(x, rel + k, z, B("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=up,
                             **{"minecraft:cardinal_direction": face}))


def column(cx, cz, base, drag_down, door_low_x, door_top_x):
    """A sealed bubble column from rel 1 to K inside glass. Doors (which hold water back) at the bottom
    and at the top lead out into the tower and the kill room."""
    for x in (cx - 1, cx, cx + 1):
        for z in (cz - 1, cz, cz + 1):
            for rel in range(1, K + 3):
                if (x, z) != (cx, cz):
                    put(C + x, rel, C + z, GLASS)
    put(C + cx, 0, C + cz, B(base))
    put(C + cx, -1, C + cz, SB)
    for rel in range(1, K + 1):
        put(C + cx, rel, C + cz, B("bubble_column", drag_down=drag_down))
        LQ[C + cx, rel + Y0, C + cz] = B("water", liquid_depth=0)
    put(C + cx, K + 1, C + cz, B("glass"))
    put(C + cx, K + 2, C + cz, SB)
    face = "west" if door_low_x > cx else "east"
    door(C + door_low_x, 1, C + cz, face)
    door(C + door_top_x, K if not drag_down else K, C + cz, face)


def tower():
    ex, dx_ = -5, 4  # up (soul sand) and down (magma) columns, both at z = 7
    zc = 7
    for x in range(-7, 8):
        for z in range(4, 11):
            edge = x in (-7, 7) or z in (4, 10)
            for rel in range(-2, ROOM):
                if edge:
                    put(C + x, rel, C + z, wallmix(C + x, rel, C + z) if (rel % 8) else DSB)
                elif rel <= 0:
                    put(C + x, rel, C + z, SB)
                else:
                    put(C + x, rel, C + z, AIR)
    for (px, pz) in ((-7, -3), (7, -3)):
        for rel in range(-2, ROOM):
            put(C + px, rel, C + pz, DSB)
    column(ex, zc, "soul_sand", False, ex + 1, ex + 1)
    column(dx_, zc, "magma", True, dx_ - 1, dx_ - 1)
    put(C, 1, C + 10, B("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=False,
                        **{"minecraft:cardinal_direction": "north"}))
    put(C, 2, C + 10, B("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=True,
                        **{"minecraft:cardinal_direction": "north"}))
    for rel in range(3, ROOM, 6):
        put(C, rel, C + 7, LANTERN)
        put(C, rel - 1, C + 7, SB)
    for x in range(-9, 10):
        for z in range(2, 13):
            put(C + x, 0, C + z, B("polished_andesite") if (x + z) % 2 else B("stone_bricks"))
    for (x, z) in ((-8, 12), (8, 12), (2, 12)):
        put(C + x, 1, C + z, B("dark_oak_fence"))
        put(C + x, 2, C + z, B("dark_oak_fence"))
        put(C + x, 3, C + z, LANTERN)
    # signs over the doors in the room: which column goes up and which goes down
    put(C + ex + 1, K + 2, C + zc, B("stone_bricks"))
    put(C + dx_ - 1, K + 2, C + zc, B("stone_bricks"))


def validate():
    path = "/projects/sandbox/.scratch/mct/node_modules/@minecraft/creator-tools/res/latest/van/preview/metadata/vanilladata_modules/mojang-blocks.json"
    if not os.path.exists(path):
        return
    dd = json.load(open(path))
    props = {p["name"]: p for p in dd["block_properties"]}
    blocks = {bk["name"]: bk for bk in dd["data_items"]}
    for name, st in P.entries:
        bk = blocks.get(name)
        assert bk is not None, name
        allowed = {p["name"] for p in bk.get("properties", [])}
        for k_, v in st.items():
            assert k_ in allowed, (name, k_)
            vals = [x.get("value") for x in props.get(k_, {}).get("values", [])]
            assert not vals or v in vals, (name, k_, v)
    print("palette OK", len(P.entries))


def main(out):
    platform()
    kill_room()
    tower()
    validate()
    sdir = os.path.join(out, "structures", "mobfarm")
    os.makedirs(sdir, exist_ok=True)
    for f in os.listdir(sdir):
        os.remove(os.path.join(sdir, f))
    tiles = []
    for ty in range(0, H, 64):
        blk = G[:, ty:ty + 64, :]
        name = f"t0_{ty // 64}_0"
        write_mcstructure(os.path.join(sdir, name + ".mcstructure"), blk, P, LQ[:, ty:ty + 64, :])
        tiles.append({"id": f"mobfarm:{name}", "dx": 0, "dy": ty, "dz": 0, "sx": N, "sy": blk.shape[1], "sz": N})
    man = {"size": [N, H, N], "center": [C, Y0, C], "tiles": tiles, "hang": [], "power": [], "villagers": [], "mobs": [],
           "start": [C, 1, C + 11],
           # blocks the placer sets again after placing, so the game updates them (soul sand starts the bubble column)
           "refresh": [[C - 5, 0 + Y0, C + 7, "minecraft:soul_sand"], [C + 4, 0 + Y0, C + 7, "minecraft:magma"]]}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"))
    np.save(os.path.join(out, "grid.npy"), G)
    json.dump({"palette": [[n, s] for n, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
    json.dump({"C": C, "Y0": Y0, "K": K, "F": F_LAYERS, "ROOM": ROOM}, open(os.path.join(out, "info.json"), "w"))
    print("done: tiles", len(tiles), "hoppers at rel", K, "vines at", F0 - 2)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
