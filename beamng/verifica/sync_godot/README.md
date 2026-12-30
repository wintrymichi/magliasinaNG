# The edits made in Godot, tried in BeamNG

The four edits of the panel's test (a street lamp moved with its light, a tree deleted, 80 points of the ground raised, a
house added from a `.glb`), all in tile 18_10 of zone ti_0_0, on the main PC with the map installed there. Two starts of the
game, without and with the files `shared/sync.py to-beamng` wrote: five pictures each, the height of the ground at the 80 points
and a grid of rays round the house.

- `make_kit.py <map> <overlay>` writes `patch.json` (only the bytes that differ, no map in git) and `plan.json`.
- `kit.ps1` on the PC: `prep`, `mods`, `use before`, `run before`, `use after`, `run after`, `clean`. It stops when the game runs, when the
  installed zone is another version, or when a file of the player lies where it would write.
- Expected: ground within one height step (0.053 m) of `published` in the first run and of `edited` in the second; the house in
  the second only, with collision; the lamp 2.2 m further and lit there at night; the aspen gone.

## Result (2026-12-30, BeamNG 0.41.0.0.332972, map `ticino-next`)

All four edits are in the game, and nothing failed to load. Ground: 80 points within 0.004 m of the edited heights, collision within
0.016 m. The house is there with collision, the aspen is gone, the lamp stands and shines in its new place. Two faults of where the edits
had been put, not of the files: the raised ground came through half of the road beside it, and the house (flat foot, on a slope) hung by
3.3 m on one side. The panel's brush now leaves the ground under roads alone and the panel tells how far a new house hangs
(`godot/game/tests/panel/roads_test.gd`). The camera `casa_vicina` looks into a neighbour's wall: move it before the next use.
