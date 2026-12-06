// Workshop dev tools: only used on the sandbox server, never shipped to the Realm.
// Console: scriptevent ws:<command> <args>. Results are logged as lines starting with "WS|".
import { BlockPermutation, system, world } from "@minecraft/server";
import { SAMPLES, SPOTS, START, TRACK } from "./testdata.js";
import { MOBTEST } from "./mobtest.js";

const out = (...parts) => console.log(["WS", ...parts].join("|"));
const ov = () => world.getDimension("overworld");

const NOT_GROUND = /leaves|_log$|_wood$|stem$|vine|short_grass|tall_grass|fern|flower|tulip|orchid|allium|bluet|daisy|poppy|dandelion|cornflower|lily|rose|peony|lilac|sunflower|bush|sapling|snow_layer|mushroom|sugar_cane|bamboo|pumpkin|melon|cactus|azalea|dripleaf|petals|moss_carpet|web|torch|seagrass|kelp|leaf_litter|cocoa|propagule|roots$|firefly|wildflowers|cactus_flower|tea/;

let areaSeq = 0;
async function withArea(id, x0, z0, x1, z1, fn) {
  const mgr = world.tickingAreaManager;
  const name = `${id}_${areaSeq++}`;
  const opts = { dimension: ov(), from: { x: x0, y: 64, z: z0 }, to: { x: x1, y: 64, z: z1 } };
  let timer;
  const timeout = new Promise((_, rej) => (timer = system.runTimeout(() => rej(new Error(`ticking area ${name} timed out`)), 1200)));
  try {
    await Promise.race([mgr.createTickingArea(name, opts), timeout]);
  } finally {
    system.clearRun(timer);
  }
  try {
    return await fn();
  } finally {
    if (mgr.hasTickingArea(name)) mgr.removeTickingArea(name);
    await system.waitTicks(2);
  }
}

// Height scan: for every column, the topmost block and the natural ground under trees/plants.
async function scan(x0, z0, x1, z1) {
  const pal = new Map();
  const idx = (id) => {
    let i = pal.get(id);
    if (i === undefined) {
      i = pal.size;
      pal.set(id, i);
      out("PAL", i, id);
    }
    return i;
  };
  const T = 128;
  const dim = ov();
  for (let tz = z0; tz <= z1; tz += T) {
    for (let tx = x0; tx <= x1; tx += T) {
      const ex = Math.min(x1, tx + T - 1), ez = Math.min(z1, tz + T - 1);
      await withArea("ws_scan", tx, tz, ex, ez, async () => {
        await new Promise((res) => {
          system.runJob(
            (function* () {
              for (let z = tz; z <= ez; z++) {
                const row = [];
                for (let x = tx; x <= ex; x++) {
                  let top;
                  try {
                    top = dim.getTopmostBlock({ x, z });
                  } catch {
                    top = undefined;
                  }
                  if (!top) {
                    row.push("-");
                    continue;
                  }
                  let g = top, n = 0;
                  while (NOT_GROUND.test(g.typeId) && n < 48) {
                    const b = g.below();
                    if (!b) break;
                    g = b;
                    n++;
                  }
                  row.push(`${top.y},${idx(top.typeId.replace("minecraft:", ""))},${g.y},${idx(g.typeId.replace("minecraft:", ""))}`);
                }
                out("ROW", z, tx, row.join(" "));
                yield;
              }
              res();
            })(),
          );
        });
      });
      out("TILE", tx, tz, "done");
    }
  }
  out("SCAN", "done");
}

// Compare sampled blocks with what the generator expects.
async function check() {
  const dim = ov();
  let ok = 0, bad = 0, unloaded = 0;
  const wrong = new Map();
  const T = 64;
  const groups = new Map();
  for (const s of SAMPLES) {
    const k = `${Math.floor(s[0] / T)},${Math.floor(s[2] / T)}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(s);
  }
  for (const [k, list] of groups) {
    const [gx, gz] = k.split(",").map(Number);
    await withArea("ws_check", gx * T, gz * T, gx * T + T - 1, gz * T + T - 1, async () => {
      for (const [x, y, z, name] of list) {
        const b = dim.getBlock({ x, y, z });
        if (!b) {
          unloaded++;
          continue;
        }
        if (b.typeId === name) ok++;
        else {
          bad++;
          const key = `${name} -> ${b.typeId}`;
          wrong.set(key, (wrong.get(key) ?? 0) + 1);
        }
      }
    });
  }
  out("CHECK", `ok=${ok}`, `bad=${bad}`, `unloaded=${unloaded}`);
  for (const [k, v] of [...wrong].sort((a, b) => b[1] - a[1]).slice(0, 15)) out("MISMATCH", v, k);
  out("CHECK", "done");
}

// Light test: every sampled indoor spot must have block light of at least 1 (no monster spawns).
async function light() {
  const dim = ov();
  const T = 64;
  const groups = new Map();
  for (const s of SPOTS) {
    const k = `${Math.floor(s[0] / T)},${Math.floor(s[2] / T)}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(s);
  }
  let ok = 0, dark = 0, min = 99;
  const hist = new Map();
  for (const [k, list] of groups) {
    const [gx, gz] = k.split(",").map(Number);
    await withArea("ws_light", gx * T, gz * T, gx * T + T - 1, gz * T + T - 1, async () => {
      for (const [x, y, z] of list) {
        const l = dim.getLightLevel({ x, y, z });
        hist.set(l, (hist.get(l) ?? 0) + 1);
        min = Math.min(min, l);
        if (l >= 1) ok++;
        else {
          dark++;
          if (dark <= 10) out("DARK", x, y, z);
        }
      }
    });
  }
  out("LIGHT", `ok=${ok}`, `dark=${dark}`, `min=${min}`, JSON.stringify([...hist].sort((a, b) => a[0] - b[0])));
  out("LIGHT", "done");
}

