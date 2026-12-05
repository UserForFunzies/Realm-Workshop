# Skull Mountain (test build)

A ring of eight snowy peaks around a tall dark central mountain, with a giant bone skull
coming out near the top. A road runs through a gap in the ring to a base camp, and a
powered mine-cart track climbs from the camp to the skull's mouth.

## Files

| File | What it is |
|---|---|
| `release/Skull-Mountain-Test.mcworld` | Copy of your world with the build already placed |
| `release/SkullMountain-v1.0.0.mcpack` | Behavior pack that places the build anywhere with one command |
| `previews/` | Pictures rendered from the generator (top view, views, skull face, floor plans, side cut, track profile) |

## In the test world

- Spawn is at X -44, Z -107. The range is centred at **X -44, Z -357**, 250 blocks north. Walk north and you reach the road.
- **Base camp and cart station:** X -42, Y 64, Z -257. Put a minecart on the rail by the stone-brick block, get in, and press the button on top of that block.
- The ride takes about 2 minutes and ends on floor 1 inside the skull, around X -56, Y 214, Z -331.
- Skull top is near Y 279.

## The skull

| Floor | Height above the jaw | What's there |
|---|---|---|
| 1, mouth | walk level +13 | Main hall, red carpet to the mouth, quartz and gold columns, chandeliers, hay-and-gold dragon nest, cart station |
| 2, eyes | +27 | Library walls, reading rug, enchanting table, soul lanterns, both eye bays open to the outside |
| 3, vault | +44 | Enclosed under the dome: gold hoard piles, chests, gold throne facing the stairs, chandeliers |

- The mouth opening is 25 wide and 10 tall. Each eye is about 14 wide and 12 tall. A full-size End dragon with a rider is about 7 wide and 8 tall.
- A spiral staircase (polished blackstone, gold edging) winds around a quartz and gold column from floor 1 to floor 3.

## The track

- 1,181 rails, rising 150 blocks.
- About half runs in mine-shaft tunnels with spruce frames, lanterns and cobwebs. The rest runs on open rock ledges with fence railings, plus a few wooden trestles.
- Powered rails sit on redstone blocks, so no levers are needed.

## Placing it in another world

1. Import `SkullMountain-v1.0.0.mcpack` and turn it on in the world's **Behavior Packs**.
2. Turn on cheats.
3. Stand where the centre should go and run `/scriptevent skullmtn:place`. You can also run `/scriptevent skullmtn:place <x> <y> <z> [rotation]`, where y is the ground height.
4. Rotation `0` puts the road on the south side. `90`, `180` and `270` turn the whole build clockwise.
5. Placement takes about 2 minutes.

The build is 448 × 448 blocks, so it overwrites everything in a 224-block radius, from 16 blocks below the ground up to about 216 above it. Make a backup first. Remove the pack afterwards: the build stays.

## Regenerating

```
python build_pack.py <work dir> <release dir>    # generator + pack
python render.py <work dir>/gen previews         # pictures
```
