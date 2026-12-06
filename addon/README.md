# Realm Builds add-on

One behavior pack with every build. Import `release/RealmBuilds-v2.3.0.mcpack`, turn it on (cheats on), then:

- `/scriptevent skullmtn:place` Skull Mountain (see ../skull_mountain)
- `/scriptevent castle:place` Royal Castle (see ../castle)
- `/scriptevent wizard:place` Wizard's Tower (see ../wizard)
- `/scriptevent shire:place` Hobbit Village (see ../hobbit)
- `/scriptevent mobfarm:place` Mob Farm (see ../mobfarm)

It replaces the old SkullMountain pack (same pack ID), so remove that one from the world first.

Build: `python addon/build_addon.py <work dir> addon/release [--reuse]`