// Mob farm test: spawn zombies on the platforms, watch them reach the pit, check their health,
// then kill them and count the loot that the hoppers move into the chests.
async function mobtest() {
  const dim = ov();
  const { spawns, chests, box, lift, down, dry } = MOBTEST;
  await withArea("ws_mob", box[0], box[1], box[2], box[3], async () => {
    if (lift) {
      const pig = dim.spawnEntity("minecraft:pig", { x: lift[0] + 0.5, y: lift[1], z: lift[2] + 0.5 });
      const b0 = dim.getBlock({ x: lift[0], y: lift[1], z: lift[2] });
      out("MOB", "lift block", b0?.typeId);
      for (let t = 0; t < 6; t++) {
        await system.waitTicks(40);
        out("MOB", "pig in lift", `t=${(t + 1) * 2}s`, `y=${Math.floor(pig.location.y)}`);
      }
      pig.remove();
    }
    if (down) {
      const pig = dim.spawnEntity("minecraft:pig", { x: down[0] + 0.5, y: down[1], z: down[2] + 0.5 });
      for (let t = 0; t < 6; t++) {
        await system.waitTicks(40);
        out("MOB", "pig in drop column", `t=${(t + 1) * 2}s`, `y=${Math.floor(pig.location.y)}`);
      }
      pig.remove();
    }
    if (dry) {
      await system.waitTicks(100);
      const wet = dry.filter(([x, y, z]) => dim.getBlock({ x, y, z })?.typeId === "minecraft:water");
      out("MOB", "water outside the columns:", wet.length, wet.slice(0, 5).map((p) => p.join(",")).join(" "));
    }
    const mobs = spawns.map(([x, y, z], i) => {
      const e = dim.spawnEntity("minecraft:zombie", { x: x + 0.5, y, z: z + 0.5 });
      return { e, i, from: y };
    });
    for (let t = 0; t <= 60; t += 10) {
      await system.waitTicks(200);
      out("MOB", `t=${t + 10}s`, mobs.map(({ e }) => (e.isValid ? `${Math.floor(e.location.y)}/${e.getComponent("minecraft:health")?.currentValue}` : "dead")).join(" "));
    }
    let atPit = 0;
    for (const { e } of mobs) {
      if (!e.isValid) continue;
      if (e.location.y < box[4]) atPit++;
      e.kill();
    }
    out("MOB", "alive in pit", atPit, "of", mobs.length);
    await system.waitTicks(200);
    let items = 0;
    for (const [x, y, z] of chests) {
      const inv = dim.getBlock({ x, y, z })?.getComponent("minecraft:inventory")?.container;
      if (!inv) continue;
      for (let i = 0; i < inv.size; i++) {
        const it = inv.getItem(i);
        if (it) {
          items += it.amount;
          out("MOB", "chest item", it.typeId, it.amount);
        }
      }
    }
    out("MOB", "items in chests", items);
  });
  out("MOB", "done");
}

// Which edge of the block does an open trapdoor's panel sit on, for each direction value?
async function trapprobe() {
  const dim = ov();
  const base = { x: 0, y: 200, z: 0 };
  await withArea("ws_trap", -2, -2, 8, 2, async () => {
    for (let d = 0; d < 4; d++) {
      for (const up of [false, true]) {
        const at = { x: base.x + d * 2, y: base.y, z: base.z + (up ? 0 : 0) };
        dim.getBlock(at).setPermutation(BlockPermutation.resolve("minecraft:trapdoor", { direction: d, open_bit: true, upside_down_bit: up }));
        const hits = [];
        for (const [name, ox, oz] of [["W", 0.06, 0.5], ["E", 0.94, 0.5], ["N", 0.5, 0.06], ["S", 0.5, 0.94]]) {
          const h = dim.getBlockFromRay({ x: at.x + ox, y: at.y + 1.5, z: at.z + oz }, { x: 0, y: -1, z: 0 }, { maxDistance: 1.4 });
          if (h && h.block.y === at.y) hits.push(name);
        }
        out("TRAP", `direction=${d}`, `upside=${up}`, `panel on: ${hits.join(",") || "?"}`);
        dim.getBlock(at).setType("minecraft:air");
      }
    }
  });
  out("TRAP", "done");
}

