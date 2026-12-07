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
track = json.load(open(os.path.join(out, "track.json")))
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
    return (255, 0, 255)


LUT = np.array([colour(n) for n in names], dtype=np.float32)
SOLIDISH = np.array([n not in ("air", "structure_void") and not n.startswith("light_block") for n in names])

# ---------- top-down map with hillshade
filled = SOLIDISH[G]  # [x, y, z]
topy = H - 1 - np.argmax(filled[:, ::-1, :], axis=1)
has = filled.any(axis=1)
topb = np.take_along_axis(G, topy[:, None, :], axis=1)[:, 0, :]
rgb = LUT[topb]
hy = topy.astype(float)
gx, gz = np.gradient(hy)
shade = np.clip(1.0 - 0.18 * gx - 0.25 * gz, 0.45, 1.35)
rgb = rgb * shade[..., None]
rgb[~has] = (30, 32, 36)
for c in track["cells"]:
    rgb[c["x"], c["z"]] = (255, 60, 40) if c["kind"] == "tunnel" else (255, 230, 40)
im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2))  # x across, z down (north up)
im = im.resize((N * 2, N * 2), Image.NEAREST)
d = ImageDraw.Draw(im)
d.text((10, 10), "Top view (north up). Track: yellow = ledge/open, red = tunnel", fill=(255, 255, 255))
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


oblique(os.path.join(img, "02_view_from_south.png"), yaw_deg=0, elev_deg=28, scale=2, title="View from the south (road side)")
oblique(os.path.join(img, "03_view_from_southwest.png"), yaw_deg=40, elev_deg=30, scale=2, title="View from the south-west")
zc = info["ZC"]


def front(path):
    # straight-on view of the skull face: first solid block seen looking north
    x0, x1, y0, y1 = C - 48, C + 49, Y0 + info["S0"] - 14, Y0 + info["S0"] + 86
    sub = G[x0:x1, y0:y1, :]
    f = SOLIDISH[sub]
    zi = N - 1 - np.argmax(f[:, :, ::-1], axis=2)
    hit = f.any(axis=2)
    b = np.take_along_axis(sub, zi[:, :, None], axis=2)[:, :, 0]
    rgbp = LUT[b] * np.clip(0.55 + (zi - (zc - 20)) / 90.0, 0.45, 1.1)[..., None]
    rgbp[~hit] = (150, 180, 215)
    im = Image.fromarray(np.clip(rgbp.transpose(1, 0, 2)[::-1], 0, 255).astype(np.uint8)).resize(((x1 - x0) * 7, (y1 - y0) * 7), Image.NEAREST)
    ImageDraw.Draw(im).text((8, 8), "Skull face, straight on from the south (darker = deeper)", fill=(0, 0, 0))
    im.save(path)


front(os.path.join(img, "04_skull_front.png"))
oblique(os.path.join(img, "10_station_closeup.png"), yaw_deg=35, elev_deg=35, scale=7,
        crop=(C - 30, C + 45, C + 85, C + 130, 0), title="Base station and camp from the south-west")
oblique(os.path.join(img, "11_garden.png"), yaw_deg=200, elev_deg=40, scale=5,
        crop=(C - 75, C + 76, zc - 80, zc + 30, Y0 + 120), title="Skull garden from the north")
oblique(os.path.join(img, "04b_skull_closeup.png"), yaw_deg=28, elev_deg=8, scale=6,
        crop=(C - 70, C + 71, zc - 70, zc + 70, Y0 + 110), title="Skull close-up from the south-west")


# ---------- skull floor plans
def plan(v_rel, path, title):
    y = Y0 + info["S0"] + v_rel
    sl = G[C - 42:C + 43, y, zc - 42:zc + 46]
    below = G[C - 42:C + 43, y - 1, zc - 42:zc + 46]
    rgbp = LUT[sl].copy()
    air = ~SOLIDISH[sl]
    rgbp[air] = LUT[below][air] * 0.8
    rgbp[air & ~SOLIDISH[below]] = (20, 20, 30)
    im = Image.fromarray(np.clip(rgbp, 0, 255).astype(np.uint8).transpose(1, 0, 2)).resize((85 * 8, 88 * 8), Image.NEAREST)
    d = ImageDraw.Draw(im)
    d.text((8, 8), title + "  (north up; the face is at the bottom)", fill=(255, 255, 255))
    im.save(path)


F1, F2, F3 = info["F"]
plan(F1, os.path.join(img, "05_floor1_mouth.png"), "Floor 1: mouth hall, dragon landing, cart station")
plan(F2, os.path.join(img, "06_floor2_eyes.png"), "Floor 2: eye bays and library")
plan(F3, os.path.join(img, "07_floor3_vault.png"), "Floor 3: enclosed vault and throne")


# ---------- vertical section through the skull centre (x = C), and front elevation
def section(path):
    y0, y1 = Y0 + info["S0"] - 10, Y0 + info["S0"] + 85
    sl = G[C, y0:y1, zc - 50:zc + 55]  # [y, z]
    rgbp = LUT[sl]
    rgbp[~SOLIDISH[sl]] = (20, 20, 30)
    im = Image.fromarray(np.clip(rgbp[::-1], 0, 255).astype(np.uint8)).resize((105 * 6, (y1 - y0) * 6), Image.NEAREST)
    ImageDraw.Draw(im).text((8, 8), "Side cut through the middle of the skull (face on the right)", fill=(255, 255, 255))
    im.save(path)


section(os.path.join(img, "08_skull_section.png"))

# ---------- track profile
cells = track["cells"]
w_ = len(cells)
prof = Image.new("RGB", (w_ + 20, 180), (25, 25, 30))
dd = ImageDraw.Draw(prof)
for i, c in enumerate(cells):
    yv = 170 - c["y"]
    colr = {"tunnel": (230, 70, 50), "ledge": (240, 220, 60), "skull": (250, 250, 250)}[c["kind"]]
    dd.point((10 + i, yv), fill=colr)
dd.text((10, 5), f"Track height profile: {w_} rails; yellow ledge, red tunnel, white skull", fill=(255, 255, 255))
prof.save(os.path.join(img, "09_track_profile.png"))
print("rendered")
