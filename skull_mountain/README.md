# Skull Mountain (test build)

A ring of eight snowy peaks around a tall dark central mountain. A giant white skull sits set into the summit:
the hillside rises behind it and a garden plateau at mouth level surrounds it, with deep dark eye sockets, scowling brows, cheekbone arches, sutures and fangs. Below the mouth the
mountain falls away in a sheer, overhung, craggy drop with rock spires. The plateau has four lit cottages, paths,
flower beds and lamp posts. A road runs through a gap in the ring to a base camp, and a
powered mine-cart track climbs from the camp to the skull's mouth.

## Files

| File | What it is |
|---|---|
| `release/SkullMountain-v1.5.0.mcpack` | Behavior pack that places the build anywhere with one command |
| `previews/` | Pictures rendered from the generator (top view, views, skull face, floor plans, side cut, track profile) |

## In the test world

- Spawn is at X -44, Z -107. The range is centred at **X -44, Z -357**, 250 blocks north. Walk north and you reach the road.
- **Base camp and cart station:** X -42, Y 64, Z -257. Put a minecart on the rail by the stone-brick block, get in, and press the button on top of that block.
- The ride takes about 49 seconds and ends on floor 1 inside the skull, around X -56, Y 214, Z -331.

## The skull

| Floor | Height above the jaw | What's there |
|---|---|---|
| 1, mouth | walk level +13 | Main hall, red carpet to the mouth, quartz and gold columns, chandeliers, hay-and-gold dragon nest, cart station |
| 2, eyes | +27 | Library walls, reading rug, enchanting table, soul lanterns, both eye bays open to the outside |
| 3, vault | +44 | Enclosed under the dome: gold hoard piles, chests, gold throne facing the stairs, chandeliers |

- The mouth opening is 25 wide and 10 tall. Each eye is about 14 wide and 12 tall. A full-size End dragon with a rider is about 7 wide and 8 tall.
- A square staircase climbs around a 5×5 quartz and gold pillar: flights of up to 5 steps, a landing at each corner, railings on the outside.
- Every indoor spot is lit (gold chandeliers, glowing floor tiles, hidden light in the eye bays so the sockets stay dark), so monsters can't spawn inside.

## The track

- 405 rails rising 150 blocks, with 4 corners. Every straight and climbing rail is powered.
- About half runs in mine-shaft tunnels with spruce frames, lanterns and cobwebs. The rest runs on open rock ledges with fence railings, plus a few wooden trestles.
- Redstone blocks under the rails keep them powered, so no levers are needed.

## Placing it in another world

1. Import `SkullMountain-v1.5.0.mcpack` and turn it on in the world's **Behavior Packs**.
2. Turn on cheats.
3. Stand where the centre should go and run `/scriptevent skullmtn:place`. You can also run `/scriptevent skullmtn:place <x> <y> <z> [rotation]`, where y is the ground height. `~` works for any of x, y and z.
4. Rotation `0` puts the road on the south side. `90`, `180` and `270` turn the whole build clockwise.
5. Placement takes about 2 minutes.

The build only writes the mountains themselves: their feet reach 40 blocks below the ground level you place it at and fade out into the surrounding land with a ragged edge. Inside the ring of peaks it replaces everything, from 40 blocks below the ground up to the mountain tops. Make a backup first. Remove the pack afterwards: the build stays.

## Regenerating

```
python build_pack.py <work dir> <release dir>    # generator + pack
python render.py <work dir>/gen previews         # pictures
```

## v1.5.0 (final polish)

- The ring of peaks is closed all the way round; the road runs through a lantern-lit stone-brick tunnel.
- The cart station sits in an enchanted dale: fireflies, flowering azaleas, moss, mushrooms and a lily pond.
- The plateau village has 8 cottages (13 beds), a different job block in each, a well with a bell, 3 fenced
  farms, paths and small touches. The placer adds one villager per bed.
- Skull floor 3: a crafting and storage hall (every work station, chests, an ender chest, a level-30
  enchanting table with 15 bookshelves) and 3 grand bedrooms.
- Outdoor areas are lit with hidden light blocks instead of lamp posts.
- Rock spires grow from the real ground, keep their distance and are rugged; floating rock is removed.
