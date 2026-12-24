# Variants of the streamer for the "pari" bench (shadow redraw round, 2026-12-22)

Each file goes to `<user>\ticino_stream_cfg.json` (stream.CFG_FILE, read after settings\ticino.json; delete it after
the runs). They need the Lua of branch `wt-perf` (or wherever these commits land): copy
`beamng/ticino/mod/lua/ge/extensions/ticino/*.lua` to `<user>\lua\ge\extensions\ticino\` as in lag_ab, step 3, and
remove that folder afterwards. Check beamng.log for the line `shadows: dynFlip ...`: it says what the run really used.
Fly `ticino_volo` twice per variant (compare the second, warm runs); for J/K/M also stand in Lugano
(`ticino_lugano_ai`): a dynamic object costs every frame, so the steady fps in a dense town is the other half of the
answer. Every file sets SLOW_FRAME_MS 45 so every frame over 45 ms has its slow-frame line (with "made dynamic N,
turned static M" and the tag `flip` in the counts lines).

| file | what it tests |
|---|---|
| E_base.json | defaults (the bar: round 4 E, ~460 frames over 50 ms, burst frame = Lua ~24 + RenderShadows ~20 + Render ~4) |
| J_dynflip.json | streamed objects (not the colliders) made dynamic, turned static in one frame every 2 s once within 3 tiles: does RenderShadows leave the burst frames (expected ~30 ms instead of ~50)? |
| K_dynflip_far.json | J + far ground, far trees, far houses dynamic for good (27 bursts a flight made only far shapes and still redrew the shadows) |
| L_dynflip_far_remake.json | K, but the static one is a NEW object of the loaded shape instead of setField('dynamic') (if J/K show the field flip does not take: fps in Lugano lower than E) |
| M_tutto_dinamico.json | every streamed object dynamic for good (the Malcantone's DYN_ALL): the 14 fps of Lugano (2026-10-30) were measured before the empty material blocks fix, so measure it again |
| N_dynflip_far_burst_piccoli.json | K with smaller, more frequent bursts (12 ms every 120 ms): once a burst no longer redraws the shadows, its own Lua is the frame |
| O_dynflip_far_segnaletica.json | K + road markings cast no shadow (flat paint on the road: nothing visible should change; check a screenshot) |
| P_dynflip_far_burst_minimi.json | K with bursts of 6 ms every 50 ms (near objects 12 ms): the same work a second, spread until no frame stands out |
| Q_dinamico_burst_minimi.json | the bursts of P with every object dynamic (M) |

Results of 2026-12-23 (frames.csv with dtRaw, second flight; frames over 20 / 33 / 50 ms, seconds over 33 ms, fps):

| variant | Manno - Agno - Magliaso (205 s) | Lugano (220 s) |
|---|---|---|
| Malcantone v3.5 | 694 / 145 / 41, 6.8 s, 61 | |
| E | 2331 / 617 / 28, 23.6 s, 89 | 2317 / 991 / 35, 37.5 s, 84 |
| J | 1861 / 470 / 25, 18.3 s, 89 | 1646 / 541 / 25, 20.7 s, 86 |
| K | 1137 / 392 / 22, 15.4 s, 92 | 1141 / 515 / 38, 20.4 s, 84 (one frame of 653 ms) |
| M | 1175 / 467 / 46, 18.9 s, 90 | 1199 / 551 / 67, 21.8 s, 83 |
| N (r2) | 1352 / 150 / 27, 6.9 s, 93 | 1402 / 145 / 40, 7.3 s, 85 |
| P (r2) | 419 / 52 / 13, 2.6 s, 98 | 654 / 69 / 16, 3.7 s, 88 |
| Q (r2) | 416 / 54 / 15, 2.7 s, 98 | 812 / 90 / 13, 4.5 s, 85 |

P is the default since 2026-12-23 (E_base.json now spells the old defaults out; the files J to O were written against them). In r2 its queue was shorter than E's, and
three pairs of screenshots showed the same objects. Every variant with dynamic objects has one frame of 330 to 810 ms in
the first second of the Lugano flight (the jump to the free camera), none over 130 ms after it.

Two flights of one variant differ by about 5 % over 20 and 33 ms. The mean fps and the frames over 50 ms look better than
the Malcantone's while four times as many frames are over 33 ms: that is the stutter one sees.

Frames that are not the terrain swap (2026-12-23, not flown yet; the reading of the numbers is in docs/lezioni/ticino.md,
"Long frames with no work of the streamer"):

| file | what it tests |
|---|---|
| R_letture_prima.json / R_letture_nuove.json | tile files decoded whole in one frame, the old tree parser, no DDS in the warm-up / the new defaults |
| S_castelli_prima.json / S_castelli_scaldati.json | first view of the castles of Bellinzona / the same with their seven shapes drawn at the start (texwarm.SHAPES) |
| S_castelli_senza_dds.json | the same first view without the DDS materials in the warm-up |

Read per run: mean fps, frames over 50 / 100 ms, the slow-frame lines by streamer act (burst / flip / near objects /
terrain swap) with their mean RenderShadows and Lua, the `dynamic N (M to turn static ...)` part of the counts lines.

The terrain window (2026-12-23, not flown yet): `T_finestra` today's block; `T_finestra_senza_ombre` the same without its
shadows; `T_finestra_512` a block of 768 m; `T_pezzi256` the ground drawn by 5 x 5 small blocks, one placed a frame, the
car on the hidden 1024 block; `T_pezzi256_insieme` / `T_pezzi512_insieme` a row placed in one frame (5 of 256 or 3 of 512
samples) with a hidden 512 block. Before a flight in the pieces modes: drop the car on the ground, drive 100 m, and look
at the ground's colours and the grass.

Heavy pieces and grass (2026-12-23, not flown yet; docs/lezioni/ticino.md, "Heavy pieces, sign pages and grass"):

| file | what it tests |
|---|---|
| U_pezzi.json | the new defaults |
| U_bosco_prima.json | the verge grass by whole tiles and forest frames of up to 30 ms of Lua, as before |
| U_bosco_passi30.json / U_bosco_passi8.json | grass in cells, with the old 30 ms / with 8 ms a frame (fewer long frames against more short ones) |
| U_insegne_prima.json | the shop signs' pages all in the frame of their shop front (with a new base they are DDS already; the old base is the real "before") |
| U_tipi_prima.json | without one material of every kind drawn at the start (the 188 ms of Render on the square of Mendrisio) |

The forest variants work on any base. The signs and the kinds need a base with `roll_mats.json` and `warm_shapes.json`; the
smaller pieces need a new slice (`region_slice.py --split-fine 0` for the old cut). Fly into Mendrisio from outside (start
at least 3 km away): at a spawn in the town the pieces come behind the pause. Read `slow object` lines, frames.csv over
33 / 50 / 100 ms, the slow-frame lines tagged `forest`, and the "GpuCull| registry" lines after a tile change.

`T_lontano_separato`: the far tiles that the window leaves are shown 3 frames before the swap, those it covers hidden 3
frames after it (against `T_finestra`): is the 80-106 ms of the swap frame the terrain, or the far tiles that change with it?

`V_mappa_dds`: the window's base colour map given as a finished BC7 DDS (bc7.lua) instead of a PNG that the game cooks
in the frame of the swap (43-48 ms, TextureCooker lines in beamng.log), against the defaults. Same colours to the eye?

## The terrain move without the hitch (2026-12-23)

`W_cache` flown at Magliaso (helper on, old exe, wall_ms, same session): the 6 moves 118-164 ms, mean 130 -> 73-105, mean 81;
shadows in that frame 87 -> 39, Lua 32 both; files cooked by the game 8 -> 0; same colours, also from above; fps, memory and
video memory the same. DEFAULT since then: `W_cache_spenta.json` is the old way. `W_cache_tenute`, same session: moves 61-72,
mean 66; shadows 24; 36 of 36 files kept; video memory 6116 MB against 6444. DEFAULT too. The W_ files name both switches,
so each stays what it was when flown. `W_cache_512`: 18 moves of 58 ms = 1044 ms a
lap, against 6 of 66 = 396 (W_cache 486, the old way 780). REJECTED, also with the textures kept (18 of ~42 = ~750).

Where the ~130 ms of a move go: 43-48 the base colour map cooked by the game, ~35 the ~41 other terrain textures read again
at every `terrainFile`, ~31 Lua (mostly `terrainFile` itself, which grows with the window's area). One variant for each part:

| file | what it tests | proof in beamng.log | expected |
|---|---|---|---|
| W_cache.json | the cooked map put in the game's own cache under its own name (tercache.lua), works with the helper on, old or new | with `"diagnostics": true` the line `terrain cache: nothing cooked by the game at this move` (only with `"stream": {"CACHE_CHECK": true}`: it lists the cache folder twice a move, not for timed flights); no `Texture added for packing` line within a second of a move | ~130 -> ~80 ms, same picture |
| W_cache_tenute.json | and the other terrain textures kept loaded by parked quads (terkeep.lua) | `terrain textures kept loaded: N of N files`; the swap's times against W_cache; the video memory (~170 MB more if nothing is shared) | up to 35 ms less, or nothing: not proven |
| W_cache_512.json | and a 512 window: rejected before only because each of its moves cooked a map too; the car at least ~96 m from the edge | as above | ~20 ms less a move, three times as many moves |
| W_cache_512_tenute.json | all three, only if the two above both help | | |

Start to measure after the line `terrain textures kept loaded`. Order: E_base (or the defaults of the day), W_cache, W_cache_tenute, W_cache_512, in the same PC session. Look at the ground from above
once in W_cache (a map the game does not take is BLACK from afar). Use the `wall_ms` column of frames.csv: the engine reads
its clock between the Lua and the render of a frame, so a frame of 31 + 80 ms was two rows of 40 and 80 in `ms`
(this is most likely the "38 ms frame before the swap"); the log line `window files: last frame ...` tells the rest.

## Every other long frame (2026-12-23, thread "Eliminare tutti gli scatti", from the logs and the simulator; not flown yet)

The terrain moves are 6 of the ~43 frames over 33 ms of a lap. These variants work on the others. Each logs every frame over
33 ms with its cause. Order: X_default, X_tutto, X_collisione, X_passi_piccoli, X_senza_collisione, then the rest; same PC
session, second flight of each. Best in a town (Lugano) and on the Magliaso lap.

| file | what it tests | in the simulator (Manno, 90 s, 33 m/s) |
|---|---|---|
| X_default.json | the defaults, with the 33 ms log | 48 collision rebuilds, 221 frames over 8 ms of Lua, 38 over 12 |
| X_collisione.json | objects.COL_AHEAD_M 160: collision cells along the way instead of the 3 x 3 square; FAR_ONCE: the far trees and houses are not worked out again at a terrain move | 20 rebuilds |
| X_passi_piccoli.json | smaller steps, a little more often: bursts of 4 ms every 34 ms, near objects 6 ms (the forest stays at 15 ms: every frame that touches it pays the engine again) | about 70 % fewer frames over 8 ms, half of those over 12; 8 % fewer objects made in the same time (look at the queue in the counts lines) |
| X_tutto.json | both | 22 rebuilds, the frames of X_passi_piccoli |
| X_senza_collisione.json | no collision cells at all: NOT for driving, only the most that X_collisione could ever give | |
| X_burst_diviso.json | BURST_SPLIT again: rejected on 2026-12-21, when every frame that made something also redrew the shadows (~20 ms); with dynamic objects it no longer does | 144 frames over 8 ms |
| X_flip_raro.json | objects turned static every 8 s instead of 2: is the flip frame (up to 400 objects and a shadow redraw) one of the long ones? | 12 flip frames instead of 45 |

Before X_collisione becomes the default: drive (not fly) over a bridge, along a wall and into a house, and turn round on the spot.

## Y_: work prepared or split over frames (2026-12-23, second round, simulator only)

Compare with X_default, same session, SLOW_FRAME_MS 33 in all.

- `Y_preparati`: everything below but the warm-up. Fly this one first; if it is better, the single ones say which part does it.
- `Y_bosco_pronto`: forest.PREPARE, the forest's tables and matrices made in quiet frames; the pass only makes the items.
- `Y_riquadro_diviso`: objects.SPLIT_MS, the work of a tile change in slices of 2 ms.
- `Y_scalda`: three ways of drawing (static shapes, forest items, water) shown once at the start. Fresh game session; look for
  "warm-up PATH_" in the log. A warm lap at Lugano was no better than a cold one, so expect little.

COL_AHEAD_M in X_collisione / X_tutto was flown without COL_HURRY_M: at 33 m/s and more the car could reach a cell not made yet.

## Z_: fewer objects alive in a town (2026-12-23, counted from the slice, not flown)

They need the tile files with the field "v" (view_dist.py): new slices have it; for an old one, `lugano_tiles_v.zip` over the
slice's `levels/ticino/tiles`. Without the field nothing changes. Along the Lugano lap (now 8,249 alive on average, 12,519 made):

- `Z_vista2`: objects.VIEW_K 2: 5,074 alive, 12,568 made, but 21 % more MB made while driving (4,529 against 3,739).
- `Z_vista3`: 5,943 alive. The careful one.
- `Z_vista2_case3`: also the real houses only to 3 tiles (1.2 km), the far houses beyond: 4,435 alive. Look at the houses at 1-2 km.

Look for things going or coming at 400-1,500 m. `../zip_store.py`: the same slice with its shapes stored, not deflated.
Flown 2026-12-23: no gain, closed.
- `Y_tieni`: the textures of roads, houses, walls and wear held from the start (texwarm.KEEP_MORE, 73 materials, 150 MB that we know
  plus 36 textures of the game's). For the single shapes that take 27-106 ms at the same place on every lap at Lugano.

`T_piu_X_tieni`: Y_piu_X and Y_tieni together. Fly it with the Lua of col_leak (2026-12-23, late), beside a Y_piu_X of the same Lua.
`T_avanti128`: the same with COL_AHEAD_M 128: in the replay 51 rebuilds of 21.6 ms against 49 of 23.2. Only if there is time.
`P_pronte`: Y_piu_X with objects.COL_PREPARE (collision pieces read in the frames that wait for the gate) and COL_HURRY_S 1.
`P_pronte_tieni`: the same with the textures of Y_tieni. Fly the one that matches the better of Y_piu_X and T_piu_X_tieni.

**The defaults changed (2026-12-23):** they are P_pronte's with VIEW_K 3 now, so X_default flies those. `D_prima` puts every changed field back to what it
was: fly it for a "before". The older variants name only some of the fields, so on this Lua they no longer mean what they did.

`S_strada250`: the defaults with the collision cells along the road (objects.COL_ROAD_M 250, COL_BRANCH_M 50; way.lua) instead of straight
ahead. Against X_default with the same Lua, at Lugano. Replay of the lap: 31-32 collision rebuilds against 50-52, each about 5 ms longer.
