"""Royal Castle generator: builds the castle as a voxel grid and writes 64x64x64 .mcstructure tiles,
a placement manifest, preview data and villager / animal spawn lists.

Usage: python gen.py <out_dir>
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

import core
from core import AIR, C, G, H, N, P, VOID, VILLAGERS, MOBS, Y0, LIGHT, log, put, get, b
import walls
import town
import keep
import court
import districts
from parts import lamp_post

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skull_mountain"))
from lib import write_mcstructure  # noqa: E402


def street_lamps():
    """Decorative lamp posts along the main roads (hidden light does the rest)."""
    n = 0
    for (x, z) in np.argwhere(town.ROAD >= 2):
        if (x + 2 * z) % 23 != 0:
            continue
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            xx, zz = x + dx, z + dz
            if 0 <= xx < N and 0 <= zz < N and town.ROAD[xx, zz] == 0 and get(xx, 1, zz) == AIR and get(xx, 0, zz) != AIR:
                lamp_post(int(xx), 1, int(zz), h=3)
                n += 1
                break
    log("street lamps", n)


def support_ladders():
    """A ladder needs a solid block behind it; add one wherever it's missing."""
    behind = {2: (0, 1), 3: (0, -1), 4: (1, 0), 5: (-1, 0)}
    fixed = 0
    for i, (nm, st) in enumerate(P.entries):
        if nm != "minecraft:ladder":
            continue
        for (x, y, z) in np.argwhere(G == i):
            dx, dz = behind[st["facing_direction"]]
            if 0 <= x + dx < N and 0 <= z + dz < N and G[x + dx, y, z + dz] in (AIR, VOID):
                G[x + dx, y, z + dz] = core.STONE_BRICKS
                fixed += 1
    log("ladders supported:", fixed)


# ---------------------------------------------------------------- lighting
LIGHT_OF = {"lantern": 15, "soul_lantern": 10, "glowstone": 15, "sea_lantern": 15, "campfire": 15, "white_candle": 12,
            "lava": 15, "cauldron": 0, "ochre_froglight": 15, **{f"light_block_{k}": k for k in range(16)}}
SEE_THROUGH = ("air", "structure_void", "light_block", "leaves", "carpet", "fence", "lantern", "chain", "bars", "pane",
               "web", "short_grass", "fern", "deadbush", "button", "chest", "campfire", "candle", "sapling", "flower", "poppy",
               "tulip", "daisy", "bluet", "allium", "dandelion", "cornflower", "lily", "door", "ladder", "wheat", "carrots",
               "potatoes", "beetroot", "water", "slab", "stairs", "wall", "rail", "pressure_plate", "bed", "pot", "rod",
               "gate", "trapdoor", "bell", "brewing", "enchanting", "lectern", "grindstone", "anvil", "cauldron", "composter")
NO_SPAWN_ON = ("stairs", "slab", "leaves", "glass", "fence", "carpet", "chest", "lantern", "bars", "chain", "campfire",
               "barrel", "hay", "froglight", "glowstone", "sea_lantern", "farmland", "water", "bed", "wall", "door", "pane",
               "lectern", "table", "anvil", "cauldron", "composter", "furnace", "smoker", "stonecutter", "loom", "grindstone",
               "brewing", "bell", "pot", "gate", "trapdoor", "plate", "ladder", "rod", "beehive", "candle", "sapling", "crop",
               "wheat", "carrots", "potatoes", "beetroot", "flower", "poppy", "tulip")
PLANTS = ("short_grass", "fern", "poppy", "cornflower", "dandelion", "allium", "azure_bluet", "oxeye_daisy", "lily_of_the_valley",
          "tulip")


def has(nm, parts):
    return any(p in nm for p in parts)


def tables():
    names = [P.name(i) for i in range(len(P.entries))]
    emit = np.array([LIGHT_OF.get(nm, 0) for nm in names], dtype=np.uint8)
    clear = np.array([has(nm, SEE_THROUGH) for nm in names])
    stand = np.array([not has(nm, SEE_THROUGH) and not has(nm, NO_SPAWN_ON) for nm in names])
    empty = np.array([nm in ("air", "structure_void") or has(nm, PLANTS) for nm in names])
    return emit, clear, stand, empty


Y_LO, Y_HI = Y0 - 3, H  # the simulated slice


def simulate():
    emit, clear, stand, empty = tables()
    sub = G[:, Y_LO:Y_HI, :]
    L = emit[sub]
    cl = clear[sub]
    for _ in range(15):
        nb = L.copy()
        for ax in (0, 1, 2):
            for d in (1, -1):
                sh = np.roll(L, d, axis=ax)
                sl = [slice(None)] * 3
                sl[ax] = slice(0, 1) if d == 1 else slice(-1, None)
                sh[tuple(sl)] = 0
                np.maximum(nb, np.where(sh > 0, sh - 1, 0).astype(np.uint8), out=nb)
        L = np.where(cl, nb, L).astype(np.uint8)
        np.maximum(L, emit[sub], out=L)
    em = empty[sub]
    spot = np.zeros(sub.shape, bool)
    spot[:, 1:-1, :] = em[:, 1:-1, :] & em[:, 2:, :] & stand[sub[:, :-2, :]]
    site = (core.D <= walls.SITE)[:, None, :]
    return spot & (L == 0) & site, spot & site


