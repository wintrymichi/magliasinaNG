**Nightly v3.5, the light map: untested build, not a release.** Two zips, BOTH go in `mods`:
`magliaso_pura_v3.5_nightly.zip` (the map) and `magliaso_pura_v3.5_nightly_skin.zip` (the cut slopes).
Disable every other Magliaso zip (v3.4, older nightlies, test overlays such as `zz_mng_*`) in the Mod Manager first,
and clear the game's cache once (launcher: Support Tools, Clear Cache): some textures kept their name but changed.

It is the nightly of 21 December made lighter for PCs with 16 GB of RAM. Nothing here was tested in the game yet: the
memory, frame rate and loading time still have to be measured.

**Lighter**
- The detailed shapes load in tiles around the car while you drive; far away a simple copy is always there.
- In a time trial only the surroundings of the race road load in detail.
- Far buildings and roads are drawn with one small blurred texture. They stay visible and are lit at night.
- Simpler collision shapes, for a shorter loading time.
- Gone: walls inside the roads, faces buried in walls and ground, duplicates, the empty parts of the texture sheets (almost half of all
  texture pixels, for the video memory).

**Better**
- Every spawn point has its own picture and a readable name.
- The edge of the asphalt slopes down to the ground instead of a sharp step (punctures on the Magliaso - Pura hairpins).
- Rock faces on the cut rock and bushes instead of the oversized cypress hedges.

**If something looks wrong:** open the console (GE Lua) and type `dump(magliaso_stream.status())`. To compare without the
loading in tiles: `magliaso_stream.setEnabled(false)`, and `magliaso_stream.setEnabled(true)` to turn it on again.
