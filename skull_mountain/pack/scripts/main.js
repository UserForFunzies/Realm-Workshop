// Skull Mountain placer.
//   /scriptevent skullmtn:place            centre on where you stand, road facing south
//   /scriptevent skullmtn:place <rot>      rot = 0, 90, 180 or 270 (turns the road: 0 south, 90 west, 180 north, 270 east)
//   /scriptevent skullmtn:place <x> <y> <z> [rot]   y = the ground level at the centre; ~ works too
// Places the build in 64x64x64 pieces, loading each area first, so it works far from players.
import { StructureRotation, system, world } from "@minecraft/server";
import { MANIFEST } from "./manifest.js";

const ROT = { 0: StructureRotation.None, 90: StructureRotation.Rotate90, 180: StructureRotation.Rotate180, 270: StructureRotation.Rotate270 };
let busy = false;

function say(player, msg) {
  console.log(`SKULLMTN|${msg}`);
  try {
    player?.sendMessage(`§6[Skull Mountain]§r ${msg}`);
  } catch {
    // player left
  }
}

// Grid (gx, gz) -> offset from the grid origin after turning the whole build clockwise by rot.
function turn(gx, gz, rot, n) {
  if (rot === 90) return [n - 1 - gz, gx];
  if (rot === 180) return [n - 1 - gx, n - 1 - gz];
  if (rot === 270) return [gz, n - 1 - gx];
  return [gx, gz];
}

function tileOrigin(t, rot, n) {
  // the tile's min corner after turning: take the turned corners and use the smallest
  const a = turn(t.dx, t.dz, rot, n);
  const b = turn(t.dx + t.sx - 1, t.dz + t.sz - 1, rot, n);
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1])];
}

async function place(player, dim, cx, groundY, cz, rot) {
  const [n, , ] = MANIFEST.size;
  const [c, y0] = MANIFEST.center;
  const ox = cx - c, oz = cz - c, oy = groundY - y0;
  const tm = world.tickingAreaManager;
  say(player, `placing ${MANIFEST.tiles.length} pieces at ${cx} ${groundY} ${cz}, turned ${rot}`);
  let done = 0;
  for (const t of MANIFEST.tiles) {
    const [tx, tz] = tileOrigin(t, rot, n);
    const sx = rot === 90 || rot === 270 ? t.sz : t.sx;
    const sz = rot === 90 || rot === 270 ? t.sx : t.sz;
    const loc = { x: ox + tx, y: oy + t.dy, z: oz + tz };
    const id = "skullmtn_place";
    if (tm.hasTickingArea(id)) tm.removeTickingArea(id);
    await tm.createTickingArea(id, { dimension: dim, from: loc, to: { x: loc.x + sx - 1, y: loc.y, z: loc.z + sz - 1 } });
    try {
      world.structureManager.place(t.id, dim, loc, { rotation: ROT[rot], includeEntities: false });
    } finally {
      tm.removeTickingArea(id);
    }
    done++;
    if (done % 10 === 0 || done === MANIFEST.tiles.length) say(player, `${done}/${MANIFEST.tiles.length}`);
    await system.waitTicks(2);
  }
  const [sx, sz] = turn(MANIFEST.start[0], MANIFEST.start[2], rot, n);
  say(player, `done. Mine-cart station: ${ox + sx} ${oy + y0 + MANIFEST.start[1]} ${oz + sz}`);
}

system.afterEvents.scriptEventReceive.subscribe((e) => {
  if (e.id !== "skullmtn:place") return;
  const player = e.sourceEntity?.typeId === "minecraft:player" ? e.sourceEntity : undefined;
  if (busy) return say(player, "already placing, please wait");
  // accepts: nothing, a rotation, or x y z [rotation]; x y z may use ~ (relative to you)
  const words = e.message.trim().split(/\s+/).filter(Boolean);
  const here = player ? player.location : undefined;
  const coord = (w, i) => {
    if (w.startsWith("~")) {
      if (!here) return NaN;
      const base = [Math.floor(here.x), Math.floor(here.y) - 1, Math.floor(here.z)][i];
      return base + (w.length > 1 ? Number(w.slice(1)) : 0);
    }
    return Math.floor(Number(w));
  };
  let x, y, z, rot = 0, dim = player?.dimension ?? world.getDimension("overworld");
  if (words.length >= 3) {
    [x, y, z] = words.slice(0, 3).map(coord);
    rot = words.length > 3 ? Number(words[3]) : 0;
  } else if (player) {
    x = Math.floor(player.location.x);
    y = Math.floor(player.location.y) - 1;
    z = Math.floor(player.location.z);
    rot = words.length ? Number(words[0]) : 0;
  } else {
    return say(undefined, "give x y z when not run by a player");
  }
  if (!(rot in ROT) || [x, y, z].some((v) => !Number.isFinite(v))) {
    return say(player, `didn't understand "${e.message}". Try: /scriptevent skullmtn:place   or   /scriptevent skullmtn:place ~ ~ ~ 90   or   /scriptevent skullmtn:place 100 64 -200`);
  }
  busy = true;
  place(player, dim, x, y, z, rot)
    .catch((err) => say(player, `failed: ${err}`))
    .finally(() => (busy = false));
});