def light_up():
    log("lighting")
    total = 0
    for rnd in range(30):
        dark, _ = simulate()
        pts = np.argwhere(dark)
        log(f"lighting round {rnd}: {len(pts)} dark spots")
        if len(pts) == 0:
            break
        placed = []
        for (x, y, z) in pts:
            if any(abs(x - a) + abs(y - b_) + abs(z - c) < 9 for a, b_, c in placed[-300:]):
                continue
            G[x, y + Y_LO, z] = LIGHT
            placed.append((x, y, z))
            total += 1
    log("lighting: hidden lights", total)
    _, spots = simulate()
    return [(int(x), int(y + Y_LO), int(z)) for x, y, z in np.argwhere(spots)]


# ---------------------------------------------------------------- block-state validation
def validate_palette():
    path = "/projects/sandbox/.scratch/mct/node_modules/@minecraft/creator-tools/res/latest/van/preview/metadata/vanilladata_modules/mojang-blocks.json"
    if not os.path.exists(path):
        return
    d = json.load(open(path))
    props = {p["name"]: p for p in d["block_properties"]}
    blocks = {bk["name"]: bk for bk in d["data_items"]}
    bad = []
    for name, st in P.entries:
        bk = blocks.get(name)
        if bk is None:
            bad.append(f"unknown block {name}")
            continue
        allowed = {p["name"] for p in bk.get("properties", [])}
        for k_, v in st.items():
            if k_ not in allowed:
                bad.append(f"{name}: no state {k_}")
                continue
            vals = [x.get("value") for x in props.get(k_, {}).get("values", [])]
            if vals and v not in vals:
                bad.append(f"{name}: {k_}={v} not in {vals[:8]}")
    if bad:
        log("PALETTE PROBLEMS:", len(bad))
        for x in bad[:40]:
            print("   ", x)
        raise SystemExit(1)
    log("palette OK:", len(P.entries), "block states")


def main(out):
    walls.ground()
    walls.moat()
    town.streets()
    walls.outer_wall()
    walls.inner_wall()
    walls.bridge()
    town.pave()
    feeders = town.aqueducts()
    keep.keep()
    court.courtyard()
    lots = town.lots()
    districts.build_town(lots)
    street_lamps()
    validate_palette()
    support_ladders()
    spots = light_up()
    # output
    os.makedirs(out, exist_ok=True)
    sdir = os.path.join(out, "structures", "castle")
    os.makedirs(sdir, exist_ok=True)
    for f in os.listdir(sdir):
        os.remove(os.path.join(sdir, f))
    top_y = int(np.nonzero(G.any(axis=(0, 2)))[0].max()) + 1
    Gt = G[:, :top_y, :]
    tiles, hang = [], []
    T = 64
    hang_ids = [i for i, (nm, st) in enumerate(P.entries) if st.get("hanging") is True or st.get("attachment") == "hanging"]
    for tx in range(0, N, T):
        for tz in range(0, N, T):
            for ty in range(0, top_y, T):
                blk = Gt[tx:tx + T, ty:ty + T, tz:tz + T]
                if not blk.any():
                    continue
                name = f"t{tx // T}_{ty // T}_{tz // T}"
                write_mcstructure(os.path.join(sdir, name + ".mcstructure"), blk, P)
                if blk.shape[1] == T:
                    for (i, k) in np.argwhere(np.isin(blk[:, -1, :], hang_ids)):
                        nm, st = P.entries[int(blk[i, -1, k])]
                        hang.append([tx + int(i), ty + T - 1, tz + int(k), nm, st])
                tiles.append({"id": f"castle:{name}", "dx": tx, "dy": ty, "dz": tz, "sx": blk.shape[0], "sy": blk.shape[1], "sz": blk.shape[2]})
    rngv = np.random.default_rng(3)
    vill = list(VILLAGERS)
    if len(vill) > 48:  # plenty of beds; don't flood the town
        vill = [vill[i] for i in sorted(rngv.choice(len(vill), 48, replace=False))]
    mobs = list(MOBS) + [(C - 6, 1, C + 120, "minecraft:iron_golem"), (C + 6, 1, C + 90, "minecraft:iron_golem")]
    manifest = {"size": [N, top_y, N], "center": [C, Y0, C], "tiles": tiles, "hang": hang, "power": [],
                "start": [C, 1, C + walls.SITE + 2],
                "villagers": [[x, r + Y0, z] for (x, r, z) in vill],
                "mobs": [[x, r + Y0, z, t] for (x, r, z, t) in mobs]}
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"))
    np.save(os.path.join(out, "grid.npy"), Gt)
    json.dump({"palette": [[n_, s] for n_, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
    json.dump(spots, open(os.path.join(out, "spots.json"), "w"))
    info = {"C": C, "Y0": Y0, "N": N, "top": top_y, "tiles": len(tiles), "beds": len(VILLAGERS), "villagers": len(vill),
            "mobs": len(mobs), "palette": len(P.entries), "built": {k: (v if not isinstance(v, dict) else dict(v)) for k, v in districts.BUILT.items()},
            "keep": [keep.KX0, keep.KX1, keep.KZ0, keep.KZ1], "spots": len(spots)}
    json.dump(info, open(os.path.join(out, "info.json"), "w"), indent=1)
    log("done", json.dumps(info)[:900])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
