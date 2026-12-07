"""Preview renders of the generated grid (no game needed).

Usage: python render.py <gen out dir> <image dir>
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

out, img = sys.argv[1], sys.argv[2]
os.makedirs(img, exist_ok=True)
G = np.load(os.path.join(out, "grid.npy"))
pal = json.load(open(os.path.join(out, "palette.json")))["palette"]
info = json.load(open(os.path.join(out, "info.json")))
N, H, _ = G.shape
Y0, C = info["Y0"], info["C"]

COL = {
    "air": (0, 0, 0), "structure_void": (0, 0, 0), **{f"light_block_{k}": (0, 0, 0) for k in range(16)},
    "smooth_quartz": (236, 230, 223), "diorite": (190, 189, 190), "polished_deepslate": (72, 72, 74), "azalea_leaves": (90, 125, 40),
    "azalea_leaves_flowered": (120, 120, 80), "oak_log": (110, 85, 50),
    "stone": (125, 125, 125), "andesite": (136, 136, 137), "tuff": (108, 109, 102), "cobblestone": (122, 122, 122),
    "mossy_cobblestone": (100, 120, 90), "gravel": (131, 127, 126), "dirt": (134, 96, 67), "coarse_dirt": (119, 85, 59),
    "grass_block": (95, 148, 60), "podzol": (91, 63, 24), "moss_block": (89, 110, 45), "snow": (245, 250, 250),
    "packed_ice": (141, 180, 250), "cobbled_deepslate": (77, 77, 80), "deepslate": (80, 80, 82), "basalt": (80, 81, 86),
    "blackstone": (42, 36, 41), "calcite": (223, 224, 220), "bone_block": (229, 225, 207),
    "polished_blackstone": (53, 48, 56), "polished_blackstone_bricks": (48, 42, 49), "chiseled_polished_blackstone": (54, 49, 57),
    "gilded_blackstone": (95, 70, 40), "gold_block": (246, 208, 61), "raw_gold_block": (221, 169, 46),
    "spruce_planks": (114, 84, 48), "dark_oak_planks": (66, 43, 20), "spruce_fence": (114, 84, 48), "dark_oak_fence": (66, 43, 20),
    "red_carpet": (160, 39, 34), "black_carpet": (20, 21, 25), "bookshelf": (117, 94, 59), "redstone_block": (175, 24, 5),
    "stone_bricks": (122, 121, 122), "web": (220, 220, 220), "short_grass": (80, 140, 50), "fern": (70, 125, 45),
    "deadbush": (107, 79, 40), "grass_path": (148, 122, 65), "moss_carpet": (89, 110, 45), "enchanting_table": (130, 40, 50),
    "quartz_pillar": (235, 230, 222), "chiseled_quartz_block": (231, 226, 218), "spruce_log": (58, 37, 16),
    "dark_oak_log": (60, 46, 26), "spruce_leaves": (40, 90, 40), "hay_block": (166, 136, 38), "lantern": (255, 200, 90),
    "soul_lantern": (90, 220, 230), "iron_chain": (60, 64, 70), "snow_layer": (245, 250, 250), "large_fern": (70, 125, 45),
    "campfire": (230, 120, 30), "stone_button": (125, 125, 125), "polished_blackstone_button": (53, 48, 56),
    "rail": (150, 130, 100), "golden_rail": (200, 160, 60), "polished_blackstone_brick_stairs": (48, 42, 49),
    "chest": (160, 110, 40), "barrel": (110, 80, 45),
    "cracked_stone_bricks": (118, 117, 118), "crying_obsidian": (40, 10, 70), "dripstone_block": (134, 107, 92),
    "glowstone": (250, 220, 140), "iron_bars": (110, 110, 110), "mossy_stone_bricks": (115, 121, 105),
    "ochre_froglight": (250, 235, 170), "shroomlight": (240, 150, 70), "smooth_basalt": (60, 60, 64),
}
names = [p[0].replace("minecraft:", "") for p in pal]
missing = []
if missing:
    print("no colour for", missing)
COL.update({"polished_diorite": (192, 193, 194), "polished_andesite": (132, 134, 133), "diorite_wall": (190, 189, 190),
            "bone_block": (229, 225, 207), "stripped_spruce_log": (115, 89, 52), "white_wool": (233, 236, 236),
            "skeleton_skull": (200, 200, 200), "raw_iron_block": (166, 136, 107), "coal_block": (16, 16, 16), "crafting_table": (130, 95, 60),
            "anvil": (70, 70, 70), "bed": (170, 30, 30), "furnace": (110, 110, 110), "blast_furnace": (90, 90, 95), "smoker": (100, 80, 60), "smithing_table": (60, 50, 50),
            "stonecutter_block": (130, 130, 130), "loom": (170, 140, 100), "cartography_table": (110, 90, 70), "fletching_table": (190, 170, 120),
            "brewing_stand": (120, 110, 90), "cauldron": (60, 60, 60), "lectern": (160, 120, 70), "composter": (110, 80, 40), "ender_chest": (20, 60, 60),
            "white_candle": (240, 240, 230), "dark_oak_slab": (66, 43, 20), "black_carpet": (25, 25, 30), "wheat": (220, 190, 80), "carrots": (240, 130, 30),
            "potatoes": (200, 170, 80), "beetroot": (170, 40, 50), "farmland": (100, 70, 40), "water": (50, 90, 200), "bell": (240, 200, 60),
            "beehive": (200, 160, 70), "sweet_berry_bush": (60, 90, 40), "spruce_fence_gate": (114, 84, 48), "oak_planks": (162, 130, 78), "glass_pane": (190, 220, 230), "wooden_door": (140, 105, 60),
            "poppy": (200, 30, 30), "cornflower": (70, 100, 220), "dandelion": (240, 220, 40), "allium": (180, 100, 220), "azure_bluet": (230, 230, 240),
            "oxeye_daisy": (240, 240, 230), "lily_of_the_valley": (240, 240, 240), "red_tulip": (220, 40, 40), "pink_tulip": (240, 160, 200), "flower_pot": (120, 60, 40), "grindstone": (140, 140, 140), "spruce_trapdoor": (103, 79, 47), "polished_blackstone_button": (53, 48, 56)})


def colour(n):
    if n in COL:
        return COL[n]
    for suf in ("_stairs", "_slab", "_wall"):
        if n.endswith(suf) and n[: -len(suf)] in COL:
            return COL[n[: -len(suf)]]
        if n.endswith(suf) and n[: -len(suf)] + "_planks" in COL:
            return COL[n[: -len(suf)] + "_planks"]
    for key, col in (("green_terracotta", (76, 95, 40)), ("white_terracotta", (210, 178, 161)), ("grass_path", (148, 122, 65)),
                     ("farmland", (100, 70, 40)), ("pumpkin", (220, 130, 30)), ("melon", (120, 160, 40)), ("cake", (240, 230, 220)),
                     ("yellow_wool", (240, 200, 40)), ("lime", (120, 200, 40)), ("light_blue", (100, 170, 220)), ("pink", (240, 150, 180)),
                     ("orange", (230, 120, 30)), ("green_carpet", (80, 110, 40)), ("brown_carpet", (110, 75, 45)), ("reeds", (120, 170, 80)),
                     ("sand", (220, 210, 160)), ("clay", (160, 165, 175)), ("waterlily", (40, 110, 40)), ("rose_bush", (180, 40, 40)),
                     ("purple_stained", (130, 50, 190)), ("crying_obsidian", (70, 20, 120)), ("obsidian", (20, 15, 30)),
                     ("amethyst", (150, 100, 200)), ("mud", (60, 55, 50)), ("soul_soil", (75, 58, 45)), ("soul_sand", (85, 65, 50)),
                     ("sculk", (15, 35, 45)), ("wither_rose", (30, 30, 20)), ("purpur", (170, 120, 170)), ("respawn", (60, 30, 90)),
                     ("beacon", (120, 230, 230)), ("soul_campfire", (80, 220, 230)), ("soul_fire", (80, 220, 230)), ("end_rod", (240, 240, 230)),
                     ("gilded", (120, 90, 40)), ("polished_blackstone", (45, 40, 48)), ("tinted", (40, 30, 50)), ("lodestone", (120, 120, 125)),
                     ("deepslate_tile", (55, 55, 60)), ("deepslate_brick", (70, 70, 72)), ("deepslate", (75, 75, 78)),
                     ("stone_brick", (122, 121, 122)), ("quartz", (235, 230, 222)), ("andesite", (136, 136, 137)),
                     ("cobblestone", (122, 122, 122)), ("stone", (125, 125, 125)), ("terracotta", (210, 180, 160)),
                     ("concrete", (180, 60, 60)), ("glass", (180, 210, 230)), ("wool", (200, 60, 60)), ("carpet", (160, 39, 34)),
                     ("spruce", (114, 84, 48)), ("dark_oak", (66, 43, 20)), ("oak", (162, 130, 78)), ("birch", (200, 185, 130)),
                     ("cherry", (230, 170, 190)), ("leaves", (60, 120, 50)), ("brick", (150, 90, 70)), ("blackstone", (50, 45, 52)),
                     ("gold", (246, 208, 61)), ("iron", (210, 210, 210)), ("prismarine", (90, 160, 150)), ("water", (50, 90, 200)),
                     ("door", (120, 90, 50)), ("ladder", (150, 120, 70)), ("lantern", (255, 200, 90)), ("candle", (240, 240, 220)),
                     ("lightning_rod", (200, 120, 80)), ("bed", (170, 30, 30)), ("pumpkin", (220, 130, 30)), ("hay", (166, 136, 38)),
                     ("smooth", (160, 160, 160)), ("calcite", (223, 224, 220)), ("purple", (120, 40, 160))):
        if key in n:
            return col
    return (255, 0, 255)


LUT = np.array([colour(n) for n in names], dtype=np.float32)
SOLIDISH = np.array([n not in ("air", "structure_void") and not n.startswith("light_block") for n in names])


# ---------- top-down map with hillshade
filled = SOLIDISH[G]
topy = H - 1 - np.argmax(filled[:, ::-1, :], axis=1)
has_ = filled.any(axis=1)
topb = np.take_along_axis(G, topy[:, None, :], axis=1)[:, 0, :]
rgb = LUT[topb]
gx, gz = np.gradient(topy.astype(float))
rgb = rgb * np.clip(1.0 - 0.18 * gx - 0.25 * gz, 0.45, 1.35)[..., None]
rgb[~has_] = (30, 32, 36)
im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2)).resize((N * 2, N * 2), Image.NEAREST)
ImageDraw.Draw(im).text((10, 10), "Top view (north up, gate at the bottom)", fill=(255, 255, 255))
im.save(os.path.join(img, "01_top.png"))
# ---------- oblique 3D view (orthographic, from the south, looking north and down)
def oblique(path, yaw_deg=25, elev_deg=32, scale=2, crop=None, title=""):
    xs, ys, zs = np.nonzero(filled)
    b = G[xs, ys, zs]
    # exposed voxels only (any non-solid neighbour above or on the south/east/west)
    ex = np.zeros(len(xs), bool)
    for dx, dy, dz in ((0, 1, 0), (0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 0, -1)):
        x2, y2, z2 = xs + dx, ys + dy, zs + dz
        ok = (x2 >= 0) & (x2 < N) & (y2 < H) & (z2 >= 0) & (z2 < N)
        nb = np.ones(len(xs), bool)
        nb[ok] = ~filled[x2[ok], y2[ok], z2[ok]]
        ex |= nb
    xs, ys, zs, b = xs[ex], ys[ex], zs[ex], b[ex]
    if crop is not None:
        m = (xs >= crop[0]) & (xs < crop[1]) & (zs >= crop[2]) & (zs < crop[3]) & (ys >= crop[4])
        xs, ys, zs, b = xs[m], ys[m], zs[m], b[m]
    yaw, el = np.radians(yaw_deg), np.radians(elev_deg)
    cx, cz = xs - C, zs - C
    rx = cx * np.cos(yaw) - cz * np.sin(yaw)
    rz = cx * np.sin(yaw) + cz * np.cos(yaw)
    sx = rx
    sy = -(ys - Y0) * np.cos(el) + rz * np.sin(el)
    depth = rz * np.cos(el) + (ys - Y0) * np.sin(el)
    up = np.ones(len(xs), bool)
    okk = ys + 1 < H
    up[okk] = ~filled[xs[okk], ys[okk] + 1, zs[okk]]
    col = LUT[b] * np.where(up, 1.0, 0.72)[:, None]
    col *= np.clip(0.75 + 0.25 * (ys - Y0) / 220, 0.7, 1.05)[:, None]
    px = ((sx - sx.min()) * scale).astype(int)
    py = ((sy - sy.min()) * scale).astype(int)
    W_, H_ = px.max() + scale + 2, py.max() + scale + 2
    order = np.argsort(depth)  # far first
    canvas = np.zeros((H_, W_, 3), np.float32)
    canvas[:] = (150, 180, 215)
    zb = np.full((H_, W_), -1e9, np.float32)
    # one pass over all splat pixels, far to near, so nearer voxels always win
    offs = [(ox, oy) for oy in range(scale + 1) for ox in range(scale + 1)]
    allx = np.concatenate([px[order] + ox for ox, oy in offs]).reshape(len(offs), -1).T.reshape(-1)
    ally = np.concatenate([py[order] + oy for ox, oy in offs]).reshape(len(offs), -1).T.reshape(-1)
    allc = np.repeat(col[order], len(offs), axis=0)
    canvas[ally, allx] = allc
    im = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8))
    ImageDraw.Draw(im).text((10, 10), title, fill=(0, 0, 0))
    im.save(path)




def plan(rel, path, title, box):
    y = Y0 + rel
    x0, x1, z0, z1 = box
    sl = G[x0:x1, y, z0:z1]
    below = G[x0:x1, y - 1, z0:z1]
    rgbp = LUT[sl].copy()
    air = ~SOLIDISH[sl]
    rgbp[air] = LUT[below][air] * 0.8
    rgbp[air & ~SOLIDISH[below]] = (20, 20, 30)
    sc = max(2, 700 // max(x1 - x0, z1 - z0))
    im = Image.fromarray(np.clip(rgbp, 0, 255).astype(np.uint8).transpose(1, 0, 2)).resize(((x1 - x0) * sc, (z1 - z0) * sc), Image.NEAREST)
    ImageDraw.Draw(im).text((8, 8), title, fill=(255, 255, 255))
    im.save(path)


C = info["C"]
bx, bz, bh = info["bag_end"]
oblique(os.path.join(img, "02_view_from_south.png"), yaw_deg=0, elev_deg=35, scale=3, title="The village from the south")
oblique(os.path.join(img, "03_view_from_southwest.png"), yaw_deg=40, elev_deg=30, scale=3, title="From the south-west")
oblique(os.path.join(img, "04_bag_end.png"), yaw_deg=15, elev_deg=20, scale=6, crop=(bx - 30, bx + 31, bz - 40, bz + 20, Y0 - 4),
        title="Bag End")
oblique(os.path.join(img, "05_village_centre.png"), yaw_deg=25, elev_deg=35, scale=4, crop=(C - 60, C + 70, C - 50, C + 90, Y0 - 4),
        title="Party field, inn and pond")
oblique(os.path.join(img, "06_farms.png"), yaw_deg=30, elev_deg=40, scale=4, crop=(C - 125, C - 15, C + 30, C + 120, Y0 - 4),
        title="Fields and pens")
plan(bh + 1, os.path.join(img, "07_bag_end_plan.png"), "Bag End rooms (door at the bottom)", (bx - 18, bx + 19, bz - 32, bz + 10))
plan(1, os.path.join(img, "08_site_plan.png"), "Site plan (north up)", (0, N, 0, N))
print("rendered")
