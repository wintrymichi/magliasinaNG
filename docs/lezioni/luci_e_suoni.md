# Night lights and sounds

Street lamp lights and ambient sounds.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Night lights

- The street lamps' lights were PointLights of 14 m radius under a head 8.4 m up, one lamp every 30 m: the road was lit
  only in a pool under each lamp (michi, 2026-10-21, "la strada non si vede"). Italy lights its road lamps with a
  SpotLight aimed down (rotationMatrix [1,0,0, 0,0,-1, 0,1,0]; s_lamp_post_street_single_01 1500 lm, range 30,
  inner/outer 100/140; highway 7500 lm from 12 m), brightness = lumen/5000, nightLight "1", isEnabled false.
  Read Italy's values from `content/levels/italy.zip` on the PC before guessing a light's numbers.
- Calibrating lights live in the game without a build: a GE extension in the user folder
  (`lua/ge/extensions/<name>.lua`), michi pastes one console line, it swaps the lights, takes one screenshot per variant
  (`require("screenshot").createScreenshotTracked`) into `screenshots/` and writes a report; read them through the
  approved user folder. In 0.40 `getObjectsByClass("PointLight")` returned nothing and `getField("nightLight")` did not
  match: list lights with `scenetree.findSubClassObjects("LightBase")` as core_environment does (two wasted rounds).
  A file-polling "run any Lua" hook in the game was refused by the permission check: keep the test fixed.
- In a night view from above, the big white cone was the player car's headlights, not a lamp: turn them off first.
- Spot lumen barely changed the picture (3000 vs 6000 alike); range and cone width did.
- fuel_stations.LIGHT (the canopy lights) is defined but never placed: the v3.0.40 zip has no light but the lamps'.
- The Ticino's towns were dark at midnight (Bellinzona, 2026-12-23) with every lamp in place: 28 posts and 28 SpotLights
  within 200 m of the crossing (11689, 23081) in the slice, about 21 lights per km of town road in ti_1_3, ti_m1_0 and
  ti_0_m1 alike, and the same density as v3.5 where the two overlap. The game lists the nightLight objects ONCE, at the
  start of the level ("Registered N night lights" in beamng.log: 2,182 in the Malcantone, 0 in every Ticino log), and
  switches only that list; streamed lights come later with isEnabled false and stay off. ticino/lamps.lua switches the
  live ones now (the 200 nearest within 600 m, no shadows, settings "nightLamps"). Whatever the game registers at level
  start must be done by the streamer for streamed objects. Seen lit in the game (Caslano 112, Bellinzona 200, no fps lost).
  The windows and signs (nightEmissive, also 0 registered) get their instance colour from objects.lua and lamps.lua.
- Caslano is in zone ti_0_m1 (x -3390..4290, y -8571..-891), not in ti_m1_0.

## Sounds

- Event names copied from an old forum list (BeamNG 0.2x: `Church_Bells_01`, `Jungle Rock>River Large 01`, Italy
  `Water QP04`...) do not exist in 0.40, and a whole feature (bells on the hour, birds/crickets by time of day with a
  mod Lua) was built on them and thrown away. Check the event list of the installed game (`dati/ambient_events.json`)
  before designing around a sound. 0.40 ambient events: `Ambient>Water>River/Waves/Waterfall`, `Roomtones>*`, `Wind>*`.
- Never rerun `ambient_sounds.py --scan` on 0.40: it finds no paths in the trie bank and would overwrite the
  hand-written `ambient_events.json` with an empty list.
- An FMOD event fixes its own range and looping (`isLooping`, `maxDistance` of the SFXEmitter do nothing with `track`);
  a 2D event (or a roomtone that may be one) placed as an emitter is heard everywhere at full volume. Turn such a
  sound on only after listening in the game (the "use" entry of `ambient_events.json`).
- The cloud container cannot reach documentation.beamng.com or the game files (proxy 403): get facts about the game
  from the PC (the integrator's RC session), not from guesses.
- Main roads without lamps (michi, 2027-01-01, photos of Cappella Agnuzzo, Magliaso - Ponte Tresa, Madonna del Piano): OpenStreetMap
  has 901 lamps for all of Ticino, and the rule of `photo_details` wants 8 buildings within 80 m, so a road along the railway or with
  houses on one side stayed dark (Cappella Agnuzzo: none on 500 m). The step `road_lamps` closes that on finished zones: ti_0_0 had
  10.3 km of 19.0 km lit main road without a lamp within 42 m, now 66 m; 248 lamps, 40 s, a second run adds none.
- Most places refused were refused for furniture (252 tries) and height (122): a guard rail stands where the lamp would, so the lamp
  tries 1.1, 1.7 and 2.4 m beyond the edge before it gives up.
- Petrol stations had no light at all: `road_lamps` hangs lights under the canopies and one at each price board (18 in ti_0_0).
- The sodium orange of every lamp was a guess. Each village has one colour now; the places seen on photos are in `dati/lamp_places.json`.
- `lamps.sample` returns None for a road with one point (it stopped the round of 2027-01-02, docs/lezioni/muri.md, last entry).
