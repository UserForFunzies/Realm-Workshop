# Royal Castle

A walled medieval town around a royal castle, placed with the **Realm Builds** add-on:

```
/scriptevent castle:place                 centre on where you stand, gate facing south
/scriptevent castle:place 90              turned: 0 south, 90 west, 180 north, 270 east
/scriptevent castle:place <x> <y> <z> [rot]   y = the ground height; ~ works
```

It takes about 2 minutes. Chat counts the pieces, then "villagers and animals moved in", then gives the bridge position.

## What's in it

- **Moat and bridge:** a 12-wide water moat all the way round. A stone arched bridge with lamp posts and a timber drawbridge section crosses it to the gatehouse, which has two big towers and two portcullises.
- **Outer wall:** 20 high with a crenellated walkway, 19 round towers with slate roofs, and stairs up to the walk.
- **Town (outer ward):**
  - Roads: a ring road inside the wall, a middle street, a ring road along the inner wall, and cross streets on a grid. The main avenue runs from the gate to the inner gate, and alleys split the blocks.
  - **Aqueduct:** a raised stone channel on arches above the middle street circles the whole town. Two feeders cross to the inner wall and pour through it as waterfalls into the courtyard canals.
  - **South quarter:** two market squares with fountains, striped market stalls and a bell; the pub (bar, kegs, tables, fireplace, rooms upstairs); the inn; and shops along the avenue.
  - **East quarter:** the smithy (open forge with a lava hearth, blast furnaces, anvils, smithing table and grindstone) and craftsmen's shops.
  - **West quarter:** houses and a stone church with stained glass, pews, an altar and a bell tower.
  - **North quarter:** fenced crop fields with water channels and scarecrows, barns with animal pens (cows, sheep, pigs, chickens), and orchards with beehives.
  - About 54 timber-framed houses and 60 shops. Every one of the 13 villager job blocks appears several times, and there are about 140 beds. 48 villagers, the farm animals and 2 iron golems are added when you place it.
- **Inner wall:** 24 high, with towers and its own gatehouse.
- **Courtyard:**
  - A gold-trimmed promenade from the inner gate to the keep, with a stone arched bridge over the canal.
  - An east–west canal fed by the waterfalls, crossed by two north–south canals, with grand fountains where they meet and wooden footbridges.
  - Hedged garden squares with flower beds, oak and cherry trees, and knight and dragon statues. Cherry groves beside the keep.
- **The royal keep:**
  - **Great hall:** two rows of quartz and gold columns, a red carpet to a raised quartz dais, and a gold throne. Behind the throne is a dragon mosaic in a gold frame. There are knight statues along the carpet, wool tapestries and tall stained-glass windows, plus grand gold chandeliers.
  - **Upper floor:** a library with a level-30 enchanting table ringed by 15 bookshelves, a banquet hall with a long candle-lit table, and two royal bedchambers.
  - **Roof deck:** crenellated, with a slate gable roof over the middle.
  - **Front:** buttresses, stained-glass windows, a rose window, banners, a balcony, and dragon statues on the grand quartz stairs.
  - **Two dragon towers** rise to about 80 blocks. Each has a staircase inside to every floor and an open roost at the top. The roosts have 11-wide, 13-tall arches on three sides, a hay nest and gold.
- **Lighting:** every spot inside the walls is lit (lanterns, chandeliers and hidden light blocks), so monsters can't spawn.

## Size and placing

- The build is 352 × 352 blocks, about 175 blocks from the centre to the edge.
- Inside that square it levels the land to the height you place it at. Blocks below that height down to 12 under are replaced with dirt and stone, and everything above is cleared up to 70 blocks.
- A short grass bank meets the surrounding land.
- Back up the world first.

## Regenerating

```
python castle/gen.py <out dir>                      # the castle only
python castle/render.py <out dir> castle/previews   # pictures
python addon/build_addon.py <work> <release> --reuse
```