// Ride test: an empty minecart is launched from the base station and followed until it stops.
async function cart(maxSeconds) {
  const dim = ov();
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
  for (const [x, , z] of TRACK) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z);
  }
  await withArea("ws_cart", x0 - 2, z0 - 2, x1 + 2, z1 + 2, async () => {
    const idx = new Map(TRACK.map((c, i) => [`${c[0]},${c[1]},${c[2]}`, i]));
    const startRail = dim.getBlock({ x: START[0], y: START[1], z: START[2] });
    out("CART", "start rail", startRail?.typeId, JSON.stringify(startRail?.permutation.getAllStates()));
    const kart = dim.spawnEntity("minecraft:minecart", { x: START[0] + 0.5, y: START[1] + 0.1, z: START[2] + 0.5 });
    await system.waitTicks(5);
    // a rider: ridden carts lose speed much more slowly than empty ones, like with a player
    const rider = dim.spawnEntity("minecraft:pig", { x: START[0] + 0.5, y: START[1] + 0.5, z: START[2] + 0.5 });
    const ok = kart.getComponent("minecraft:rideable")?.addRider(rider);
    out("CART", "rider", ok);
    await system.waitTicks(10);
    dim.getBlock({ x: START[0], y: START[1] - 1, z: START[2] })?.setType("minecraft:redstone_block");
    let best = 0, lastBest = 0, still = 0;
    for (let s = 0; s < maxSeconds * 2; s++) {
      await system.waitTicks(10);
      if (!kart.isValid) {
        out("CART", "cart gone");
        break;
      }
      const l = kart.location;
      const fx = Math.floor(l.x), fy = Math.floor(l.y), fz = Math.floor(l.z);
      let i;
      for (const dy of [0, -1, 1]) {
        i = idx.get(`${fx},${fy + dy},${fz}`);
        if (i !== undefined) break;
      }
      if (i !== undefined && i > best) best = i;
      if (s % 10 === 0) out("CART", `t=${s / 2}s`, `at ${fx} ${fy} ${fz}`, `track ${i ?? "off"}`, `best ${best}/${TRACK.length - 1}`);
      if (best >= TRACK.length - 2) {
        out("CART", "ARRIVED", `t=${s / 2}s`);
        break;
      }
      if (best === lastBest) still++;
      else still = 0;
      lastBest = best;
      if (still >= 16) {
        const c = TRACK[best];
        out("CART", "STALLED", `best ${best}`, `at ${fx} ${fy} ${fz}`, `rail ${c}`, dim.getBlock({ x: c[0], y: c[1], z: c[2] })?.typeId);
        for (let j = Math.max(0, best - 2); j <= Math.min(TRACK.length - 1, best + 3); j++) {
          const r = TRACK[j];
          const b = dim.getBlock({ x: r[0], y: r[1], z: r[2] });
          out("CART", "rail", j, r.join(" "), b?.typeId, JSON.stringify(b?.permutation.getAllStates()));
        }
        break;
      }
    }
    if (kart.isValid) kart.remove();
    if (rider.isValid) rider.remove();
  });
  out("CART", "done");
}

system.afterEvents.scriptEventReceive.subscribe((e) => {
  if (!e.id.startsWith("ws:")) return;
  const a = e.message.trim().split(/\s+/).filter(Boolean).map(Number);
  const cmd = e.id.slice(3);
  const run = async () => {
    if (cmd === "ping") out("PONG", world.getDefaultSpawnLocation().x, world.getDefaultSpawnLocation().y, world.getDefaultSpawnLocation().z);
    else if (cmd === "scan") await scan(a[0], a[1], a[2], a[3]);
    else if (cmd === "check") await check();
    else if (cmd === "light") await light();
    else if (cmd === "mobtest") await mobtest();
    else if (cmd === "trapprobe") await trapprobe();
    else if (cmd === "setblock") {
      const [x, y, z] = a;
      const id = e.message.trim().split(/\s+/)[3];
      await withArea("ws_set", x, z, x, z, async () => {
        const b = ov().getBlock({ x, y, z });
        b.setType(id);
        out("SET", x, y, z, ov().getBlock({ x, y, z }).typeId);
      });
    }
    else if (cmd === "cart") await cart(a[0] || 400);
    else out("ERR", `unknown command ${cmd}`);
  };
  run().catch((err) => out("ERR", `${cmd}: ${err}`));
});

out("READY");
