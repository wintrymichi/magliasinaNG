# The trees of Ticino

30 trees of 8 species and 3 bushes, made by scripts; no model of anyone else is used. The leaves and barks are CC0 photographs (`../CREDITS.md`).

| Step | Script | Result |
|---|---|---|
| 1 | `blender --background --python make_twigs.py -- <textures> <twigs>` | leafy branches modelled from single leaves, rendered from above: colour, normals, transparency |
| 2 | `python make_trees.py -- <trees> [variant ...]` | `<name>.tree`: bark tubes, coarse tubes and leafy cards (JSON header, then plain arrays: position, normal, tangent, uv, colour, anchor and rank, index) |
| 3 | `python make_bark.py <textures> <twigs> godot/game` | bark and leaf pictures of the game |
| 4 | `godot --path godot/game res://tools/build_trees.tscn -- --from=<trees> --pictures=<raw>` | `trees/mesh/<name>_<level>.res`, `trees/library.json`, and pictures of every tree from 8 sides and 3 heights |
| 5 | `python make_far.py <raw> godot/game` | the flat pictures for far away |

`python make_far_wood.py godot/game` makes the pattern of places of the far woods (`trees/far_wood.json`) and their crowns from above (`far_wood.webp`).
After a change of `make_trees.py` run 2, 4, 5 and `godot --headless --import`. `--only=<species>` in step 4 draws only that one's pictures; the others in `<raw>` stay. `<textures>` holds the unpacked downloads named in `../CREDITS.md`.

**Levels of detail.** Every leafy card has a rank. With the distance the shader shrinks the cards of high rank into their twig and makes the
others bigger, a few at a time, so no step is seen; a coarser mesh holds only the ranks that are still drawn where it begins (30 m,
50 m, 80 m), and from 50 m a card is two flat triangles. Mesh `_4` is the shadow: the cards of rank up to 0.30, 1.66 times bigger. From 112 to 140 m the flat picture takes over. For another engine: take the cards with rank up to 21 / distance and make
them `keep ** -0.33` times bigger (keep = the share that is drawn).

## Which model stands for which tree of the map

Where a tree stands and how tall it is comes from the map; `TreeLibrary.species_for()` chooses the species, always the same for the same spot. In
woods 70 % of the neighbours within 70 m are of one kind, and the slender variants `_f` and `_g` are used.

| Tree of the map | Below 750 to 950 m | Higher up |
|---|---|---|
| `tree_oak_*` | chestnut 50 %, oak 35 %, robinia 15 % | beech 60 %, birch 20 %, chestnut 20 % |
| `tree_beech_*` | chestnut 45 %, robinia 15 %, beech 40 % | beech 88 %, birch 12 % |
| `tree_aspen_*` | robinia 35 %, birch 65 % | birch |
| `tree_douglasfir_*` | spruce, few larches | larch up to 80 % at 1,800 m, else spruce |
| `holm_oak` | oak | oak |
| palms | palm (Trachycarpus) | palm |
| `cypress_tree` | cypress, 19 m at most | the same |
| any small broadleaf outside the woods, below 340 m | 7 % palms | |
| any broadleaf above 1,500 m | | larch and birch |

| `fluffy_bush`, `generibush`, `tree_*_bush_*` | hazel from 2.4 m, else laurel and bramble | the same |

## Hedges and plants in pots

`game/world/road_plants.gd` gives the packages' box hedges (`cypress_hedge_3m`) and the pots of the squares (`prop_piazza_tree_pot_*`, `prop_piazza_planter_*`)
new surfaces when a tile is loaded, in every zone and without a new export. Names, places and collisions stay. A connected row is one kind: laurel 42 %,
thuja 32 %, hornbeam 26 %, and box where it is lower than 1 m.

| Step | Script | Result |
|---|---|---|
| 1 | `blender --background --factory-startup --python make_plants.py -- <plants>` | `hedge.plant`, `tub.plant`, ... |
| 2 | `godot --headless --path godot/game -s res://tools/build_plants.gd -- --from=<plants>` | `trees/plants/*.res`, `surfaces.json` |

`game/tests/plants_look.tscn -- --out=<folder>` draws them all without a map. Their leaves come from `make_twigs.py` and `make_bark.py` like those of the trees.

## More than the map has

Nothing of this is in the packages, so every zone has it without a new export.

- **Younger trees** (`TreeLibrary._more_trees`): 35 % of the trees of a wood get a neighbour of half to 0.85 of their size. They are solid and break like the others.
- **Undergrowth** (`TreeLibrary.undergrowth`, drawn by `TreeField` up to 95 m): bramble, hazel, laurel, and small spruces from 1,000 m up. The car drives through it.
  Both stand only on the layers `ForestFloor*` and `BankWood` without `Verge`: in the zones looked at, roads and houses never lie on those.
- **Grass** (`game/world/grass_field.gd`, `game/shaders/grass.gdshader`): patches of 4 x 4 m modelled blade by blade in `make_grass.py`, made into
  meshes by `game/tools/build_grass.gd`. The layer of the ground says how high and how thick it grows (lawn, meadow, verge, ferns in the woods).
  A mask of each 64 m cell, made from the collision's triangles, keeps it off roads, houses and walls.
- **Tall grass** (third kind of patch, own row "Erba alta fuori dai paesi"): tufts with seed heads above the meadow's plants, in drifts. None within 10 m
  of a house's wall, where the meadow is a lawn of 11 cm; all of it from 24 m (`GrassField._lawn`). Lower and thinner over the last metre to the road,
  straw-coloured on slopes that look south. Costs 1.8 ms of the graphics card at 2560 x 1440 in the middle of the meadows (84 to 73 fps), 0.3 ms in Magliaso.

| Step | Script | Result |
|---|---|---|
| 1 | `blender --background --factory-startup --python make_grass.py -- <patches>` | `meadow_0.patch` to `wood_2.patch`, `tall_0.patch` to `tall_2.patch` |
| 2 | `godot --headless --path godot/game -s res://tools/build_grass.gd -- --from=<patches>` | `trees/grass/*.res` |
