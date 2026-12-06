// Realm Builds placer. One command per build:
//   /scriptevent skullmtn:place      Skull Mountain
//   /scriptevent castle:place        Royal Castle
//   /scriptevent wizard:place        Wizard's Tower
//   /scriptevent shire:place         Hobbit Village
//   /scriptevent mobfarm:place       Mob Farm
// Each takes the same arguments:
//   (nothing)                 centre on where you stand, entrance facing south
//   <rot>                     rot = 0, 90, 180 or 270 (turns the build: 0 south, 90 west, 180 north, 270 east)
//   <x> <y> <z> [rot]         y = the ground level at the centre; ~ works too
// Places the build in 64x64x64 pieces, loading each area first, so it works far from players.
import { BlockPermutation, StructureRotation, system, world } from "@minecraft/server";
import { BUILDS } from "./builds.js";

const ROT = { 0: StructureRotation.None, 90: StructureRotation.Rotate90, 180: StructureRotation.Rotate180, 270: StructureRotation.Rotate270 };
let busy = false;

let LABEL = "Realm Builds";
let TAG = "BUILD";
function say(player, msg) {
  console.log(`${TAG}|${msg}`);
  try {
    player?.sendMessage(`§6[${LABEL}]§r ${msg}`);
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

async function place(MANIFEST, player, dim, cx, groundY, cz, rot) {
  const [n, , ] = MANIFEST.size;
  const [c, y0] = MANIFEST.center;
  const ox = cx - c, oz = cz - c, oy = groundY - y0;
  const tm = world.tickingAreaManager;
  say(player, `placing ${MANIFEST.tiles.length} pieces at ${cx} ${groundY} ${cz}, turned ${rot}`);
  // If this build is already here, switch its track power off a block at a time first.
  // (Overwriting a whole powered track in one go can crash the server.)
  const pts = (MANIFEST.power ?? []).map(([px, py, pz]) => {
    const [qx, qz] = turn(px, pz, rot, n);
    return { x: ox + qx, y: oy + py, z: oz + qz };
  });
  let removed = 0;
  if (pts.length) {
    const xs = pts.map((p) => p.x), zs = pts.map((p) => p.z);
    const area = `rb_power_${system.currentTick}`;
    await tm.createTickingArea(area, {
      dimension: dim,
      from: { x: Math.min(...xs), y: oy, z: Math.min(...zs) },
      to: { x: Math.max(...xs), y: oy, z: Math.max(...zs) },
    });
    try {
      for (const at of pts) {
        const b = dim.getBlock(at);
        if (b?.typeId === "minecraft:redstone_block") {
          b.setType("minecraft:stone");
          removed++;
          await system.waitTicks(1);
        }
      }
    } finally {
      tm.removeTickingArea(area);
    }
    await system.waitTicks(2);
  }
  if (removed) {
    say(player, `switched off ${removed} old track power blocks`);
    await system.waitTicks(20);
  }
  let done = 0;
  for (const t of MANIFEST.tiles) {
    const [tx, tz] = tileOrigin(t, rot, n);
    const sx = rot === 90 || rot === 270 ? t.sz : t.sx;
    const sz = rot === 90 || rot === 270 ? t.sx : t.sz;
    const loc = { x: ox + tx, y: oy + t.dy, z: oz + tz };
    const id = "rb_place";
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
  // hanging lanterns in a piece's top layer hang from the piece above, which came later: set them now
  const groups = new Map();
  for (const [hx, hy, hz, name, states] of MANIFEST.hang ?? []) {
    const [qx, qz] = turn(hx, hz, rot, n);
    const at = { x: ox + qx, y: oy + hy, z: oz + qz };
    const key = `${Math.floor(at.x / 64)},${Math.floor(at.z / 64)}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push([at, name, states]);
  }
  for (const [key, list] of groups) {
    const [gx, gz] = key.split(",").map(Number);
    const area = `rb_hang_${gx}_${gz}`;
    await tm.createTickingArea(area, { dimension: dim, from: { x: gx * 64, y: oy, z: gz * 64 }, to: { x: gx * 64 + 63, y: oy, z: gz * 64 + 63 } });
    try {
      for (const [at, name, states] of list) {
        try {
          dim.getBlock(at)?.setPermutation(BlockPermutation.resolve(name, states));
        } catch {
          // leave it
        }
      }
    } finally {
      tm.removeTickingArea(area);
    }
    await system.waitTicks(2);
  }
  // blocks that need the game to update them after placing (a bubble column starts from its soul sand)
  for (const [rx, ry, rz, name] of MANIFEST.refresh ?? []) {
    const [qx, qz] = turn(rx, rz, rot, n);
    const at = { x: ox + qx, y: oy + ry, z: oz + qz };
    const area = `rb_refresh_${system.currentTick}`;
    try {
      await tm.createTickingArea(area, { dimension: dim, from: at, to: at });
      const blk = dim.getBlock(at);
      blk?.setType("minecraft:stone");
      await system.waitTicks(2);
      blk?.setType(name);
      await system.waitTicks(10);
    } catch (err) {
      console.warn(`${TAG}|refresh failed: ${err}`);
    } finally {
      if (tm.hasTickingArea(area)) tm.removeTickingArea(area);
    }
  }
  // one villager per cottage bed, so the village is lived in and the job blocks give trades
  say(player, "lanterns set");
  let villagers = 0;
  let animals = 0;
  const vpts = [...(MANIFEST.villagers ?? []).map((v) => [...v, "minecraft:villager_v2"]), ...(MANIFEST.mobs ?? [])].map(([vx, vy, vz, type]) => {
    const [qx, qz] = turn(vx, vz, rot, n);
    return { x: ox + qx + 0.5, y: oy + vy, z: oz + qz + 0.5, type };
  });
  if (vpts.length) {
    const xs = vpts.map((p) => Math.floor(p.x)), zs = vpts.map((p) => Math.floor(p.z));
    const area = `rb_village_${system.currentTick}`;
    let timer;
    const timeout = new Promise((_, rej) => (timer = system.runTimeout(() => rej(new Error("village area did not load")), 600)));
    try {
      await Promise.race([
        tm.createTickingArea(area, { dimension: dim, from: { x: Math.min(...xs), y: oy, z: Math.min(...zs) }, to: { x: Math.max(...xs), y: oy, z: Math.max(...zs) } }),
        timeout,
      ]);
      await system.waitTicks(20);
      for (const p of vpts) {
        const at = { x: p.x, y: p.y, z: p.z };
        try {
          if (dim.getEntities({ location: at, maxDistance: p.type === "minecraft:villager_v2" ? 2 : 0.6, type: p.type }).length === 0) {
            dim.spawnEntity(p.type, at);
            if (p.type === "minecraft:villager_v2") villagers++;
            else animals++;
          }
        } catch (err) {
          console.warn(`${TAG}|villager failed: ${err}`);
        }
      }
    } catch (err) {
      say(player, `villagers skipped: ${err}`);
    } finally {
      system.clearRun(timer);
      if (tm.hasTickingArea(area)) tm.removeTickingArea(area);
    }
  }
  if (villagers || animals) say(player, `${villagers} villagers and ${animals} animals moved in`);
  const [sx, sz] = turn(MANIFEST.start[0], MANIFEST.start[2], rot, n);
  say(player, `done. ${MANIFEST.startLabel ?? "Start"}: ${ox + sx} ${oy + y0 + MANIFEST.start[1]} ${oz + sz}`);
}

system.afterEvents.scriptEventReceive.subscribe((e) => {
  const key = e.id.endsWith(":place") ? e.id.slice(0, -":place".length) : undefined;
  const build = key ? BUILDS[key] : undefined;
  if (!build) return;
  LABEL = build.label;
  TAG = key.toUpperCase();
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
    return say(player, `didn't understand "${e.message}". Try: /scriptevent ${key}:place   or   /scriptevent ${key}:place ~ ~ ~ 90   or   /scriptevent ${key}:place 100 64 -200`);
  }
  busy = true;
  place(build, player, dim, x, y, z, rot)
    .catch((err) => say(player, `failed: ${err}`))
    .finally(() => (busy = false));
});
