"""Mob farm generator.

Layout (rel heights above the ground you place it on, centre column = the drop shaft):
  - Spawning platform: 4 dark layers (floors at 70, 73, 76, 79), 19x19 inside, 2 blocks of air per
    layer so zombies, skeletons, creepers and spiders spawn but endermen don't. Each layer has four
    1-deep water channels running from the walls to the 3x3 drop shaft in the middle.
  - A cobweb at the bottom layer catches every mob, so they all fall exactly 22 blocks from there:
    fall damage leaves zombies, skeletons and creepers on 1 HP (spiders die). One hit kills them.
  - Kill room (floor 46): the mobs land on 9 hoppers in a 3x3 pit; you hit them through a slit at
    head height. The hoppers pass the loot into 3 chests in front of you.
  - Water elevator up (bubble column over soul sand) and a water drop back down, in a tower.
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

N, H, Y0, C = 32, 92, 4, 16
P = Palette()
G = np.zeros((N, H, N), dtype=np.uint16)
LQ = np.zeros((N, H, N), dtype=np.uint16)  # waterlogged layer (bubble columns sit in water)
B = lambda n, **s: P(n, **s)  # noqa: E731

F_LAYERS = [70, 73, 76, 79]
ROOF = 82
F0 = F_LAYERS[0]
K = F0 - 23  # hopper level: mobs land with their feet at K + 1, 22 blocks under the cobweb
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
def platform():
    # shell: walls, floors and a roof of deepslate, all dark inside
    for dx in range(-R_IN - 1, R_IN + 2):
        for dz in range(-R_IN - 1, R_IN + 2):
            x, z = C + dx, C + dz
            for rel in range(F0 - 1, ROOF + 1):
                if d(dx, dz) == R_IN + 1 or rel in (F0 - 1, ROOF) or rel in F_LAYERS:
                    put(x, rel, z, DSB if d(dx, dz) == R_IN + 1 else DT)
                else:
                    put(x, rel, z, AIR)
            put(x, ROOF + 1, z, SLAB)  # nothing spawns on the roof
    for f in F_LAYERS:
        for dx in range(-R_IN, R_IN + 1):
            for dz in range(-R_IN, R_IN + 1):
                x, z = C + dx, C + dz
                if d(dx, dz) <= 1:
                    put(x, f, z, AIR)  # the drop shaft
                    continue
                along = abs(dx) if dz == 0 else (abs(dz) if dx == 0 else None)
                if along is not None and along >= 2:
                    # 1-deep water channel: a source at the wall, flowing 7 blocks to the shaft's edge
                    depth = R_IN - along
                    put(x, f, z, B("water", liquid_depth=depth))
                    put(x, f - 1, z, DT)
    # the shaft through the bottom of the platform down to the kill pit, with the cobweb brake
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            put(C + dx, F0, C + dz, B("web"))
            put(C + dx, F0 - 1, C + dz, AIR)
            for rel in range(K + 1, F0 - 1):
                put(C + dx, rel, C + dz, AIR)
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if d(dx, dz) == 2:
                for rel in range(K, F0 - 1):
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
            if d(dx, dz) > 2:
                put(x, ROOM + 5, z, SLAB)
    # the pit: 3x3 hoppers with the shaft walls around them
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            x, z = C + dx, C + dz
            if d(dx, dz) == 2:
                for rel in range(ROOM, ROOM + 5):
                    put(x, rel, z, DSB)
            else:
                put(x, K, z, B("hopper", facing_direction=3, toggle_bit=False))  # all feed south
                put(x, ROOM, z, DSB)
                for rel in range(K + 1, ROOM + 5):
                    put(x, rel, z, AIR)
    # front of the pit: three chests take the loot, a slit above them at head height to hit through
    for dx in range(-1, 2):
        x, z = C + dx, C + 2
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
def tower():
    ex, dx_ = -5, 5  # elevator (up) and drop shaft (down) columns, both at z = 7
    zc = 7
    # the tower: from the ground up to the kill room floor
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
    # pillars under the rest of the kill room
    for (px, pz) in ((-7, -3), (7, -3)):
        for rel in range(-2, ROOM):
            put(C + px, rel, C + pz, DSB)
    # up: a bubble column over soul sand, in glass
    for x in (ex - 1, ex, ex + 1):
        for z in (zc - 1, zc, zc + 1):
            for rel in range(1, ROOM + 3):
                if (x, z) != (ex, zc):
                    put(C + x, rel, C + z, GLASS)
    put(C + ex, 0, C + zc, B("soul_sand"))
    for rel in range(1, K + 1):
        put(C + ex, rel, C + zc, B("bubble_column", drag_down=False))
        LQ[C + ex, rel + Y0, C + zc] = B("water", liquid_depth=0)
    for rel in (K, K + 1):  # step out into the kill room at the top
        put(C + ex + 1, rel, C + zc, AIR)
    put(C + ex, K + 2, C + zc, SB)
    # down: a straight drop into a pool two blocks deep
    for x in (dx_ - 1, dx_, dx_ + 1):
        for z in (zc - 1, zc, zc + 1):
            for rel in range(1, ROOM + 3):
                if (x, z) != (dx_, zc):
                    put(C + x, rel, C + z, GLASS)
    for rel in range(1, ROOM + 1):
        put(C + dx_, rel, C + zc, AIR)
    put(C + dx_, 0, C + zc, B("water", liquid_depth=0))
    put(C + dx_, -1, C + zc, B("water", liquid_depth=0))
    put(C + dx_, -2, C + zc, SB)
    for rel in (K, K + 1):
        put(C + dx_ - 1, rel, C + zc, AIR)
    # the way in: a door in the middle of the tower's south wall; the column bottoms open into the tower
    put(C, 1, C + 10, B("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=False,
                        **{"minecraft:cardinal_direction": "north"}))
    put(C, 2, C + 10, B("wooden_door", door_hinge_bit=False, open_bit=False, upper_block_bit=True,
                        **{"minecraft:cardinal_direction": "north"}))
    for (x, z) in ((ex + 1, zc), (dx_ - 1, zc)):
        put(C + x, 1, C + z, AIR)
        put(C + x, 2, C + z, AIR)
    for rel in range(3, ROOM, 6):
        put(C, rel, C + 7, LANTERN)
        put(C, rel - 1, C + 7, SB)
    # signs of life outside: lanterns on posts at the doors, a flat stone pad
    for x in range(-9, 10):
        for z in range(2, 13):
            put(C + x, 0, C + z, B("polished_andesite") if (x + z) % 2 else B("stone_bricks"))
    for (x, z) in ((-8, 12), (8, 12), (0, 12)):
        put(C + x, 1, C + z, B("dark_oak_fence"))
        put(C + x, 2, C + z, B("dark_oak_fence"))
        put(C + x, 3, C + z, LANTERN)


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
           "refresh": [[C - 5, 0 + Y0, C + 7, "minecraft:soul_sand"]]}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"))
    np.save(os.path.join(out, "grid.npy"), G)
    json.dump({"palette": [[n, s] for n, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
    json.dump({"C": C, "Y0": Y0, "K": K, "F": F_LAYERS, "ROOM": ROOM}, open(os.path.join(out, "info.json"), "w"))
    print("done: tiles", len(tiles), "hoppers at rel", K, "cobweb at", F0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
