"""Shared helpers: block palette, voxel grid, noise, and the .mcstructure (little-endian NBT) writer."""
from __future__ import annotations

import io
import json
import struct

import numpy as np

VOID = 0  # structure_void: leave the world's block alone
AIR = 1
# Block-state version written into structure palettes (the one Minecraft Creator Tools writes;
# the game upgrades older versions on load).
BLOCK_VERSION = 18161159


class Palette:
    def __init__(self) -> None:
        self.entries: list[tuple[str, dict]] = [("minecraft:structure_void", {}), ("minecraft:air", {})]
        self.index: dict[str, int] = {self._key(*e): i for i, e in enumerate(self.entries)}

    @staticmethod
    def _key(name: str, states: dict) -> str:
        return name + json.dumps(states, sort_keys=True)

    def __call__(self, name: str, **states) -> int:
        if ":" not in name:
            name = "minecraft:" + name
        k = self._key(name, states)
        i = self.index.get(k)
        if i is None:
            i = len(self.entries)
            self.entries.append((name, states))
            self.index[k] = i
        return i

    def name(self, i: int) -> str:
        return self.entries[i][0].replace("minecraft:", "")


# ---------- noise ----------
def vnoise(shape: tuple[int, int], scale: float, seed: int) -> np.ndarray:
    """Smooth 2D value noise in [0, 1]."""
    r = np.random.default_rng(seed)
    gx, gz = int(shape[0] / scale) + 3, int(shape[1] / scale) + 3
    g = r.random((gx, gz))
    x = np.arange(shape[0]) / scale
    z = np.arange(shape[1]) / scale
    xi, zi = x.astype(int), z.astype(int)
    xf, zf = x - xi, z - zi
    sx = (xf * xf * (3 - 2 * xf))[:, None]
    sz = (zf * zf * (3 - 2 * zf))[None, :]
    a = g[np.ix_(xi, zi)]
    b = g[np.ix_(xi + 1, zi)]
    c = g[np.ix_(xi, zi + 1)]
    d = g[np.ix_(xi + 1, zi + 1)]
    return (a * (1 - sx) + b * sx) * (1 - sz) + (c * (1 - sx) + d * sx) * sz


def fbm(shape, scale, octaves, seed, gain=0.5) -> np.ndarray:
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * vnoise(shape, max(1.0, scale / (2**o)), seed + 101 * o)
        norm += amp
        amp *= gain
    return total / norm


def ridged(shape, scale, octaves, seed) -> np.ndarray:
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        n = vnoise(shape, max(1.0, scale / (2**o)), seed + 977 * o)
        total = total + amp * (1 - np.abs(2 * n - 1)) ** 2
        norm += amp
        amp *= 0.5
    return total / norm


# ---------- NBT (little endian, Bedrock) ----------
class _W:
    def __init__(self) -> None:
        self.b = io.BytesIO()

    def raw(self, fmt, *v):
        self.b.write(struct.pack("<" + fmt, *v))

    def string(self, s: str):
        e = s.encode("utf8")
        self.raw("H", len(e))
        self.b.write(e)

    def named(self, tag: int, name: str):
        self.raw("b", tag)
        self.string(name)


def _state_value(w: _W, name: str, v):
    if isinstance(v, bool):
        w.named(1, name)
        w.raw("b", 1 if v else 0)
    elif isinstance(v, int):
        w.named(3, name)
        w.raw("i", v)
    else:
        w.named(8, name)
        w.string(str(v))


def write_mcstructure(path: str, blocks: np.ndarray, pal: Palette, liquid: np.ndarray | None = None) -> None:
    """blocks: int array [x, y, z] of global palette ids (VOID = structure void).
    liquid: optional array of the same shape for the second (waterlogged) layer, VOID where empty."""
    sx, sy, sz = blocks.shape
    flat = blocks.reshape(-1)  # x-major, then y, then z: the .mcstructure order
    lflat = liquid.reshape(-1) if liquid is not None else None
    used = np.unique(flat if lflat is None else np.concatenate([flat, lflat]))
    used = used[used != VOID]
    lut = np.full(int(max(blocks.max(), 0 if liquid is None else liquid.max())) + 1, -1, dtype=np.int32)
    lut[used] = np.arange(len(used), dtype=np.int32)
    idx = lut[flat].astype("<i4")
    w = _W()
    w.named(10, "")
    w.named(3, "format_version"); w.raw("i", 1)
    w.named(9, "size"); w.raw("b", 3); w.raw("i", 3); w.raw("3i", sx, sy, sz)
    w.named(10, "structure")
    w.named(9, "block_indices"); w.raw("b", 9); w.raw("i", 2)
    second = lut[lflat].astype("<i4") if lflat is not None else np.full(idx.shape, -1, dtype="<i4")
    for layer in (idx, second):
        w.raw("b", 3); w.raw("i", len(layer)); w.b.write(layer.tobytes())
    w.named(9, "entities"); w.raw("b", 10); w.raw("i", 0)
    w.named(10, "palette")
    w.named(10, "default")
    w.named(9, "block_palette"); w.raw("b", 10); w.raw("i", len(used))
    for gid in used:
        name, states = pal.entries[int(gid)]
        w.named(8, "name"); w.string(name)
        w.named(10, "states")
        for k, v in states.items():
            _state_value(w, k, v)
        w.raw("b", 0)
        w.named(3, "version"); w.raw("i", BLOCK_VERSION)
        w.raw("b", 0)
    w.named(10, "block_position_data"); w.raw("b", 0)
    w.raw("b", 0)  # end default
    w.raw("b", 0)  # end palette
    w.raw("b", 0)  # end structure
    w.named(9, "structure_world_origin"); w.raw("b", 3); w.raw("i", 3); w.raw("3i", 0, 0, 0)
    w.raw("b", 0)  # end root
    with open(path, "wb") as f:
        f.write(w.b.getvalue())
