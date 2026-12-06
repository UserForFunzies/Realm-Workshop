"""Hobbit village generator: hills with hobbit holes, lanes, inn, mill, party field, farms and pens,
written as 64x64x64 .mcstructure tiles with a placement manifest, villagers and animals.

Usage: python gen.py <out_dir>
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "..", "castle"))  # shared parts (statues etc.); they use this folder's core
import core  # noqa: E402
from core import AIR, C, G, H, N, P, VOID, VILLAGERS, MOBS, Y0, LIGHT, log, put, get, b  # noqa: E402
import terrain  # noqa: E402
import holes  # noqa: E402
import village  # noqa: E402

sys.path.insert(0, os.path.join(HERE, "..", "skull_mountain"))
from lib import write_mcstructure  # noqa: E402


def drop_loose_lanterns():
    """A hanging lantern needs a block above it and a standing one a block below; remove any that
    would fall in the game, so the lighting check doesn't count them."""
    gone = 0
    for i, (nm, st) in enumerate(P.entries):
        if not nm.endswith("lantern"):
            continue
        for (x, y, z) in np.argwhere(G == i):
            other = G[x, y + 1, z] if st.get("hanging") else G[x, y - 1, z]
            if other in (AIR, VOID) or P.name(int(other)).startswith("light_block"):
                G[x, y, z] = AIR
                gone += 1
    log("loose lanterns removed:", gone)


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
    inside = (terrain.RR <= terrain.R_EDGE - 2)[:, None, :]
    return spot & (L == 0) & inside, spot & inside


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
    terrain.hills()
    terrain.pond()
    for i, (hx, hz, r, hh, faces) in enumerate(terrain.HILLS):
        for face in faces:
            holes.plan(hx, hz, r, hh, face, grand=(i == 0))
    village.lanes()
    terrain.fill()
    jobs = list(core.JOBS.keys())
    for i, hole in enumerate(holes.HOLES):
        job = core.JOBS["librarian"] if hole["grand"] else core.JOBS[jobs[i % len(jobs)]]
        holes.carve(hole, job)
    village.pave_lanes()
    village.inn()
    village.mill()
    village.party_field()
    village.fields()
    village.pens()
    village.orchard()
    village.sprinkle()
    validate_palette()
    drop_loose_lanterns()
    spots = light_up()
    # output
    os.makedirs(out, exist_ok=True)
    sdir = os.path.join(out, "structures", "shire")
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
                tiles.append({"id": f"shire:{name}", "dx": tx, "dy": ty, "dz": tz, "sx": blk.shape[0], "sy": blk.shape[1], "sz": blk.shape[2]})
    vill, mobs = list(VILLAGERS), list(MOBS)
    manifest = {"size": [N, top_y, N], "center": [C, Y0, C], "tiles": tiles, "hang": hang, "power": [],
                "start": [C + 6, 1, C + 118],
                "villagers": [[x, r + Y0, z] for (x, r, z) in vill],
                "mobs": [[x, r + Y0, z, t] for (x, r, z, t) in mobs]}
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"))
    np.save(os.path.join(out, "grid.npy"), Gt)
    json.dump({"palette": [[n_, s] for n_, s in P.entries]}, open(os.path.join(out, "palette.json"), "w"))
    json.dump(spots, open(os.path.join(out, "spots.json"), "w"))
    info = {"C": C, "Y0": Y0, "N": N, "top": top_y, "tiles": len(tiles), "beds": len(VILLAGERS), "villagers": len(vill),
            "mobs": len(mobs), "palette": len(P.entries), "spots": len(spots), "holes": len(holes.HOLES),
            "bag_end": list(holes.HOLES[0]["door"]) + [holes.HOLES[0]["h0"]], "keep": [C - 20, C + 20, C - 110, C - 40]}
    json.dump(info, open(os.path.join(out, "info.json"), "w"), indent=1)
    log("done", json.dumps(info)[:900])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
