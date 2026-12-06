"""Wizard's Tower: shared grid, palette and drawing helpers (same helpers as the castle, smaller grid).

Grid G[x, y, z]: N x H x N. Grid y = Y0 + rel, rel 0 = the ground surface you stand on.
The gate faces +z (south). Distances use the square metric d = max(|x - C|, |z - C|).
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skull_mountain"))
from lib import AIR, VOID, Palette, fbm  # noqa: E402

T0 = time.time()
N = 224
H = 172
Y0 = 14
C = N // 2
P = Palette()
rng = np.random.default_rng(20261208)
G = np.zeros((N, H, N), dtype=np.uint16)

xs = np.arange(N)
X, Z = np.meshgrid(xs, xs, indexing="ij")
DX, DZ = X - C, Z - C
D = np.maximum(np.abs(DX), np.abs(DZ))  # square distance from the centre
RND = np.random.default_rng(7).random((N, H, N), dtype=np.float32)  # per-block randomness for material mixes


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# ---------------------------------------------------------------- blocks
def b(name, **st):
    return P(name, **st)


DIRS = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}
OPP = {"E": "W", "W": "E", "N": "S", "S": "N"}
STAIR_DIR = {"E": 0, "W": 1, "S": 2, "N": 3}  # weirdo_direction: the side you climb toward
CARD = {"N": "north", "S": "south", "E": "east", "W": "west"}
BED_DIR = {"S": 0, "W": 1, "N": 2, "E": 3}


def stairs(kind, d, upside=False):
    return P(kind, weirdo_direction=STAIR_DIR[d], upside_down_bit=upside, **{"minecraft:corner": "none"})


def slab(kind, top=False):
    return P(kind, **{"minecraft:vertical_half": "top" if top else "bottom"})


def log_(kind, axis="y"):
    return P(kind, pillar_axis=axis)


def door(kind, face, upper):
    # face: the side of the house the door is on (it opens outward toward that side)
    return P(kind, door_hinge_bit=False, open_bit=False, upper_block_bit=upper, **{"minecraft:cardinal_direction": CARD[OPP[face]]})


def wall_post(kind):
    return P(kind, wall_post_bit=True, wall_connection_type_east="none", wall_connection_type_west="none",
             wall_connection_type_north="none", wall_connection_type_south="none")


STONE_BRICKS, MOSSY_SB, CRACKED_SB = b("stone_bricks"), b("mossy_stone_bricks"), b("cracked_stone_bricks")
CHISELED_SB = b("chiseled_stone_bricks")
COBBLE, MOSSY_COBBLE = b("cobblestone"), b("mossy_cobblestone")
ANDESITE, P_ANDESITE = b("andesite"), b("polished_andesite")
STONE, SMOOTH_STONE = b("stone"), b("smooth_stone")
DEEP_BRICKS, DEEP_TILES = b("deepslate_bricks"), b("deepslate_tiles")
GRASS, DIRT, COARSE, PATH, GRAVEL = b("grass_block"), b("dirt"), b("coarse_dirt"), b("grass_path"), b("gravel")
WATER = b("water", liquid_depth=0)
OAK_P, SPR_P, DOAK_P, BIRCH_P = b("oak_planks"), b("spruce_planks"), b("dark_oak_planks"), b("birch_planks")
OAK_L, SPR_L, DOAK_L = log_("oak_log"), log_("spruce_log"), log_("dark_oak_log")
PLASTER = b("white_terracotta")
PLASTER2 = b("calcite")
BRICKS = b("brick_block")
GLASS_PANE = b("glass_pane")
LANTERN, LANTERN_HANG = b("lantern", hanging=False), b("lantern", hanging=True)
SOUL_LANTERN = b("soul_lantern", hanging=False)
CHAIN = b("iron_chain", pillar_axis="y")
GOLD, QUARTZ, QPILLAR = b("gold_block"), b("quartz_block", pillar_axis="y"), b("quartz_pillar", pillar_axis="y")
CHQ = b("chiseled_quartz_block", pillar_axis="y")
SMOOTH_Q = b("smooth_quartz")
RED_CARPET, GOLD_CARPET = b("red_carpet"), b("yellow_carpet")
BOOKSHELF = b("bookshelf")
HAY = b("hay_block", pillar_axis="y", deprecated=0)
IRON_BARS = b("iron_bars")
LIGHT = b("light_block_14")
FARMLAND = b("farmland", moisturized_amount=7)
FLOWERS = [b(f) for f in ("poppy", "cornflower", "dandelion", "allium", "azure_bluet", "oxeye_daisy", "lily_of_the_valley",
                          "red_tulip", "pink_tulip", "orange_tulip")]
SHORT_GRASS = b("short_grass")
OAK_LEAVES = b("oak_leaves", persistent_bit=True, update_bit=False)
CHERRY_LEAVES = b("cherry_leaves", persistent_bit=True, update_bit=False)
AZALEA_LEAVES = b("azalea_leaves", persistent_bit=True, update_bit=False)
AZALEA_FLOWER = b("azalea_leaves_flowered", persistent_bit=True, update_bit=False)
CAMPFIRE = b("campfire", extinguished=False, **{"minecraft:cardinal_direction": "south"})


def chest(face):
    return P("chest", **{"minecraft:cardinal_direction": CARD[face]})


def barrel(up=True):
    return P("barrel", facing_direction=1 if up else 2, open_bit=False)


JOBS = {  # profession -> job block
    "armorer": b("blast_furnace", **{"minecraft:cardinal_direction": "south"}),
    "butcher": b("smoker", **{"minecraft:cardinal_direction": "south"}),
    "cartographer": b("cartography_table"),
    "cleric": b("brewing_stand", brewing_stand_slot_a_bit=False, brewing_stand_slot_b_bit=False, brewing_stand_slot_c_bit=False),
    "farmer": b("composter", composter_fill_level=0),
    "fisherman": barrel(),
    "fletcher": b("fletching_table"),
    "leatherworker": b("cauldron", cauldron_liquid="water", fill_level=0),
    "librarian": b("lectern", powered_bit=False, **{"minecraft:cardinal_direction": "south"}),
    "mason": b("stonecutter_block", **{"minecraft:cardinal_direction": "south"}),
    "shepherd": b("loom", direction=0),
    "toolsmith": b("smithing_table"),
    "weaponsmith": b("grindstone", attachment="standing", direction=0),
}

# ---------------------------------------------------------------- drawing
VILLAGERS: list[tuple[int, int, int]] = []  # bed spots (grid x, rel, z)
MOBS: list[tuple[int, int, int, str]] = []  # animals and golems to spawn
LOCKED = np.zeros((N, N), bool)  # columns already used by a building/feature


def inb(x, z):
    return 0 <= x < N and 0 <= z < N


def put(x, rel, z, blk):
    y = rel + Y0
    if 0 <= x < N and 0 <= y < H and 0 <= z < N:
        G[x, y, z] = blk


def get(x, rel, z):
    y = rel + Y0
    if 0 <= x < N and 0 <= y < H and 0 <= z < N:
        return int(G[x, y, z])
    return VOID


def fill(x0, x1, r0, r1, z0, z1, blk):
    """Inclusive box fill (clipped)."""
    x0, x1 = max(0, min(x0, x1)), min(N - 1, max(x0, x1))
    z0, z1 = max(0, min(z0, z1)), min(N - 1, max(z0, z1))
    y0, y1 = max(0, min(r0, r1) + Y0), min(H - 1, max(r0, r1) + Y0)
    if x0 > x1 or z0 > z1 or y0 > y1:
        return
    G[x0:x1 + 1, y0:y1 + 1, z0:z1 + 1] = blk


def mix(choices, x, rel, z):
    """Pick from [(block, weight)] using the fixed per-block randomness."""
    r = float(RND[x % N, (rel + Y0) % H, z % N])
    acc = 0.0
    for blk, w in choices:
        acc += w
        if r < acc:
            return blk
    return choices[-1][0]


WALL_MIX = [(STONE_BRICKS, 0.58), (MOSSY_SB, 0.12), (CRACKED_SB, 0.12), (P_ANDESITE, 0.08), (ANDESITE, 0.05), (COBBLE, 0.05)]
BASE_MIX = [(COBBLE, 0.35), (MOSSY_COBBLE, 0.2), (STONE_BRICKS, 0.25), (ANDESITE, 0.2)]
ROAD_MIX = [(COBBLE, 0.3), (STONE_BRICKS, 0.2), (ANDESITE, 0.15), (GRAVEL, 0.15), (P_ANDESITE, 0.1), (MOSSY_COBBLE, 0.1)]
AVENUE_MIX = [(STONE_BRICKS, 0.45), (P_ANDESITE, 0.25), (SMOOTH_STONE, 0.15), (CRACKED_SB, 0.15)]
ALLEY_MIX = [(GRAVEL, 0.35), (PATH, 0.3), (COARSE, 0.2), (COBBLE, 0.15)]


def stone_at(x, rel, z, base_h=3):
    return mix(BASE_MIX if rel <= base_h else WALL_MIX, x, rel, z)
