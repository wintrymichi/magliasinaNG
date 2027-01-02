# Ticino (beamng/ticino): lessons

All of Ticino as one streaming level. Moved from the CLAUDE.md of branch `ticino` at the merge of main (2026-12-22).

## Tunnels (tunnels.py, finish step `tunnels`, 2026-10-26)

- The swissTLM3D tunnel lines of all of Ticino come from tunnels_ref.yml (beamng/ticino/dati/tunnels_tlm.json.gz): 436
  lines, 346 km. In the Malcantone level only the FLP Galleria del Vallone d'Agno (60 m, 2064,-54 -> 2091,0) joins
  the built meshes: Crespera has no track near it, the other road tunnels are in Italy or outside the network.
- A portal is "live" if a road or track mesh is there. Rail heads are 7 cm wide: a point-in-triangle test at the
  portal never hit one and the first run found no live portal. Tops.height takes the median rail-head z within 2.5 m.
- Holes are terrain layer 255 (no render, no collision). Anything that indexes a lookup table by layer crashes on it
  (render3d's layer colours did: IndexError 255). So the step runs last among the steps that touch the ground
  (after vineyards_ground). Steps that read layers (steep_skin, forest_mosaic, understory) must never run after it
  without handling 255. The assumed square convention (sample (r,c) owns [c..c+1] x [r..r+1]) is NOT checked in the
  game yet.
- The first tube had no straight walls: the inner sweep took ring[1:-1], so the vault started at the wall top and
  one saw the lake under it from inside. Sweep the whole ring.
- A yard of the roads group (mp_hard_bank of steep_yards, meshed on the DTM over the tube) stood inside the tube as a
  big curved grey sheet: the roads are cut too (in_volume only, so a road on top of the tube stays). Check the inside
  with a probe (points of every group inside the inner profile), not only with renders.
- In render3d the coarse far terrain (step > 1) spans the holes and draws a grey sheet through the tube that the game
  does not have. Lower it in the render script, as for the cut slopes.
- The camera "25 m out on the tangent" stood inside the bank: the track curves before the portal. Place cameras from
  the Tube's own stations.
- cut_meshes read every shape of the groups across the whole level (76 s for one tunnel). Skipping shapes whose
  position is more than SHAPE_REACH from a tube: 12 s.
- Importing config without MAGLIASO_ROOT made a folder "D:\beamng_magliaso" in beamng/pipeline (Windows paths taken as
  relative): export MAGLIASO_ROOT before any scratch import.
- In the game (laptop run 3) the vault stood bare behind the S headwall: the DTM's portal cuttings reach 4-8 m into
  the swissTLM3D tube and on the lake side the slope stands under the shell along the whole tunnel (holes there, the
  shell was what one saw). tunnels.mound raises the terrain over the tube (COVER_MIN over the shell, 1:1 down over
  MOUND_W, never over a road/track face beside it): shell points over the ground 38 -> 0, holes 100 -> 27. Raising
  vertices up to the headwall's back made the terrain and the hole caps in front of the face slope up into the
  opening (spikes on the track): only from the swissTLM3D portal in. A floor plate now covers the stretch under the
  headwall (one saw the lake through the holes beside the ballast). Check with a probe of shell points vs the
  terrain (square_height, holes skipped), not by eye.
- Laptop run 4: the headwalls stood on nothing on the lake side (ground 2.4 m under the floor beside the track, the
  wall's sides ended 0.6 m under it): a gap under the S portal at track level. Each side now goes FOOT under the
  lowest ground at its outer edge, with the triangle under the floor's edge closed.

- Galleria Vedeggio-Cassarate (zone ti_1_0, 2026-10-29, michi: "mi sembrava rotto"): swissTLM3D splits a tunnel's line
  wherever its class or a junction changes, and every piece was a tube of its own built only with a live portal. The
  29 m piece before the Cassarate portal had none: a 29 m gap in the tube, the main tube ending open in the hill. The
  portal's two one-way lanes (Einfahrt 15 m, Ausfahrt 11 m, 4.6 m apart) were two 6.6 m tubes standing in each
  other's lane. tunnels.chain joins pieces end to end (a node of two lines, or the straightest pair under CHAIN_TURN),
  makes two short lanes ending at portals PORTAL_SPAN apart one piece as wide as both (the whole tube takes the widest
  piece: Vedeggio-Cassarate is 9.2 m of carriageway now), and a branch left at a node of three lines (the 8 m service
  access) gets no portal at its joined end; open_junction takes out the faces of either tube standing in the other's
  clear space. A group of lines that meet is built when any of them has a live portal. All of Ticino: 436 lines ->
  340 tubes. Checked in the cloud on the pack alone (a plan view of the junction, no face in a driving envelope), not
  in the game. Look at the lines of a tunnel in tunnels_tlm.json.gz (the pieces, their classes, which ends touch)
  before blaming the tube geometry.

## Streaming helper process (beamng/ticino/helper, 2026-10-29)

- michi asked for a separate local process that streams to the game. Only DATA can come from outside: the terrain
  window (.ter + base map) is made by ticino_helper.py with numpy and handed over as files (temp/ticino/helper). The
  scene work (terrainFile/postApply, TSStatic, Forest, ProceduralMesh, reloadCollision, map.reset) has no API from
  outside the game thread; BeamNGpy would run its commands in the same Lua. A .exe cannot ship in a repository mod.
- In the simulator the Lua window was ~1/3 of the first jump's frame (382 of 1,106 ms); the in-game freeze at that
  jump (5 min, a core at 100 %) was in an engine call, not the Lua (thread "Far partire BeamNG con il Ticino
  completo"): the helper cannot fix such a freeze, check where the time goes before promising a gain.
- tests/sim_stream.lua had no TerrainBlock:getPosition stub (stream.lua checks the block after the swap) and crashed
  at the first jump; there is no luajit in the cloud: `python tests/luajit.py <file.lua> args` (lupa). `REALTIME=1`
  runs the sim in real time, else a helper beside it never keeps up with simulated driving.
- The perf csv of the sim is written 10 frames after a swap: a sim of 0.02 s writes none.
- In-game test on the main PC (2026-10-30, camera flight from ti_0_0_spawn_manno north, 33 m/s, 10 km, 7 moves,
  4 runs): the helper works (every move helper=1, buildMs 0, 52-104 ms wait at a jump, a window 5-16 ms .ter +
  17-28 ms base map) but the game is NOT smoother: 28.1 vs 28.4 fps mean at 30 fps with warm caches. Without it the
  Lua made the window in 104-307 ms spread over 25-37 frames at its 4 ms budget, so no frame was long because of it.
  The hitches are engine work: the swap frame (terrainFile ~105 ms, 207-256 ms frame), the forest after a spawn
  (~75 frames of ~190 ms) and the AI map re-read at a jump (25.6 s). Measure where the frame time goes first.
- The first pair of runs was useless: run 1 (helper) found the shape cache cold, run 2 (no helper) warm, and the
  game ran up to 105 fps. Run the A/B pair twice and compare the warm pair. The FPS cap is
  settings.setValue('fpsLimitEnabled', true) + settings.setValue('fpsLimit', 30) ('FPSLimiter*' does nothing).
- forest.PER_FRAME 250 -> 64 (ticino 12c25f3) did not remove the ~190 ms frames after a spawn (118 -> 110 forest
  slow frames, max 223 -> 202 ms): the cost is per frame that touches a Forest, not per item. Try touching fewer
  Forests / fewer frames (a whole tile's items in one frame), not fewer items a frame.
  Now forest.ONE_FOREST: a frame finishes the pass of one tile and stops (PER_FRAME only a cap of 4,000), and a far
  tile gets one pass, not the wave's two (each pass is a frame touching its Forest). Not measured in the game yet.
- Teleport bug (2026-10-30, spawn.safeTeleport from Manno to ti_1_3_spawn_bellinzona): the jump swaps the terrain
  (right window, heights right, spawn z 227.3 = terrain) but the ground stays plain grey and no object of Bellinzona
  comes for ~65 s: the objects queue keeps importing the ti_0_0/ti_1_0 shapes of Manno after the jump, the forest of
  the old place hangs on the horizon. A jump must drop the old queue and put the new place first. michi saw it.
  In the code: at a jump objects.step(clock, nil) broke after the first spawn over SLOW_SPAWN_MS (every shape of a
  zone never seen is a COLLADA import), so the paused jump made ONE object; the far ground (the mountains) was made
  only when the object and forest queues were both empty; and the old place's deletions sat behind the new rings.
  Now (ticino): a jump farther than twice the objects/forest radius deletes every streamed object and tree at once
  (objects.dropAll, forest.clear, while paused), makes the near rings whole (step untilRing, no heavy break without
  a budget) and FAR_JUMP_MS of far ground, and the far ground also gets FAR_EVERY_MS each frame beside the objects.
  The grey ground (base colour map, log "base 0.0 ms") is not explained yet: read the jump's log lines.
  PC test of 79f0e61 (spawn Manno, jumps to Bellinzona and Airolo, 30 fps, warm cache): Bellinzona's jump removed
  4,330 objects and 14,647 trees at once; slow forest frames 110 -> 0 (ONE_FOREST), frames over 100 ms 139-249 -> 96,
  mean 25.4 fps. The paused jump frame is longer (spawn 8.1 s, Bellinzona 8.7 s, was 3.9-5.2 s; Airolo ~4 s): the
  near rings and FAR_JUMP_MS are made inside it. Still seen: 2 object frames of ~0.9 s 60 s after a jump and 25 of
  ~215 ms at 100 s (the traffic starting). The ticino stream.lua without PR #105's aimap hook gives 12,849 "Map node
  could not be set" again: expected until #105 is merged. "base 0.0" at every jump, grey ground not confirmed.
  Now ring 0 is made whole at a jump, rings up to NEAR_RINGS only for OBJ_JUMP_MS (2.5 s), FAR_JUMP_MS 2000 -> 500 (the
  rest in the next frames, nearest first). "base 0.0 ms" is expected (setField only stores the path, the engine
  reads the texture later): setBase now logs a base map file missing at a swap and an empty list of base materials.
  PC test of b45a209: jump frame 6.55 s (spawn) and 7.35 s (Bellinzona), swap 110 ms, no "base colour map" line (the
  file was there): the near rings were not the cost. The jump frame is the SUM of its budgets: FOREST_JUMP_MS was
  3000, then OBJ_JUMP_MS 2500 and FAR_JUMP_MS 500. Now forest 1000, objects 1500, and the "jump to tile" line gives
  the ms of each part (files, drop, swap, objects, cols, forest, far). Airolo's jump wrote no "jump: window" line
  twice: jump() now logs its start and a failed window job, read those lines next time.
- 13 fps standing still in Lugano against Italy's 81 (2026-10-30, CPU-bound, GPU ~30 %): every streamed TSStatic was
  created with dynamic = true (copied from BeamNG.Earth, to spare the cached sun shadow map a redraw per added object),
  and a dynamic object is sent once per shadow cascade every frame. setField('dynamic', 0, 'false') on the 5,392 live
  TSStatics: 14.0 -> 83.2 fps. objects.DYNAMIC is false now (settings "dynamicObjects": true for the old way). Setting
  dynamic back to true at runtime did NOT bring the cost back: an A/B test must reload the level, not flip the field.
  The base scene's 57k AI DecalRoads and 4,343 SFXEmitters were not the cost (127 and 327 left near Lugano after a jump).
- After the static fix (2026-10-30 evening, PC sweeps at Lugano with the queues empty): 49 fps against Italy's 81, and
  hiding the 103 props TSStatics alone gave 85 (all TSStatics hidden: 116). No single prop shape mattered (hiding one
  at a time: nothing) and dynamicCubemap off on the 1,146 materials did nothing: the cost was material blocks.
  region.split_dae / clip_dae kept EVERY <triangles> block of the source in every piece, an empty one as a triangle of
  no area; the merged sign/prop shapes have hundreds of materials, so each 192 m piece was hundreds of draw calls per
  frame and shadow cascade. _write_kept now drops the blocks it keeps nothing of (60 materials split into 23 pieces:
  1,380 -> 222 blocks). Count the <triangles> blocks of a cut shape, not only its triangles.
- SETTLE_MS (objects made dynamic, then flipped to static in batches) was worse than static from the start: with the
  queues empty 13 fps against 50; an object flipped at runtime stays costly. Off by default, kept for tests.
- The queues while standing: an object costs ~8 ms of engine in the game; at 3 ms a frame the ~4,500 objects of Lugano
  took minutes, and every frame that changed the scene was slow (14-20 fps the whole time). Bursts (BURST_MS 40 once
  a second, every 200 ms below SLOW_MPS) made the flight 47 -> 94 fps. Giving the trees 40 % of each burst made 91
  slow bursts (up to 711 ms, 89 fps); "one Forest a burst + a clock check inside the tile" was WORSE (204 bursts of
  ~220 ms, 80.5 fps): a frame that touches a Forest costs ~200 ms whatever it adds, so more partial touches = more
  hitches. The objects take the whole burst and the trees only what is left (93.5 fps, debf2f8).
- Flight at 33 m/s (2026-10-31): the "near" frames of ~200 ms were forest passes (one Forest touched costs 185-230 ms
  whether it adds 140 or 1,305 items). Hysteresis of the shares (forest.HYST) did not change them; sharing one Forest
  among BLOCK x BLOCK tiles and doing their passes in one frame did: BLOCK 3 near-forest frames 63 -> 3, frames over
  100 ms 130 -> 52. With the props fix (empty material blocks) Lugano standing still is 84.4 fps against Italy's 81.
- Burst A/B/C flight (2026-10-31, second of two runs each): A standard (40 ms, adaptive) 80.0 fps, 1,030 frames over 50 ms;
  B fixed 1 burst a second 89.9 fps, 504, but the deletions (WAVE_DEL_AT, behind every new object) never came: 10,649
  live and 45,524 queued after 5 min; C BURST_MS 20 86.3 fps, 672, queue 3x A's. A deletion that waits behind the adds
  never runs while driving: objects.stepDels now takes the tail of the queue for BURST_DEL_MS of every burst, BURST_MS
  is 20 and the adaptive interval counts only the objects to make (addsQueued).
  PC flight of 83fabe4 (D, default): 94.2 fps, 87 frames over 50 ms (A: 1,030), 25 over 100 ms, no slow bursts, 2,231
  live at the end. E (one burst a second) 97.9 fps but the queue 3x behind: D stays the default. Left per 5 min flight:
  ~9 forest frames ~190-250 ms (one per new 3x3 block, every ~1,150 m), ~5 object frames 160-479 ms, 6 terrain swaps
  ~250 ms, the jump (swap 2.35 s: position 1.16 s + terrainFile 1.19 s). The object frames were the near ring after the
  jump, ONE building a frame (OBJ_BUDGET_MS 3 and the one-heavy-object break) with spawns of only 4-42 ms: the frame cost
  is the engine's per frame that adds a building. The near rings now get NEAR_BURST_MS (40) a frame with no heavy break.
- PC flight of ef915d5 (2026-10-31): 93.1 / 95.1 fps, frames over 50 ms 171 / 124 (83fabe4: 87): the near bursts
  work (225 objects in one 188 ms frame), but ~38 s after the jump 6 "near objects" frames of 122-461 ms added only
  2-8 objects each (road_wear, road_m3, skin pieces, slowest spawn 10-36 ms). The slow-frame line now gives the sum
  of the spawns and the streamer's own Lua time of that frame (st.luaMs): frame minus Lua = engine, to tell before
  guessing (shadow cache redraw, material first use, collision).
- PC tests of d945d41 (2026-10-31): sun shadows off (113 fps) and NEAR_BURST_MS 150 (worse, a 579 ms frame) did not
  remove the 2-3 frames of 450-580 ms that add 3-7 objects (Lua 40-50 ms, the rest engine). Hypothesis "PNG textures
  cooked on first sight" (1,838 PNGs, 578 Mpx outside the warm-up's mp_ch_/mp_fuel_) was WRONG on disk: the flights
  wrote only temp/art/terrainMaterialCache/<hash>.dds (one per terrain swap, part of its ~230 ms). The slow frames are
  a first use per SESSION: gone on a second flight in the same session, back after a restart. Next: tell material
  first use from shape first use (jump to another zone first, then fly).
  It was neither: spawning in Bellinzona and arriving in Manno later, Manno (first visit) had no slow frame, and the
  8 frames (125-483 ms, 4-8 objects each) always came in the 2 s right AFTER the first jump's map.reset frame (28-32 s),
  wherever that was; the AI map is read once a session (later jumps keep it), hence "first use per session". Not
  dropAIRoads either (same frames with DROP_AI_ROADS false, which costs 0.7-1 s a terrain swap). beamng.log shows only
  "GpuCull| registry: <n> instances" lines in those seconds (the engine rebuilding its GPU culling registry). stream.lua
  now keeps the game paused RESET_HOLD_MS (3 s) after that map.reset while the streamer goes on, so the tail passes
  in the pause. Read the frames before a slow frame too: a 30 s frame just before it is the likelier cause.
- BeamNG 0.40.4 GE Lua: ffi.cast('const uint8_t *', aLuaString) returns the string itself, and pointer arithmetic on
  an ffi.new('uint8_t[?]') array failed with "bad argument #1 to '__add' (invalid C type)" (aimap.lua:33/36): the
  precomputed AI map never loaded. Read binary files with string.byte / plain Lua there, and test in the game.

## Ticino a blocchi (beamng/ticino, 2026-10-26)

- A second map in the same repo: level `ticino`, its own mod zip, never `levels/magliaso_pura` (michi: "devono convivere
  le due versioni"). Phase 1 cuts the released v3.1.1 into blocks (blocks.py) instead of building; on the PC all data
  goes on the 6 TB disk (pc_prepare.sh <disk>).
- The scene objects kept in the level (backdrop, landmarks) still pointed at /levels/magliaso_pura/ after the first cut:
  copy_level rewrote the files it copied but write_scene wrote the kept objects as read. Grep the cut level for the old
  level name after any change to blocks.py.
- A coroutine keeps the arguments of its FIRST resume: the yield function made in runJob read the first frame's start
  time forever, so every later call yielded at once and a window took 461 frames (7.7 s) instead of ~17. Read the frame
  start from a table the caller updates (job.t0).
- Writing the 12 MB window .ter in one f:write took ~40 ms (one frame): write it row by row with yields (writeParts).
  The PNG writer also never joins its 800 kB IDAT (CRC computed over the parts).
- `blocks.py --no-far` first deleted the far/ folder with the other outputs (a quick rerun lost the far tiles).
- Unknown until the game test: the terrain materials' *BaseTexSize unit. The pipeline writes metres (12288 = 8192 x 1.5),
  BeamNG.Earth measured samples in game; the window's maps assume samples (zone `base_size_unit`).
- BeamNG.Earth (github.com/TecnaGamer/BeamNG.Earth, MIT, cloned fine from the cloud) has in-game measurements of every
  engine limit the streaming needs (docs/research/2026-10-12-engine-limits-and-worldgen.md): read it before guessing.
- blocks.py hard-links the source level into the output and then wrote info.json over the linked file: the SOURCE
  v3.1.1 info.json got "Streaming test of the Ticino level:" once more per run (seen 4 times). Every write into the
  output goes through blocks.wopen (removes the path first). After a run, `find <src> -newer <zip>` must list nothing.
- michi tests the Ticino mod on the main PC (Windows) (2026-10-26, "questo qua è un pc windows usa questo"),
  not on the Linux PC: no Python there, so ticino_test.yml cuts and packs on GitHub (draft release ticino-test) and
  tests/game/run_test.ps1 runs the test (autotest.lua, as the v3.0.40 runner did).
- First in-game look (2026-10-26, the main PC, 0.40.3): level ticino loads in 9 s, no missing material, streaming
  runs. Hitches: every tile change ended in be:reloadCollision and the physics rebuilt ALL static collision ("Loaded
  Static Collision" 0.3-1.5 s, 7.4 M triangles) once per 384 m; the window swap itself is 0.16-0.2 s. The first jump
  made all ~1,000 far tiles at once (7.8 s: the game converts every new DAE). Now far tiles come a few a frame, a
  deleted collider no longer forces a rebuild, and ticino_stream.setCollision(radius, groupsOff) switches groups (the
  skin is 26 of the 46 M collidable triangles) for measuring. michi drove east past Agno, out of the built zone (the
  airport runway is bare terrain there in v3.1.1 too): "no objects" at the zone edge is not a streaming bug.
- What a collision rebuild costs (console, standing still in ticino, 2026-10-26): the whole static collision 7.12 M
  triangles 3.40 s; without the Forest 1.12 M and STILL 3.40 s (274k tree instances share ~30 meshes: free); only
  the car's tile 156 k, 0.54 s; no streamed object at all 4.8 k, 0.002 s (the terrain costs nothing). The time is
  "Loaded Static Collision" after "Physics collision reloaded" (0.05-0.12 s): about 3 us per unique triangle, skin
  the worst (57 % of the collidable triangles, most of the time). Do not delete the Forest object to test: the game
  log stopped being written after it (the game went on).
- Quick travel into a zone never seen: about 40 s, nearly all "Importing COLLADA" of 551 shapes (the game converts
  each .dae once, cached afterwards) + 4 s of collision.
- Collision cells (collision.py, 2026-10-26): fast_simplification (quadric) on a road mesh left holes (1.2 % of the
  surface samples at 50 % reduction, 4 % at 70 %) and moved edges by up to 0.5 m (the skirts): roads, sidewalks and
  railway stay exact; only the skin (to 7 %), houses, walls and props are simplified. A sim run whose clock is CPU
  time (tests/sim_stream.lua) never let a "150 ms after the swap" wait expire: count such waits in dtReal.
  Collision .cdae with real normals and tangents were 1.1 GB (563 MB zipped); with constant normals 228 MB zipped.
- Laptop run 1 (2026-10-26, the laptop, 0.40.1, iGPU 512 MB): no crash, no Out of VRAM, load 48 s, peak 9.5 GB
  private, ~10 fps. The car fell through the road during autotest's own reload test (cells radius -1 for 12 s with
  the physics running: no road collision under it) into a yard 1.6 m lower and was stuck for the whole drive. The test
  now pauses the physics and puts the car back. map.findClosestRoad(vec3(x, y, 1000)) found nothing with 20,810 nodes
  in the graph: query near the ground (and the test falls back to the nearest node by hand, noting it).
  colPiece's ffi.cast of the Lua string raised "arithmetic on a string value" for one cell (10 times, the pos not
  advanced): the piece is now copied into an ffi buffer, and any failure turns ffi off for the session.
- Laptop run 2 (2026-10-26): that fix made it worse: `ffi.new('uint16_t[?]')` is an array, and `u + 3 * nv` on it
  raises "bad argument #1 to '__add' (invalid C type)" for EVERY piece (colTris 0, 2,126 failures, no cell had any
  collision; the car fell through the tunnel floor). The fallback never ran: the error came after the pcall'd copy.
  Index the array (u[3 * nv + k]); a failed piece now drops the rest of its cell (the read position is lost). Run any
  decoder change against a real cell file in luajit with stubs before a game test (the ffi and byte paths agree).
  The AI drove this time (2.3 km in 14 min, 9 stops, "moved 30 m on" worked). Every jump put the car at z 0.5: the
  AI map's nodes far from the start had z 0 (the AI DecalRoads clip to the terrain, which exists only in the
  streamed window; the json nodes have their heights). The test now takes the ground under the node and counts the
  z < 1 nodes before and after a map.reset() at each jump; the 3,124 core_trafficSignals "Map node could not be set"
  likely have the same cause. Also logged: material cbv array exhausted (8192 slots) at 113 s, a 16x448 bollard
  texture that is not a power of two (TextureCooker refuses it).
- Laptop run 3 (2026-10-26): collision cells work (colFailed 0, 1.7 M triangles made), no jump fell, the car stands
  on the tunnel floor. map.reset() after the window came gave every AI node within 300 m its height (0 of 59-281 left
  at z < 1), while 14-19 k of the 20,810 stayed at 0: stream.lua now reads the AI map again MAP_RESET_FRAMES after
  every window swap (perf row "mapreset"). A collision cell dropped half made left its pieces in the scene and the
  remade cell registered the same names (56 SimNameDictionary::insert warnings); colTris was a "made" counter, now live.
  createScreenshot2 takes the shot a few frames later: with the camera moved on at once, every tunnel shot showed the
  NEXT pose (and the last two were alike). Wait 2 s after each shot before moving the camera.
- Laptop run 4: that map.reset() froze the game 1.9-2.5 s at EVERY window move (perf rows "mapreset"): never call it
  on the fly. map.lua (0.40, loadJsonDecalMap) takes a DecalRoad's subdivided edges (clipped to the terrain) when
  useSubdivisions is on and edgeCount > 2, else its control points with their own z: blocks.py now writes the ticino
  AI roads with useSubdivisions false and MAP_RESET_FRAMES is nil. The AI left the road twice at Pura (250-290,-890,
  runs 3 and 4, into the wood against a tree): the same place as the known lamp/4 m AI drop of the piano video
  (Known issues), a map fault, not streaming.
- Laptop run 5: useSubdivisions false CRASHED the level load. map.lua (0.40.1) L459 edgeCompare compares `a.lanes <
  b.lanes`; the node reduction (RDP, ~L1985) builds a new edge with NO lanes when it removes a middle node between two
  nodes already linked directly, and compares it with that edge: "attempt to compare nil with string" when posMin/max,
  radii, drivability, oneWay and speedLimit are all equal (two AI roads joining the same two nodes, one with a node in
  between). Control points coincide exactly where subdivided edges differed by mm. The game then reloaded the level by
  itself and crashed in C++ (c0000005). In the ticino roads the ties were the two one-way halves of a road round a
  splitter island (X and X_j1, islands.island_lanes). beamng/ticino/aimap_check.py emulates map.lua's passes from
  the code read on the laptop and blocks.py stops if it finds a crashing compare (resolveT/XJunctions and
  mergeNodesToLines are not emulated).
- Laptop run 6: the first fix, a speed limit of its own per road, crashed the same way: 0.40.1 does NOT read a
  DecalRoad's `speedLimit` from items.level.json (an in-game probe read r.speedLimit nil and getField '' on all 3,451
  roads; vanilla Utah writes none), so createSpeedLimits gave both halves the same value. The emulation had read the
  json value, so it said 0. Emulate only what the game is shown to read. Now blocks.ai_roads gives every road a node
  width of its own (+2e-6 m per road, float32 keeps it), which ends the compare at the radii: 11 crashing compares in
  3 orders before, 0 in 8 after, with the speed emulated as one auto value and the nodes as float32. Not drivability:
  a lower drivability makes the AI give way at the joint. (The probe also read useSubdivisions as nil, yet runs 1-4
  without the key had subdivided z 0 nodes and no crash, and 5-6 with false crashed: the key is read.)
- Laptop run 7: the width offsets loaded (47.9 s, no crash) but the control-point graph did not help: far nodes kept
  z 0 all the same (the control points' z is also clipped where no terrain is loaded) and the AI drove 762 m against
  2,383 m in run 2 (more stops, it hung at joints the subdivided graph had smooth). Reverted: the ticino AI roads are
  written as the source has them (subdivided, no width offsets, aimap_check.py kept as a tool), and stream.lua calls
  map.reset() once at each jump, while the game is paused for the reload (MAP_RESET_ON_JUMP), never on the fly.
  Between jumps the far nodes stay at z 0 (only the window's are right). Also seen: 4,857 core_trafficSignals errors,
  hitches up to 260 ms at jumps. The S tunnel portal showed the lake through two small gaps at the jamb feet: an
  apron (tunnels.APRON, 1.6 m of ballast/asphalt 3 cm under the floor) now runs out in front of each face.
- Laptop run 8: loads (48.7 s), no crash, jumps fine, the reset at a jump reads every node near it (1.8-2.5 s inside
  the paused jump), the jamb gaps are closed. But the apron stood out past the S headwall as a plate 1-1.5 m over the
  lake-side slope: its open edges now go FOOT under the lowest ground beside them. The AI drove only 873 m: in "span"
  mode it turned into a 3.4 m village lane north of the start (630-690,-790..-850), spun its wheels there and looped
  with the "moved 30 m on" helper, never leaving the first window. Not a streaming fault: the cell collision there
  matched the exact meshes on every road cell (0.25 m raster, 0 cells over 3 cm; only the skin moved, up to 0.67 m,
  off the road), the lane is smooth at 14 %. Which way span mode turns is luck: the drive now follows the scripted
  route (16.8 km, Magliaso-Pura-Ponte Tresa-Caslano-Agno) first, then the AI. The autotest's own map.reset at a jump
  doubled stream.lua's (6,553 trafficSignals errors): removed.
- Laptop run 9: load, jumps, cells and the tunnel all fine (the apron skirt closes the S portal; tunnel done). The
  scripted route flipped the car after 155 m: it started inside the Magliaso roundabout, hung there 26 s, then
  scriptai raced the late timeline at 14 m/s (it keeps to the times, not to a speed) and at the bend at 684,-1040 the
  car left the cantonale and fell 2 m on its roof into the lane below. make_route.py now starts on the cantonale,
  weights the path by drivability ** 4, drives at most 40 km/h and slower in bends (A_LAT). The AI drive after it went
  1.16 km west through Pura with 6 short stops. The jump check 1 s after stream.lua's reset log still saw the old
  heights; 5 s later all were right (the reset lands a few frames after its log line).
- Laptop run 10: the slower route (A_LAT, 40 km/h) flipped at the same place, 684,-1040, at 3-7 m/s: not speed. The AI
  road strada_cantonale_i1_0 there lies on the EAST EDGE of the cantonale, and its 7.7-9 m width covers the lane
  tlm_1052 1.2-1.6 m lower beside it: every car on that AI line (scriptai, span AI) goes over the edge. Making the route
  graph directed for one-way roads gave a 33.8 km detour (reverted). New finish step ai_lanes (pipeline/ai_lanes.py, in
  ticino_test.yml after tunnels): every AI node walks the road surfaces across its width, and a step over 0.5 m inside
  it moves the node away and narrows the width (lane 0.3 m from the drop, never under 3 m), spread over 2 nodes each
  side, faded out 6 m from the ends. On v3.1.1: 9 of 3,451 roads, 48 nodes, at most 3.2 m (the cantonale 2.9 m west).
  route.json regenerated from the fixed roads. Not run in the main build yet (only on the Ticino test level).
- Laptop run 11: the ai_lanes fix held (the car stayed on the cantonale at 684,-1040), 2.3 km of route, 6 window moves,
  no fall. Two stops: (1) at 59,-748 the car hit a street lamp standing 2.2 m inside the cantonale's AI width and stood
  40 s: 17 of the 2,108 lamps stood inside an AI width (also the known one at Pura, 287,-892). ai_lanes.lamps_clear moves
  those out to the half width + 0.6 m with their lights, or removes them where the ground there is 0.8 m off (2). A first
  version moved every lamp closer than half width + 0.6 (1,447): the lamps stand 0.3-0.5 m beyond the edge on purpose;
  only lamps INSIDE the width move. (2) the route ran into dead ends and back over the same nodes ((-240,50) and
  (-250,-1000) were places on side roads), and scriptai cannot turn round: it stopped at -259,61. make_route.py now
  makes roads already driven cost 20x, cuts spurs under 120 m and reports longer ones; new places, 19.6 km, no
  turn-round (cos < -0.8) left. Unwinding every A-B-A with no length limit collapsed the route to 7.7 km (whole legs).
- Collision cells as ProceduralMesh (EarthNG's way, michi: "basta che non cambia la grafica"): decoding a piece in Lua
  is the cost, not the file: a 2,500-triangle piece took 7-10 ms in luajit with s:byte, so a frame went over budget.
  ffi.cast of the string to uint16_t* and pieces of 1,200 triangles keep a piece under ~5 ms. The cells hold
  triangles by their centre, so a piece reaches up to ~70 m outside its cell (long road triangles): a range check of
  a cell file must allow that (XY_OFF_CM). Not known until the game test: whether setRenderEnabled exists on
  ProceduralMesh in 0.40 (pcall; the materials are alpha 0 anyway) and whether the winding (clockwise) lets the car
  stand on it.
- Zone builds (zone_build.yml, MAGLIASO_ZONE, 2026-10-27): download_worldcover failed at once on the probe zone ti_1_0
  (Lugano): the window of tile N45E006 rounded to start one cell west of the map's box, c0 = -1, and `out[r0:, -1:...]`
  is an empty slice ("boolean index did not match ... size of axis is 0"). The Malcantone box never touched a tile
  edge. Clamp a pasted window's offsets, never slice with a start that may be negative.
- Next on ti_1_0: network_surface.cantonale_hold -> roadheight.build crashed (NaN bounds): the corridor surfaces are
  cut along the Malcantone's cantonal road, which no other zone touches. With no polygons
  roadheight now saves an empty Surface (distance inf, height nan). Expect more such Malcantone-only data (poses,
  road_profile, photo markings, wall caps): a zone has none of it in reach and every reader must take "nothing".
  The Actions cache saves only when the job succeeds: the zone workflow saves the downloads right after them.
- More Malcantone-only assumptions found on ti_1_0 (2026-10-27), all fixed so the Malcantone build is unchanged:
  stage_roads with no corridor polygons (bb of an empty list); vanilla/carryover read the reference zip under
  levels/<LEVEL_NAME> (the zip's level is always magliaso_pura) and carryover took over the v1.1 route paint and props
  (now none in a zone); the Monte Lema cable car/summit outside the zone's terrain; guardrails_final.json and the
  photo rails (NaN feet outside the zone's DTM: savgol "array must not contain infs or NaNs"): area.in_zone drops
  photo data outside a zone; spawns from poses.json (zone_route picks main roads near the core); races skipped.
- A dense zone is slow on one process: ti_1_0 stages roads 81 min, walls 21, buildings 36, vegetation 20, canopy 28,
  finishing optimize 11, unpaved 17, markings 13, road_wear 12 (cloud container). wintryserver (6 cores) ran the
  stages in 73 min. GitHub stops a job at 6 h: zone_build.yml runs the stages and the finishing steps as two jobs.
  NET_WORKERS forks the network tiles (results added in tile order, same level). MAGLIASO_CHECKPOINT=1 pickles
  (scene, ctx) after every stage (700 MB on ti_1_0) and `build_level.py --reuse-roads --resume` goes on after a crash.
- The cloud container's disk (about 30 GB usable) fills with a zone: the raw swisstopo tiles (data/swissalti3d_05,
  dsm_05, buildings3d) are not read after build_rasters/extract_buildings and can go during a build.
- skimage was missing in the cloud container (vegetation's watershed): pip install scikit-image before a local build.
- wintryserver (michi's Ubuntu server, 6 cores, 14 GB, /mnt/disk8tb): RC sessions work only inside /mnt/disk8tb/ticino.
  Claude Code's auto-mode check refused to run the cloned repo's Python ("Code from External") until michi wrote the
  exact permission in the thread; sudo asks a password (osmium-tool unpacked from the .deb into /mnt/disk8tb/ticino).
  `claude remote-control` in a terminal registers the folder as a device; an RC started inside a running session did not.
- Traffic lights (markings_rules, 2026-10-27): OSM highway=traffic_signals on an arm makes the junction signalled
  (3+ arms): every way in gets a stop line, an instance of a two-phase sequence (axes) and the stock boom
  /art/shapes/objects/s_trafficlight_boom_sn.dae on its kerb side, local +x to the kerb (as BeamNG.Earth places it,
  tested by them in 0.40.3; not yet seen in our level). Controllers and instances share one id count. Replaced on
  2026-12-22 by the step traffic_lights (the sequences had ids of their own from 1: every light always red, see
  traffico_e_ai.md).
- signs_net had `levels/magliaso_pura` written in (KeyError in a zone after 6 min of the signs step): grep the pipeline for
  the old level name, every reader must use LEVEL_NAME.
- wintryserver OOM (2026-10-27, ti_1_0): the finishing step unpaved peaked at 12.95 GB RSS + 2 workers of 1.7 GB, and
  immich/java hold ~3 GB with 3 GB swap: the kernel killed build_level (rc 137, no traceback). PATCH_WORKERS=1 passed
  (633 s). Run the zone finishing steps there with PATCH_WORKERS=1.
  Then paved_edges went OOM even with PATCH_WORKERS=1 (12.36 GB peak; Minecraft with -Xmx8G and immich run there too):
  unpaved_step built the two TriSurfaces (7.9 M faces, ~1.5 GB each) in main although Python 3.14 starts the pool
  workers from a forkserver, which build their own. Main builds them only under "fork" now (same output).
- lamps_step read props/street_lights, which only props.py makes from the panorama lamps of the Malcantone: KeyError in a
  zone. It now makes the group (and its SimGroup line in props) when it is missing.
  The first version of that fix crashed in pits(), which reads ALL in main too (the cloud container's Python 3.13 forks,
  so the local run never took that path): ALL is built from al.npy there when it is missing. Test a change that depends
  on the start method under "forkserver" too (multiprocessing.set_start_method).
- signs_more planned 0 signs in a zone (then crashed on an empty DAE): its in_ch() needs the Swiss commune outlines
  (dati/osm_communes.json.gz), which download_osm.zone_main leaves empty. In a zone without them everything counts as
  Swiss for now; the zone extract should get the communes from the pbf before the border zones are built.
- fuel_stations.new_canopy (a station with no survey canopy, never reached in the Malcantone) used the 2D np.cross that
  numpy 2 refuses: crashed in the zone. A code path the Malcantone never took is untested: expect more of these.
- parking.Ground.terrain converted the whole 8192x8192 terrain to float64 at every call (three calls a parking spot):
  more than 20 min of parking on the dense zone ti_1_0. It now converts only the four samples it reads (same numbers).
- roof_posts took 36 min on ti_1_0 (union_all of the buffered roof faces of each shape); not changed yet.
- The finishing steps ran one after the other in ONE process and the memory they left added up (wintryserver: 7-10 GB
  at the start of each step after two hours, OOM at road_seams with 13.1 GB). build_level.finish now runs each step in
  a forked child (MAGLIASO_STEP_FORK=0 turns it off; no fork on Windows): the steps share nothing but the files.
- tunnels.holes tested every terrain square of a tube's bounding box (16 KD queries each): the Lugano zone has 32 live
  tunnels, some kilometres long and reaching out of the zone (a box of 2,650 x 3,410 squares), and the step ran over
  40 min. Only the squares within a band round the tube's line are tested now.
- First full zone ti_1_0 on wintryserver (2026-10-27): zip 1.88 GB (5,020 files, level 10.6 GB unpacked), stages 1 h 46
  min, finishing steps about 4 h with the restarts (tunnels 42 min with the old holes(), paved_edges 32, roof_posts 24,
  steep_skin 19), package 7 min. Server setup: python3-venv missing (venv --without-pip + get-pip.py), osmium-tool
  unpacked from the .deb (no sudo), long runs under setsid/nohup. Peak RAM after the fixes ~10 GB; it shares 15 GB
  with Minecraft (-Xmx8G) and immich. No gh there: the zip stays in /mnt/disk8tb/ticino/bm/dist.
- download_osm.pbf_communes checked on the server: 25 municipalities over the Malcantone-Lugano box in 19 s, 2 GB.
- GEOS constrained_delaunay_triangles raised "Unable to find a convex corner" on a wall polygon of ti_m1_7 (stage walls):
  config.py wraps it for every caller (retry on the cleaned polygon, else no triangles and a log line).
- zone_build.yml: zone_retry_stamp.txt builds only zone_retry.txt (failed zones after a fix) in its own concurrency
  group, so it does not cancel the run of the whole list (a push of zone_stamp.txt would: cancel-in-progress).
  A retry commit must have "[zone retry]" in its message: the first test (head_commit.modified/added holding the
  stamp's name) came out false in the workflow and the retry started all 71 zones (cancelled at once). Check the
  setup job's zone list of a new run before leaving it.
- GEOS union_all stopped on "TopologyException: found non-noded intersection" (zone ti_1_3, clearance._tile in the
  vegetation stage, 22 min in). config.py wraps shapely.union_all/unary_union like the CDT: on a GEOSException it
  retries snapped to a 1 mm, then 1 cm grid (shapely.ops.unary_union goes through shapely.union_all, so it is covered).
  Then ti_1_6 (after its CDT fix) stopped in landmarks.band_all on an intersection ("Ring edge missing"): the wrapper
  (config._safe_overlay) now covers shapely.intersection/difference/union/symmetric_difference too (the Geometry
  methods and operators call them), with make_valid inputs as the last try.
  ti_1_6 failed again: make_valid turned a facade polygon into a polygon + line collection and the retry stopped on
  "Overlay input is mixed-dimension". The last tries now clean polygonal inputs with buffer(0) (stays a polygon).
- canopy.run crashed in zone ti_0_m1 (int(NaN) in TileRasters.cell): TileRasters.intrusion returned a NaN direction,
  so _fix moved the tree to NaN (0 * NaN is NaN even at the step d = 0). Some drivable raster cell had a NaN height:
  a mesh of that zone has NaN vertices somewhere (not found yet: look at the zone's road/yard DAEs when the zip is
  there). intrusion now treats a NaN cell as no intrusion, _fix falls back to (1, 0), items with no ground are dropped.
- zone_route (spawns) took the nearest 6-10 m Strasse: zone ti_0_3 (mountains) has none and argmin of an empty list
  crashed. It falls back to any Strasse, then any segment. A new retry push REPLACES a retry still pending (one pending
  run per concurrency group): put the pending run's zones into the new list too.
- Zone ti_m1_7 crashed in buildings_mesh (None.strip on b['uuid']): some swissBUILDINGS3D features of the Lugano sheets
  have no UUID, and extract_buildings merged all of them into ONE building keyed None. They now get a key per EGID,
  else per feature (the Malcantone has none: unchanged).
- props_osm.build wrote its DAE even with no furniture at all (zone ti_2_m1): bng.write_dae fails on an empty
  MeshBuilder ("need at least one array to concatenate"). Every writer of a merged shape must skip an empty one.
- Zone ti_m4_3 has no road segment at all: zone_route now puts the three spawns on the ground of the core (facing
  east), and the village spawns are skipped when no main road exists (a cKDTree of no points).
- Zone ti_0_6's finish job stopped in unpaved with "The runner has received a shutdown signal" (exit 143, no
  traceback): the GitHub runner's 16 GB ran out (unpaved peaked ~13 GB on wintryserver too). zone_build.yml now adds
  a 16 GB swap file in /mnt to both jobs and runs the finishing steps with PATCH_WORKERS=1. A "shutdown signal" with
  no Python error in a zone job is memory, not a cancelled run.
- Zone ti_1_3's finish crashed in poles.roadside_step (network_mesh.terrain_top: IndexError, row -13659): a zone's AI
  roads reach far out of its terrain. terrain_top now clamps points to the terrain's edge (inside it nothing changes).
  Zones ti_m1_2 and ti_m2_2 (same row) both crashed at row -8539, ti_1_3 at -13659: the SAME absolute point south of
  every zone: ai_roads.build added the Malcantone's cantonal road (strada_cantonale, road_profile.npz) to every
  zone's AI roads. A zone now leaves it out unless it lies wholly in the zone's terrain (the network lines take it).
  Zones built before this fix (main run 40595329416) still carry it: drop strada_cantonale when merging them. The same log showed wall_feet lowered_m_max 354 m: some wall vertex was far off in that zone; not looked at yet.
- Zone ti_0_7's finish crashed in markings_rules (KeyError roads/markings/items.level.json): the group is made only
  by the v1.1 route paint (carryover, Malcantone). markings_rules makes it (and its SimGroup line in roads) when missing.
- Zone ti_1_6 has no railway: the finish step catenary read railway/items.level.json and stopped (KeyError). It now
  skips a level without a railway group. Other zones without a line will reach the same steps: expect more of these.
- Zone ti_0_6's finish was shut down in unpaved again WITH the 16 GB swap (32 GB in all, 6 min into the blocks): one
  block asks TriSurface.height for 1.7 M points, and its work arrays hold one entry per point and face of the point's
  2 m cell (a face is listed in every cell of its bounding box: long faces of a dense zone fill many). height now
  answers more than HEIGHT_CHUNK (200k) points in pieces (same result, checked on random faces); the finish step
  prints [mem] lines every minute so the next such stop shows what grew. With it ti_0_6 passed unpaved (peak 11.1 GB RSS, no swap).
- Zone ti_0_1 stopped in house_details (KeyError 'gbaup'): a GWR record of a zone may lack the period of construction
  (download_gwr counts records with gbauj or gbaup: both are optional). house_details reads gkat, egid, gbaup with .get.
- Every zone of the full run 40614904081 failed in its finishing steps (gbaup, catenary, memory) after 2 h of good
  stages. zone_build.yml now takes "[zone finish <run id>]" in the commit message (with a zone_stamp.txt change): no
  stages, the finish jobs download that run's root-<zone> artifacts (run-id + github-token, permission actions: read;
  kept 2 days) and run the finishing steps of the new commit. Use it whenever a fix touches only finishing steps.
- Zones ti_m1_2 and ti_0_2 (with a railway) stopped in catenary: a railway shape had an mp_sleeper part with no top
  face, and vid.max() of the empty part raised. sleepers() skips such parts, catenary skips a level with no sleepers.
  A finish run with "[zone finish <run>] [zone retry]" takes zone_retry.txt and has a group of its own (no waiting).
- Zone ti_1_1 has no lake: water.lake_step stopped on "no WaterBlock LagoDiLugano" (SystemExit). It now skips the level.
- Zone ti_m2_3: 3 tunnel lines, none with a live portal, and cut_meshes concatenated no tubes. tunnels_step now stops
  right after the portal check when no tube is live.
- Zone ti_0_3 (mountains) has no traffic island: sidewalks read roads/islands/items.level.json unguarded (KeyError).
  It now reads the group only when it is there (roundabouts and direction_signs already did).
- Zone ti_m3_3 has no sign at all: signs_net wrote props_signs.dae from an empty MeshBuilder (concatenate of nothing).
  With no sign it now writes no shape and no object (mb.empty() is a method: `if not mb.empty:` is always False).
- Zone ti_0_m2: signs_more planned signs but placed none (all outside the map or left out) and wrote an empty DAE.
  It now stops before writing when nothing was placed (it already stopped with nothing planned).
- Zone ti_2_7 has no carriageway face at all (paths only): markings_rules.paint_level concatenated nothing. The step now
  paints nothing there and only makes the empty roads/markings group the later steps read. Other steps that read the
  carriageway (road_wear, stop_paint, parking) may meet the same zone next.
- Zone ti_2_0 has no prop at all, so no MissionGroup/props group: poles.roadside_step read props/items.level.json and
  stopped (KeyError), and lamps had written its group file under a props group that did not exist. build_level.finish
  now makes an empty props group (props_group) before the steps when a level has none.
- ti_2_7 then stopped in road_wear (no asphalt face: concatenate of nothing). road_wear now writes only its overlay
  materials and textures there (yard_wear needs them), and the other readers of the carriageway (yard_wear, islands,
  direction_signs, bus_shelters, stop_paint) take markings_net.tops_of, an empty (0, 3, 3) array when nothing is there.
- Zone ti_0_m1 (the one with NaN mesh heights) raised no terrain vertex at all in unpaved and the report's percentile of
  the empty lift crashed; then the job hung until GitHub's 6 h limit: the [mem] loop started with & kept running after the
  failed step. The loop is now killed by a trap on EXIT. That NOTHING was raised there likely comes from the NaN vertices
  (optimize warned "invalid value encountered in cast" in bng.py): still to be found in that zone's road meshes.
- ti_2_7 then stopped in road_seams (sags: no AI road sample over a carriageway, an empty cKDTree index). sags returns
  nothing there and road_seams_step stops after the sags when the level has no carriageway face.
- ti_0_m1 then stopped in house_extras (int(NaN): the windows of a building with NaN corners). optimize, the first
  finish step, now drops every triangle with a NaN corner while it merges the shapes (no change where there is none),
  so the later steps read clean meshes; house_extras also skips NaN pieces. Where the NaN come from is still unknown.
- Of the 46 zones without GWR buildings, those wholly outside Switzerland (ti_3_m1, Italy) stop at once in
  build_rasters (FileNotFoundError swissalti3d_05/*.tif: no swissALTI3D tile there). They are not Ticino: leave them out.
- Zone ti_m3_1 (mostly Italy) has no road at all: ai_roads.graph_report concatenated nothing. ai_roads.build now leaves
  an empty AIRoads group there (the many readers of AIRoads/items.level.json find an empty file).
- Joining zones into one streaming level (beamng/ticino/region.py, 2026-10-28): every zone is built with its own Z0/MAXH,
  terrain material names (GUIDs) and TextureSet: requantize the heights to one global range, match the layers by
  internalName and rename the TextureSet, or the window's TerrainBlock keeps the first zone's set. The 1152 m merged
  shapes straddle the core edges: clip them per triangle (by centre) to each zone's core, never keep them by position
  (two zones would both draw their overlap). A region's forest (millions of items) cannot be one Forest: forest.lua
  streams one small Forest per tile from a pool (BeamNG.Earth's way). The first forest.lua remade whole tiles at every
  tile change: a pass now compares each row with what is made and adds or removes only the difference.
- Welding the region's roads (region_net.py, 2026-10-28): the zones build a road crossing a core edge with the SAME
  nodes (122 of 123 crossings of ti_0_m1/ti_1_m1/ti_0_0/ti_1_0 within 5 cm), so region.py's first cut ("one node
  beyond the edge") was already linked in the AI graph (pieces 90 and dead ends 2,298 before, 90 / 2,296 after): what it
  really did wrong was doubling the last segment of every crossing road (122 doubled segments, two parallel edges for
  the traffic). Roads are now cut exactly on the edge and the two cut ends welded into one point; every cut end left
  unwelded (58) lies on the region's outer border. Check a merge with graph_report AND a count of doubled segments.
- Do not drop strada_cantonale from every zone: in ti_0_m1 and ti_0_0 the surveyed route lies wholly in the zone's
  terrain and is the ONLY AI road of the Magliaso-Pura cantonale (swissTLM3D lines along it covered 0-13 %: the route
  replaced them, ai_roads main_zone). region_net.stale_cantonale drops it only from a zone where it reaches beyond the
  zone's terrain (the zones built before the fix of ai_roads.build).
- signals.json of a zone: `sequences` is a LIST, ids of instances, controllers AND sequences must come from one counter, the stop and
  give-way controllers (ids 1, 2, isSimple) are in every zone. A light group (sequence) goes to the zone whose core holds
  the middle of its lights: by single position the lights of one junction on a core edge would split between zones.
- A release zip of the draft release can be read in parts with HTTP range requests (zipfile over a seekable reader on
  the asset's redirect URL): the scene files of four 1.5-2 GB zone zips came down in seconds, no full download.
- ti_0_m1 then stopped in sidewalks (merged_pieces_raised: max of an empty array): a merged prop DAE has NaN vertices,
  so `W <= W.min() + 0.05` found no feet. The piece is skipped. Props DAEs carry the NaN too (not only roads/buildings).
- Sparse zones (ti_m1_m1: one road shape, no unpaved road) crash in one finishing step after another on empty data
  (network_mesh.top_faces concatenated nothing). In a zone, build_level.finish now leaves out a step whose child ends on
  "need at least one array to concatenate" / "zero-size array to reduction operation" or a KeyError of a group's
  items.level.json the stages never made (ti_m3_1: no buildings group) (nothing_there, exit code 3) and
  goes on; the Malcantone build still stops on them. A step that wrote some files before such an error keeps them.
- Zones ti_m4_2, ti_m5_3, ti_m5_4 have Swiss terrain but no swissTLM3D road at all (network.nodes_of: max of nothing):
  mostly Italy, left out for now. About 25 zones of the 46 without buildings stop in build_rasters (no swissALTI3D).
- Zone ti_3_8 has no building of the Federal Register: markings_rules built a cKDTree of np.array([]) (shape (0,), not
  (0, 2)) and stopped. Every GWR point array (markings_rules, lamps, poles, signs_more, street_life) is now
  reshape(-1, 2): an empty KD tree answers inf / 0 counts.
- The first region with Magliaso (run 40721234941) stopped at once: ti_0_m1's TerrainBlock had position z and maxHeight
  NaN. One NaN height anywhere made terrain z0 = floor(H.min()) NaN and every height of the .ter garbage (the build log
  said "terrain z0 nan maxHeight nan" and nobody read it; the NaN mesh vertices of that zone likely have the same root).
  build_terrain now fills NaN heights from the nearest finite ones and logs where they were (nan_report), and each
  terrain post step (walls, lake, rivers, railway) prints how many NaN it left. Grep a zone's build log for "nan" in
  the terrain line before joining it.
  The rebuild (run 40723783273) showed the source: "terrain post 0 left 909 NaN heights", i.e. walls.carve_terrain /
  adjust_terrain_roadside (post 0) writes NaN at 909 vertices of ti_0_m1; not looked into yet (z0 240, maxHeight 874).

## All of Ticino in one level (region_plan / region_slice / region_base, 2026-10-29)

- region.py loaded every zone at once: 87 zone zips are 65.6 GB (not 120), too much for one runner anyway. Now one
  GitHub job per zone (ticino_all.yml, region_slice.py) writes the zone's blocks, far ground, clipped shapes, tiles,
  forest and collision cells, and one small job (region_base.py) the scene, roads, signals, materials, info.json and
  stream.json from the zones' small files read by HTTP range (87 zips' scenes + materials in about 1 min).
- What the slices share is fixed in zones/ticino_plan.json (region_plan.py, lists only grow with --add): heights
  150..3650 m (5.3 cm a step; the Malcantone alone had 1 cm), 21 layers, 43 forest types, 15 ground types. The zones'
  own z0 went down to -116 m (ti_1_2, ti_1_3) and -704 m (ti_m3_9): carved lake beds / bad ground, clipped at 150.
- No level shape of any zone is used by more than one TSStatic (all single-use merged chunks): every zone's shapes go
  under z/<zone>/. Same path, different content across zones: 15,000 shapes (roads, buildings, skin...) and 7 sign
  PNGs (osm_stop/timetable) and material files: shapes are per zone, the PNGs first zone wins, materials merged by name.
- A slice writes only the tiles and 64 m collision cells of its own core (Src.core_cell, collision.build bounds): a
  clipped DAE keeps all its vertices, so dae_center (the box of the first geometry) can lie outside the core, and two
  zones would have written the same tiles/o_*.json or col/c_*.bin (one file wins in the game's mount).
- warmup_shapes.json of all Ticino lists every tile shape (hundreds of thousands): the warm-up of the 4-zone region
  had 13,707 (10,212 took 968 s on michi's PC). region_base writes warmup/<zone>.json and stream.json zoneCores;
  warmup.lua warms only the zones within RADIUS_M (3 km) of the camera.
- First run of the 87 zones (run 40830705580, 2026-10-29): 78 slices in about 45 min (20 at a time, the densest
  ti_1_0 19 min), 9 stopped in collision.write_cell ("a vertex out of the cell's range"): triangles with a corner up
  to 560 m from their 64 m cell (the 4 Magliaso zones never had one). write_cell now leaves such triangles out and
  counts them (colStats tris_out_of_cell_range: ti_0_5 20,799 of 10.5 M, ti_m3_9 272, ti_1_2 100). Which meshes they
  are is not looked at yet: if a car falls through something in those zones, look there first.
- The base of 87 zones took 2 min (86 s of HTTP range reads): 452 spawns, 57,051 AI roads (4,737 km), 1,534 welded
  cut ends, the main AI piece 1,879 -> 2,944 km, 122,091 parking spots, 306,957 collision cells in stream.json.
  89 zips, 51.8 GB. The old ticino_region_*.zip hold the same levels/ticino paths: never install both.
- `gh api --paginate` on release assets follows a next link with repositories/<id>/..., which the cloud proxy refuses
  (403): page by hand (&page=N).

- Loading in a wave (michi, 2026-10-29, "prima le cose vicine, poi quelle lontane a onda"): objects.retarget queued the
  drawn objects in the raster order of the tiles, so a building 6 tiles out could be made before the wall beside the
  car, and while the next terrain window's files were written (many frames) no object was made at all. Now the queue
  is sorted by ring (colliders first, deletions after ring 1), forest.retarget makes rings 0-1 whole, then the far
  rings at WAVE_PART of their share, then the rest, and stream.lua makes rings 0-1 before the window's files. The
  forest rows of the next ring are read in idle frames (they were read in the frame of the first tree). Checked
  only outside the game (tests/wave_order.lua); not measured on the PC yet. There is no luajit binary in the cloud
  container: `pip install lupa` gives LuaJIT 2.1 (`from lupa import luajit21`).

- Phase 2 of the wave (region.split_dae, 2026-10-29): a streamed single-use shape over SPLIT_BYTES (2 MB) whose kept
  triangles reach a 192 m square or more is cut into 192 m squares, each its own tile entry (z/<zone>/<shape>_q<i>_<j>.dae).
  clip_dae keeps ALL vertices of a geometry: cutting into many pieces that way would carry every vertex in every piece,
  so the pieces are compacted (each source cut to the indices its triangles use; sources must look as bng.write_dae
  writes them, else that geometry is not compacted). A piece with no triangle of some block gets one of no area on the
  corner nearest the piece (a placeholder at idx[0] lay anywhere in the shape and opened collision cells there).
  ti_0_m1 before/after: same 22,558,815 triangles with the same world centres per group, z/ 3,050 -> 2,905 MB, DAEs
  1,829 -> 3,357 (p95 7.2 -> 3.3 MB; the 128 m skin tiles stay whole), one more tile and collision cell, slice 152 -> 227 s.
  First run on all 87 zones (run 40881073781): ti_3_6 stopped in _write_kept (argmin of an empty sequence): a
  <triangles> block with NO triangles in the source shape asked for the placeholder's nearest corner. An empty block
  now stays empty.

## Motorways and missing textures in the Ticino zones (2026-10-28, first region test)

- Street lamps, benches and delineators were red "missing texture" models in the region: a zone never runs props.py
  (carryover.props returns at once in a zone), so art/shapes/props/vanilla.materials.json (italy_poles_lights_etc,
  eca_bld_wood, m_oldwood, italy_bld_metal, trafficlight...) and the mp_delineator_* definitions were never written,
  while lamps_step, street_life and props_osm place those models in every zone. dati/vanilla_shape_materials.json holds
  the v3.1.1 definitions; carryover.zone_materials writes them in a zone, region.py adds any the zones lack. Compare
  a zone's material keys with the released Malcantone's (and the DAEs' `<material name=` against them) after adding a
  step that places game models.
- Motorways had no AI road, paint or guard rail: ai_roads.TLM_DRIVE had no "Autobahn" (the Malcantone has none), and
  markings_rules and the rails work from the AI roads / measured runs only. In a zone Autobahn is now drivable (one-way
  by RICHTUNGSG, lanesRight from the width, 120 km/h, no village 50), markings_rules.lay_lanes draws 6/12 lane lines and
  the hard-shoulder line on one-way roads of 2+ lanes, guardrail_mesh.motorway_runs lays rails on both edges, open
  where another road comes within its half width + 0.8 m at the same level (z within 3 m: not under a viaduct).
- swissTLM3D draws the two carriageways of the A2 2.5-4 m apart along the MEDIAN, not in their middles (survey at
  Lugano: carriageways at -11.5..-0.5 and 2.5..14.3 m across one line). Meshed 11 m wide on those lines they overlapped
  into one 14 m slab. network.separate_carriageways (zone only) moves each line away from its twin to carriageway +
  MEDIAN apart before measuring: share of line points inside the survey road 0.1-0.6 -> 1.0 on most of ti_1_0's lines.
- Twin tunnel tubes (Galleria della Collina d'Oro, lines 10.5-18 m apart) ran into each other: a 10.5 m motorway
  carriageway made 13.5 m tubes and 16.7 m headwalls, each closing half the other's opening ("tunnel mezzi rotti").
  Motorway tubes are now 8 m of carriageway, and twin_heads stops a headwall TWIN_GAP short of the twin's inside wall.
  The two halves of a tube across a zone core edge matched to the cm (both zones build the whole tube): not the cause.
- None of these can be fixed in region.py (it only reads the built zones): they need the zones rebuilt (stages ai,
  guardrails + finishing markings, tunnels). Only the materials went into the region of 2026-10-28 evening.
- The first Magliaso region (ticino_region_1..5, 2026-10-28) opened West Coast USA on the main PC: region.py took
  the first zone's info.json as it was, with spawnPoints spawn_magliaso... (the region names them ti_0_m1_spawn_* )
  and a preview ti_0_m1_preview.jpg the copy skips (*.jpg). beamng.log: "Spawnpoint validation failed", 404 on the
  preview, and freeroamConfigurator.json kept west_coast_usa: the level was never requested. region.py now lists the
  region's own spawns and packs the preview as ticino_preview.jpg. A local fix (info.json + jpg) sits in the user
  folder levels\ticino on that PC: delete it once a fixed zip 1 is installed. After any change to object names, check
  info.json's spawnPoints and previews against the packed level.
- With info.json fixed, 0.40.3 crashed as soon as forest.lua registered a Forest: the engine reads EVERY *.forest.json
  of the level as old-format forest data (ForestData::readAppendJsonV23Format "string pointer is null" on
  tiles/t_10_0.forest.json, the streamer's row format). The tile files are now t_<cx>_<cy>.trees.json (region.py,
  forest.lua M.FILE). Never give a file of our own a name ending the game claims (.forest.json, .materials.json,
  items.level.json...). warmup_materials.json (region.py) broke the same rule: "loadJsonMaterialsFile| unable to
  deserialize" at every load of all Ticino (2026-10-31); now warmup_mats.json. michi's zip 1 was rewritten by hand on the main PC (original in
  %LOCALAPPDATA%\BeamNG\ticino_backup\ticino_region_1.orig.zip).
- First region drive on the main PC (2026-10-28 evening, fixes tried there as user-folder overrides, then ported):
  - Shipping .dae: the game imports each COLLADA file on first use (~0.1 s, up to 46 s for bld_*/river_*) -> 30 s of
    stutter in every new zone (13,707 shapes, ~27 GB of XML). Ship .cdae or warm up once. A warm-up from the main menu
    writes grey stub main.materials.json next to the shapes in the user folder (level materials not loaded): run it
    inside the level or delete them. Now ticino/warmup.lua (extensions.load('ticino_warmup') inside the level, once)
    reads warmup_shapes.json and warmup_materials.json that region.py writes.
  - Textures (412 sign PNGs, mp_ch_*) are cooked on first sight, 0.05-0.14 s each: warm up (one ProceduralMesh quad
    per material in front of the camera for a few frames, ~4 s) or ship cooked DDS. Same warmup.lua, after the shapes.
  - Terrain window swap 0.6-0.9 s every 384 m: the 12,639 invisible AI DecalRoads re-clip to the terrain at every swap
    (+0.1-0.35 s), 7 distinct base colour maps force 7 terrainMaterialCache repacks (~50 ms each), and the window moved
    at every tile. stream.lua: the window moves only when the car's tile leaves places FOLLOW_LO..HI (2..5 of 8), then
    by 4 tiles; DROP_AI_ROADS deletes the AI DecalRoads after the first map.reset (later jumps keep that map);
    BASE_COMBINED makes one base map for all materials. ~0.22 s every ~1.5 km. setField('position') costs the same as
    setPosition. The AI roads need heights of their own, read once, not clipped to the terrain (to do).
  - Reading 4.9 MB terrain blocks from the zip inside one frame: 150-230 ms frames. stream.lua yields after each block
    read (yieldingCache) and pack_region stores blocks/ uncompressed.
  - be:reloadCollision costs ~0.15 us per ProceduralMesh triangle: 9 collision cells of 128 m in Lugano were 60-110 ms
    a rebuild (radius 2: 25 cells, 170-250 ms). collision.CELL_M is 64 (25-35 ms, hysteresis colCell / 8). Rebuilds
    only for props or trees wait up to RELOAD_DEFER_MS for the cells' next one; street clutter never collides
    (objects.NO_COLLISION_SHAPES, 60 % of the colliders).
  - A GE extension named ticino_warmup is looked up as ticino/warmup.lua (an underscore is a folder).
  - The PC keeps user-folder overrides (lua/ge/extensions/ticino/, levels/ticino/{info.json, ticino_preview.jpg,
    stream.json, col64/, blocks/}) that win over any zip: run D:\ticino_tools\pulizia_override.ps1 before new zips.

## Ticino as a product (branch ticino, install/, settings, 2026-10-29)

- The branch `ticino` holds all Ticino work (n0o5te + wave loading + helper + parking cap); thread branches open PRs
  against it, not main. beamng/ticino/diag (test overrides) was dropped from it: get it from history if needed.
- The traffic signal errors of the full Ticino ("Map node could not be set", 4,020 of 4,065 instances, each logged
  twice: at the load and at the jump's map.reset) are the AI map's z 0 nodes: the 45 that worked all lie within
  ~2.5 km of the spawn (the only terrain at load). trafficSignals.getBestRoad uses map.findClosestRoad, a 3D
  distance searched up to 200 m. Checked against the json first: every signal is 0.6-4.3 m from an AI road node in
  xy and within 0.1 m in z, so the data is right and the game's graph is not. In 0.40 map.reset IS loadMap and takes
  ready nodes (loadMap(customMapNodes): only convertToSingleSided, no linkMap): the way out without DecalRoads.
- ticino_perf.csv of the first jump on the full map: posMs 1,711 + terMs 1,811 (the 57,298 AI DecalRoads re-clip on
  the block move), next1Ms 11,684 (frame after the swap), then a 30.5 s frame (the map.reset of the jump).
- stream.lua reads <user>/settings/ticino.json (preset, helper, diagnostics, field overrides); the csv files are off
  unless "diagnostics": true. A PC test that reads ticino_perf.csv must write that file first.
- The installer's helper and installer zips must not be called ticino_*.zip: the installer (and the game's mods
  folder logic of every earlier script) treats every ticino_*.zip as a level zip. They are helper_ticino.zip and
  installer_ticino.zip.
- Windows PowerShell 5.1 (Win11 5.1.26100) returns a JSON array as ONE object when a function returns
  Invoke-RestMethod straight (`return Invoke-RestMethod ...`): @(Api ...) had Count 1, the asset pages stopped after
  the first and the installer said "no ticino_base zip" (PC test 2026-10-30). Assign the result first (`$r = ...;
  return $r`). The pwsh parse check of ticino_tools.yml cannot see this: run -ListOnly in 5.1 after any change to Api.
- Installer test on the main PC (2026-10-30, 12c25f3): 5 zips downloaded, 84 sha256 checked, overrides moved,
  cache cleared, settings and shortcut written; the shortcut starts the game and the helper, which ends with the game
  (level 2.4 s, first jump swap 125 ms). One fault: ticino_tools.yml replaced helper_ticino.zip on the release while
  the installer ran (new asset id) and curl got 404 (error 22) six times on the old id. Get-Asset now reads the
  assets again after a failed try and takes the new one. Run from PowerShell with `*>&1`, curl's progress bar on
  stderr shows as NativeCommandError (not from the .bat): cosmetic, not changed.
- Helper test on the main PC (2026-10-30, 4 flights Manno -> north at 33 m/s, warm cache): the helper works
  (window wait at a jump 62-72 ms) but changes nothing in the frames (28.1 vs 28.4 fps at the 30 cap). The real
  hitches: the terrain swap frame 207-256 ms at every window move (terrainFile ~105 ms + the frame after), the forest
  after a spawn (~75 frames of ~190 ms for ~100 s at PER_FRAME 250, the budget was looked at only every 64 items) and
  the AI map read at a jump (25.6 s, PR #105). forest.PER_FRAME 64 did not help (see Streaming helper process).
- Installer on an incomplete release (2026-10-31, ticino-all-cdae while two slices were rebuilt): every ticino_*.zip in
  mods not named in the release counted as old, so the valid ti_2_4 zip was moved out, and the Move-Item error
  ($ErrorActionPreference Stop) ended the install (the PC run discarded stderr, so no message). Now only zips of a zone
  the release has under other names are old, the others are kept with a warning, and a failed move does not stop it.
  Capture stderr (`*>&1`) when running the installer in a test.
- The cloud session could not run a downloaded pwsh to check the PowerShell scripts (auto mode refused code from
  outside): ticino_tools.yml parses every install/*.ps1 in pwsh and in Windows PowerShell 5.1 before packing.
- `gh api --paginate` on release assets failed through the proxy (it follows a "repositories/<id>/..." next link,
  403): page by hand with &page=N.
- Pushing a branch for the first time (or the same commit to a second branch) starts every workflow whose push
  paths the branch's commits touch, as if every file changed: the first push of claude/project-thread-361hr5 (a
  merge of n0o5te) started zone_build.yml for the 59 zones of zone_list.txt, ticino_region.yml, ticino_all.yml and
  ticino_test.yml (2026-10-29 19:28Z); pushing ticino's commits also to claude/project-thread-mfvmk9 doubled
  ticino_all/ticino_tools (both write the same draft release). The zone build and region run were cancelled after
  25 min (19 runners busy). Push Ticino work only to `ticino`; check `actions/runs?branch=<new branch>` after any
  first push and cancel what was not meant.
  Again 2026-10-30: merging origin/ticino into claude/project-thread-qgsibb (.cdae) and pushing started ticino_all
  (4-zone retry list + base), ticino_tools and ticino_helper on the thread branch; cancelled at once (the base job had
  to be force-cancelled: a plain cancel left it running; it stopped at its first step, nothing uploaded). Before
  pushing a merge of ticino, check whether it brings changes to all_stamp.txt, helper/** or install/**.

## Stutters of the Ticino and what BeamNG.Earth does about them (thread "Eliminare gli scatti del Ticino", 2026-11-01)

- BeamNG.Earth (github.com/TecnaGamer/BeamNG.Earth, MIT) clones fine with `git clone --depth 1` in the cloud. Its
  answers to the same problem: (1) governor.lua: streaming gets ~2 ms a frame from a token bucket, and a heavy step
  (terrain commit) runs alone with 2 quiet frames before and after, because the engine moves the world by a smoothed
  frame time (median of 3 + slow average): a LONE slow frame is dropped (a hitch, game speed right), two or more in a
  row pass and the game runs slow then fast. Our PC flights had 8 "near objects" bursts in 1.6 s, one EVERY frame,
  exactly the bad pattern. (2) framepacer.lua: frames shorter than the recent 70th percentile sleep the rest
  (socket.sleep in onPreRender), on by default, costs up to a tenth of the fps. (3) server/staging.py: temporary files
  outside the user folder (the game's file watchers fire for every file made or renamed in it, up to ~1 s a frame)
  and one read of every new file on Windows before the game opens it (the antivirus scan of a first open cost the
  game 20-184 ms a tile file). (4) TerrainBlock castShadows 0 (every block move redrew the cached sun shadow map). (5)
  pooled shape and Material names (the frame cost grows ~0.3 ms per 1000 distinct shape files ever loaded in a
  session: "long sessions get more stuttery"). Not ported: (5) needs the server to serve fixed slot paths.
- Ported (ticino/pace.lua, stream.lua): the gate (every scene-changing step: near objects, bursts, forest, collision
  cells, rebuilds, the terrain swap waits for QUIET=2 calm frames, open while paused, CALM_TIMEOUT 30 frames), the
  pacer (settings "pacing"), engine subsystems in the slow-frame lines (Engine.Debug.getLastPerformanceMetrics), the
  helper/server write_atomic with staging + warm read, terrainShadows as a setting (default still on: mountain
  shadows must be checked in screenshots first). The window job's files and its swap are now in different frames.
- Forest frames (~200 ms a touch "whatever it adds", PC 2026-10-30/31) fit BeamNG.Earth trees.lua: a frame adding or
  removing Forest items costs the engine ~0.5 us for every item in the level of each SHAPE touched (any Forest), and a
  pass touches nearly all 43 tree shapes. Earth splits the populations with SHAPE_VARIANTS path spellings
  (dir/./name). forest.SHAPE_VARIANTS (default 1 = off) does it per block; to be checked on the PC with 4 (frames, and
  no imposter squares: a respelled path may need its own imposter bake).
- tests/sim_stream.lua cannot judge the gate: its frame "wall time" is the Lua's CPU time, so every frame is calm;
  it only proves no Lua error and the same throughput (2,402 vs 2,406 objects in 120 s with SPAWN_MS=30).
  tests/pace_test.lua emulates the engine's filter for the effect. sim_stream needs a level: curl ticino_base_1.zip
  and ticino_ti_0_0_1.zip from the public pre-release ticino-v1 (2.1 GB, ~1 min) and unzip both into one folder.
- Phase 0 of the exe patch study (2026-12-21, kit tests/game/lag_swap, 0.41.0.0 build 332972, ticino-all-cdae): the
  stand runner could not copy the helper's window files (/temp/ticino/helper/h1_*.ter/.png: "stand: copy failed"),
  so its first S1 did nothing: run stand tests with "helper": false in settings/ticino.json. Standing still at Manno a
  re-swap of the .ter under a new name costs the setField+postApply call (35 ms at 1024, 113 ms at 2048) and only
  ~25-30 ms in the next 6 frames; a new base map alone costs nothing (0 new cache dds at 1024). In flight the same
  call is ~29 ms (terMs) but the frame AFTER the swap is ~110 ms (next1), and with the base map kept (BASE_MODE jump)
  260 ms, RenderShadows ~217: the cost is in drawing the block at its new place, not in the base map or the cell
  build. So BeamNG.Earth's terfast (cell scans) can save at most part of the ~30 ms, and texkeep (packed base
  textures) nothing. 594 "dont have required size of 512-512" lines per flight in beamng.log (base maps not 512 px).

- Shadow redraw round (2026-12-22, thread of the "pari" bench, analysis ticino_pari/analisi_stream.md in the project
  folder): in the r4 logs RenderShadows was ~20 ms in EVERY frame that made a static object, whatever it made (0 objects
  and only far shapes 19.6 ms, 1 object 19.8, 2-3 20.6, 16+ 20.2, a near frame of ~95 objects 18-19; H/I with 2-3x the
  burst 20.5 / 21.5): the cached sun shadow map is redrawn once per such frame. A burst frame = Lua ~24 (budget-bound,
  the queue never empties in flight) + ~20 shadows + ~4 render; ~880 a flight. The two "dynamic is bad" results of
  2026-10-30 (Lugano 14 fps all dynamic; SETTLE_MS "a flipped object stays costly") were both measured BEFORE the
  empty material block fix (97c93a1, 23:10 that evening), with hundreds of draw calls per piece: they do not tell what
  dynamic objects cost now. New switches, all off by default until the PC measures them (variants J-O in
  tests/game/pari/varianti): objects.DYN_FLIP / settings dynFlip (non-colliding streamed objects made dynamic, turned
  static by flip() in one gated frame every stream.FLIP_EVERY_MS once within SHADOW_RING 3 tiles: beyond 800 m a dynamic
  object is in no cascade), FLIP_MODE remake, FAR_DYNAMIC / farDynamic, NO_SHADOW_GROUPS / noShadowGroups.
  sim_stream without REALTIME showed only 2 flips in 120 s (FLIP_EVERY_MS is measured on the CPU clock, as the bursts):
  judge any ms-timed rhythm with REALTIME=1 (there: 4,807 turned static, none left dynamic within the ring, same
  throughput as the defaults, 11,335 vs 11,340 objects made). In that sim at 33 m/s with 5 ms a spawn the queue never
  reached ring 4, so nearly every object is flipped within 2 s; buildings (r 6) stay dynamic only when the queue keeps up.

## Shapes compiled to .cdae (beamng/ticino/dae2cdae.py, 2026-10-29)

- The zones' shapes are all bng.write_dae files (one node `<name>_a<size>` per detail level, one <triangles> per
  material, VERTEX/NORMAL/TEXCOORD/COLOR with the same index for every input): dae2cdae parses only that and refuses
  the rest (trees' bb_autobillboard, transforms, polylists), which stays .dae. Forest shapes (managedItemData) and
  shapes with prebaked imposters beside them (x.dae.imposter.dds) are never compiled: the imposter names follow the
  shape file's name.
- cdae.encode's `lods` follow BeamNG.Earth's convention (the main mesh drawn from lods[0]'s size up), NOT Collada's
  (each node's trailing number is its OWN size, nothing drawn under the smallest): cdae.encode_details writes our DAEs.
- First self-check failed on 6 of 709 shapes: the test flipped v in float64, the writer (as the engine) in float32
  (2048.0325 vs 2048.0322 on large building uvs). Compare in the writer's precision before suspecting the writer.
- region_slice compiles AFTER collision.build (it reads the .dae) and rewrites the tiles itself; the base cannot see the
  slices' files, so the shared shapes are decided on both sides by the same test (dae2cdae.compilable) and the
  slices list what they left as .dae (slice.json "cdae.kept"). objects.lua falls back to the .dae if a .cdae is missing.
- The proxy blocks `gh api --paginate` on a release's assets (it follows a repositories/<id> URL: 403): page by hand
  with `?per_page=100&page=N` (a draft release with 178 assets showed only 100).
- `rm -rf zsrc/*` after a `cd` in the same command was blocked by the safety check (relative glob): use absolute paths.
- Golden check against 43 .cdae the game wrote on the main PC (tests/test_dae2cdae.py --golden, 2026-10-30): the
  game TRUNCATES vertex colours (floor(c*255), our first writer rounded: off by 1), computes tangents in float32, skips
  triangles of zero uv area and falls back to (0,0,1) for a zero tangent (not orthogonalised); it orders the triangles of
  a primitive its own way (same set, same picture). After matching that: 33 comparable pairs identical in positions,
  normals, colours, primitives and triangles; tangents differ on 2.5 % of the vertices, all with degenerate uvs. Ten
  pairs came from another version of the shape (the cache was older than the zips): compare positions first and drop
  such pairs before calling the converter wrong.
- First full .cdae build (run 41095920457): slice ti_1_m2 stopped in compile_level (min of an empty array): a shape whose
  <triangles> blocks are all empty. parse now refuses it (stays .dae), and any other error of one shape keeps that
  shape as .dae (listed in cdae.kept) instead of stopping the slice.

## Ticino server (thread "Studiare la mod tutta nel server", 2026-10-29)

- With the 88 Ticino packs in mods the game spends 75-81 s at EVERY start in initDB (beamng.log: the last
  "mountEntry" at 5 s, "took ... to reorganise 596326 files" at 80-86 s): mounting is per file or per byte, not free.
  Runtime FS:mount of one zone pack would cost about 1 s on the game thread: the server puts loose files under temp
  instead. Read the game's own log for a cost before guessing it.
- The game's .cdae cache of our zone DAEs lives at temp/<same path>.cdae (12 GB after four zones on michi's PC).
  dae2cdae.py output vs those files: same geometry; the engine keeps the DAE node tree (base00, start01) and names
  the details detail<size>, sets smallestVisibleSize to the smallest detail (a shape is hidden below it: cdae.encode
  drew everything down to 2 px), takes the LOD meshes' own normals (encode ignored them), stores colours truncated
  (floor(c * 255)) and reflectanceMap = the material's index. Device files more than 7 folders deep cannot be staged:
  copy them to a shallow folder first (temp/claude_cmp on michi's PC, left there).
- raw.githubusercontent.com is blocked from michi's PC device shell too (403): files reach it only through the thread.
- The pkill self-kill again (exit 144): `pkill -f "[t]icino_server.py"` in a command that also ran
  `server/ticino_server.py`. Kill by PID in a call of its own.
- Server mode, first try: re-asking for late tiles called forest.retarget at every ready.json change; the forest queue
  restarted each time and the far ground (made only when objects and forest are idle) was never made (10 far tiles
  instead of 1,155). Ask again only for tiles that were late and are ready now, at most once a second.
- The "packs in mods" probe must not test one tile file: the first key of stream.json tiles may be a zone that a test
  install does not have.
- ticino's own dae2cdae.py (build-time .cdae, PR #103) replaced the server's: the server calls compile_bytes(bytes).
  A shape it raises Unsupported on is counted as failed and NOT served (the tile names it as .cdae): watch "failed" in
  the server's status line. Zone packs built with the .cdae already are copied as they are.
- PC test of the server (2026-10-31, kit c77c2de): game start 85 s -> 4 s, level load the same, flight 94 fps, but
  standing still in Lugano from an empty cache the scene never settled (live 1,357 -> 6,943, 27 fps after 6 min). In
  the simulator: every tile the server finished made the streamer re-queue its objects and trees and force a collision
  rebuild (68 rebuilds against 1 with the packs). files.poll now holds the tiles that came until none came for
  SETTLE_MS (at most SETTLE_MAX_MS, at once within URGENT_RING of the car), and a refresh rebuilds the collision only
  for a tile within one ring and touches the forest only within its radius: 5 rebuilds, the scene still in ~40 s.
- tests/sim_stream.lua without REALTIME=1 runs its clock on CPU time: with SPEED=0 the bursts wait forever ("wait
  burst") in BOTH modes. Compare server and packs standing still only with REALTIME=1.
- adopt with shutil.move hit WinError 32 on a zone zip held by a ticino_helper.exe left running (a PyInstaller onefile
  child survives Stop-Process of its parent): the 1.85 GB copy was made and the original stayed. adopt now probes every
  pack with a rename first and moves nothing while one is open, and a cross-disk copy goes to .part and is removed
  again if the original cannot be.
- PR #104 was merged with conflict markers left in beamng/ticino/README.md (the merge of ticino into the thread branch:
  only CLAUDE.md, stream.lua and dae2cdae.py were checked). Run `git grep -n "^<<<<<<<"` before every
  commit of a merge.
- Restarting the thread branch from ticino after the merge and pushing started ticino_all.yml on the thread branch
  (the ticino commits new to the branch touch all_stamp.txt): force-cancel at once. ticino_tools.yml now runs only on
  ticino (a thread branch with installer changes replaced the release's tools); installer changes are tested with
  ticino_install_check.yml (check_stamp.txt: parse, Move-Zip, Test-BaseServes, -ListOnly, no upload).
- Windows PowerShell 5.1's ZipFile.CreateFromDirectory writes entry names with backslashes: a check of a zip entry by
  name must take both separators (Test-BaseServes said "no files.lua" on the test zip).
- It happened a second time when the branch was restarted from ticino again to bump exe_stamp.txt: every restart of a
  thread branch onto ticino commits that touched all_stamp.txt starts ticino_all there. Bump a stamp on the branch
  only after checking `git log origin/<branch>..origin/ticino -- beamng/ticino/all_stamp.txt` is empty, or force-cancel.
- A new server flag (--game-pid) was merged into the installer while server_ticino.zip on the release was still built
  without it: the shortcut would have started a server that stops at once (argparse error). Rebuild the exe (exe_stamp)
  in the same round as any installer change that passes a new flag.

## View distance of Ticino (farlod.py, objects.lua FAR_LOD, 2026-11-01)

- Up to ticino 8008a51 nothing stood past the far tiles (16 tiles of 384 m, ~6 km) and LevelInfo.visibleDistance was
  12 km: the mountains ended in the sky. farlod.py (run by region_base.py) makes 3,377 coarse tiles (levels 2-5: 1.5 /
  3 / 6 / 12 km, 33 x 33 vertices like a far tile) from the 39,300 far tiles (read by HTTP range from the slice zips in
  ~90 s), ~300 MB raw, ~107 MB zipped in the base; objects.lua shows them as BeamNG.Earth's quadtree (~500 more drawn
  tiles). stream.lua sets visibleDistance 60 km and haze 6e-5 (settings viewKm, fog) only when the base has them.
- A far tile's .cdae vertices are reordered by the writer (cdae first_use) and the skirt repeats the border's xy 4 m
  lower: read a far tile by the xy of its vertices, keeping the highest z, never by vertex index.
- First Lua version, checked by tests/far_lod.lua (every far tile covered exactly once each frame): at a teleport the
  old coarse tile under the new terrain window stayed drawn with the terrain (64 tiles doubled). Coarse tiles that
  reach into the window are hidden now (a few holes round a jump while the new far tiles come, never two layers).
- Not tested in the game yet (2026-11-01): FPS with ~500 more static tiles and 60 km view, and whether the borders
  between levels show (each coarse border vertex is the highest far height of its stretch, skirt down to the lowest).
- First look in the game (PC photos from San Salvatore, 2026-11-01, bases 69a1db7 .. 4a53bd1): the ground ended ~6 km
  out in a straight edge (the square of the fine far tiles), no coarse tile anywhere, although the log had "far levels
  2..5: split within ..." (no override, current base, packs mode). The coarse tiles were queued and never made: after
  the jump's FAR_JUMP_MS (which made the fine tiles, nearest first) only the bursts make far tiles, and a burst gave
  stepFar what the objects and the forest left of BURST_MS, i.e. nothing while objects were queued (always, driving or
  in a town). The far trees are stepped INSIDE stepFar, so they never came either (FAR_TREES_MIN_MS could not help:
  stepFar was not called). The sim showed it only with SPAWN_MS > 0: 166 far tiles (all from the jump) for a whole
  150 s flight with 1,255 queued; with free shapes every queue drains at once and the starved step looks fine. Now
  stepFar gets FAR_BURST_MS (6) of every burst before the objects: REALTIME=1 sim, 1 ms a shape, 0 -> 252 coarse tiles
  in 2 minutes of flight. Judge any budget change with REALTIME=1 and SPAWN_MS > 0 (the burst clock is CPU time
  otherwise: 18 bursts in 60 s of driving instead of 170).
- The thin dark straight lines over the plain and the lake in the same photos (they ran on from the land into the lake,
  so not the WaterBlocks) were the far tiles' NORMALS: cdae.write without normals takes face_normal_sum, and the
  skirt's vertical faces share the border vertices, so every border vertex leant 45 degrees out of its tile (a slice's
  far tile: border median 45.0, inside 0): a line of shade along every 384 m tile edge, and every coarse tile edge. A
  ray-cast render with Lambert shading of those normals made the photo's grid of lines; with central differences on the
  height grid they were gone (scratch view/shade.py). farlod.build_fine now writes the far tiles again in the base
  (farlod/l0_<cx>_<cy>.cdae, stream.json farFine, objects.lua loads them as they are, never from the server): the
  slices' heights and colours to the mm, the far ground's own normals across tile and zone borders (normals_at), 39,300
  tiles in ~30 s; the coarse levels get normals_at too, blocks.far_cell far_normals (for a future slice build). Give
  any mesh whose border vertices are shared with a skirt or other extra faces its own normals.
- Since then the base comes in four parts (region_base, pack_region.pack_fixed: sorted, one date and mode, bytes that
  depend only on the files): 1 scene, Lua, map, textures and the rest; 2 the far ground (farlod levels 0-5, ~1.2 GB);
  3 the far trees; 4 the far houses. The installer keeps a zip with the release's size and sha256, so a base rebuilt for
  its Lua sends ~0.3 GB instead of everything. Anything that handles "the base zip" must take every ticino_base_<n>.zip
  the release lists and read info.json / files.lua from ticino_base_1.zip: the server's download command removed every
  other ticino_base_*.zip when it took one (fixed in ticino_server.py, exe not rebuilt) and the GUI app of PR #106
  retired the others and read the last-sorted one.
- A fixed packing is not enough: the FILES must be the same bytes too. Part 4 changed between two bases with no change
  to farbld (the sha256 of the 6705113 base), and two local runs of fartrees on the same rows differed in 30 of the 36
  coarse tiles: the coarse tiles and blocks were assembled in the order the pool's imap_unordered handed the tiles
  back, and bng.material gives every material a random uuid4 persistentId (pipeline/bng.py pid()). The coarse sets
  are now joined in tile order and the far materials take a uuid5 of their name: two runs with 4 workers, 0 of 390
  (trees) and 287 (houses) files differ. Build a part twice and compare the files before trusting it to stay put.

## Ticino map and spawn names (worldmap.py, 2026-11-01)

- The stock big map (M, freeroam/bigMapMode.lua) is a 3D camera over the loaded level framed on
  `core_terrain.getTerrain():getWorldBox()`: in the streamed Ticino that is the 3 km window round the car. A first plan
  (a photo mesh shown only in big map mode, the terrain box faked) was dropped for BeamNG.Earth's way (michi: "prendi
  spunto da beamng earth"): replace toggleBigMap / enterBigMap with a 2D UI route of our own drawing level-file tiles.
- The far ground's vertex colours (12 m, every zone, `farlod.Ground`) already look like a map; no imagery service is
  needed (swisstopo WMTS is blocked in the cloud anyway). `farlod.read_release('ticino-v1', ...)` reads them by range in
  ~2 min for a local test.
- Every zone's route spawn points are called spawn_magliaso / spawn_mid / spawn_pura (build_level.stage_spawns copied
  from the Malcantone): 452 points, "magliaso" at Airolo. The village points carry an ASCII slug only. swissNAMES3D is
  blocked in the cloud: worldmap.fetch_settlements falls back to the slugs; check `spawn_names.json` of the base run.
- Lua 5.5 (lupa, for a quick stub test of a mod file) has no math.atan2; LuaJIT in the game does.
- The first names (base of 2026-11-01) took the NEAREST swissNAMES3D "Ort" of any size: alp hamlets (Pardé, Büèe,
  Ligiazun) over the village 1 km away, labels 10 km off ("Cioss Prato (10 km SW)") and repeats numbered ("Stabio (2 km
  SW) 2"). Second try (base 12:00Z): "never give a place twice" pushed points onto unknown hamlets (Manno (0.6 km S) ->
  Taiáda) and a strong town weight gave "Andermatt (13 km W)"; and swissNAMES3D lists every name of a place as its own
  row (UUID shared): "Bellinzone (3 km SW)", "Lucarn" (Locarno) slipped past the village names. Now: one entry per
  UUID with its official name, never an exonym (a zone's village point "ligiaun" is Lugano: its Romansh exonym was
  the village slug, and taking the village's spelling first renamed Lugano Ligiaun in the third base), a mild weight by EINWOHNERKATEGORIE
  (x1-2.5), a used place again with distance and direction, beyond FAR_M the plainly nearest place. Compare the whole
  spawn_names.json of a run with the one before (changed labels), not a few samples. spawn_magliaso_paese is a
  VILLAGE point: strip "_paese" only after the GENERIC test (its slug is "magliaso").

### The map painted again, the races always on it (2026-12-26)

- michi: "le cronoscalate così non si vedono nella mappa ... puoi farla la mappa un po' più carina". The races WERE on the page,
  behind a "Races" button that was off when the map opened: nobody found it. What a player looks for must be there on opening.
- The far ground's vertex colours are made for the game and gave a murky olive map (the note above, "already look like a map",
  was wrong). worldmap.py now paints: a table from ground colour to map colour (PALETTE), relief shaded from the 12 m heights,
  snow by height, lakes where the ground lies under the WaterBlocks' level (sub-pixel shore), roads drawn 3x finer. No
  imagery: swisstopo's photo ends at the border and the level does not.
- Level 0 is now 3 m a pixel and SPARSE (only tiles with roads): 1,722 tiles, 62 MB, about 70 s with 4 processes. Code that needs a
  whole level must take level 1 or coarser (races.previews does); the page puts the parent tile under a missing one.
- Tried on the way: small lakes have no WaterBlock (Muzzano came out brown: their two ground colours are in PALETTE); those
  colours also occur as single squares in the woods (blue specks: pieces under LAKE_MIN take the ground beside them); a
  water rectangle reaches cellars and underpasses in Lugano (blue dots, same rule); the catalogue's race lines are cut to
  8 m or so and made spikes of the Tremola's hairpins (dati/race_lines.json is 1 m exact).
- To see the page without the game: vite + @vitejs/plugin-vue, a main.js that mounts TicinoMap.vue with a fake
  `window.bngApi.engineLua` (uiInfo -> map.json, uiState -> a car, uiGo -> ok), Playwright. The ground of a test: `farlod.read_release(
  'ticino-nightly', ...)`, 65 s.
- The Malcantone keeps the stock map of the game: read in its Lua (0.41), missions stand on it with "quick travel" to their start.

## Visible defects of the in-game test (spawns.py, minimap.lua, teeth.py, roof materials; 2026-12-22)

- Spawns (region_base.free_spawns, spawns.py): build_level.stage_spawns put the village points on the middle of the
  nearest 4-10 m Strasse line at road + 0.8 m; swissTLM3D runs such lines across cobbled squares and between houses
  (Lugano ti_1_0_spawn_ligiaun: 1 m from a house wall). Strict audit of the 452 (exact 4.8 x 2 m box): 412 ok -> 444.
  Mistakes made: (1) Roads.near took a hypot over all ~600k AI segments for every junction test, the first full run
  went past 25 min: bucket grid + junction test only on the candidates (MAX_TRIES), now 15-40 s warm. (2) A first
  policy moved every spawn to a main road (264 "minor road" misses, village points moved for nothing): a point stays
  where its own road (>= 0.8) passes the checks. (3) Slopes gave "something in the box" hits from the road itself: fit
  a plane under the wheels, test the height over that plane, a grade allowance in the wall test. (4) check() stops at
  its first failure: an audit that counts reasons sees only the first one (Lugano looked "not on asphalt" only).
- HUD minimap: stream.lua AI_MAP is false, map.getMap() is empty, the stock ui_apps_minimap_roads.drawRoads draws
  nothing. minimap.lua replaces drawRoads (BeamNG.Earth's way) with the roads of map/roads.bin (worldmap.minimap_roads,
  1.3 MB for 57k roads). Not yet seen in the game.
- Mendrisio "teeth": the zones were built before the v3.2 wall_teeth step (only on main), and lod.py is not on the
  ticino branch either. teeth.py ports wall_teeth to the slice. Mistakes: the first render looked along the spawn's
  heading (-113 deg, into houses), michi's camera looked north at the curved wall (80 deg): ask where the camera
  looked. The wall_teeth port alone left the visible saw (render unchanged): a cross-section showed a hump 2-3 m in
  front of the wall, DTM smear between two wall lines cut by the alternating split; a 3 x 3 grey-opening pass within
  5 m of the wall feet (teeth.saw) takes it (teeth > 0.5 m 3477 -> 840 in 200 m round the spawn). What stays is held
  by road meshes behind the wall (a 1.5 m grid square across a wall cannot do better without a skirt).
- Chiasso "bare poles": no forest, no catenary within 119 m. They are roof_posts.py posts under a roof that reaches
  2.5 m out over walls built along the cadastral outline (close_roofs); buildings_mesh.soffits subtracts the
  building's own ground plan (the whole roof plan there), so the eave had no underside and the roof faces up only: from
  the street only the posts showed. Base fix: region.two_sided_roofs (bld_roof_* doubleSided, as the walls). Look for
  merged shapes (p at a tile corner) before concluding nothing stands there: tiles list them at the tile origin.

## Far trees of Ticino (fartrees.py, objects.lua far trees, 2026-11-01)

- michi: "non puoi anche aumentare la distanza degli alberi?". More rings of Forest were not the way: every frame that
  touches a Forest cost ~200 ms on the PC. fartrees.py (run by region_base.py) bins each tile's tree rows (the slices'
  t_*.trees.json, read by HTTP range) on a 28 m grid, one card per cell (two crossed quads, a clump texture made in
  numpy: fartrees.png 4 kinds x 2), and objects.lua shows them as plain TSStatics (collisionType None) from the Forest's
  RADIUS out to FAR_TREES_RADIUS (12 tiles, settings "treeKm"). A tile coming into the Forest's rings keeps its cards
  until forest.made(key) (at most 20 s): no gap at the line where the real trees begin.
- A ProceduralMesh was no option for them: it always enters the static collision (EarthNG: disableCollision does not
  take it out; every rebuild would pay for ~400k card triangles). Render-only things must be TSStatic + collisionType None.
- Size on ti_0_0 (397 tiles): 30 MB raw, 6.4 MB zipped; all of Ticino ~0.5 GB zipped in the base. Cells of 24 m were
  only 20 % bigger than 28 m (most cells hold few trees). Not tested in the game yet.
- v2 (michi 11:37Z: "gli alberi devono vedersi sempre come anche le case", "metti gli alberi low poly lontani del
  Malcantone"): the clumps are now drawn from the side views of the Malcantone's far trees (dati/far_imposters, 8 side
  views per model at 256 px, cells 8-9 are from above). The game bakes those imposters' albedo in LINEAR light (the
  fir's crown reads 8,12,7 in the DDS): convert to sRGB before using one as a colour map, and it still reads pale
  (SATURATE 1.4). The bare trunks of the imposters stood out as pale bars in a clump: below the fill line, pixels with
  no green take the under-fill's shade too. Coarse tiles l2_<bx>_<by>.cdae (4 x 4 tiles, cards of 64 m, +20 % of the
  fine bytes) carry the woods to FAR_TREES_RADIUS 40 tiles (~15 km); fine tiles only in the blocks within
  FAR_TREES_BLOCKS0 (2) of the car's block. A level change keeps the old shape until its cover is there.
  tests/far_trees.lua checks it: its first holes were the test's own (a first move of 7 tiles, and a made-up Forest
  that dropped its old rings before the far tiles came): count a tile the Forest still shows as covered.
- PC A/B flights at Manno (2026-11-01, base of 00:19Z, 150 s): gate+pacing on 83.1/84.6 fps vs off 90.1/80.5 (noise),
  frames over 100 ms 7-8 in every run. The gate as first written let more steps into a frame that had already changed
  the scene ("costs nothing new"): it concentrated the same cost into 2-3 frames of 400-550 ms. Now one scene-changing
  step a frame (pace.SAME_FRAME false). Pacing: no measurable difference, off by default. SHAPE_VARIANTS 4 was worse
  (a 537 ms near-forest frame with 255 ms "Ticking"): stays 1. The near-forest frames of 195-270 ms were the streamer's
  OWN Lua (createNewItem ~70 us a tree, 2,400-4,000 trees a pass), not the engine: forest.PASS_MAX_MS (30) splits a pass.
  After the jump's map.reset LuaGC took up to 520 ms in one frame: a full collectgarbage at the end of the paused hold
  (GC_AFTER_HOLD; the sim shows 180-245 ms there, inside the pause). A 482 ms frame with lua 0 in the streamer was other
  Lua (traffic/AI?), not looked at. Terrain swap 226-272 ms = terrainFile ~115 ms Lua + RenderShadows 102-135.
- PC round of fc13b35 (2026-11-01, 3 runs): the full collectgarbage('collect') at the end of the hold took 1.2 s in
  the frame the game went on ("near objects 1342 ms, lua 1217 ms, LuaGC 104": an explicit collect is counted as the
  caller's Lua, not as LuaGC), worse than the 520 ms it was meant to remove. Now collectgarbage('step') for
  GC_STEP_MS a frame during the paused hold until two cycles end (the hold waits up to GC_HOLD_MAX_MS more), and the
  game goes on in a frame of its own. The "near forest" frames of 185-205 ms that added 7 trees ("forest passes 0
  items +7", lua 177-198) were the jsonDecode of the tile's rows before the pass loop (PASS_MAX_MS only looked at the
  clock inside the loop). forest.lua parses the rows itself, PARSE_MS a frame (a 2,593-row tile: 5 ms in luajit, same
  rows as json.loads), prefetches the queued tiles first, and a block's next pass waits for the next frame after
  PASS_MAX_MS. CACHE_TILES 120 was under RADIUS 4 + the prefetched ring (121 tiles): 200.
- PC round of 4a53bd1 (2026-11-01): the 1.2 s frame was gone, but the hold ended "not all collected in 75 ms of
  steps": a time cap (3 s past the hold) let only 3 frames of steps happen (the paused frames are long), and LuaGC came
  back as 210-370 ms in 3 frames of the drive. The hold now waits for the two cycles by FRAMES (GC_HOLD_MAX_FRAMES).
  The 4 "near forest" frames of 186-196 ms (Lua) were still there with the own parser: about one per new 3x3 block
  early in a flight, when the Forest pool is empty and the frame creates and registers a Forest. forest.POOL_WARM
  makes 24 Forests at init, and the slow-frame line gives the step's parse / new Forest / slowest item ms to tell.
  terrainShadows false moved the swap's RenderShadows 110-122 ms into Render: no gain, stays on. A "wait burst"
  frame of 443-519 ms (Lua 382-435, streamer lua 0) ~10 s after the hold in every run is another extension's Lua.
- PC flights of 00e48dc (server mode): near-forest frames gone (POOL_WARM), frames over 100 ms 4-5, but over 50 ms
  190-226: ~15 "burst" frames of 120-430 ms, lua 66-79 + LuaGC 36-336. Each part of a burst (deletions, far houses,
  far ground, the far sets' <P>_MIN_MS inside stepFar, objects) looks at the clock only AFTER a spawn, so each made
  one shape past the burst's 20 ms. The burst now passes each part only the time left, and stepFar gives the minimum
  to one far set a call in turn. The forest row cache was a table a row (~600k live tables in 200 tiles), walked by
  the collector every cycle: the rows are one flat array a tile now.
- The "wait burst" frame of ~480 ms (engine Lua 411-417, streamer lua 0, traffic off) ~2 s after the hold was the stock
  minimap: ui/apps/minimap/roads.lua drawRoads builds a kd-tree of every navgraph link at its first draw ("if not
  kdNodes"), the 57k roads after the jump's map.reset, and resets it only at mission start/end. The traffic signals
  were ruled out first (their setup runs inside the map.reset frame). Found from BeamNG.Earth's notes
  (long-distance-gps.md 1.4). stream.lua now resets and builds it in the paused hold, once onNavgraphReloaded says
  the new map is there (map.reset lands a few frames after its call). The hold after the map read holds a live Lua
  heap of 1.1 GB (the AI map): every GC cycle walks it, the root of the LuaGC frames; a smaller AI map is the lever.
  PC flight with the minimap off (2026-11-01): the ~420-460 ms frame gone; left 3 bursts of 143-395 ms, nearly all LuaGC.
  The streamer's own share of every GC cycle: stream.json's colCells (307,321 "x_y" strings) and far (39,300) were kept
  as string sets and as the decoded lists in cfg: a full collection of such a set alone took 47-51 ms in luajit (lupa),
  as number keys 2 ms. objects.lua keeps both as number sets (nk) and drops the lists. tiles / forestTiles (~50k
  strings) are still string sets. A set of many string keys costs every cycle: use number keys for big lookups.
  michi 2026-11-01 17:38Z ("intanto disattivala completamente"): stream.AI_MAP false by default (settings "aiMap"):
  stream.noAIMap deletes every AI DecalRoad at the start and reads the map empty (map.lua drops the graph it built at
  the load), no map.reset, hold or minimap build at the jumps. No AI traffic or AI driver in Ticino meanwhile.
  The first PC run (76c3d7e) logged "(map.reset failed)" with no reason (a bare pcall): the empty read at the start
  raised and map.lua kept whatever it had. noAIMap now logs the error with a traceback and tries again AI_RETRY_MS
  (3 s) later, up to 3 times ("AI map read empty again"). Never swallow an error with a bare pcall: log what it says.
- "IMPORTING TEXTURE" on the house walls (PC 2026-11-01, server mode, cold cache, still there after 10 min): the log
  had t_bld_plaster_b / t_bld_ashlar_b cooked without error but no "reloadResource File changed" for them (there was one
  for plaster_nm and ashlar_ao): a material bound while its colour map is being cooked keeps the placeholder. No
  descriptor or slot error. texwarm.lua now draws one quad per material of the level art (113: buildings, roads, walls,
  skin, trees; not the 4,000 sign/prop plates) for 120 frames at the start, game paused, before any streamed object
  (settings "texWarm"). Not seen in the game yet. The same log: "Could not open /levels/ticino/z/ti_0_0/.../
  cableway_ropes.cdae" (and pylons, cabins, lema_summit): the base scene's landmarks name zone files, which in server
  mode are not there at the load. region_base.static_shapes copies them into the base (static/<zone>/...).
  PC flight j_A of 76c3d7e: no placeholder walls, no cableway error. Left: the first spawn of a zone's sign shapes in
  one frame (direction_signs.cdae 195 ms, props_signs 230 ms in ti_0_1, warm cache): one shape names 45-270 sign
  materials, each a PNG of its own. texwarm.roll (settings "signWarm") holds such a shape in the objects queue
  (objects.warmReady, S.waitWarm) until each sign material it names (warmup_mats.json, found in the last 128 KB of
  the .cdae, where the material names are plain strings) was drawn on a 4 mm quad 0.5 m in front of the camera, 3 new
  a frame for 3 frames, at most ROLL_WAIT_MS. Sim at tile 20,19: 271 materials of 3 shapes, scans 27 ms. Not seen in
  the game yet: if the spawn frames stay, the cost is the material instances, not the textures.
- PC test of the far trees v2 (base 69a1db7, 2026-11-01): treeKm 15 and 0 gave the SAME picture from San Salvatore,
  no far tree anywhere, while the sim made them. The base held the shapes, the material and stream.json farTrees /
  farTrees2 (checked by range read). Suspect: stepFarTrees only got what stepFar's budget left after the far ground,
  and in the game a far ground queue that each shape takes ms of keeps the whole budget. Now the far trees get
  FAR_TREES_MIN_MS of every call, and the log says "far trees in stream.json ..." at start, "far trees at tile ..."
  at every update and "far trees: first shape ..." once: read those before guessing again.
  The real cause (found with the missing far levels, see View distance of Ticino): stepFar itself was never called
  in a burst while objects were queued; FAR_BURST_MS gives it a share of every burst.
- PC photos of base 00e48dc (2026-11-01, San Salvatore, far trees on): the far trees were PALE grey-green boxes in a
  checkerboard over every hill, far brighter than the far ground's forest beside them (~165,180,170 against ~90,100,95
  on screen at 3 km). Three causes, all in fartrees.py: (1) the card normals pointed straight up, so every far view saw
  them at a grazing angle (N.V ~0.1) and they took the sky's reflection (Fresnel), pale blue-white; a double-sided back
  face may also get the normal flipped straight down (dark), hence a bright and a dark face per card; (2) the atlas kept
  the imposters' own mean colour (broadleaves 80,94,73 sRGB: twice the far ground's forest 62,65,41 in linear light),
  while a flat card has none of the self-shadowing that makes a wood dark from afar; (3) the dark under-fill below pale
  crowns made each card read as a box. Now each quad is two single-sided faces back to back, counter-clockwise from
  their side, each with its side's normal tilted TILT (40) degrees up (no doubleSided), the crowns are scaled to
  CROWN_RGB per kind (36,48,30 conifers .. 50,64,34 broadleaves) and the under-fill is UNDER (0.65) of them. The
  trunks are told from the crowns BEFORE the scaling (scaled, a grey trunk passed as green and stood as a light bar).
  The tiles are twice the bytes (16 vertices a card): base part 3 ~0.42 -> ~0.83 GB. Not seen in the game yet.
- The "boxes" had a cause in the geometry too: a card stood level on the LOWEST tree foot of its cell with its top at the
  tallest tops, and on a slope a 28 m cell spans 8 m (median) to 21 m (90th pct) of height near Lugano: a quarter of the
  cards were 1.5 times the trees' height or more, flat-topped, and every wooded hill a staircase of blocks with a
  stepped skyline. A card now follows the plane of its cell's tree feet (fartrees.plane, ridge-regularised so one tree
  or a row gives no slope across; each quad sheared, its sides still vertical): cards over 1.5 times the trees 25 % ->
  0.9 % (coarse 64 m cards 9.6 %). The three.js preview (scratch farview2.py: far ground, far houses and far-tree
  tiles in headless Chromium) shows the stepped skyline gone, but NOT the game's light: the old pale cards came out
  dark green in it (Lambert, no sky reflection). Judge colours and brightness only on PC photos.
- PC photos of 547c25a (2026-11-01, San Salvatore and over the lake towards Paradiso): the cards were STILL pale
  grey-green whatever their atlas and normals (big light triangles on the Morcote/Campione hill, a pale dotted carpet on
  the slopes) and their even spacing still drew a comb on every ridge at 2-5 km. Cards were dropped: fartrees.py now
  makes a CANOPY, a height field on the far ground's own 12 m grid (farlod.Ground, region_base passes it; 24 m in the
  coarse tiles) at the trees' height over the ground, with the far ground's material setup (vertex colours, no texture,
  roughness 1, no shadows of its own) and normals of its own heights, so it is lit like the terrain, which reads dark
  from afar in every photo. A vertex is in the wood by the crown cover of the 2 x 2 cells round it; out of the wood it
  goes DROP under the ground (a steep wood edge, nothing on open ground), skirts close every tile border (the next tile
  may be real Forest or the other level). Blocks of 4 x 4 tiles are made with their neighbours' trees: the 11,468 fine
  and 1,496 coarse points two tiles share near Lugano are identical, two runs (2 and 4 workers) the same bytes. Lugano:
  21 MB raw, 7.9 MB zipped (the cards v2 about twice). A height "mean + 0.3 (tallest - mean)" made one tall tree
  (a few are scaled to 40-50 m) a pinnacle on the skyline: crown-weighted heights smoothed over the vertices round it.
  A pinnacle that stays in a render may be the far ground's own (a rock outcrop): render without the canopy first.
  Isolated garden trees are no canopy (cover under COVER_MIN): towns from afar have only their woods.
- PC flights of the canopy (1860ef2, l_A cold / l_A2 warm, 2026-11-01): the woods looked right, but the fps fell along
  the flight (78-91 -> 55-60) while the far trees grew 0 -> 448 live, "removed 0" on every far trees line. Three faults
  of the far sets, all found in the log lines, none in tests/far_trees.lua (it let every move settle): (1) fsUpdate
  cleared every shape's doomed timer at every tile change, every 11.6 s at 33 m/s, under the trees' 20 s hold (so since
  the far sets were written); (2) 1860ef2's "busy" rule restarted it while the set's queue had anything to make, and the
  trees' queue never emptied (~2 shapes a second from their 1 ms minimum in turn inside stepFar; a 33 m/s flight needs
  ~3); (3) the coarse blocks the fine tiles behind waited for were queued by distance, after every fine tile, and never
  came (0 coarse after 250 s). Now a wait counts from when the shape was first doomed for the same cover, the covering
  blocks go first in the queue, a coarse block waits only while its own fine tiles are queued (F.pend2), the trees get
  FAR_TREES_BURST_MS of every burst. tests/far_trees.lua "starved flight" (one shape a frame, 20 frames a tile, the
  20 s hold): the old code held 1.71 times the shapes the tile wants, the new 0.51. A test of a hold must run with the
  queue slower than the moves, not settled after each one.
- The dark flat pieces among the near trees under the Lema (PC photo of 1860ef2): canopy tiles kept over the real Forest
  (inner tiles wait for forest.made). Their drop check (fsDrop) ran only inside the set's own step (while its queue had
  work) or when every queue was idle, so while the objects or the forest worked it never ran: now in every burst.
- stream.lua logs a "counts:" line every COUNTS_EVERY_MS (10 s): fps and frames over 50 ms of those seconds, objects
  live / to make / to delete / houses held, far ground, far trees and far houses (live, to make, over real ones, waiting
  for a cover, dropped, timed out), collision cells, distinct shapes seen in the session, forest items, Lua heap. Read
  what grows next to the fps before guessing. extensions.ticino_stream.farSets(treeKm, bldKm) sets the far sets' reach
  at run time (0: none) for an A/B standing still.

## Far houses and the free camera (farbld.py, objects.lua far sets, stream.lua followFreeCamera, 2026-11-01)

- michi 11:37Z: "ottimizza la mappa in modo che si possano fare riprese aeree comunque dettagliate", "gli alberi devono
  vedersi sempre come anche le case"; 12:12Z: "nello streaming puoi fare che segue anche la cam libera quando schiaccio
  SHIFT + C?". Up to here the houses ended at the buildings' radius (6 tiles, ~2.3 km) and the far ground beyond was
  bare. farbld.py (run by region_base.py after fartrees) makes far houses from the level's OWN building shapes (the
  buildings group of each o tile, read from the slices by HTTP range): fine b_<cx>_<cy>.cdae per tile = the roof planes
  (rims, tile heads and ridge caps of roof_details dropped: pieces under MIN_AREA / MIN_WIDTH) + plain walls down from
  every free roof edge to the house's foot; coarse l2_<bx>_<by>.cdae per 4 x 4 tiles = one box per house of 40 m2 or
  more in the roof's colour. Lugano (ti_1_0, the densest zone): 256 tiles, 30,605 houses, 1.0 M triangles, 93 MB raw
  in 7 s; 30 blocks 18 MB. Roof winding: the engine's is clockwise seen from outside (normal = (p2-p0) x (p1-p0)).
- The far trees' code in objects.lua is now one "far set" for both (farSet/fsUpdate/fsStep/fsDrop; S.ft, S.fb):
  tests/far_trees.lua gives the same result as before the change (3,024 moves with a moment of two layers). The houses
  need it both ways: a streamed house leaving the radius is held in the objects queue until its far tile or block is
  made (bldHold, released to the queue's tail by onMade or after FAR_BLD_HOLD_MS), and an inner tile whose streamed
  houses are not all made (after a jump, a long queue, a fast free camera) shows its far tile until they are (F.fill,
  objects.bldMade). After a jump the objects took every burst and the far queue never ran: far houses get
  FAR_BLD_JUMP_MS in the jump frame and FAR_BLD_BURST_MS of each burst. tests/far_bld.lua: its first run reported 48
  holes at a jump that were the test's own (dropAll removes the old place's houses at once, by design): reset the
  "drawn before" set at a jump.
- The free camera: commands.isFreeCamera, else core_camera.getActiveCamName() == 'free' (BeamNG.Earth core.lua).
  Beyond FREE_AWAY_M (500 m; back at FREE_BACK_M 400) the focus is the camera and the game is paused (the car would be
  left without ground and collision); collision cells and rebuilds stay with the car meanwhile; the game goes on
  FREE_BACK_FRAMES after the car's near rings and cells are made again. A jump's own pause runs as usual inside it
  (pause(false) never unpauses while st.carHold is set). Not tested in the game yet.
- tests/sim_stream.lua FREECAM="x,y,t0,t1[,v]" emulates it (the sim's car time stops while paused, so t0/t1 count
  frames). A release asset being replaced answers 404 for a minute (the base was being uploaded): list the assets again.
- Merging the far sets with the other thread's far-tree fix (9af14dc, FAR_TREES_MIN_MS and its log lines): the fix and
  the log lines now live in the generic far set (fsUpdate/fsStep log "<far trees|far houses> at tile ...", "...: first
  shape ...", farSet "... in stream.json: ..."), and both sets get their <P>_MIN_MS of every stepFar call.
- `local function` defined BELOW its first caller is a nil global at the call (fsCount used by fsUpdate): move it up.
- PC test of the free camera (base 00e48dc, 2026-11-01): no "free camera away" line in the log after a flight far from
  the car. Not explained (the calls are BeamNG.Earth's; a scripted flight leaves followCamera(true) on, which skips
  the free camera logic, and the flight may have stayed within 500 m). freeCamera() now asks commands.isFreeCamera and
  core_camera.getActiveCamName with the player 0 and without, logs "free camera on/off, <m> from the car (<which call>)"
  at every change, and any camera more than FREE_FAR_M (1,500 m, or twice freeCameraAwayM) from the car takes the
  streaming whatever the game reports (tests/sim_stream.lua FREECAM: on, away, off, back in order).
- PC run g6_A of 547c25a: the camera far from the car took the streaming (FREE_FAR_M), but at the level's START too: the
  camera stood where the level put it, 6.2 km from the car at Manno, the first jump went there, paused the game and
  jumped back to the car (a 7.7 s frame); "free camera off, 6161 m from the car" was the first state logged, not an
  inverted word. The camera now takes the streaming only after it has been within FREE_BACK_M of the car since the
  start or the car's last teleport (CAR_JUMP_M in a frame); tests/sim_stream.lua CAMSTART="x,y,s" (the camera elsewhere
  for the first s seconds) shows the first jump going to the car. No call has ever said "free" on the PC: what each one
  answers is logged at every change ("camera calls: ..."), read those lines after a Shift+C test.
- The "light grey patches" of the 547c25a photos from San Salvatore (behind Paradiso, 1-2 km out) were a BAND of tiles
  with no house and no road at all, bare terrain and trees, between the made houses near the camera and the far houses
  beyond the inner radius: compare the same crop over all the runs of a view before blaming a colour (the 15:43 runs had
  the band in one shot and far houses in the next). After a jump the objects queue of Lugano takes minutes, and every
  hold of the far sets ran out after FAR_BLD_HOLD_MS (60 s) whatever was still coming: the far tiles over the town
  (F.fill) went while their houses were queued, and the coarse blocks round the camera went while the fine tiles that
  replace them were still in the far queue (~1 far house tile a burst). tests/far_bld.lua set the hold to 1e9, so it
  never saw it. A hold now counts only from when nothing more is coming: inner tiles while the objects queue has
  objects to make (F.coming), doomed shapes while their own set's queue has shapes to make. far_bld.lua "jump3 (short
  hold)": 249 frames with a hole before, 0 after. Test a timeout with the value the game uses against a slow queue.
- Under such a band the window's paved ground was what showed: the streamed asphalt map is the orthophoto (yards and
  streets as greys up to ~200, not one colour: a statistic over the first 6 blocks of a zone, all outside its towns,
  said "uniform") and the concrete under every house a flat 156. region_base.tone_window_greys tones every light grey
  window base texture (mean over GREY_CAP, low saturation) to farlod.tone_grey's colour (asphalt 133,131,126, concrete
  134,131,125) and takes its map out of baseTextures (the window and the helper take baseFlat, test_helper: same map).
  The paved ground of the window loses the photo's detail (it is under the road and yard meshes once they are made).
- michi 19:07Z: "e le case voglio che si vedono sempre! se mai usa un LOD per le case più lontane però voglio che si
  vedono". The houses ended at FAR_BLD_RADIUS (40 tiles, 15 km) while the far ground went on to the 60 km of view.
  farbld.build_levels adds levels 3-5 (blocks of 8, 16, 32 tiles: 3, 6, 12 km; the houses of each 16, 32, 64 m cell one
  box of their plan area, height and colours) and objects.lua's far set a quadtree over its coarse levels (fsWant,
  fsCover/fsCovered: a block that splits or merges goes once the shapes over its square are made), out to the view
  distance (stream.lua, unless "bldKm" is set). Lugano: +20 MB raw for the 111 MB of b_ + l2. All Ticino (base
  b6348de): level 3 459 blocks (1.8 M triangles), 4 139 (1.0 M), 5 40 (0.4 M), base part 4 233 -> 271 MB zipped.
- The far ground's coarse levels lie far from the 12 m ground under the houses (Lugano: level 5 vs 0 more than 10 m off
  under 29 % of the houses, p99 38 m; level 2 only 0.3 %): boxes at their true heights were 9.5-28 % under 1 m of their
  coarse ground (buried). A house quadtree on its own rings (2 blocks a level) would have stood a level on 3-4 ground
  levels across the presets; splitting a house level k block where the far ground splits level k - 1 (fsSplitD reads
  S.lod.D) puts it on ground k - 1 or k only, in every preset (level 2 on 0 or 2), and farbld.stand keeps the house's
  height over the higher of the two (mean of centre and corners) and its foot under the lower: 0.01-2 % under 1 m.
  Measure what the game draws under a far object (farlod.coarse_heights + drawn_height) before standing it on the DTM.
- First run of tests/far_levels.lua hung (far_bld.lua too, 20,000 frames a move): the cover of a coarse block counted a
  wanted inner fill tile that fsStep then skipped (its streamed houses had come) as missing, so the block waited
  forever. An inner tile's cover is its real things, never its fill shape (fsCovered). Run the old far set tests against
  any rewrite of the far sets: far_bld.lua and far_trees.lua gave the same live counts as before (213/219 fine, 0.51x).
- Then a drive of far_levels.lua stuck at 120,59 with two far tiles over the car's tiles for good (the 60 s hold in the
  game): objects.bldMade answered nil for a tile no longer in the tile cache (S.tiles keeps the CACHE_TILES 400 last
  read, first in first out), so its far tile never saw its houses made. Older than the levels (the old test's map was
  too small to evict anything); bldMade reads such a tile again. A cache that can forget must never be the only record
  of what is live.
- And after a jump its level check found level 3 and 4 blocks 66 tiles from the car (R 60): the band beyond the radius
  (kept for a car going back and forth) kept any shape of the old place that fell in it. A shape stays in the band only
  if it is of the level the quadtree would draw there (fsLeaf).

## White patches and lines on the lake from above (PC photos from San Salvatore, 2026-11-01)

- The light grey / white patches "like rock or snow" on the plain and the slopes from ~1 km out were the combined base
  colour map of the terrain window (stream.lua combinedRows, BASE_COMBINED): each pixel took the streamed map of the
  material under it, and the materials WITHOUT a streamed map (base texture under 2048: ForestFloor*, Bank*, Concrete
  and their twins, 61 % of the ground of ti_0_0) took the first one, t_base_asphalt_b, light grey (166). The near
  ground looked right (detail textures), the base colour shows from the detail distance on. The far tiles' colours were
  right (dark forest). Now stream.json baseFlat (blocks.base_flat: the mean of each material's window base texture)
  gives those pixels their own colour, in the Lua and the helper (tests/test_helper.py: .ter and map identical).
  Seen in a render of the map before guessing: decode a window's combined map from the blocks (scratch combined.py).
- tests/test_helper.py had been failing since the csv files became opt-in ("diagnostics"): the sim never wrote
  ticino_perf_sim.csv. sim_stream.lua now sets stream.DIAG (DIAG=0 turns it off).
- The straight light and dark lines across the lake: every zone lays its lake with WaterBlocks on its OWN 25 m lattice
  (water.py: rectangles of 25 m cells, gridElementSize 25, reaching far under higher ground) at its OWN level (median of
  its DTM over the lake: Lugano 270.477-270.482), and region.clip_box cut them at the zone cores into sizes that are no
  whole cells, side by side with blocks of other lattices and levels. In the Malcantone level (one lattice, one level)
  no line was ever seen. region.unify_water (region_base, before write_scene) lays every lake again on ONE lattice
  (the offset of a zone's own blocks that leaves the fewest cells to decide; a lake inside one zone keeps its blocks)
  at one level: a cut cell is water when half covered, always when the far ground in its covered part is under the
  lake (the carved bed must stay wet), never when the far ground in its uncovered part is 0.5 m under the lake (a
  river below a weir, the foot of a dam: water.py's forbidden cells). Region of 87 zones: 52 lakes, 335 -> 300 blocks,
  Lugano 52 -> 34 on one lattice, 459.4 -> 460.0 km2, 4 cells both wet and dry (keep the zones' own pieces). With the
  plain world lattice (0, 0) 318 cells were both (dams of the alpine lakes): pick the lattice per lake.
  The base zips also gave every block the name LagoDiLugano_NN of its zone (duplicate names in one scene): now
  Lake<level>_NNN. Not seen in the game yet: if lines stay, look at the window edge and the far tiles under the water.
- With baseFlat the window was right, but the PC photos with the far trees off (2026-11-01) still had pale patches "like
  rock or snow" on the villages 2-6 km out (Collina d'Oro): the FAR ground's colours. Under every building its terrain
  layer is Concrete at the fixed 156,154,148, and one 12 m vertex on a footprint spread that grey over the squares round
  it; the orthophoto maps of the open ground carry the roofs, streets and yards as greys up to 200 (17 % of the far
  ground of the Collina d'Oro was a grey over 130). farlod.fill_buildings (region_base, after worldmap so the M map
  keeps the footprints) gives the footprints the nearest other ground's colour (the far houses stand there) and tones
  greys over GREY_CAP (130) down, half way to a warm grey (scaled alone, the faint casts of 200,195,197 made the towns
  mauve); the mountains' rock (133,133,121) stays. Over all Ticino: 183,119 samples filled, 1,100,428 toned. Checked in
  the ray-cast render of the far ground (scratch view/shade.py), not in the game yet.
- Lag round of 2026-12-21 (thread "Far girare il Ticino senza lag", BeamNG.Earth 1.11.5 read again): new ports gcpace.lua
  (the engine's full Lua collections paced away while driving), forest SPLIT_ITEMS (a spelling only for big
  populations: Earth found each new spelling a first load with up to ~30 slow ticks, the likely reason SHAPE_VARIANTS 4
  was worse on 2026-11-01) and a 1024 terrain window. The 1024 window had a bug in stream.lua: the jump test (car
  outside places 1..n-2) and the follow places of a 4-tile window (1..2) were the same tiles, so EVERY move was a jump
  (sim: 17 jumps, 0 moves at 120 km/h). A 4-tile window now jumps only when the car leaves it (12 moves, 0 jumps).
  The helper built only the built window size: it now takes n x cell from the request and writes W in the manifest.
  Earth's engine patches (terfast, texkeep, dtsmooth: the game exe patched in memory by its launcher) were left out:
  they break at every game update. Not yet measured in game (PC A/B kit tests/game/lag_ab/).
- PC A/B of that round (2026-12-21, 0.41.0, 87 zones, free camera Manno north 33 m/s 240 s, second flight of each pair):
  window 2048 88.3 fps / 52 frames over 100 ms / worst 489 ms; 1024 91.8 / 29 / 305 (swap Lua ~100 -> ~26 ms, 10 moves,
  no jump); + gcPace 92.2 / 17 / 326; + SHAPE_VARIANTS 4 (with SPLIT_ITEMS) 92.4 / 14 / 188. Defaults since: window 1024
  (stream.WINDOW), SHAPE_VARIANTS 4, gcPace on. gcPace logged "gc full 0, paced 0 ms" in EVERY flight (no full collection
  in 4 min, Lua heap up to ~220 MB): the 29 -> 17 between B and C was run-to-run noise, not the GC; judge it on a longer
  drive. The swap frame keeps RenderShadows 70-145 ms (engine).
- That PC test ran on the WRONG release: the installer on the PC's Desktop (and tools_release.txt) named `ticino-all`, the
  draft of 2026-10-29/30 with zone zips WITHOUT .cdae and a base without files.lua, while the product build is on
  `ticino-all-cdae` (all_release.txt). So the "slowest frames left" (terrain skin, merged props, rails, roads: 100-450 ms
  each, warm cache too) were .dae imports. tools_release.txt is ticino-all-cdae now. Before a PC test, read the base's
  date and check a zone zip for .cdae files.
- install_ticino.ps1 -DataFolder D:\... with a base that cannot serve (no files.lua) fell back to packs mode after the
  free-space check, which had been made on the data folder's disk (D:, 2.6 TB), not on mods (C:, 36 GB for 48 GB):
  stopped by hand at the second zip. Set-ServeFromBase now checks mods' disk when it falls back. Workaround used on the
  PC: zone zips in D:\ticino_mods and a junction mods\ticino_d -> it (0.41 mounts zips in subfolders of mods).
- PC round 2 (2026-12-21, ticino-all-cdae, same flight, second flights): defaults 83 fps / 481 frames over 50 ms / 12 over
  100 / worst 122 ms; window 2048 82 / 430 / 5 / five swaps of 226-254 ms; terrainShadows false 84-86 / ~460 / 11 / 121.
  terrainShadows false does NOT remove the swap frame (the third time this was seen): RenderShadows 80 -> 0.7 ms but Render
  4 -> 75 ms, the first draw of the new TerrainBlock costs the same in whichever pass draws it first. Stays on.
  The frames of 50-100 ms tripled against round 1 (~150 -> ~450 a flight) with every setting: they came with the new base's
  far trees and far houses (~580 and ~390 live in flight, none in round 1). The "slow frame" log line starts at ~110 ms,
  so those frames have no breakdown: lower the threshold before guessing.
- City screenshots of that round (30 fps, each place waited up to 4 min: ~15 objects a second, 450-2,900 still queued at
  Lugano/Bellinzona/Mendrisio/Locarno): Lugano's spawn ("ligiaun") stands in a pedestrian square with the car's tail in
  a house wall; terrain teeth through a flower bed in front of a retaining wall at Mendrisio; tall bare grey poles at
  Chiasso; Chiasso's spawn object is ti_2_m3_spawn_magliaso (the copied route names); the minimap is an empty grey disc
  everywhere (no minimap image for Ticino).
- Files off the PC with michi away: the RC session uploads them with gh to a DRAFT release, the cloud downloads the
  assets by REST into /mnt/project-files and attaches them (SendUserFile from the RC session does not reach the thread).
- PC round 3 (2026-12-21, a534e35/a4fe9fc Lua on ticino-all-cdae, second flights): E defaults 82 fps / 490 frames over
  50 ms / 11 over 100 / worst 112; F burstSplit (each burst part in a gated frame of its own) 79 / 589 / 12 / 149: WORSE,
  stays off. The new counts tags: of the 490 frames over 50 ms 482 created objects (obj), farGround/farTrees/farHouses
  only came with them; standing at Paradiso 599 of 619. A burst frame (median 50 ms): Lua ~24 ms (spawns 15-22) +
  RenderShadows ~21 ms (the static shadow map redrawn for the new objects) + Render ~4. Moving Lua out (helper,
  launcher) would save ~5-10 ms of it; the lever is fewer objects or fewer burst frames, not where the Lua runs.
  Standing at 30 fps: BURST_SLOW_MS 20 drained 2,744 -> 120 objects in 170 s (619 frames over 50 ms, ~0 over 100);
  60 ms drained 1,600 in 40-50 s with 121-146 frames over 100 ms (worst 139-153), then none.
- The route spawn object names spawn_magliaso / spawn_mid / spawn_pura are the same in every zone (Chiasso is
  ti_2_m3_spawn_magliaso, Pardé ti_0_9_spawn_magliaso): only the labels of spawn_names.json name the place.
- tests/sim_stream.lua maps only /levels, /temp and /settings into the level folder: a test override written as
  <level>/ticino_stream_cfg.json is never read (stream.CFG_FILE is "/ticino_stream_cfg.json", the file system root),
  and two runs came out identical. Put sim overrides in <level>/settings/ticino.json as {"stream": {...}} (the settings
  take the same tables) and reset it to {} afterwards. Scaling only BURST_MS and the interval starved the far sets (their
  own *_BURST_MS stayed): scale every burst share together (round 4 kit, variants H and I).
- PC round 4 (2026-12-21, second flights): fewer, bigger bursts are WORSE. E defaults 82.8 fps / 461 frames over 50 ms /
  12 over 100 / worst 124 / 25.6 s spent in frames over 50 ms / p99 55 ms; H (40 ms every 400 ms, far shares x2) 81.1 /
  605 / 11 / 144 / 43.5 s / 74; I (60 ms every 600 ms, x3) 80.1 / 456 / 59 / 143 / 40.6 s / 92. The shadow redraw saved
  by fewer burst frames does not pay: a frame's cost grows with the objects made in it (the sim, with a flat 8 ms a
  shape, said the opposite: it has no engine cost per frame or per object). Defaults stay; the lever is the cost per
  object (fewer, merged objects), not the burst rhythm. dtReal in onUpdate is clamped (~30 ms) and never shows a slow
  frame: take frame times from the "slow frame" lines (SLOW_FRAME_MS 45 logs every frame over it) or a timer of your own.
- PowerShell 5.1 Set-Content has no -Encoding utf8NoBOM: write kit files with gh ... > file from bash.
- PowerShell 5.1 breaks `gh ... --jq` with double quotes inside: use --json and ConvertFrom-Json.
- A Google Play Games uninstall from Remote Control stops at a UAC prompt nobody can answer remotely (it timed out); an
  Epic launcher uninstall needs none. A decision-card tap in the thread did NOT reach the RC session: ask for words.

## Ticino nightly and the launcher's Ticino tab (2026-12-21)

- The public Ticino build is the pre-release `ticino-nightly`, made by ticino_publish.yml on branch `ticino` (change
  beamng/ticino/publish.txt): it copies the zips of a draft (zips=, tools=) on GitHub's side, skips assets with the same
  sha256, rewrites the installer's release.txt to the tag, then publishes (never latest). The workflow first lived only on
  a thread branch (claude/project-thread-9w6q31, with the GUI app parts): it was not on `ticino` when asked for. A stamp
  pushed while a publish runs queues a second run (cancel-in-progress false); the 52 GB copy took ~40 min.
- install_ticino.ps1 now counts zips in subfolders of mods (michi's PC keeps the zones in D:\ticino_mods behind the
  junction mods\ticino_d; the installer used to see none and would have downloaded 48 GB onto C:), and -DataFolder in
  packs mode links the folder as mods\ticino_zones.
- Launcher 1.5.0 (beamng/launcher, MainWindow.Ticino.cs, Core/Ticino.cs): a third tab runs that release's
  installer_ticino.zip in a console window and reads <user>\ticino_tools\install.json; Play shows a message box that the
  start takes minutes and "Not responding" is no crash (michi). The first screenshot showed "Looking for the newest
  version": the tab's own LoadTicino was still running and ShotTicino's second call returned at once (ticinoLoading).
  A new branch must be added to launcher.yml's branch list, or the push builds nothing.
- send_message to the Remote Control session on michi's PC is refused ("receives only that person's OWN messages"):
  instructions for it go through michi's words in the thread.

## Weight of the Ticino base scene and the launcher start (thread "base pari", 2026-12-22)

- Measured on ticino-nightly ticino_base_1.zip (2026-12-21): main/ 98.6 MB, 62,757 objects: 57,504 AI DecalRoads
  (57,298 AIRoads + 206 tunnels, 1.32 M nodes, 96 MB), 4,343 SFXEmitters (river 3,104, waves 1,239), 452 spawns, 300
  WaterBlocks, 236+236 fuel POI/areas, 25 GroundCover. With stream.AI_MAP false (the default since 2026-11-01) all
  those roads were loaded, map.lua built its ~1.1 GB map from them at the load, and noAIMap deleted them again: pure
  load cost. region_base.split_scene now writes them to ai/roads.json (made by mod ticino/base.lua only with settings
  "aiMap": true) and the emitters to sounds.json (made within 600 m of the camera): main/ 0.77 MB, 1,269 objects.
  Not measured in the game yet (needs a base rebuild, `[all base]`).
- 47 persistentIds were used twice in the base scene: region_net.cut_road copies the source road's persistentId into
  every cut piece (X and X_c1). Gone with the roads out of the scene (ai/roads.json has no persistentId); any other
  object that is ever cut into pieces must drop or renew its persistentId.
- The first sounds.json kept one "volume" for all emitters: the scene has three (river 1.0 and 0.45, waves 0.8). The
  writer warns when a field differs between emitters; volume is now per point. Check every field's values across all
  objects before folding them into one.
- "dont have required size of 512-512" (594 lines a flight): the TerrainMaterialTextureSet base slot was the built
  window's 2048 / basePx 4 = 512 px, but stream.lua runs a 1024 window (M.WINDOW, since 34323f5) and its streamed base
  maps are 256 px. The slot and the w/ textures are now min(W, region_base.STREAM_WINDOW) / SPP; a test keeps
  STREAM_WINDOW equal to stream.lua's M.WINDOW. A settings level.window of 2048 brings the message back (512 px maps).
- The 'pari' bench kit's Ticino "ai" configs set no aiMap: with the default (aiMap false) the Ticino has no AI map and
  ai.setMode("random") has nothing to drive on. Write settings/ticino.json "aiMap": true for those runs (and say so).
- Launcher 1.5.0 Ticino start (michi 2026-12-21 19:12Z "il ticino non si avvia", no detail, no log): start_ticino.ps1
  ran in a hidden window with $ErrorActionPreference Stop and wrote nothing anywhere, and the launcher did not wait for
  it: any throw was invisible. The likeliest cause found in the code: the thread told michi to set "Zones in" to
  D:\ticino_mods, which michi's mods\ticino_d junction already pointed at; the installer then made mods\ticino_zones
  -> D:\ticino_mods too, so the game would see every zone zip twice (two mods of each name, double mount time). Now:
  the installer reuses a link that leads to the data folder and removes such a duplicate ticino_zones; start_ticino.ps1
  writes start_log.txt, checks base/zones/overrides/duplicates, turns Ticino mods back on in db.json, exits 1 with the
  reason; launcher patch (not committed, /mnt/project-files/ticino_pari/launcher_fix.diff) waits for it and shows the
  reason. Not run on Windows: the cloud has no pwsh (ticino_tools.yml parses the scripts in pwsh and 5.1 on push).

## The Malcantone's detail in every zone (zone_data.py, luoghi.py, case_auto.py, 2026-12-22)

- prepare_work.py copies all of dati into the zone's WORK, so a step that reads a file measured on the Malcantone (hedges,
  fences, vine rows, drains, asphalt survey, ads, stop paint) either drew nothing or drew the Malcantone's things: ti_1_0
  carried the fences of Magliaso. In a zone these steps ask zone_data.py, which measures the same things from what the zone
  build downloads (surface model, OpenStreetMap, 10 cm orthophoto). A new measured file needs an answer there too.
- Hedges from the surface model minus the terrain model: 75,652 points on Lugano at the first run, 60 % of them the rim of
  tree crowns, which is as high and as long as a hedge. Nothing within RIM (1.5 m) of anything taller than a hedge counts:
  30,527 (+ 2,671 from OpenStreetMap), on the real hedges in the overlays looked at.
- case_auto weights its colours by the age of the hand-made houses, read from the building register: a zone's register does
  not hold those houses, all ages were lost without a word. They are recorded in dati/case_mano_eta.json
  (`python case_auto.py eta` after a new hand-made house; tests/test_luoghi.py checks it).
- The strong tones of the palette (Da Renato's orange) are village houses: on Lugano's six-storey blocks they turned whole
  streets orange. Footprints over BLOCK_AREA of a zone draw from the quiet tones only.
- The castles of Bellinzona are complete in the survey's 3D buildings (walls, towers, wall walks); the house stages had
  drawn them as yellow plaster with rows of windows. luoghi.py takes the pieces out of the level and writes them in stone.
  The walls face either way: with the one-sided mp_wall_stone half of them were holes, the step makes a two-sided copy.
  Some flat tops are `bld_roof_metal`, not `bld_roof_flat`: dropping all metal as gutters took the wall walks away.
- The survey stands a slab 1.6 m thick over the Murata, level at 277.2 m while the walk climbs from 246 to 271 m: not a real
  wall. `false_above` in dati/luoghi_ticino.json names the places where what rises over the walk is dropped.
- facade_relief and case_auto take minutes per 100 building shapes in a city zone (325 shapes in Lugano, against 20 in
  ti_1_9): plan the finish job of ti_1_0 with hours to spare.
- catene built a fascia round the roof and a pylon for every chain store: right for a supermarket of its own, but in Lugano
  21 of 32 are the ground floor of an old house or a block of flats (a fascia 27 m up, a pylon in a lane). In a zone those
  keep only their shop front (TOWN_H).
- benzinai_auto on Lugano, seen only by running it there: (1) the atlas ran out of room with 11 brands and the step stopped
  the build: benzinai.textures now makes the pictures smaller until they fit; (2) 12 of its 17 "canopies" were flat-roofed
  houses, cut open: it looked for walls inside the outline only, the walls of a house stand on it. In a zone walls along
  30 % of the outline (EDGE_WALLS) make it a house. Look at the renders, not at the count of stations built.
- 18 of the 29 petrol stations of ti_1_0 have no canopy in the survey and get neither pumps nor totem: fuel_stations and
  benzinai_auto build only what the survey shows. Open.

## One pipeline for the Malcantone and the Ticino zones (branch wt-merge, 2026-12-22)

michi: the Ticino has the detail of the Malcantone's v3.5, and what improves in the Malcantone improves in Ticino. The
zones were built by an October copy of the pipeline; now beamng/pipeline is one, with `MAGLIASO_ZONE` for a zone. The
rules for a new step are in docs/finish_steps.md, "Ticino zones". Mistakes and findings of the merge:

- **Hand-made steps have no guard for a place that is not there.** edifici_veri put a house of Magliaso into ti_1_7
  (Blenio), benzinai stopped with an IndexError outside the terrain. Hence `zone_steps.PLACES` and `area.here`.
- **"nothing there" hid real errors.** `nothing_there` takes a ValueError of an empty array for "this zone has no
  such thing" and leaves the WHOLE step out: one empty tile mesh lost all 1,541 dressed houses of ti_m1_0 (case_auto),
  one tile without overlay faces lost perf_collision. Both guarded in the step; every step left out is now a
  `::warning` of the run and a line of its summary. Look at them after each zone build.
- **Half an optimisation is worse than none.** perf_collision takes shapes away before it writes the scene that names
  the new ones. In a zone a perf_* step runs on a level with a hard-linked copy beside it, put back when it stops.
- **Triangles with NaN corners**: compile_shapes refused 6 wall tiles of ti_1_7 for them (the game's importer had shown
  the rest of the tile); dae2cdae drops such triangles.
- **perf_collision and terrain holes** (tunnels, layer 255): it stopped with an error; the holes now count as very low
  ground, so nothing near a tunnel mouth is taken for buried.
- **Leaning forest items.** The rows of the forest tiles held only a yaw. The October zones had few items that lean;
  v3.5 brings rock faces (turned up to 179 degrees), guard rails and verge clumps on slopes: 106,214 of the 612,006
  items of ti_m1_0. A row now has the two angles more when needed. The order of the angles (MatrixF:setFromEuler) comes
  from the engine's formula and a round trip in tests/test_compiled_zones.py, NOT from the game: look at a rock face and
  at a guard rail on a slope in the first pilot zone.
- **Verge grass in the forest tiles** (45 % of the items, up to 11,800 in a tile) would have been made out to 1.7 km:
  `forestNear` / `forest.NEAR_RADIUS`.
- **One name, two pictures.** The region merges materials and pictures by name, the first zone wins: the October zones
  already did it with t_shop_signs0 (the signs of one town on the shops of another). Content-hashed names (zone_names.py),
  and region_base/region.copy_shared warn about any name left with two meanings.
- **Suffix tests on file names**: a collision shape cut into squares is x_col_q3_4.cdae, so `endswith("_col.cdae")` missed
  477 of them and they were shipped as drawn shapes: use `cdae_cut.is_col_name`.
- **Size to split a tile's shape** (`SPLIT_BYTES`) was tuned for .dae; the ratio .cdae / .dae measured on zones is 0.53, not
  the 0.22 first assumed: 1.05 MB for .cdae.
- **A shape used by several objects** (radar_box.dae) was written by nobody in the region: neither the slicer nor
  shared_wanted took it. region.py now copies it under z/<zone>/.
- **2 GiB a file on a release**: the zone zips grow by 12 % with .cdae (ti_1_7: 450 -> 504 MB); ti_1_0 was at 2.006 GB
  already. package.py goes on in <zone>_part2.zip; ticino_all.yml and ticino_region.yml take all parts.
- `for f in a b*; do [ -f "$f" ] && cmd; done` as the last line of a workflow step fails the step (bash -e, status 1 of
  the last test) when the glob matches nothing: use `if`.
- Not in the zones, on purpose, with the way to get it later: `perf_textures` / `perf_atlas` (would need one table over all
  zones: which part of each shared picture is in use anywhere, made from the zones' reports, then one crop for all);
  `perf_forest` (pairs of tufts as one item, -30 % items: take the pair shapes of the Malcantone level as shared files,
  add their types to the plan and let the zones only choose among them). The radar boxes stand in Ticino but do not flash:
  the Malcantone's radar.lua looks for its own level name; the region would need the zones' radars.json merged.
- **Run on two zones with places of the Malcantone** (the whole new chain on the October zips of ti_0_0 and ti_0_m1, in the
  cloud): negozi_novaggio stopped on a facade triangle whose corners lie on one upright line (a zero vector normalised:
  NaN ring). The Malcantone's houses never had one: a hand-made step is not proven for a zone by its run in the Malcantone.
- **A step left out in the zones may carry a repair**: perf_textures also defines mp_rst_concrete, which ristoranti never
  defined ("no material" on the slab edges). Zones do not run perf_textures: ristoranti.py defines it in a zone. Before
  adding a step to ZONE_SKIP read its header for what it does besides its job; `level_check.py` finds such a material.
- ti_0_m1 sliced from the new zone against the October one: the road surfaces have 14 ha less area, all of it upright
  faces between two paved pieces (perf_joints); seen from above nothing is lost (0.01 ha, replaced by hand-made pieces)
  and 4 ha are gained (road_lips). Compare what is covered from above, not the area of the triangles.
- The zones get bigger: ti_0_m1 0.91 -> 1.44 GB (zone zip), its slice 1.42 -> 1.96 GB unpacked, mostly the dressed houses.
- **A step of the pipeline that the slicer already did**: teeth.py is wall_teeth ported to the slice, for zones built
  without it. The new zones have wall_teeth itself, which is not idempotent: the slicer lowered 102,660 more vertices of
  ti_0_m1 on top. It now reads the zone's record (finish_steps.json, `teeth.feet_done`) and does only the saw pass (42,861).
  When a step goes into the pipeline, look for its double in beamng/ticino.

## Same flight on both levels (bench kit `tests/game/pari`, 2026-12-22/23, the main PC, 0.41, Ultra 2560x1440)

- The kit timed frames with `onUpdate(dtReal)`: the game smooths it, so every spike vanished (worst frame 28 ms while
  the streamer logged hundreds of 45 ms frames) and both levels showed "0 frames over 50 ms". The frame time is the
  third argument, `dtRaw`. Six flights were thrown away. When two meters disagree, find out why before reporting either.
- With `dtRaw`, Manno - Agno - Magliaso at 33 m/s, second flight: Malcantone v3.5 61.0 fps, 41 frames over 50 ms (3.0 s),
  21.9 GB private; Ticino (nightly of 2026-12-21) 89.0 fps, 25 frames (1.6 s), 10.1 GB. The Ticino still had about 3,500
  objects in its queue during the flight: part of the lead is detail not there yet, and its zones had October's detail.
- The mean fps and the frames over 50 ms said "level with the Malcantone", and that was wrong: over 33 ms the Ticino had
  627 frames against 145 (24 s of the flight against 7 s), over 20 ms 2,338 against 694. The streamer's bursts end at 25
  to 40 ms, just under the limit that was counted. Compare the whole tail (20 / 33 / 50 ms, p95, p99). All variants:
  `tests/game/pari/varianti/README.md`.
- The "slow frame" lines of stream.lua (45 to 48 ms, about 930 a flight) are not frames over 45 ms by `dtRaw` (70 to 116
  a flight): compare variants with frames.csv, use the lines only to see what the streamer was doing.
- The launcher had taken `ticino_base_*.zip` and the zone links out of `mods`: check what is installed before a test.
- Bringing the game to the front with a synthetic Alt key resets Windows' idle counter, which the test used to tell
  whether the owner is at the PC.

## Merging main into `ticino` (2026-12-23)

- Main had taken the zone support out of `beamng/pipeline` (2fa0ebbd), so a plain merge would have deleted it: the
  pipeline of main was taken whole and the zone changes put back on top as a patch.
- A push of such a merge changes the stamp files of a dozen workflows: with `[skip ci]` in the head commit's message none
  starts. The commits that are meant to start something are pushed afterwards, on their own.
- The zones built with the v3.5 pipeline go to a draft release of their own (`beamng/ticino/zones_release.txt`): the
  October zips stay as they were until the new ones are proven.
- The first pilot run of the v3.6 zones (51241709177) died after 3 minutes in all four jobs: `apt-get install osmium-tool`
  without `apt-get update` asked for a package version Ubuntu had replaced (404). It was seen only 95 minutes later:
  look at a new run again 5 to 10 minutes after starting it, not only when it should be done.
- Round r2 (same flight): variant P (dynamic objects + bursts of 6 ms every 50 ms) has 52 frames over 33 ms against 595 of
  the old defaults and 145 of the Malcantone v3.5; Lugano 69 against 1,048. Default since 2026-12-23. The two changes only
  work together: dynamic objects alone (K) left 392.
- The clean-up after r1 wrote `mods/db.json` with a UTF-8 BOM (PowerShell 5.1 `-Encoding utf8`): the game could not read it
  ("unable to decode JSON: mods/db.json"), made a new one with EVERY mod on, and r2 ran with three more mods active. Write
  it without BOM (`[IO.File]::WriteAllText`) and grep the log for that line.

## The five stations by hand (stazioni_ticino.py, stazioni_kit.py, 2026-12-23)

- One shape pair per station through case_kit.run_step; the shared pieces (walls with real openings, mouldings, canopies,
  platforms, signs) are in stazioni_kit.py. Frame: u along the building, -v the square, +v the tracks; a `Side(a, b)` has its
  outside on the right of a -> b. The railway's name on the signs is a parody ("SBR CIF FFZ").
- **Cut-outs drawn as solid sheets** (balustrades, iron girders, the clock without a face): materials 1.5 ignore the alpha of
  the colour map. The mask goes in a picture of its own (`*_o.data.png`) set as opacityMap.
- **`area.here` is True everywhere in the Malcantone** (it means "build it"): a step for places of Ticino must return early
  when `area.ZONE` is empty, or it builds Lugano's station in the Malcantone level.
- **White spikes on the square of Locarno**: the cut takes a triangle when its centroid is between ZLO and ZHI, and the old
  walls go below the ground: with ZLO at the ground their lower triangles stayed. Put ZLO 2 to 3 m under the ground.
- **A house that is not there**: the zone had a white two-storey house before Locarno's arcade; the survey (DSM) and the
  orthophoto show an open square. Compare the level with the DSM round a place before modelling it.
- The rails follow the terrain's bumps (0.1 to 0.5 m along a platform): take the platform's top above the highest rail head
  beside it (survey plus 0.3 m), not one height for the whole station.
- Tinted plaster under the renderer's sun looks more saturated than the photo: start from a paler colour. Pass
  `reveal_col` where a stone frame stands on a coloured wall, or the reveals take the wall's colour.
- Overpass answered nothing for two of five jobs ("no Overpass server answered"): rerun the failed jobs once the whole run has
  finished (before that GitHub refuses with 403).
- Six renders of render3d at the same time ran the 16 GB container out of memory (a process was killed): at most three.
- ruff_check.py without ruff installed prints "no new findings (0 in the baseline)" and a list of "fixed": that is not a pass.
  Install requirements-dev.txt first.
- Not modelled: the funicular and the FLP station of Lugano, the underpasses (the stair heads are pictures), the bus
  canopies south of Bellinzona's square.
- Removing an "unused" import of stazioni_kit that ruff named (`ROOF`) broke two stations: stazioni_ticino.py read it as
  `sk.ROOF`. All tests passed, because none built a station, and the broken commit was pushed. The test now builds all five.
- **Old ground and slabs through the new platforms** (Mendrisio, platform 1, seen in the game 2026-12-23): the step laid
  floors and lowered nothing under them. Measured on the finished ti_1_m2: terrain up to 0.28 m over the lower half of the
  ramps (drawn at one height, G + 0.04, while the yard is up to 0.41 m higher), yards up to 0.38 m over the ramps and the bus
  island, the walls of the old platform edges up to 0.42 m over all three platforms. stazioni_sotto.py now lowers the
  terrain and clips paving, paint, skin and low walls along every floor. A new floor in a station must be declared:
  `platform` and `sk.ramp` do it, a floor drawn with m_flat or m.face needs `sk.deck(m, outline, z)`.
- Some of the "holes" were the station's own: the OSM outlines of Mendrisio's platform 1 and Lugano's platform 4 have notches
  (stairs), and the canopy's columns and benches stood over them. The outlines are filled; a test checks every column.
- **The foot of a footbridge** (Bellinzona, u -92): cutting all paving up to 0.8 m over a platform took the last metres of its
  stairs. Connected steep faces that climb over 1.6 m inside a floor stay (`landings`). Render a second station before
  trusting a rule found on the first.
- Two floors side by side: the face that closes a step must not be built towards the other floor, or it stands alone in it.
- A finished zone can take the fix without a build: `stazioni_ticino.py <root> --refit` (30 s) makes the stations again and
  edits the .cdae and the .ter in place. Slices (region_slice) and the far tiles made from the zone must be made again.
- Still open: at Bellinzona (u -12) a path of the survey crosses the tracks and the platforms on a "bridge" at rail level with
  parapets 1 m high (an underpass drawn as a bridge?); it was there before and is not the station's.

## Round r3 with the new streamer defaults, and stopping a zone run (2026-12-23)

- The defaults of 9e07d3d0 (variant P) on the comparison flight, old zones: 97 fps, 91-100 frames over 33 ms (P in r2: 52/59), 14 over
  50 ms, 10.1 GB private. The ~40 frames more than in r2 are not the code: the exact Lua and cfg of r2 flown again gave 86, minimap
  off 85-101, BURST_SLOW_MS 20 88. It is the day (in r2 every mod was active by a db.json with a BOM; nothing else found). So
  compare only flights of the same session: fly the Malcantone again beside the final Ticino, do not reuse its 145.
- Standing 6 minutes in Lugano: 13 frames over 33 ms (old defaults 360), queue empty after ~115-120 s (old ~150 s), 81.5 fps at
  the end in both.
- Long flight, 15 min / 27 km Manno - Lugano - Mendrisio and back: 97.3 fps, 617 frames over 33 ms, 200 over 50, 20 over 100.
  Memory follows the place (10.0-11.4 GB), no growth. 15 frames of 199-207 ms between Maroggia and Mendrisio did NOT come
  back in a flight that started at Maroggia (285 s, one frame over 100 ms: the first). Cause open.
- Terrain swap: one every 20-30 s at 30 m/s, 71-82 ms (bench): RenderShadows 61-70 + Lua 34-39. The streamer's log says
  106-118 ms for the same frame.
- BeamNG's log stops at 15,000 lines: the slow-frame lines of the middle of a long flight were cut. Raise SLOW_FRAME_MS
  (150) for a long flight.
- Cancelling a zone run did not stop it: the finishing jobs had `if: always()`, so they started on stages that did not
  exist, and the next run of the group stayed pending behind it. `POST runs/<id>/force-cancel` ended it; the job now has
  `!cancelled()`.
- Two traps of the bench: wrapping the global log() of GE Lua in an extension recurses (stack overflow at every log call, the
  flight never started); a queued script copied with sed kept the old wait condition, started at once and changed the
  override files under the running flight. A chain that aborts must not touch the override. For long flights use the
  streamer's own perf file (setting diagnostics true) instead of the game's log.
- A white rectangle on the mountain beyond the lake (Lugano from above, 15 s after coming back from Paradiso) did not show
  in 7 cases with a settled queue nor in 12 shots after a jump from the square: it belongs to the reload, cause open.
- mly_points.py --ticino fetched 117 zones one square after the other: over 5 h without a word, close to the job's 340 min,
  and nothing would have been saved. Now 8 zones at a time, a time budget, and a failed zone keeps its old points. Any job
  that fetches for the whole canton needs these three from the start.
- The ~200 ms frames of the long flight (Maroggia - Mendrisio, always the same 15 seconds of the flight, none on the way
  back, none in a flight that starts at Maroggia) are not the collision: with level.colRadius -1 they stay, while the
  frames over 33 ms halve (573 -> 265). With diagnostics the slow-frame lines now go to /ticino_slow.txt too.
- Found with ticino_slow.txt: they are `new Forest`, 191 ms to create ONE Forest object in a frame of the drive, when the
  pool made at load (forest.POOL_WARM 24) was empty: 25 blocks round the car, the next row made before the last is
  emptied. A flight that starts at Maroggia never emptied it. POOL_WARM 48 now. When a frame time is nearly constant whatever
  the work, look for a creation of an engine object, not for the amount.

- **2026-12-23, Lugano (ti_1_0): GitHub lost the runner after 113 minutes of finishing steps** ("The hosted runner lost
  communication with the server"), with no log at all (404) and everything done so far lost. The cause is not known:
  memory is the first suspect (dense zone, 16 GB + 16 GB of swap), not proven. Since then a part of the finishing steps
  stops starting new steps after 95 minutes (it was 240) and hands over, up to six parts, and every 10 minutes the last
  lines and the memory go to the zones' release as `<zone>_live.txt`: read that one when a job has no log.

- **2026-12-23, the loading screen stayed for ever on the first v3.6 base** (~13,000 errors "kdtreebox2d.lua:219: attempt
  to compare nil with number", one a frame). facilities/facilities.facilities.json was copied like a shared file, the
  first zone's copy for the whole region: it listed three gas stations whose pumps lay in the next zone's core (Eni,
  Anfro, Grancia: no such objects in the base) and none of the other zones' stations. Now `region_net.merge_facilities`
  joins the files of all zones and keeps only the pumps that are in the scene. Any per-zone file that names scene objects
  needs a merge of its own, never `copy_shared`. Frame rates measured behind the loading screen are not valid: check
  one screenshot of every run before reading its numbers.

- **2026-12-23, forest.POOL_WARM 48 checked in the game** (27 km flight, same as with 24): frames over 100 ms 21 -> 3,
  over 200 ms 13 -> 1 (the first jump), no "new Forest" on the way; it costs 5 s of loading (24.8 -> 29.9 s) and no
  memory. Frames over 33 ms (~587) and 50 ms (~169) stay: they are the terrain swap and the collision cells.

- **2026-12-23, the ~250 ms frames near the houses made by hand were their PNG atlases** (coop_caslano, tresa_bay,
  caslano_flp, the fuel stations...: 10 frames over 200 ms in a lap of 5.6 km, the v3.5 none). An 18 KB shape took
  200 ms: the game decodes a 4096 px colour PNG, with no line in the log, in the frame of the first object that uses it,
  and again after the last one had gone (cg2_piccadilly twice in a lap). It cooks only the names with .color/.data/
  .normal to DDS (temp/levels/...), the atlases are called t_<x>_atlas.png. In the Malcantone all is loaded with the
  level. Now `pipeline/textures_dds.py` writes the base's textures as DDS as the game's own (BC7_UNORM_SRGB, BC4, BC5, all
  the mipmaps) and region_base.py runs it on the whole base; .dds files are deflated in the zips.
  The zones' level steps that split the atlases (`_p2`, `_p3` in the v3.5) do not run in a zone.
- `etcpak.decompress_bc7` crashes Python (0.9.15): read a DDS back with PIL.

- **2026-12-23, Locarno (ti_m1_2): ai_graph stopped after 3 h 40 of finishing steps** ("point array must contain 0 or >1
  elements"): one AI road of the zone had a single node. ai_graph now leaves such roads out (rep one_node_roads_dropped).
  The whole job was lost: since then a finishing step that fails leaves the build of before it as `root-<zone>-failed`
  and `[zone finish <run id>] [zone retry]` goes on from there (taken from the faster zone builds, 9259a964).

- **2026-12-23, textures as DDS in the game** (same lap of 5.6 km, PNG -> DDS): frames over 200 ms 10 -> 2 (both the first
  jump), over 100 ms 14 -> 4-6, over 50 ms 44 -> 30-33, private memory 11.5 -> 10.9 GB, VRAM 6.6 -> 5.7 GB, playable 4.7 s
  earlier, no visible difference in 11 views. A 4096 px atlas still cost 48-78 ms at its first house: region_base.py
  now writes keep_mats.json and texwarm.keepStart keeps those textures loaded (~0.76 GB; setting texKeep).
  What is left over 100 ms: the terrain swap, 111-206 ms, 6-7 a lap (engine: first draw of the moved block).
- **The minimap without roads**: `type(td) == 'table'` in minimap.lua, but the game's td is a userdata, so the stock function
  drew its empty map with no error. The test had a table as td. Give the stubs of engine objects as userdata (newproxy).
- A probe wrapped round ui_apps_minimap_roads.drawRoads made a stack overflow in every frame: the mod hooks that
  function again at every update. Never wrap what the mod hooks again; read its state (minimapStatus()).
- A camera placed at raycast ground + h lands on roofs and canopies: take the z of the nearest AI node + 1.7 m. The
  origins of the castle shapes are not their centres: aim at the middle of the bounding box.

## First full build of Mendrisio, ti_1_m2 (2026-12-23)

Found on the zone's zips with render3d and audits; the fixes have unit tests on made-up data
(`tests/test_mendrisio_fixes.py`) and still have to be seen in a rebuilt zone.
- A footpath under the railway (10295, -15685) went 410 m under the ground and stood 26 m over it at its other end:
  its DTM data were on the embankment, the reweighting of `network_surface.solve` rejected them and the line ran on
  along the slope of the few kept. Only pieces that lost ALL their data were caught. Now a line more than 10 m from its
  data takes the swissTLM3D heights (`runaway`; the build prints "ran away").
- `tunnels.mound` laid up to 2.8 m of ground over the road beside a portal (11383, -15420): it spared the terrain
  vertices under a road, not those one square beside it, and the terrain is flat between vertices.
- A chain-link on a wall came out in trapezes with gaps (9000, -12965; 9013, -12762; 9069, -12897): `fences.rebase`
  looked for a wall VERTEX within 0.8 m, but they are 1-2 m apart, and between two the fence went down to the ground.
  It reads the outline every 0.4 m now. The Malcantone uses the same code.
- A new petrol canopy stood on a 7.4 m bank behind the forecourt (5780, -14103); the other five have at most 0.84 m of
  fall. `new_canopy` takes at most 2 m now, and none where the survey has a roof.
- `walls.roadside_runs` built six walls of the Malcantone in the zone, outside its terrain, with NaN heights (they were
  the shapes the compiler refused). Data measured on the Malcantone's route need `area.in_zone` in every reader.
- Shop signs: KFC, AXA and CASA kept their real name (`parody_name` leaves words under 4 letters and common words as
  they are), Peugeot, Lexus and Honda stood inside a longer one. Chains need a row in `shopfronts.BRANDS`: list the
  names of `reports/shopfronts.json` after the first build of a zone.

## Long frames with no work of the streamer (branch swarm-frame, 2026-12-23)

- **The tag of a slow frame says what the streamer was at, not what the frame paid for.** "prefetch" was the tag of every
  frame in which the streamer had nothing to do, read or not; "gate" and "wait burst" are frames in which it waited. In
  the PC logs of rounds r3/r4 (2026-12-21) the "gate" frames of 84-103 ms had Lua 0-2 ms and were TextureCooker +
  Ticking: PNG textures cooked, then reloaded ("reloadResource File changed"), for objects made a few frames before, and
  only in the first run with a cold temp cache. So a tag alone proves nothing: read `lua`, `engine` and what follows.
- New in the slow-frame line: `last work: <act> N ms before`, `N first-time shapes M ms before (last <file>)`, `sign
  plates loaded N`, `tile files decoded N (M at once)`, `collision pieces deleted N`; the acts `prefetch objects`,
  `prefetch trees` and `nothing to do` instead of `prefetch`; `none/<act>` in the counts line.
- Proven in the code: a tile file (up to 52 kB in Bellinzona) was decoded whole in one frame, and read ahead only when the
  queue was empty. In the sim over Bellinzona the queue never was (0 calls in 140 s), so the frame of the tile change
  decoded a whole row. Now sliced (objects.PARSE_MS) and also in the frames that wait for a burst (PREFETCH_WAIT_MS):
  that frame's Lua 13.1 -> 9.0 ms mean, 23.4 -> 15.6 worst (luajit, sim_stream). It does not explain 190 ms by itself.
- Proven in the code: the texture warm-up of the start looked for `.png`. When the base's textures became DDS it lost 214 of
  its 396 materials (43 of them kept loaded by keep_mats.json), with no error. A filter on a file extension must be looked
  for whenever a format changes. `texWarmDds`.
- Not proven: the 644 ms at the first view of the castles. Their seven shapes are small (3.2 MB in all, the largest 1.3 MB; a
  14 MB railway piece is made without such a frame), and their stone is one of three double-sided materials with a detail
  map: a shader made at the first draw fits better than a large shape. The warm-up draws that stone on a quad already, so if
  it is the shader it is the one for shapes; the roofs, openings and plinths of the same shapes were among the 214. `texwarm.SHAPES` draws the real shapes at the start to tell.
- In-game check (kit `tests/game/pari`, variants R_* and S_*): each variant in a fresh game, second lap; compare the slow
  lines by act, and frames.csv over 33 / 50 / 100 ms. For the castles delete nothing between runs but start each from a
  fresh game: a driver's shader cache may hide the effect after the first run, so fly `prima` first and once more last.

- **2026-12-23, drawn terrain in pieces (`terMode` "pieces", terpieces.lua; outside the game only)**:
  - A TerrainBlock of N samples has N - 1 squares (BeamNG.Earth lattice.lua, P1): blocks laid side by side at N samples
    leave a slit of 1.5 m along every seam. The first version did; the audit counted N squares and passed it. Pieces now
    overlap by 4 samples. The one window has the same slit on its north and east sides, over the far tile's skirt.
  - With that overlap the pieces no longer end on tile edges: the far tiles at the grid's rim are under the real ground in
    part, from ~330 m off the car. They are drawn 2.5 m lower there (objects.FAR_SINK_M).
  - Known from BeamNG.Earth's notes (Linux 0.39/0.40), to be checked on Windows 0.41: only the first block collides;
    a second one created with a vehicle in the world dropped the vehicle through the ground (`pieces.CREATE` "start");
    `setRenderEnabled(false)` keeps the collision, `disableCollision()` also stops the drawing; base, detail and macro
    textures start at each block's corner; any block's change empties the GroundCover of the whole level.
  - A 512 window was called impossible in the study of 2026-12-21 ("at least 4 tiles"): with 2 tiles the places
    FOLLOW_LO..HI have no answer (lo 1 > hi 0), but following the car in metres works (stream.lua followAt).
  - tests/sim_stream.lua: SIMCLOCK=1 gives the streamer the sim's time, so bursts, waits and the gate run as in the game
    without REALTIME; CHECK=1 audits the terrain in every frame (ter_check.lua).
  - tests/test_helper.py says DIFFERENT since the 1024 window (the helper's --once makes the built 2048 one, the Lua
    1024): already so before this change, not fixed here.

## What one terrain change costs, measured in the game (0.41, Windows, 2026-12-23)

Standing at Magliaso, window 1024, no helper, 10 changes each, 3 s apart. The frame includes the call itself.
- Same .ter under a new name: drawn 67 ms (Lua 28 + terrain shadows 35), hidden 35 ms (28 + 7): no draw, no shadow cost.
- Moving a drawn block: 128 samples 39-50 ms, 256 38-54, 512 36-45, 1024 67-72. The shadows cost about 35 ms at any
  size, the Lua call grows with the area (1.7 / 3 / 8 / 27.5 ms). Making a block: 67-91 ms.
- Collision comes from one block only. A hidden main block still collides; a second block made later never does. But
  after `be:reloadCollision()` with the main one HIDDEN (setHidden) the physics takes the second block and the car falls
  through beside it. The streamer calls reloadCollision for the objects: `terpieces.reloadWith` shows the physics block
  for the call alone.
- **`terMode: "pieces"` is a dead end for collision (0.41).** With 25 pieces in the level the car fell through at 200 m and
  more from the spawn whatever was done: physics block hidden, drawn, remade last; every piece hidden for
  reloadCollision; theTerrain shown for its own postApply. Any postApply on any block can take the collision away. It
  drove 1.1 km and fell at the second window change. Drops under the car prove nothing (the objects' collision cells
  hold it there): drop the car at least 200 m away. The code stays, off by default.
- 25 pieces of 256 samples with their own base maps: 7.6 GB of video memory against 5.9 GB of the one window.
- terrainShadows false gives no fewer long frames in flight: RenderShadows 1.4 ms, Render about 80 ms. The engine
  rebuilds the changed block at its first draw, in whichever pass comes first.
- A car put on a far place before its terrain is loaded falls for ever: wait for the jump to end.
- Four 512 blocks in place of the window: heights, seams, shadows and grass right, base colours wrong (each block lays
  the whole window's base map from its own corner): every piece needs its own base map.
- Mistakes of the test: deleting the .ter the block still used ("cannot read"); a .ter cut outside the window is too
  short and crashes the game natively; the first numbers left out the time of the call (measure the frame that
  contains it); a high camera with an absolute z under the ground gave a grey picture; `isEnabled` of a light is a
  field, not a method.

## Heavy pieces, sign pages and grass (branch swarm-pezzi, 2026-12-23; outside the game only)

- **A shape of 166 kB took 569 ms: its textures, not its triangles.** shop_front_+18_-27 (Mendrisio) has 1,558 triangles and 28
  materials with 17 sign pages of 2048 px, all PNG. `textures_dds.py` had left them: one file named as `baseColorMap` and as
  `emissiveMap` had "two formats", and emissiveMap was not in the table. Same for the chains' signs (cat_n3493391853: 6 kB,
  one PNG of 1024 x 8192, 206 ms) and the lit windows of the houses by photo (4096 px, named by 1,273 shapes of the zone). 52
  textures, now DDS. After a conversion list what is LEFT and why, not only what was converted
  (`heavy_shapes.py <slice> <base>`: 1,392 shapes of ti_1_m2 named a PNG of 2 Mpx or more, now none).
- 17 DDS pages of 5.6 MB in one frame would still be long, and all zones' signs kept loaded would not scale: they come one every 3
  frames before their shop front (texwarm roll, `roll_mats.json`) and stay up to HOLD_MB. The old roll deleted its quads after
  3 frames; a texture goes with its last user (seen for the atlases), so that gives nothing by itself for a large one.
- House pieces are geometry: 5.0 MB / 41,000 triangles = 101 ms, ~20 ms/MB. 234 shapes of the zone are over 2 MB (88 terrain skin,
  66 houses, 27 houses by photo, 20 railway), 1,222 over 1 MB. `region.split_fine` cuts those over 2 MB in squares of 96 m (64 m
  for the 128 m skin tiles): 1,226 pieces, 9 % more materials to draw in the zone, largest 3.2 MB. With 64 m for all it was 2,099 pieces
  and seven times their materials. The engine picks a detail level by the size of the piece on screen, so half the piece
  changes level at half the distance: the pixel sizes must shrink with the radius (the first cut to 192 m does not do it).
- The verge grass is 76 % of the forest items of ti_1_m2 (up to 15,000 of the 20,000 of a tile) and is drawn to 30-50 m, but three
  whole tiles of it were made at every tile change, and the car's tile was removed and made again whole to collide, grass
  included, which has no collision mesh. In squares of 128 m within 160 m of the camera: items made and removed along 5.6 km
  1,271,000 -> 541,000, live 138,000 -> 72,000 (tests/forest_grass.lua); in sim_stream 379,000 -> 78,000 live after 4 km.
- Frames of 4,500 items every 80 ms are PASS_MAX_MS (30 ms of Lua at ~7 us an item) and the gate's calm frames. Now 15. In a model
  with 14 ms of engine a frame: over 50 ms 69 -> 0, over 33 ms 295 -> about 200; with 8 ms a pass none over 50 either but MORE
  over 33, because every frame that touches a Forest pays the engine again. The model's 14 ms is fitted, not measured.
- Guess, not proven: the 188 ms of Render on the square (9532, -13335) are shaders of kinds of material drawn for the first time. 18 of
  the 81 kinds of the base's art stood only in the folders the warm-up skips, among them the 44 shop sign materials.
  `warmshape.py` draws one of each kind at the start (`kindWarm`).

- `package.py` exists in beamng/ticino and in beamng/pipeline: a module that puts only the pipeline folder first in
  sys.path made region_base pack with the wrong one (no pyproj there; the base run of 3e2a6a37 failed after its last
  step). Put HERE before it; tests/test_import_order.py checks it.
- Locarno's ai_graph failed a second time on a road of one node, made inside the step: `_rejoin` trims both ends of a
  road that leaves the source AND arrives at the sink, and checked its length only once. A check at the entry of a step
  (the first fix) does not cover what its own passes make.

## Why the terrain swap costs twice as much in flight (2026-12-23)

- Standing, a real move of the block costs 70 ms: Lua 29 + shadows 34. Moving it by two cells, the far tiles that change
  with it (FAR_APART 3: no gain) and the camera's motion add nothing. In flight the shadows are 80-106.
- The rest is the base colour map: the game cooks every new PNG into a BC7 DDS inside the frame that draws the terrain
  first (beamng.log at each move: "TerrainCellMaterial| Texture added for packing, because cache outdated", "TextureCooker|
  ... imported in 0.043 secs"). One file a move in temp/art/terrainMaterialCache, never deleted (857 of ours).
- `bc7.lua` makes such a file in Lua in the frames before the move (256 px, 9 mipmaps, 13 ms in all, 48 dB):
  `BASE_FORMAT = "dds"`. Whether the game takes it without cooking it again: see varianti/README.md (V_mappa_dds).
- baseTexSize 256, lightMapSize 64, screenError 32 and a 512 window do not lower the cost of a move.
- In the same day's flights the grass in 128 m squares and the forest passes of 15 ms took the frames over 33 ms from
  140 to 27 a lap (Malcantone v3.5: 60).
- First flight with `BASE_FORMAT = "dds"`: no more TextureCooker lines, but the ground's base colour is BLACK from afar
  (green within the detail textures' distance): the game does not take the .dds into its texture array, without a word in
  the log. A photo from 1.7 m does not show it: judge a base map from above. BASE_MODE "split" gains nothing (one
  combined texture, cooked at the first material).
- `powershell -File kit.ps1 -Steps '"key": value'` loses the quotes and breaks ticino.json; a key given twice wins with
  the first value. The kit takes key=value now and replaces the key.
- Names base_N repeat from one run to the next: compare files of the same run only.


## Faster zone builds (2026-12-23, branch claude/project-thread-tuz09r)

What made a zone slow, measured on Lugano west (ti_1_0) and on the two pilot zones, and what was done. The map stays the
same to the byte: every changed step was run with the old and the new code on the same level and compared file by file.

- **The workflow waited for the slowest zone**: all the stages of a run, then all the finishing steps. Now every zone goes
  on by itself (zone_finish.yml), the biggest first, and the finishing steps follow the stages in the same job: no packing,
  uploading and downloading of 5 to 13 GB between the two.
- **One core of four in use**: most stages and steps read or write hundreds of shapes one after the other. They now go
  through `tilepool.pmap` (forked workers, results in order). Write a new step that way from the start: a function per
  shape that returns what it adds and its counts, `tilepool.merge_report` for the counts, never a write into the step's own
  arrays inside the function (a forked worker's writes are lost, without an error).
- Random draws stay in the parent, in the old order (road_wear: the draws first, then the roads in the workers).
- Results that go into a grid with "lowest wins" or "or" do not depend on the order; sums of floats in a report do, in the
  last digit.
- `tilepool.gaussian_filter` and `by_rows`: the filters over the whole 8192 terrain in threads, equal to scipy's.
- `LevelWriter.keep` hard-links the files a step does not change instead of reading and writing them: no step may read a
  file only to write it back.
- `np.fromstring(text, sep=" ")` reads the arrays of a .dae four times faster than `np.array(text.split(), float)`, same
  bits.
- Work done only for the log goes: paved_edges measured the edges before AND after (a zone now only after).
- **Memory** is the limit of the workers: PATCH_WORKERS 3 in paved_edges peaked at 11.2 GB on Lugano west (runner: 16 GB and
  16 GB of swap). Measure the PSS of the whole process tree on a dense zone, not the RSS of the parent.
- **A failed step costs only itself**: build_level.py takes a snapshot of the level before every finishing step
  (`.before_step`, hard links), puts it back on an error, and the job keeps the build as `root-<zone>-failed` for 2 days;
  `[zone finish <run>]` goes on from there with the code of its commit.

- **What a killed process leaves** (found by a review, 2026-12-23): when the OOM killer took the process of a step, its
  workers waited for ever with the log's pipe open, and the job with them until the 6 h limit. run_one gives every step a
  process group of its own and kills what is left of it. A plain `multiprocessing.Pool` hangs in the same way: use
  tilepool.pmap. A perf_* step that loses a worker runs again with one process (before, the zone went on without it).
- When the build itself is killed, `.before_step` stays: `--finish --rest` starts again from it.
- `zipfile.open(ZipInfo)` ignores the compresslevel of the archive: the zips were always packed at level 6, the threads
  packed at 9, three times as slow for 1 % less. A test on random bytes did not show it (they pack the same at every level).
- The live log goes up every 10 minutes: 20 zones at once share the 1000 requests an hour of the repository's token.
- Python loops that look for near things are worth more than the cores: `road_seams` scanned all the faces for each shape,
  `verge_grass` read every road shape twice, `rock_faces` made 25 dictionary lookups per point.
- 9 wall shapes of Lugano west (`walls/rwalls_*`, e.g. `rwalls_-02_-01`) have NaN heights: walls of the
  Malcantone outside the zone's terrain, mended on ticino in walls.roadside_runs (a3b49f6).

Mistakes of the comparison itself, to not repeat:
- Several threads comparing dense levels filled the disk three times (3 to 6 GB a pair): a full disk shows up as "files
  differ". Keep the hashes of the old result and delete it before the new run.
- One canopy of 375 missing: not the new code, the test had rewritten `dati/buildings_diff.json` of one of the two copies.
  Give the two builds the same `dati` and `work` before blaming the code.
- A checkpoint per stage (1.5 GB each) filled the disk and stopped both builds: one rolling checkpoint is enough.
- Two builds side by side swapped 8 GB and their times meant nothing: compare times on GitHub, contents locally.
- swisstopo is blocked in the cloud container: vineyards retries every vineyard. Put the same `zone_vineyard_rows.json` in
  both roots.
- A file copied into the pipeline of a running build is imported lazily and mixes two versions: never sync the code while a
  build uses it.
- **The same code on two runners gives two slightly different zones.** ti_m1_0 built twice differed in 47 files: zeros with
  another sign, one texture a step apart in 6 pixels (and so another name for it in its materials), 28 m of edge line more on
  two roads exactly 4.5 m wide (`W >= edge_w` in markings_rules.edge_lines). numpy and OpenBLAS pick their code by the
  processor and round the last bit differently. Seen by running one step twice on one machine, the second time with
  `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR" OPENBLAS_CORETYPE=Haswell`. Compare old and new code on one
  machine; the runner's processor is in the zone's logs (logs/cpu_<part>.txt).
- Proof on ti_0_m1 (2026-12-23): the new code gave 139 of 5,704 files different from the old on an EPYC 7763 (no AVX512: the
  wear texture, some edge lines, up to 58 m of one), and none on three other machines (EPYC 9V45, 9V74, 9V45). To tell a fault
  from the processor, run the same commit on several runners and compare digests of the files.

## The game's terrain cache: the base map given already cooked (2026-12-23, flown, default)

- The engine never reads a DDS as the source of a terrain material: a `.dds` in baseColorBaseTex is the black ground above. It
  reads `/temp/art/terrainMaterialCache/<HASH>.dds` when that file is there, newer than its sources and of the texture
  set's size. HASH = XXH64 (seed 0, 16 digits, upper case in the log, lower case on disk) of the source paths as written in the material, joined: colour x3 + ao for
  a colour file (DXGI 99), roughness + height + normal + normal for the other (DXGI 98). 36 of 36 names in our logs fit.
  Rule from BeamNG.Earth (MIT), server/terraincache.py. So: keep the PNG in the material, write the PNG first, then the cache file
  (`tercache.lua`, setting `baseCache`). The ao path is part of the name: read it from the material, never write it in the code.
- With the helper on (the default) the .png is the helper's: it makes the .dds too when req.json says `"dds": true`; with an older
  helper the mod cooks the map itself, spread over the frames before the move.
- The game never deletes a cache file: ours go with their window's files.
- WRONG CONCLUSION of 2026-12-21, "a new base map is free, keeping textures saves nothing": it came from a level whose
  baseTexSize (512) was not the map's size (256), so every run cooked everything anyway. Check the TextureCooker
  lines of a run before reading its times.
- At every `terrainFile` the game reads the ~41 packed files of all 21 terrain materials again (4 of them ~19 ms, the
  others 1-4 ms each); a material whose files another has just loaded takes 0.3 ms. Hence `terkeep.lua` (setting
  `terKeep`), a guess to be proven. Listing in the .ter only the materials in use does NOT help: of 81 windows of the
  Manno zone each uses 13-21 of the 21 (19 on average) and 7-11 of the 11 looks.
- The "38 ms frame before the swap" is most likely the Lua half of the swap frame: the engine reads the clock of `dtRaw` between
  the Lua and the render, so one frame of 31 + 80 ms is two rows of the csv. Counts of frames over 50 ms made with dtRaw are
  too low for such frames, in all our earlier flights: use the `wall_ms` column.
- A test of a file format against the game's cache needs the cache folder: `FS:directoryCreate` is an empty stub in sim_stream.lua
  and the first runs of test_tercache.py wrote nothing (cache_probe.lua makes the folder).
- First check of "did the game take it" compared our file with what we had written: it stays intact also when the game looks for
  another name and cooks its own. The check now looks for NEW files in the cache folder (found by a review, not by a test).
- A half-written cache file is newer than its PNG and has a good header: remove it when a write fails.
- Resolving a merge of this file with a regex over the conflict markers lost and left lines, because a lesson above quotes the
  markers. Take the other side's file whole and add the own section again, then `git diff <other side> --stat`: only insertions.
- The W_* variants did nothing in their first flight: `baseCache` and `terKeep` were read only from settings/ticino.json, the kit
  puts a variant in ticino_stream_cfg.json. Both files count now, the log says `terrain move: base map cache, ...` at the
  start, and test_variants runs the variant files themselves. A new variant: test the file, not the setting.

## Installing only some zones (2026-12-23)

- `install_ticino.ps1 -Zones "ti_1_0,ti_1_m2"`: the base and those zones only; zones already there stay.
- The base has no terrain blocks and no far ground: both are in the zones' zips. A window over a zone that is not installed
  is filled with height 0 (the bottom of the height range) and the first material: a pit with a cliff at the border, and no
  far ground to look at. So a town needs its neighbours too.
- Zones of the towns: Lugano ti_1_0, Locarno and Ascona ti_m1_2 (Tenero ti_0_2), Bellinzona ti_1_3 (Arbedo
  ti_2_3, Giubiasco ti_1_2), Mendrisio and Stabio ti_1_m2 (Chiasso ti_2_m3), Agno and Magliaso ti_0_0, Ponte Tresa ti_0_m1.
  A core is 7.7 km wide; check a place against `area_lv95` in zones/ti/<zone>.json.

- Flown at Magliaso with the helper on: a move 130 -> 81 ms on average, nothing cooked by the game in 8 moves, same colours. Left in
  the frame: 32 ms of Lua (terrainFile) and 39 of first draw. The laps' counts of long frames hardly change (over 50 ms 13 ->
  10): 6 moves a lap are few among them, so judge a change of the move by the frames of the moves, not by the lap.
- `terKeep` flown: a move 81 -> 66 ms (shadows 39 -> 24), 36 of 36 files kept, video memory not higher: the game shares a texture
  between an ordinary Material and the terrain. The same gain as BeamNG.Earth's native patch (texkeep), without touching the game.
- "Failed to create resource: /TEMP/ART/TERRAINMATERIALCACHE/<hash>.DDS": the game wants to read again a file of ours that has gone (Earth
  met it too, README of gcpatch) or, less likely, one just being written; one of three names was a helper window's map. So the
  files of a left window go 15 s later, and a new cache file is used after 250 ms. Not yet confirmed by a log.
- The ~31 ms of `terrainFile` are one engine call that Lua cannot split: it rebuilds the block's cell tree and scans each leaf of 64 x 64
  samples three times (Earth measured ~80 % of the call there, the reading of the file ~1 ms). It follows the number of
  leaves (1024: 256, 512: 64), not the materials nor the file's place or format. Only a smaller window lowers it.

## Every other long frame, from the logs we already had (2026-12-23, no game used)

- **A collision rebuild is paid by the number of rebuilds, and we asked for one every 64 m.** 191 rebuilds of the r4 flights against
  the triangles of the 9 live cells (read from the zones' col files): 7.2 ms + 0.21 ms per 1,000 triangles, R2 0.90. The square of
  3 x 3 cells changes at every cell side crossed. `objects.COL_AHEAD_M` 160 (off until flown) keeps the cells along the way and
  changes them only when one within 56 m is missing: 71 -> 28 rebuilds in 124 s of sim_stream from Manno, 124 -> 73 on a winding
  road, same nearest missing cell (50 m against 54; tests/col_ahead.lua). Bigger squares (COL_LAZY 1, radius 2) are the wrong
  way: fewer rebuilds, each three times as long.
- The trees are not what a rebuild pays for: in 1,182 rebuilds of the r3/r4 logs the 1,000 to 14,000 "instances" of
  collisionCache add nothing once the triangles are counted. The log lines between "Physics collision reloading" and "Loaded Static
  Collision" give the time of each part (terrain and cells 10 ms, instances 1.5, static load 5.6 in those flights).
- WRONG GUESS: the frames in which dynamic objects turn static (62 in 124 s, up to 400 objects each) as the source of the frames
  over 33 ms. The flights P and Q (no flips at all) of 2026-12-23 have the same count: 52 and 54. X_flip_raro checks it once.
- The r3/r4 flights have 4 to 12 frames over 45 ms each in which the streamer did nothing (Lua 0-2 ms) and RenderShadows took 25-68
  ms, at about the same places of the route: the engine redraws its shadows also without us. The sun stands still (TimeOfDay play false).
- At a terrain move and at a tile change the wanted far trees and houses were worked out twice for the same tile (3 to 10 ms of
  Lua in the frame of the move, `farMs` in ticino_perf.csv): `objects.FAR_ONCE`.
- burstSplit was rejected when every frame that made something also redrew the shadows (~20 ms). A verdict from before
  dynFlip must be measured again: the reason for it is gone.
- A forest pass cut smaller is not a free gain (8 ms gives MORE frames over 33 in the model above): it was in the first X_ variants
  and was taken out, so that they change one thing at a time.
- The simulator under load (tests running beside it) counts more long Lua frames: compare variants started together only.
- The size of the window, all sizes at once: with the car at least m from the edge a window of side S goes S - 2m between two moves. m = 384 m
  (today's): 1024 samples = 768 m a move; 768 samples = 384 m, twice the moves, and a move cannot cost less than half (~24 ms do
  not follow the area); 512 at m ~96 m = three times the moves (flown: 1044 ms a lap against 396). 2048 would make fewer moves,
  but each ~2.5 times longer. 1024 stays. A shorter m would save moves too, but the coarse far ground would come nearer the car.
- **The bench's wall_ms still cut a terrain move in two (rows of ~40 and ~45 ms).** mngpari.onUpdate runs after the streamer's
  in the same frame, so its stamp falls between the streamer's Lua and that frame's render: any clock read there does it.
  The streamer stamps the start of its own update (`ticino_stream.frameMs`), before its work: start to start holds the whole frame.
  The bench uses that in the Ticino. Older counts have a move as two rows over 33 ms.
- The 123 ms frame of the Magliaso lap at (1130, -2309), Render 106, streamer still: that is the shore at Caslano's Piazza Lago. Of
  the materials of the zone's shapes, the tile there brings one new (0.3 MB): it is not a texture that arrives with
  the tile. Guess: the route turns there, so a whole new view is drawn for the first time in one frame.
- **COL_AHEAD_M as first committed was unsafe at speed**: a new set is up to 12 cells and the rebuild waited for the last one. With
  the real cells, 250 km/h at 85 fps put the car inside a missing cell for 63 frames. The first test missed it: one-triangle pieces,
  one every frame, no gate. Fix: COL_HURRY_M 40 (rebuild once the near cells are made). The plain square is not safe either at
  250 km/h and 45 fps. A test of streaming needs the real cost per piece and the real gate.
- The 123 ms frame at (1130, -2309) was the test route's own U-turn, the camera turned in one frame: a test artefact.
- The simulator's luajit pays 9-15 ms collector steps the game does not log: `{"stream":{"GC_PACE":false}}` for before/after runs.
- **Lugano is slow because of its objects (PC flight 2026-12-23, 244 frames over 33 ms, 160 with objects made).** The slowest object of
  a slow frame took 1.8 ms + 5.1 ms per MB of its .cdae (111 frames, wide scatter: correlation 0.12 with the outliers of
  69 and 84 ms in); inflating is 2.5 ms per MB in the cloud. 52 of 117 such frames had two or more costly objects.
- **Wrong first reading: "two objects in three are too far to be drawn".** It took the detail sizes at their planned distance
  (PIX_K 1000). In game they are drawn 5.6 to 7.9 times farther (perf_stream.py), so most of them may well be drawn. What holds:
  half are kept beyond the distance they were made for. VIEW_K (off) cuts that; it lowers the objects alive, not the
  number made, and the MB made while driving go up.
- **Ideas for cheaper objects counted and dropped (Lugano slice along the PC's lap; 1.8 ms + 5.1 ms per MB assumed; not flown):**
  a far copy (coarser levels only) beyond 1 tile and the full shape inside: 46 s of making a lap against 42, since every shape
  met is made twice; it halves the memory of the live shapes (3.6 -> 1.8 GB), so keep it for PCs with little memory. Welding: the
  houses and reliefs have 2 vertices a triangle, separate quads already at their least. Tangents are 23-29 % of the bytes; whether
  the game can do without them is not known.
- VIEW_K does not lower the time spent making objects either (3: 47 s against 42 by the same count): it is for the frame at rest.
- **The same shapes are slow on every lap (Lugano, three flights):** road_m3_+12_+05_q62_35_f_q124_70 101 and 106 ms, bld_m3_+13_-01_q64_21
  69 ms three times, lugano_lac_decor 27-29 ms six times. The first two are 0.7 and 0.1 MB, so it is not their size. Guess: a
  shared texture nobody else holds then (bld_roof_coppi, 160 shapes; t_steep_bank). KEEP_MORE (Y_tieni) tests it.
- With X_tutto the collision rebuild is the largest group: 48 of 160 frames, Lua 21 ms + physics 8, one engine call.
- "window files" frames of 20-56 ms at Lugano (budget 4): with an older helper the mod cooks the base map itself and read a whole
  terrain block (4.9 MB out of the zip) in one go only for its layers. Now the layers come from the helper's own .ter
  (`terwin.terLayers`), and without a helper a block is read in pieces of 256 kB. test_longest_step gives the blocks the PC's reading
  speed (11 ms a MB): a sim with a fast disk never showed it. The swap line now names the longest frame and its stage.
- A check made for a test must not run in the timed flights: listing the ~1000 files of the game's cache at each move did
  (`CACHE_CHECK`, off now).
- **There is little to take out of Lugano's collision** (the 247 cells round the PC's lap, 1.26 M triangles; the 9 cells round the car hold
  47,000 on average, 100,000 at most). Asphalt is 36 %, concrete 23, rock 15. Over 6 m above the terrain 6 %, under it 1 %,
  smaller than 0.01 m2 3 %: about a tenth in all, 1 ms of 17. Fewer rebuilds (COL_AHEAD_M) is the way that pays.
- numpy: a uint16 height times 3500 overflows without a word (every triangle came out "12 m over the terrain"): astype(float) first.
- **A Lua test that passes alone and fails in the suite need not be about time.** col_ahead_edge has a made-up clock; it changed at every
  run (12 runs, 12 outputs) because luajit's pairs() gives string keys in another order in every process and the collision
  queue broke its ties that way, in the game too. Ties now go by the distance from the car, then by the key: 8 runs, one
  output. Sort anything filled by pairs() with a last key that is never equal.
- Dense cells at 250 km/h stay out of reach in that model with or without COL_AHEAD_M (3,874 against 3,879 frames of 5,100 in a missing cell).

## geodienste.ch refuses the GitHub runners (403, evening of 2026-12-23)

- The three neighbour zones (ti_1_2, ti_0_2, ti_1_m1) stopped after 3 minutes in download_av.py: `403 Forbidden` from
  geodienste.ch. A probe (av_probe.yml, one more runner) got 403 on every page of the site, robots.txt included: it is
  a fair-use refusal of the address range, not a wrong request. Do not go round it from another address.
- Mistake: three zones at once, no pause between requests and six tries after a 403, on top of the zones of the day.
  Now: 1 s between requests and the step stops at the first 403. Before a round of zones change
  beamng/ticino/av/probe_stamp.txt (one request) and start only when it answers 200, one or two new zones at a time.
- Zones that stay on a saved stage (`[from stages]`, `[zone finish <run id>]`) do not need geodienste.ch.
- For the ~80 other zones the survey should be downloaded once (the export files the site offers for offline use) and
  kept in a draft release, instead of asking the WFS again at each build. Not done yet.
- "Failed to create resource" after the deletions were moved 15 s later: 7 -> 1 at Lugano, so those 6 were the deleted files. The one left, 93AF29EE...,
  is the map of h1_8448_2816, the window of the first jump. Cause open: with diagnostics on the log says now when each cache
  file is written and deleted. A hash in the log becomes a name again by hashing the helper's names h<gen>_<wx>_<wy> (seconds).
- **Shapes stored instead of deflated in the zone zips (zip_store.py): flown at Lugano, no gain, closed.** 63.9 fps, 313 frames over 33 ms
  against 66.9 and 234 (one flight each, the new files perhaps cold on the disk). My estimate of a third less per object came
  from the inflating time in the cloud and a fit with much scatter: a cost that grows with the size of the file need not be
  the reading of it. Do not make the zips three times larger for this.
- Flown, one flight each: X_tutto at Lugano 151 frames over 33 ms against 277, at Magliaso 29 against 49. X_burst_diviso 236 against 277.
- **Collision pieces were left behind for good (bug since 2026-10-26, on by default too).** A cell half made when the car's set of cells
  changed stayed the job AND went into the queue: it was made twice, and nobody knew the first set of pieces any more. They
  stayed in the physics, invisible, at the right place, in every later rebuild. Replay of the Lugano lap at 33 m/s: 152 pieces in the
  scene, 122 known. Fixed (_setCols, stepCols); tests/col_leak.lua compares the scene with what the streamer knows.
- **COL_HURRY_M 40 cost more than it was worth**: 70 rebuilds in the replay against 41 without; flown, 71 slow frames were rebuilds against 48
  (Y_piu_X, X_tutto). 28 gives 49 rebuilds and the car never closer than 26 m to a missing cell, at 20 and at 33 m/s.
- Count the causes by the `streamer:` word of the slow-frame line. In Y_piu_X 71 of the 132 lines after the start say reload and 26
  made an object; a first summary had said 92 objects, 8 collision. The csv's colcell rows miss the rebuilds of a hurry.
- **A cheaper single collision rebuild: what is left (Lugano, counted, not flown).** By the fit 7.2 ms are fixed, and the physics adds 8-12 ms
  to the frame, so even an empty rebuild makes a frame of about 30 ms: the number of rebuilds counts more than their
  triangles. COL_AHEAD_M 96 to 288, COL_NEED_M 32 to 56, COL_SIDE_M 40 to 75 replayed along the lap: 49 is the fewest; 128 / 56 / 60
  has 51 and slightly smaller ones. Merging flat neighbours would take away 31 % of the triangles at the very most (60 cells;
  1.1 degrees; asphalt 36 %), some 3 ms of 20, needs new slices and once left holes in the roads. Double triangles: 0.4 %.
- Y_tieni flown: the shapes it holds are gone from the slow lines, 0.02 GB more video memory, but 283 frames over 33 ms against
  234 (something else ran on the PC during the flight): not decided.
- The cause of that last line (log of Lugano): the jump's map was deleted 15 s after the second move, 52 s after its last use, and 0.2 s later
  the engine tried to read it again: it holds the first window's texture for good, and the deletion wakes its file watch. Harmless.
  A longer wait only moves the line; the cache files now stay until the level ends (at most 200, 17 MB).
- **The csv showed 36 rebuilds where the log had 71 slow ones:** a second rebuild for the same cells had no row, and one within 90 frames of
  the last threw the last row away. Every rebuild has a row now (kinds colcell and colagain).
- COL_PREPARE (off): pieces read and decoded in the frames that wait for the gate, only made in the gated one. Replay of the Lugano lap: 668
  frames making pieces against 1,340, the longest 6 ms against 9.6, 43 rebuilds with COL_HURRY_S 1 against 49, and the car never
  nearer than 34 m to a missing cell (26). Not flown.
- **Flown at Lugano, one flight each, frames over 33 ms:** X_default 227, Y_piu_X 134, T_piu_X_tieni 121 (same Lua), P_pronte_tieni 133
  (COL_PREPARE, COL_HURRY_S). The last three are within the noise of one flight: about half of the start is what these remedies
  give. KEEP_MORE stays out (more frames over 50 ms, slower terrain moves). The replay foretold the rebuilds (43, flown
  44) but not a gain in slow frames: fewer and better spread jobs of ours are no longer what the frame waits for.
- **A car put elsewhere (P_pronte drive, 2026-12-23: put 2 km away on an AI node, it fell to z -548).** At a jump (out of the window) the
  game is already paused until terrain and cells are in the physics, also in the simulator (tests/test_hop.py: no frame driven
  with a cell missing). Likely cause, not proven: AI nodes outside the window the map was read with have z 0 (terrain there about 300 m
  higher), so the car was put under the ground. Now, before the game goes on, a car more than 2 m under the terrain with no
  floor within FLOOR_M (60) below comes up on it; in a tunnel the floor holds it back. A test must take the height after the jump.
- The same test found a real hole: a move INSIDE the window (map, F7 with the camera nearer than 500 m, a script) paused nothing, and the cells
  came a few ms a frame while the car stood on none. HOP_M (40 m between two frames, on by default) pauses it as a jump does,
  without reading the AI map again. Not tried in the game yet.
- **P_pronte is the default** (flown at Lugano: 70.4 fps, 136 frames over 33 ms; Y_piu_X 134, X_default 227). It is no faster than Y_piu_X; it was
  taken because the car stays farther from a missing cell. Two tests (forest_steps, small_pace) took "off" from the defaults and failed when
  these changed: a test that compares on with off has to set both.
- **Single shapes of the game in a frame of a drive:** the zones place only eight .DAE of the game as objects (read from the tiles of the
  12 zone zips of draft ticino-pilota): the bar umbrella (1,979 times), six pieces of the petrol station, the rubbish bags. The first
  umbrella took 96 and 124 ms in one frame, the pump's base 39 ms on every lap. texwarm.GAME_SHAPES loads them at the start and keeps one of
  each under the ground. Not flown. The street furniture of the October zones was objects too, now it is Forest items.
- **VIEW_K 2 against 3 at Lugano, what goes** (14 places, mean, 932 objects of about 7,000): house details of case_auto 324 (from 1.15 km
  on), retaining walls 180, facade reliefs 141, wear and markings 77, pavements 65, roads 59, chimneys and the like 36 (from 0.4 km on).
  The radius counts tiles, so the real distance is up to one tile (384 m) shorter or longer.
- **VIEW_K 3 is the default too.** Flown alone at Lugano: 74.0 fps, 128 frames over 33 ms, 1.2 GB less memory (2: 76.5 fps, 125). At Locarno
  P_pronte + VIEW_K 3 + GAME_SHAPES against the old defaults: 85.0 fps against 76.4, over 20 ms 520 against 1,400, over 33 ms 40
  against 43, over 100 ms 0 against 11, and no game shape in the slow lines. Of the 8 zones of draft ticino-pilota only the four towns
  (ti_1_0, ti_1_3, ti_1_m2, ti_m1_2) have the field "v"; the others keep every radius until they are sliced again.
- The four towns with P_pronte + VIEW_K 3, frames over 33 / over 100 ms, before and after: Lugano 245 / 9 and 81 / 0 (66.6 and 77.8 fps), Bellinzona
  40 / 10 and 32 / 0, Mendrisio 17 / 4 and 23 / 0, Locarno 43 / 11 and 40 / 0. Of Lugano's 81, 49 are collision rebuilds.
- **PROPOSAL, not written yet: the collision cells along the ROAD instead of straight ahead.** COL_AHEAD_M lays its cells on a straight
  line, and at the first bend the car leaves them. Counted on the Lugano lap (5.6 km, the real cells, 7.2 ms + 0.21 per 1,000 triangles; the count for
  today's rule gives 45 rebuilds, flown 43):

  | cells, line | rebuilds | mean ms | longest ms | all together ms |
  |---|---|---|---|---|
  | 64 m, straight 160 m (today) | 45 | 23 | 40 | 1,047 |
  | 64 m, the car's true way 160 m | 30 | 24 | 40 | 709 |
  | 64 m, the car's true way 300 m | 17 | 30 | 45 | 517 |
  | 32 m, straight 160 m | 55 | 19 | 33 | 1,059 |
  | 32 m, the car's true way 300 m | 18 | 25 | 44 | 457 |
  | 32 m, true way 300 m, half the triangles off the road | 18 | 22 | 37 | 398 |

  "True way" is the lap itself, known beforehand: the best possible, a road graph will do worse (a wrong guess at a junction is a rebuild more).
  First step: the way from the graph of the AI map (its x and y; its z is 0 outside the window), straight on at junctions, the straight line
  where there is no road. Only Lua, no new slices, and the safety rules (COL_NEED_M, COL_HURRY_M) stay. Start at 160-200 m: longer gives
  fewer but longer rebuilds. Smaller cells alone gain nothing (more rebuilds, each cheaper) and need new slices; so does a simpler
  collision off the road (12 % less in all at 64 m). Do the graph first, count it with the replay, and only then think of slices.
- **Written, off by default: the cells along the road (objects.COL_ROAD_M, way.lua, variant S_strada250).** The roads are the minimap's
  (map/roads.bin): the AI map is empty in the Ticino, as aiMap is off. They have no graph: the way follows a line, and at its end takes the
  straightest line that passes within 4 m. 0.4 ms of Lua for a new set on average, 1.4 at most, only when one is made.
- **The replay's lap was wrong.** route.txt was made of the slow lines' places: up to 300 m apart, so it cut the bends and left the
  road, and a rule that follows the road looked useless (median 48 m until the lap "left" it). The three laps below are matched to the roads
  (same roads as the rule's: it favours the rule a little). Rebuilds, P_pronte / X_passi_piccoli / X_default (6.4-6.5 km):

  | cells ahead | rebuilds | all together ms | longest ms | nearest missing cell |
  |---|---|---|---|---|
  | straight 160 m (default) | 50 / 52 / 52 | 1,170-1,206 | 38 | 48 m |
  | road 160, no side roads | 44 / 47 / 48 | 994-1,066 | 39 | 45 m |
  | road 160, side roads 50 | 39 / 40 / 40 | 960-984 | 40 | 44 m |
  | road 200, side roads 50 | 34 / 35 / 35 | 914-933 | 44 | 43 m |
  | road 250, side roads 50 | 31 / 32 / 32 | 907-933 | 47 | 41 m |
  | road 300, side roads 50 | 30 / 30 / 30 | 949-961 | 54 | 36 m |

  At 33 m/s: 37-38 against 49-52 with road 250, and the car as near to a missing cell as before (27 m against 29).
  A third fewer rebuilds, but a mean one is 29 ms by the fit instead of 23: only a flight can say whether fewer frames pass 33 ms or the
  same ones get longer. The first metres of the side roads matter as much as the length.
- **FLOOR_M did nothing in the game (flown 2026-12-24): car put at (7110, 1802) z 0.3, 20 s later at z -1184, no line in the log.** The
  check left without a word at `rawget(_G, 'core_terrain')`: most likely nil, as the game loads that extension at its first use (the PC's next
  log will tell). The simulator had made the global itself, so its test passed. Now: core_terrain by its plain name in a pcall, the surface
  height from above if it fails, a line in the log for EVERY way out ("car and ground (jump): ..."), a ray that gives nothing or 0 is no floor,
  and no ray at all below the level's lowest height (z0 150 m - UNDER_M): nothing drivable is there. The same rule is looked at every 2 s while
  driving. For extensions the game loads lazily never use rawget; and a protection that can leave early must say so in the log.
- **The two places where the test's AI car stuck at Lugano have no invisible obstacle** (collision cells, drawn shapes and trees within 12 m):
  (5978, 277) is the crossing's traffic island, a sign post with a collision 8 cm wide 1.6 m from the car's centre; (5822, 394) is not
  the road: it is the gap of 2-2.5 m between the road's retaining wall (top 295.5, carriageway 295.3) and a house, 2 m lower. The wall's
  top is only 0.2 m over the road there and nothing holds a car that leaves it. Whether a parapet stands there in reality is not known.
- Real decks and tunnels near Lugano for tests of the collision (read from the AI roads' nodes and checked against the cells): deck of tlm_3576, 84 m
  long, middle (5526.6, -85.1) z 302.85, terrain 295.8, direction (0.315, 0.949); tunnel of the Collina d'Oro, 550 m, middle
  (4548.4, -96.6) z 341.65, terrain 403.9, direction (-0.903, 0.430).
- **S_strada250 flown at Lugano (d695506a, one flight each): no gain, it stays off.** Against X_default (which is P_pronte + VIEW_K 3 now):

  | | fps | p99 ms | > 20 ms | > 33 ms | > 50 ms | longest ms | rebuilds | mean / longest rebuild ms |
  |---|---|---|---|---|---|---|---|---|
  | default | 77.6 | 25.6 | 1,364 | 80 | 17 | 81 | 47 | 19.3 / 35 |
  | road 250 | 77.5 | 25.7 | 1,358 | 81 | 26 | 79 | 35 | 23.6 / 40 |

  The replay had the counts right (a quarter to a third fewer rebuilds, each about 5 ms longer), but fewer rebuilds were the wrong aim: the rest of
  the frame is there anyway, so a longer rebuild takes it over 50 ms more often. What helps is a LIGHTER rebuild: a simpler collision in the
  slices, exact on the road and coarse off it (the count above gave 12 % less in all at 64 m cells; not made, needs new slices).
- FLOOR_M (f0995e4), HOP_M, the deck of tlm_3576 and the Collina d'Oro tunnel are confirmed in the game (2026-12-24). With the old Lua the check
  did work after a later small move, once core_terrain was loaded: rawget was the cause. Pushed at (5978, 277) the car goes 12.5 m, to a real step of 4.3 m.
- Left at Magliaso, not solved: the first appearance of a terrain_skin (246 ms) and of a road_m3 (157 ms), with no Lua in the frame. To try from a
  fresh start of the game: texwarm.PATH_STATIC, then texwarm.SHAPES with that skin.

## Driving tests of the night of 2026-12-24: errors of the test scripts

- The AI car did not move in the first drive: `aiMap` is off by default, so the Ticino has no road map and no AI mode can
  drive. Switch it on in settings/ticino.json for that launch only (no frame rates measured there).
- `obj:applyClusterVelocityScaleAdd` does not exist in the vehicle's Lua: the push against a wall never came, and two
  drives reported "stopped by the wall" for a car that had never reached it. Call it from the GE side
  (`veh:applyClusterVelocityScaleAdd(veh:getRefNodeId(), 1, x, y, z)`) and count a wall only when the largest
  displacement comes near its distance. Vehicles face -Y: `quatFromDir(dir)` alone puts them backwards.
- A picture of a view on a sheet of thumbnails is not enough to say "the trees are missing": at full size they were there.
- Reel scouting: the game kept 2560x1440 although the kit asked for 1080x1920, and `tod` 0.80 is a dark violet dusk (0.1-0.15 is
  a clear afternoon). Look at the size and the light of the first picture before the other 62.
- Open: grass on the asphalt of the A2 by Mendrisio (8230, -13640) in the pictures of the scouting. The terrain layer there is Asphalt and
  no forest item stands on the road, so it is the GroundCover, perhaps from an old layer after a jump of the camera. With the car
  there (after a jump, and 1 km away and back) the asphalt is clean, with and without flushGroundCoverGrids: only the free
  camera of the reel kit showed it.
- `castRayStatic(origin, dir, max)` gives back `max`, not nil, when it hits nothing: test `d < max`. The third wall test took five empty
  directions for walls at exactly 22.0 m and reported three "went through" (2026-12-24).
- A start with an empty terrain cache folder (a new player's) gives the same colours and the same lap as a full one (Lugano 77.8 fps, 86
  frames over 33 ms; full 77.6 and 80), 51 cache files made.
- Magliaso with the slices that carry the view distances: longest frame of the double lap 208 -> 123 ms; texwarm.PATH_STATIC adds nothing
  (127 ms). The frame at (1360, -2136) stays (177-261 ms, first show of a road_m3 shape).
- Walls: four real ones hit at 50 and 100 km/h, none gone through. The ray has to go from both sides of the car too: twice it hit
  a corner before the wall. A picture from 7 m behind the car often stands inside a house: check the camera with a ray.
- 2026-12-24: still 403. The federal download service (data.geo.admin.ch, STAC) answers the runners but has no cadastral survey
  collection, so the survey for the ~79 zones can only come from geodienste.ch (an order by hand of the whole canton).
- All 87 zones meanwhile: zones_release.txt lists more than one release, a zone comes whole from the first that has it (v3.6, else
  October); draft `ticino-completo`. Trap: the release `ticino-zones` was the 65th of the list and the workflow read only the first
  50 (`per_page=50`): it would have said "no zip". Checked before (old ti_0_1, ti_2_2 against new ti_0_0): 5-6 pictures and 16
  materials have the same name with other content; the first zone's win, so old zones get the new roofs and rock.
- The survey of the whole canton exists as one GeoPackage export of geodienste.ch (one export a day per person, by hand, 407 MB zipped): draft
  `catasto-ticino`, read by download_av.py through MAGLIASO_AV_GPKG. The zone builds make no request to geodienste.ch any more.
  The border zones use a second export (GR, UR, VS in one file, 1.07 GB). The files are listed with their sha256 in
  beamng/ticino/av_files.txt. The order form of geodienste.ch wants an e-mail and the preparation only starts when the
  link of the confirmation mail is opened; the page stays at 0% until reloaded (ready 7 minutes after the confirmation).
- A new ticino-nightly: keep the old zips until the launcher's difference files are made from them (launcher thread, 2026-12-24).
- The export holds only its canton, the WFS answered for all of them: compared with the counts in the October logs, 48 zones left to build have
  the same features, 31 border zones lose the Mesolcina, the Leventina's neighbours in Uri or Valais (ti_3_4: 6,539 land cover
  polygons -> 0). download_av.py takes several exports (one a canton); build those 31 only with them.
- Four test zones: ti_2_0 done in 16 minutes; ti_1_2 and ti_1_m1 stopped because Geofabrik was "unreachable" (every zone fetched Switzerland
  and north-west Italy, 1 GB, for itself). Now one job of the run (`shared` in zone_build.yml) fetches both, cuts them to the zones and
  hands them over as an artifact. Rule for a run of many zones: a file that every zone needs comes from outside once.
- `ticino-completo` (87 zones, 8 new + 79 of October): slices 41 min, base 21 min, no error, 58 GB + base 2.6 GB. Pictures with the
  same name and other content in the old zones (shop signs t_shop_signs0-9, bus stops mp_osm_bus_*) show the first zone's: wrong shop names
  and stop names there until those zones are built again.
- 2026-12-24, shapes with NaN heights in the zones built on 23.12 before a3b49f6d (4 rwalls_*.dae in ti_0_m1): the roadside
  walls of the Malcantone's route outside the zone's terrain. Invisible in the game and in the renders, so nobody saw
  them; found by the wheel_ramps thread. New builds do not write them (area.in_zone), region_slice.drop_nan_shapes leaves
  them out of the slices of the older zones. A check of a zone must also look for invalid numbers in the shapes.
- 2026-12-24, 13 of the 31 border zones stopped in photo_details ("data must be of shape (n, m)"): the building register
  was downloaded for the canton of Ticino only (ti.zip), a zone in Graubuenden, Uri or Valais had no building of it. The
  18 others went through with houses without floors, age, village names and fewer lamps. download_gwr.py now reads the
  four cantons in a zone. When a source is cut by canton (survey, register), check it on a border zone first.
- 2026-12-24, michi: "ma c'e' anche il gottardo?" The A2 tunnel Airolo-Goeschenen had both portals and 7.7 km missing in
  the middle: a tube was built only in a zone with one of its portals and every slice keeps only its core. Same for the
  old railway tunnel, the Ceneri base tunnel (ti_1_1) and the Furka (ti_m4_7). tunnels.passing builds the lines that cross
  a zone without a portal (up to 20 km; the 57 km base tunnel has one portal in the map and stays as it was). About 100 s
  more a tube of 16 km. The portals had been checked in the game, never a drive from end to end. The Tremola is there,
  with its setts (58,000 m2 of mp_road_sett).
- 2026-12-24, ti_2_9 stopped in forest_grass ("run forest_mosaic first"): forest_mosaic itself had failed on a shape without
  faces (understory.face_cells, np.concatenate of nothing) and build_level.nothing_there had taken that ValueError for
  "nothing there" and gone on. The error shown was one step late: look for "##[warning]nothing there" above it.
- 2026-12-24: `cancel` does not stop the base job of ticino_all.yml (`if: always()`), it went on and held the next run
  pending: use `POST /actions/runs/<id>/force-cancel`.

## Merging main (v3.6) into `ticino` (2026-12-24)

- `release.yml` starts on a push of any `beamng/release/*.json`, on every branch: a merge of main brings such a file and
  would publish a release again. The head commit of the merge push needs `[skip ci]`; push the next stamp on its own.
- `croce_bedigliora` moved 180 m in v3.6: its box in `zone_steps.PLACES` had to move too. After a merge compare the
  constants of the steps in PLACES with their boxes, the tests cannot see a place that moved.
- `edge_lips` (from main) must come before `tunnels`, `pasta_bus` and `race_ground` are Malcantone only (ZONE_SKIP).

## The v3.6 ground steps on built zones (zone_patch.yml, 2026-12-24)

- `one_ground` takes the terrain skin away with its materials; a zone's tunnels use `mp_steep_bank` at their portals and lost it
  ("material is not defined" in level_check). It now keeps the materials another shape uses, with their pictures.
- `teeth.py` (in the slicer, for zones older than wall_teeth) held only the vertices under the skin: on a zone without skin it would lower
  60,000 vertices, up to 6 m. `region_slice.ground_done` leaves it out when finish_steps.json has one_ground done.
- After the steps some road tiles of a zone have over 65,535 vertices (the game draws those wrongly). The slicer writes them
  again in pieces (largest mesh of the slice of ti_0_m1: 30,056), so a zone must not go into the game unsliced.
- New terrain layers (BankFall0-7) need `region_plan.py --level <patched zone>`, and then ALL zones sliced again: the base stops when
  a slice was made with another number of layers.
- The ground of ti_0_0 and ti_0_m1 at their border (y = -891) differs as before the steps (at most 0.36 m, 13 samples over 10 cm).
- `curl --retry` does not try again when the connection is cut in the middle (exit 56, zone ti_0_5): `--retry-all-errors` does.

## The Gotthard road tunnel in the game (2026-12-24, first test of the complete level)

- 1.1 of its 16.9 km had no solid floor: the numbers of a collision cell reach 655 m, and `write_cell` threw away what lay lower
  than the median - 300 m. Roads of the pass lie up to 1.1 km over the tunnel. 300,000 triangles in 19 zones were lost like
  that (Ceneri, Leventina), and the slice logs said so (`tris_out_of_cell_range`): read that number. Now TCC2, tests/test_col_lift.py.
- At the north fork the lanes' lines start 1.4 m beside the main line (JOIN was 1 m): three tunnels with portals inside the mountain, and
  a 2.8 m hump in the road. JOIN is 1.6 m; only the Gotthard changes with it.
- A line of points along a tunnel must end at the real portals: mine turned back at the fork, and the test called that a portal under
  the ground. The portals are open. A car that a test creates needs its engine started before `input.event("throttle")`.
- `getSurfaceHeightBelow` does not see water: a camera flew under the lake of Lugano. An orbit camera in a tunnel ends in the ground.
- Three faults of that test had one cause, the slow filling after an arrival: Lugano nearly empty, no mountains at Andermatt, rows of
  trees in the air at Oberwald (far trees over the coarse far ground; the real trees stand within 1.7 m of the ground, 98% of them).
  A burst of 4 ms every 34 ms went to the far houses, trees and ground, one object a burst was left: 57 of 3,600 objects in ten seconds.
  Now ARRIVE_BURST_MS (12 ms for 30 s after a jump, while the car stands). Not measured in the game yet. A photo of an arrival needs
  the seconds since the jump and the line `counts` beside it.
- "outside the terrain window" in the log came from the test script: it moved the view first and the car after.
- `italy_cobblestone` (16 log errors): a game model asks for a material that only the game's own Italy level defines. It is now in
  dati/vanilla_shape_materials.json.
- The finishing steps of v3.6 on all zones: `pavements` stopped in ti_2_0 and ti_m1_4 (no walls near the pavements: a maximum of an empty
  array), and the jobs still ended green, because a step that fails is only written in the log. Search the logs for `Traceback` after
  every zone run. zone_patch.yml never takes a zone from the release it writes to (the steps are not idempotent).
- A patched zone and a zone finished anew run the steps in another order towards each other: on a built zone the tunnels are there when
  `one_ground` drops the skin, in a whole finish they come after it. The first fix (keep the skin's materials that a shape uses) left the
  31 tunnel shapes of the new ti_m3_9 without `mp_steep_bank`. In a zone the material now always stays (test_one_ground.py).
- The base gives `mp_steep_bank` a definition by its plain name when only the renamed ones exist (region.plain_names), for ti_m3_9 of that
  evening, and `mp_ballast` for the railway tunnels of ti_m1_8 and ti_m4_7 (missing in the public build of 2026-12-24 too). Before a base goes out, compare the material names in the zones' shapes with those the base defines.
- A collision triangle belongs to the cell of its centre, and the game has only the 3 x 3 cells round the car: triangles with a corner more
  than 64 m from their centre (a few hundred in the tunnel zones) could be missing under the car, and the longest (1,650 in seven zones,
  most in ti_0_6 and ti_m1_8) did not fit their cell at all. `collision.short` cuts edges over 90 m; counts from the next slices.

## Roads, bridges, motorways and tunnels of the zones (2026-12-25, v38)

michi: motorways and bridges wrong and narrower than the roads, no signs, guard rails in the air, tunnels one falls out of.

- **swissTLM3D draws a one-way line on the LEFT edge of its carriageway**, not in the middle (337 lines of ti_1_0: 4.5 m in the median).
  Everything was built round the line: bridge decks half beside the road, rails and AI lanes in the median. `carriageways.py` measures
  the carriageway in the survey right of the line and puts line, width and nodes there. The first repair (network.separate_carriageways,
  October: move the two lines apart by half a width) guessed, and is gone. The direction of the line is the direction of travel.
- **Bridge decks take their edges from the survey**, station by station (`bridges.deck_edges`): a width per class was too narrow for
  the shoulders. No parapet where another deck or a road joins at the same height (`no_parapet_at_joins`), no pier on a deck below.
- **An underpass is either a gap under a bridge or a box, never both.** Ground over it <= 1 m: the road above becomes a bridge;
  more: `tunnels.py` builds a box. A small way whose box would stand in a road or whose portal stands on one is not built.
- **Two roads at different heights in one survey polygon** (a lane on a wall beside the main road) were one surface as soon as they met
  somewhere in the 512 m tile: the mesh between them was a row of teeth, 5 m high. `network_mesh.wall_sides` gives the two sides.
  A test window of 44 m did not show it (there they do not meet): look at such things in a window as big as the tile.
- **Tunnel portals**: the floor went on flat in front of the portal and everything "over" that floor was cut, also the road that climbs
  from it, and a second road above the way out. The height of the road ahead is now read (Tube.ahead) and road meshes are cut only inside the tube.
  The change of height of a short tube faded over 60 m, longer than the tube: one portal moved the other.
- **Motorway guard rails** stood half a width beside the road at the height of the line: `edge_fn` answered only near panorama rails, none on
  motorways. They now look for the edge of the asphalt that was built (`guardrail_mesh.motorway_rails`), none on bridges (parapets) or where a road joins.
- **drive_check.py** drives every AI road over what the car collides with; run it on any finished folder or zip. The published ti_1_0 (v37):
  8.2 km of 456 without a floor, 4.7 km with steps. Mistakes made while writing it: the ground just under a road can be nearer to the line
  than the road (take the highest within 0.6 m); a line up to 1 m beside the middle of a narrow road is no fault (try +-0.5 and 1 m beside it).
- A shell that has sourced a file with MAGLIASO_LEVEL_DIR hands it to the build started from it: the build wrote over another copy.
- **Lane lines of the motorways** followed the measured edge and made an S wherever it jumps (a bridge whose deck goes on over the median, a lay-by,
  a slip road). `markings_rules.ease_lanes` joins the carriageways that follow one another and lets the lanes go aside by 1 m in 40 m at most.
  First tried road by road: a bridge of 15 m is a road of its own, so the jump stayed at its two ends.
- `--finish markings` on a level that already has its markings stops with "invalid literal for int()": rerun it on a copy of the stages.
- **Walls of a subway across the road over it**: three kerbs of 0.2 m over the A2 at Lugano Nord. The survey draws the walls of a stream or
  subway under the road too, and `walls.measure` makes a wall 0.25 m high at least, under the 0.3 m of FREE_OVER. In the zones such a piece is cut
  (`walls.kerb_across`). First tried with the height of the paving (`ctx["surface"]`): it has no data in a zone, use the way's own stations.
- **An underpass too high under a road** although `under` lowers it: its line ran on under a hill, and only the stations under the hill counted
  (0.7 of the highest ground). Its AI road was also tied to a street 15 m over its closed end (now LINK_DZ).
- The whole of ti_1_0 can be built in the cloud container: 25 min of stages with NET_WORKERS=4 (one worker: over an hour), it needs work/ortho.tif
  (a flat colour does), then markings, motorway, tunnels and drive_check in 8 min.
- Two extents that overlap give the same roads to the centimetre (lugsud inside ti_1_0, 4158 nodes): zones meet at their edges.
- **Sawtooth asphalt on small roads (steps 0.5-1.5 m)** came mostly from the rule "no paving deeper than 0.75 m under the bare ground" (SUNK), not from
  the walls: it lifted single cells of a lane whose smoothed line runs lower. Lanes keep their line down to 3 m deeper (`LANE_CUT`). Also: a line won
  cells past its own end (`road_ends`), blades where three facets meet (`no_slivers`; collect all the tongues first, widen with round corners), a line
  that ends short of the road it meets (`touches`), a wide road that took the lane of a small one beside it (`WIDE_OWN`; without limits it broke a fork).
- **A road over a tunnel's mouth lost its edge** (Lugano Nord 4863,2774): one survey polygon holds both roads, the mesh of the upper one falls to the lower
  one and `cut_meshes` took the slope. "Never cut above the shell" does not help, the lost faces slope between the two: the gap is paved after the cut
  (`tunnels.lids`), only where faces were cut (an earlier version paved an intact yard), and the tube starts in the lane that is left (`Tube.room`).
- **Motorway exits**: OSM cuts ramps and carriageways at every tag change, one way is never the whole ramp: the gore signs were 0 because the search
  stopped at the first piece. The asphalt also "opens" at the edge of the built area: a nose needs the two roads joined before it.
- **Motorway guard rails**: old panorama runs crossed the lanes (dropped on motorways), joints in the asphalt were taken for its edge (gaps up to 1 m
  are bridged, on ramps only: between two carriageways the slit is the median), posts stood on the survey DTM instead of the terrain as built.
- **drive_check on a finished level was wrong until 2026-12-25 04:00Z**: perf_collision moves the road collision into `x_col.cdae` ("Collision Mesh")
  and the check read the finest drawn detail, empty there: every bridge counted as a hole (ti_m3_9: 2.896 km of void, really 0.021). The "8.2 km without a
  floor" of the published ti_1_0 above comes from the same fault. Test it on a level that went through perf_collision, not only on fresh stages.
- **Links between two lanes on a viaduct** (Goeschenen tlm_80, a "Verbindung" not marked as a bridge) take the height of the ground and pull the decks
  down with them: `network.deck_links`. Marking it is not enough, both its ends must share a height.
- **A node where only bridges meet at an angle** is held by nothing: the deck ended 2 km under the ground, the terrain was carved after it and the height
  range of the zone went to 3926 m (`network_surface.hinges`).
- File names from place names: `isalnum()` is true for umlauts, the pictures were missing from the level: add `isascii()`.
- Never run drive_check on a whole published zone (3.5 GB and more) while a build runs: the kernel killed the build (15 GB container).
- The tests must run without MAGLIASO_ZONE in the environment (test_config fails with it).
- **A road under the wall of the motorway in the same survey polygon** was measured as part of the motorway's carriageway: the A2 south of Lugano
  (ti_1_m2, 8955,-9435 to 8740,-9990) had its line 2 m over the lower road for 300 m. `carriageways.Beside` ends the carriageway where a two-way
  road at another height (1.5 m) runs along. Not on bridges: there the road runs under the deck, and a sound A2 viaduct lost 1 m in the first try.
- **Hills inside a tunnel in render3d** (2026-12-25): the far terrain is drawn 1 m lower and coarser under the near one, also round the camera, so a
  tunnel in a steep slope shows a green wall that is not there. Check with `drive_check` ("ground") or leave out the terrain with `lower`.
- **Lane arrows on a line before an exit** (Lugano Nord): the arrows split the whole asphalt by the lanes of OSM (3), the lines took the 2 lanes of
  the network and drew the exit lane as a hard shoulder. `lay_lanes` now adds the lane OSM counts where 3 m are left, the arrows use the same lanes.
- **Lugano ti_1_0 with all of it** (local build, 450 km of roads, paths left out): void 0, step 21 m, low 32 m, wall 4 m, narrow 6 m (published v37:
  37, 130, 276, 23 and 191 m). Rails of the motorways: 5 of 8,256 modules more than 30 cm over the ground (at most 41), 7 in the asphalt.
- **A building across the Gotthard** (test on the PC, 2026-12-26): the car ran into a white wall 170 m before the north portal. It is the portal
  building of Göschenen (swissBUILDINGS3D): its two end walls closed both lanes. `buildings_mesh.passages` opens a building over the roads of the
  network, but the tunnels are not in the network, and `tunnels.cut_meshes` cuts only skin, walls, fences and yards. New step `tunnel_passages`; the
  slices run it too (`ticino_all.yml`), so a zone need not be built again. **Why no check had seen it**: (1) the zone was built before drive_check read
  the AI roads of the group `tunnels`, so its log speaks of 76 km instead of 89: compare the km; (2) `SHIFTS` drops a fault that is gone a metre
  beside the line, and a wall 12 degrees askew is crossed one station further on there, so every station was "well" somewhere: each slanting wall of
  the map was lost. `beside_too` now keeps a wall that is still near by (SLANT). "wall 1 m" in a log is not small: it is a closed road.
- The slice jobs install only numpy, scipy, pillow, fast_simplification and shapely: the first try of `tunnel_passages` there failed on cv2 (through
  buildings_mesh), the next would have failed on pyproj (through config). Try a script for that job in a venv with only those before the push.
- **Cancelling a run of `ticino_all.yml` does not stop its base** (`if: always()`): the base went on with the slices of before. Use the API's
  `force-cancel`, and check the jobs.
- **A slice or a base made again for a version under test took the swapped zones of the NEXT version** (region_plan.zone_assets prefers the draft
  `ticino-zones-swap` when it is newer; seen in time, 2026-12-26). While `beamng/ticino/swap_off.txt` is there, it does not look at that draft.
- `level_shapes.mended` threw away the new faces of a mesh whose old faces all went (now it keeps them).
- **Göschenen ti_m3_9** (GitHub, run 51722938338): 76 km, void 0, steps, walls, low and narrow 1 m each. But the profile of the north fork of the
  Gotthard showed the floors 2.8 m apart: `on_the_lane` (v38) had moved the ends of the two bores 5 m aside, out of JOIN, and undone the fix of
  2026-12-24. `drive_check` follows each AI road by itself and does not see that. The ends now stay on the two-way tube (FORK_EASE).
- **Bellinzona ti_1_2** (test build, 349 km: void 43 m, step 27, low 86): every one a road that could not be driven. (1) Three plain roads under the
  railway, where the terrain model shows the embankment, went 5 m up onto the tracks: `network.sunk` makes such a stretch an underpass (a railway or
  road crosses it and the ground lies 3.5 m over it) and `tunnels.lines` builds it. (2) The new raised roundabout of Bellinzona Centro lay 1.4 m over
  the A2, a slab across both carriageways: first blamed on swissTLM3D and "corrected" by hand, wrongly (see "Bridges sank" below). Look at "low" on a motorway first.
- **"left out::" in a log is a fault too**: `lod` and `perf_collision` of ti_1_2 were skipped for the whole zone because the tunnels step had cut a
  traffic island down to no triangle. The job stays green and there is no failed step. Search for `Traceback`, `is not defined` AND `left out::`.
- **A hand-made step must not find its place by the name of an AI road.** colomba_tornanti took "strada_cantonale_i1_0"; ai_graph cuts the
  roads and in ti_0_0 and ti_0_m1 that name was a piece a few metres long: 27 posts in one point, tubes with no length, NaN vertices. The
  step ended well and the fault came out an hour later in cartelloni ("'x' must be finite"). Look for the first RuntimeWarning "invalid
  value encountered in divide" in the finishing log: it names the step. The line is a constant now (AXIS).
- **Ramps of two lanes and the access roads of the motorways had no lines** (seen in the renders of Lugano Nord, michi's ask): the network gives a
  ramp one lane, so nothing was painted between the two, and a "Zufahrt" (the trunk road out of the Vedeggio-Cassarate tunnel) has an AI road of
  4 m on 14 m of asphalt, so its edges lay outside EDGE_REACH. `link_lanes` takes the lanes from OSM, `LINK_REACH` looks further. The checks
  by numbers (drive_check, rails) do not see missing paint: render every junction of a motorway from the driver's seat.
- **An empty bytes object is not "no change"**: `level_shapes.mended` returns b"" for a .dae with no face left and one_ground wrote it as an
  empty road shape (ti_m3_5, a tile that was only a bank): props_off_road stopped. `drop_emptied` takes the file and its object out. The
  kept level of the failed job already has such a fault in it: redo it with `[from stages]`.
- The floor of a fork of two tubes had wedges 1 m long and 4 m wide open (faces dropped by their middle): `open_junction` keeps a face of the floor
  unless all of it lies on the other's. `drive_check` misses a hole this short; a test samples the fork.
- **The probe of a zone (2026-12-25)**: the cloud session cannot download the 7 GB of a zone's build. `beamng/ticino/zone_probe.txt`
  (first line the run, then the zones, one group a line) starts `zone_probe.yml`: the road network, what `network_surface.solve`
  reads of the terrain and the swissTLM3D roads of each zone go to the draft release `zone-probe`.
- **"Dosso di Taverne" (ti_1_1, 4809, 8977; a player's photo, 2026-12-25)**: the Cantonale goes under a road there in a 60 m box;
  up to v3.7 underpasses were left out and two tall walls with a bank of earth stood across the road. v3.8 builds it. render3d drew
  the holes of the terrain as ground, so every tube looked shut in our pictures: it leaves them open now. What `holes()` did not open
  (ground less than CLEAR over the floor) showed as patches of grass on the asphalt at the mouths: `tunnels.clear_floor`.
- **`ai_graph.ring_snap`, IndexError (ti_2_m3, 2026-12-25)**: a road between two roundabouts lost its nodes in the first ring and the
  index of the nodes was not made again for the second.
- **Bridges sank, slip roads fell off viaducts (2026-12-25, almost every zone; the Ceneri exit at 6808, 17733, Bellinzona Centro, Biasca,
  Chiasso, Mendrisio).** Two causes. (1) A road leaving a viaduct is no bridge in swissTLM3D though it runs on in the air for 5-80 m: it took the
  terrain model's height, the ground under the deck, and pulled the viaduct down with it. `network.hanging` makes such stretches bridges; a
  motorway needs no bridge beside it (the A2 at Maroggia stands 1-6 m over the slope for 750 m). (2) Bridges had no height data but their ends:
  now every deck is held to swissTLM3D (`network_surface.W_DECK_ZONE`, footbridges with stairs `W_STAIRS`). Road bridges off the TLM deck, p95:
  ti_1_2 3.52 -> 0.33 m, ti_1_m2 2.54 -> 0.38, ti_m1_2 2.10 -> 0.34.
  (3) A swissTLM3D height more than 30 m over the ground was thrown away: the A2 viaducts of the Leventina (ti_m1_7, 45 m high) fell into the
  valley in the middle (`network_surface.deck_known`). The swissTLM3D heights were right everywhere we looked: compare with them BEFORE
  correcting one by hand. `dati/quote_svincoli.json` + `network.lifted` matched no line and are gone. The fault was in v3.7 and before too.
- **Names like "Bu00fcu00e8e" on the Ticino map**: json.dump writes accents as \u00fc and the game's reader seems to drop the backslash (from the
  code, not tried in the game). `worldmap.py` and `region_base.py` write UTF-8 with ensure_ascii=False.
- **"Pieces are missing on the way down from the Ceneri" (players, 2026-12-25)**: measured on the collision cells of the published level: at the
  ends of the A2 viaducts (4616, 17017; 8334, 18001; 6655, 17627; 7781, 17783) up to 5.6 m of the 13-14 m carriageway had no floor and the guard rail stood
  across the outer lane: the decks were built round the line at the left edge. v3.8 has them whole. `drive_check` had passed: it follows the AI
  road, which ran on the wrong line too. Measure across the SURVEYED width as well. A published zone can have a second zip with half of its cells.
- **Geofabrik down (2026-12-25)**: the 87-zone run died in its first job after 8 min and nobody looked for 15. `zone_build.yml` falls back on the OSM
  extracts of the last run (artifact shared-osm, 2 days). Look at a run once its zones have started, not only when it is pushed.

## Cadenazzo by hand, the place of the new traffic lights (2026-12-25, step `cadenazzo`; renders and tests only, not seen in the game)

- **Compare with the photos from the driver's seat, both ways, before calling a place done.** The first round modelled the houses named in the
  plan; the photo sheet (photo | before | after) then showed that what makes the station junction recognizable was missing: the
  silo of 51 m, which the automatic build had made a block of flats, and the workshop with the round windows. Look at the skyline first.
- **Lights that are part of a house's shape cannot be lit by the game**: the heads stand in my shapes with dark lenses, and each lit lens is a
  small emissive shape of the mod (`art/shapes/semaforo/lente_*.dae`) that `ticino/lights.lua` hides and shows (`signalLamp`, tenth value
  of a head in lights.json). render3d draws shapes outside the level folder as grey posts: copy them into the bench level for a picture.
- **`traffic_lights` lost the approach from the west**: the new AI road had inherited `gatedRoad` from the old ring, and gated roads are not in its graph.
  A road made from old ones must not take their flags without a look.
- **A roundabout that became a junction**: cutting its islands left holes in the asphalt (`patches` fills them, but only small ones near the edge:
  its first version paved the verges too), the terrain under the old island stood out of the road, and its paint and AI ring had to go as well.
- **The old footbridge lay across the road** (OSM bridge without a height in the automatic build): the "wall" at u 311. Cut and built again.
- **An atlas that overflows gives wrong pictures, silently** (4096 px, west part): `files_of` raises an error now. A hip roof over a square has a ridge
  of length 0 and gave NaN corners.
- **`ruff check --fix` without `--select` on the whole tree changed 439 files that were not mine** and removed names that other modules import from
  `cadenazzo_kit` (F401). Undone with git the same minute. Lint with `tests/ruff_check.py`; `--fix` only on named files, then run the step again.
- **Renders show lawns brown**: the base texture of the grass layers is the soil under the blades, which render3d does not draw. Not a fault of the map.
- Two render jobs at once ran out of memory (15 GB, each loads the bench level twice): no more than three browsers together.
- **A road one-way against swissTLM3D (Cadenazzo, Via Camoghè, ti_1_2)**: OSM draws two carriageways, swissTLM3D one line, and `ai_roads.one_ways` took
  the nearer one: nobody could arrive at two of the three lights. `both_ways_apart` looks for the opposite carriageway. `osm_look.yml` prints
  the OSM ways round a point (the cloud session has neither Overpass nor artifacts).
- **`tunnels.lids`, 'MultiPolygon' has no 'exterior' (ti_m1_2)**: shapely.segmentize gives a polygon that touches itself back in parts.
- `drive_check` counts "void" on strada_cantonale_1 in ti_0_m1 (1.4 km): the route goes on north of the zone's area, where ti_0_0 has the road.
- **The hole at the exit of the Monte Ceneri (ti_1_2, 6812, 17739; 2026-12-25)**: between the end of the A2 viaduct and the deck of the slip road the
  survey has carriageway but no line of its polygon is near (the bridges' lines are taken out), so 50 m2 fell to the ground 10 m lower.
  `drive_check` drives the AI roads only and saw nothing: look at every fork beside a viaduct in a render. `Network.between_decks` gives those cells the
  height of the two roads. Tried and wrong: every cell near a deck (flat yards beside small bridges went up 0.8 m), the nearest second road only (the 3 m
  link "Verbindung" hid the ramp), a limit of 6 m over the ground (the place is 10 m high), a lower road from 1 m (the descending A2 itself is).
  The link's deck, as wide as the survey, was a level slab 0.5 m over the sloping lane: `LINK_HW`.
- **A shelf beside bent twin viaducts (Leventina, 2026-12-25)**: `bridges.median_geometry` filled the convex hull of the two edges, up to 15 m
  outside the outer deck. Now only what lies within half `TWIN_GAP` of both.
- `beamng/ticino/gap_probe.py` (zone_probe.txt, lines "gaps <zones>") lists per zone both faults from the stages a run kept: only those zones are rebuilt.
- To see a change of the road mesh without a 3 h build: the probe's `work_<zone>.tar.zst`, then `mesh_tile` + `bridges.build` of the chunks round the place
  into a hard-linked copy of the zone, and render3d (3 minutes).
- A zone whose railway is all in a tunnel had no track materials (ti_0_7): `railway.write_materials` from tunnels.py too.
- **A road buried over a railway gallery (Biaschina, ti_0_6, -1849, 47904, 2026-12-25)**: `tunnels.mound` raises the ground `COVER_MIN` over the shell and
  spared roads only beside the tube, never over it: where the cantonal road crosses 0-0.1 m over the vault, 15 m of it lay under up to 0.8 m of grass.
  `drive_check` counted it as `ground` 0.015 km: a small number can be a closed main road, look at every event of a 6 m road. Now the mound ends
  `ROAD_OVER` under the AI roads and the tracks that cross a tube, and `Tube.under_roads` lowers the vault of a railway tube a little (up to `LID_LOW`).
  The same in ti_1_m1 (Castagnola, 81 m of a street), ti_m1_6 (over the A2), ti_m2_2 (cantonal road of the Centovalli) and ti_2_m3: the underpasses of the
  station of Chiasso are "tunnels" of swissTLM3D, 5.7 m high under 3 m of ground, with a dam of grass over all the tracks. A road tunnel of up to
  `LOW_LENGTH` now fits under the ground, the roads and the tracks over it (`LOW_CROWN` at least, flat ceiling under `LOW_FLAT`).

- **`drive_check` never looked inside the tunnels (2026-12-25)**: their AI roads are in the group `tunnels`, not in `AIRoads`; it reads both now.
- **A portal missing in a render**: `render3d` left out shapes whose position is more than 560 m away, and a tunnel is one shape placed at its middle
  (Vedeggio-Cassarate, 2.7 km). Fixed; the level was whole.
- **Open (next update)**: footways under stations (Lugano 5923-6054, 1588 and 1695: "Unterfuehrung (mit Treppe)", 1m/2m Weg and 4 m wide) are not built
  at all.
- **Underpasses that stuck out into the road or track over them (2026-12-26, for the version after v3.8)**: where 4.6 m of height did not fit, the box
  was "built all the same", up to 1.2 m into what crosses it (38 places), and a street narrower than 4.6 m got none (4 places). Now a street's box
  (from BOX_WAY) becomes lower first (never under 2.5 m), then steeper and lower (2.2 m, 22 %). The log line "too high for the road over it" tells what is left.
- **Two underpasses side by side (2026-12-26)**: the cycle way beside the main road at Riazzino is a "4m Strasse" 6.3 m from it; its box, 1 m higher,
  stood with a corner in the right lane (ti_0_2, 929, 20418). tunnels.side_by_side makes the narrower one slimmer (3 m at least) and moves it out; three such pairs
  in all Ticino. drive_check did not see it: it follows the middle of the lane.
- **Paving that climbed the rock (2026-12-26)**: on mountain roads the survey's road polygon reaches the foot of the cliff or lies a metre into it. Cells off the
  carriageway take the smoothed ground (FILL_OFF, SUNK), there the rock: towers of asphalt up to 12 m at the edge (ti_1_6, 10451, 48280), 30 m spikes at the foot of a
  dam (10863, 48275). network_mesh.off_the_cliff: paved cells on ground steeper than CLIFF keep to the nearest paving on flat ground, and rock does not bleed into
  the smoothed ground in front. Tried on all of ti_1_6 with the zone's work files (zone_probe): steep cells halved, lanes changed by 0.37 m at most.
  Not enough: the first zone built with it still had spikes 7 m high there. The cells were right, `not_sunk` lifted the mesh to the ground again: the cells on rock now count as `S.lane`.
  Lesson: check the triangles (tile.py on the work files prints the surface along the lines), not only the raster.
  Render trap: green blades beside a mountain road were the hill seen from INSIDE (the camera stood under the ground): read the .ter height at the camera first.
- **Guard rails lying in the bank (2026-12-26)**: 750 m of the motorway at Maroggia (ti_1_m2, 8949, -9454), rails placed at the edge of the asphalt where the slope
  starts right there: only the back of the beam showed. rails_fix opens the rail where the ground stands more than BURIED over the edge. To count them: height of the
  .ter at each rail piece of forest/italy_guardrails_basic (254 of 9,871 in that zone).
- **A ledge in front of a portal (2026-12-26)**: the paving of the survey runs on under the hill at a portal and is lifted to the ground over it (network_mesh, SUNK);
  Tube.join took that for the road and the tunnel of Mergoscia started 1.2 m too high, with a step (ti_0_3, -3067, 23918). tunnels.no_ledge leaves such heights out.
- A bar of concrete 0.5 m high beside the lane in front of an underpass (ti_1_1, 8228, 8667): the apron in front of the portal was a flat
  plate as wide as the headwall on a yard that falls to one side. Its outer corners now lie down on the ground (`tunnels.apron_corners`).
- A wedge of asphalt 5 m high in the lane under a bridge (Chiasso, ti_2_m3, 12880, -16763 and 12152, -16657): the strip of a motorway lane is wider than the
  reach of its line (`heights` gives nan 7.3 m out); `strip_height` then took the nearest station of any line, the bridge's. In the zones: the nearest one of its own line.
- Sheets of river water across a road tunnel (ti_1_3, 11575, 21943): the water of a stream follows the ground down into the cut of the underpass. `tunnels.cut_meshes`
  now cuts the shapes of the group Water too.
- A white hole between the hillside and the road over a shallow tube (Biaschina, ti_0_6, -1849, 47904, first game test of v38): `holes()` opens every
  square that meets the shell, `cap()` closed only what lay beside the tube, so the hillside ended up to 1.5 m over the shell with nothing under its
  edge. In a zone the cap now also covers the tube where the ground is higher than the shell, and comes down onto it. A test that looks from
  straight above (highest up face on a grid) finds no hole there: look from the driver's eye. Caps no longer reach into ANY tube beside (`beside`).
- **Walls of an upper road standing in the lane under it (2026-12-26, drive_check on the 87 zones)**: three causes. The side wall of a piece of paving that
  belongs to the bridge (between two decks) went down to the ground through the lower lane (Chiasso, ti_2_m3, 13073, -16761): over a lane it now ends HANG m
  under the piece, with an underside (`Network.over_a_lane`, `road_mesh.underside`). A sliver 1 cm wide had one corner on the lane and one on the deck, 6 m
  higher (Castione, ti_2_3, 13067, 25790): `no_tongues`. A slip road beside the end of a bridge was "under the ground" by more than LANE_CUT, because the terrain
  model there is the abutment, and was lifted onto it, 5 m (A13 at Roveredo, 12486, 25395): `under_a_bridge`.
- Trying the paving of one place takes a minute, not a build: the work files of a zone (`zone_probe.txt`) and mesh_tile on the one or two tiles round the point.
- **Portals on other roads (2026-12-26, drive_check)**: the tube of Mappo-Morettina started on the nearer one of the two one-way lines of its road, 2.7 m off
  the middle, and a jamb stood in the other lane (`Outside`: a two-way tube starts between them). swissTLM3D ends the short tunnel of a house on the axis of the
  street: 8 m of concrete across the street (ti_m1_2, -5494, 20733); `Tube.trim` moves the portal back into the hill, up to TRIM m. The class "Verbindung"
  only joins the lines of one road and crosses it: never count it as a road that passes. A headwall under a bridge stood 1.7 m out of its carriageway (Chiasso, 12870, -16766): `low_heads`.
- **Side roads that open into a gallery (Schoellenen, ti_m3_9, 2026-12-26)**: the carriageway of the Steglauitunnel was missing for 3 m over the mouth of a branch whose floor lies
  0.2 m lower (`open_junction` took it for something standing in the branch); it stays now. A side road that ends inside a gallery without sharing a node with its line was a tunnel
  of its own, with a headwall in the gallery and its cut through the floor: `tunnels.branches` joins it.
- **What stands across a lane in the finished level (`lane_clear.py`, 2026-12-26)**: garden walls of the survey over an entrance, houses dressed again after `buildings_mesh.passages`
  had opened them, tubs of the shops: some 80 places in 87 zones, each with a reason of its own. The step runs the drive check and cuts a gate where it finds a wall across a lane or
  something low over it; only buildings, walls, fences and loose props, never roads, tunnels, stations or hand-made places. ti_1_0: 41 shapes changed, 3 min 40 s.
- A lane 2.4 m under its line for 15 m (Co' d'Denta, ti_0_1 3971, 8570) had correct heights in the raster: `no_slivers`
  gave the whole carriageway (70 m2) to the facet beside it. Cause: GEOS loses a whole piece of a MultiPolygon in a
  NEGATIVE buffer with `join_style="mitre"`, so the piece looked like a tongue narrower than 0.45 m. Erode with round joins (the
  exact result), use mitre only to grow. When a mesh is wrong and the raster is right, print the parts after each cut.
- Trying `tunnels_step` on a `cp -al` copy writes into the original: `items.level.json`, `main.materials.json` and the pictures are written in place.
  Copy those files first. The released .cdae shapes have their origin moved: never put a new .dae at the old shape's position.
- **Where two tubes meet (`tunnels.crotch`, 2026-12-26)**: at the north fork of the Gotthard and at the service access of the Vedeggio-Cassarate one saw
  green triangles, white splinters and teeth on the road. The tubes are cut out of each other in pieces of 0.25 m: gaps between the pieces showed the sky and the
  ground, the feet of the walls (they go under the floor) kept their tips, whole walkway faces were missing between the two carriageways, painted lines were cut into
  dashes. Now there is a skin behind the edge of the two vaults, a floor under everything, a wall across the wider side of the branch, and lines and walkways end at the
  other's carriageway. To see it without a build: rebuild only the two tubes in a finished zone and look from inside, 5-40 m from the fork.
- A headwall over whose portal a street passes ends 5 cm under it, without cornice, when the street lies on the slab of the box (Val Colla, ti_1_1, 8220, 8653: a bar
  of concrete across the lane; `low_heads` stopped at the top of the shell and the cornice stood 0.3 m over that).
- A bridge that ends at a tunnel's mouth is a dead end of the network (the tunnel is no line of it): `bridges.ends_to_ground` raised it to the ground
  there, the hill over the portal (Mergoscia, ti_0_3, -3067, 23918: 2.4 m in front of the tube, deck sides across the old road). It now goes to
  the tunnel's height (`tunnel_mouths`), and the headwall's wing ends at a road that passes beside the portal (`tunnels.heads_beside_roads`).
- A street that the survey draws as a pavement was levelled with the main road beside it by `pavements` (Riazzino, ti_0_2, 928, 20408: the cycle road over the
  underpass went down 2 m, its AI road hung in the air for 80 m, the tube of the small underpass was built at the height of the big one). `own_street`: 12 m
  and more of a street at its own height on a pavement keep it. The network's paving was right: compare the level with `mesh_tile` first, then look which step moved it.
- **A 2 m box across the Cantonale (Contone, ti_1_2 4088, 17714).** An underpass box was built although the street it "passes under" runs
  at the height of its floor. `tunnels.street_through` measures the lowest street over the floor: under BOX_ABOVE (2 m) no box is built.
- **The A2 5 m too low at Capolago, a step at the roundabout of Balerna (ti_1_m2 8770, -9935; 11311, -16186).** network_surface rejects the
  terrain model beside a bridge (it falls to the valley), and then nothing held the road: only the smoothness. Now, at the end, the
  rejected stations go to their swissTLM3D height (W_LOST 0.5, `lost_ground`). Not in every pass: a line pulled off its ground too early
  rejects more of it. A weight of 0.01 moved nothing. The same fault: 11767, 22762 (Bellinzona, 3 m) and 4171, 10024 (Taverne, 5 m).
- **The first version of it broke the A2 junction of Faido (ti_0_5 803, 44298: 56 m without a floor).** The junction is newer than the
  terrain model, the two differ by 5-9 m on the ground that was kept too. Lines pulled that far counted as run away and went to swissTLM3D
  whole, 5 m under the ground. Now: after `runaway`, only upwards (beside a bridge the terrain model falls, it does not rise), and not
  where the ground kept within 40 m (LOST_NEXT) of the gap differs by more than LOST_AGREE, 1 m in the median (Balerna and Capolago 0.0,
  Faido 2.1 to 5.5). The first limit, 6 m on the same line, left steps of 0.9 m across the arms of the roundabout (679, 44298).
  Check a change of the heights on ti_0_5, ti_1_m2, ti_1_3 and ti_0_1.
- **A bridge shorter than half the road it joins lies on that road** (`stubs`, W_STUB): its two ends share one height. At Balerna the road
  surface of the roundabout stood 0.55 m over the decks, across six lanes. A link (Verbindung) on a deck too: the lane onto the A2 at Bellinzona
  Nord (ti_1_3 10227, 22369) began 0.3 m under the edge of its roundabout. W_STUB 1 only halved the step, 30 closes it.
- **A road on a deck that ends at the side of a wider one climbed on to its line (`arms`)**: the Cantonale met the edge of the ring of Bellinzona Nord 0.3 m
  too low, both lanes (ti_1_3 10218, 22402). Its stations under the ring's width share the height of its end now (W_STUB).
- **The headwall of a railway gallery stood 1 m into the Furka road (ti_m2_9 -16338, 73830)**: `heads_beside_roads` looked at road tubes only.
  Then only at roads at the height of the floor: on the hairpin of the pass (ti_m5_8 -40448, 62297) the road runs 4.5 m over it, and the wall stood 3 m out of it.
- **Left as they are**: a steep path that pulls the corner of a 3 m road up 0.5 m (ti_m2_2 -11308, 16532); `network_mesh` gives both one height there.
- **drive_check outside the core of a zone**: the neighbour serves that ground, so look at the same place in the NEIGHBOUR's own check before calling it
  harmless. The hole at Ascona was put aside as outside ti_m1_1; it was in the core of ti_m1_2 and real:
- **The lake road fell 6 m at Ascona (ti_m1_2 -6590, 14558).** The step `pavements` lowered the pavement between it and the street under it, and with it the
  corners of the asphalt that the pavement shares. The other way round north of Lugano (ti_1_0 7155, 5070): corners of the lower road 6 m up at the
  pavement of the upper one, two spikes of asphalt in the lane. A pavement that moves more than KEEP leaves those corners now (`PavementLift.at`, zones only).
- **A triangle missing in the road beside a gallery (Furka, ti_m2_9 -16338, 73830; the link over Mappo-Morettina, ti_m1_2 -6858, 18991, was NOT cured by it: a notch of 2 m
  in its shoulder is left)**: `cut_meshes` took
  a road's face out as soon as one corner lay in the tube's SHELL. For road shapes only the room between the walls counts now (`in_volume(clear=True)`).
- **A plinth 0.5 m high across the passage under a house (Chiasso, ti_2_m3 12002, -16917)**: the gate of `lane_clear` began 0.3 m over the road (kerbs). In
  houses it begins at the road (SILL). The top of the plinth was a face without a surface, too small for LEAST: such faces go.
- A zip that is still being uploaded can be listed and give an empty folder: the check says FAILED, repeat it after some minutes.
- **Left**: the A2's paving reaches 0.4 m from the line of the lane under it at Chiasso (12870, -16765: 0.6 m high for 7 m, the lane's other half is free):
  the survey's border runs along that line. The outer 1-2 m of a hairpin (ti_m3_8 -23895, 60818) hang down to the lane 7 m under it: a survey strip
  between the two is filled from both and pulls the road's edge along; the middle of the road is right.
- **The ballast of a railway hung into the motorway tunnel under it (Piottino, ti_m1_7 -10311, 55113)**: `cut_meshes` cleared it only from underpass boxes,
  now from every road tube. The side of an embankment over half the road beside its bridge (Dazio, -4895, 52954): `lane_clear` cuts railway shapes too.
- **Two copies of my check script ran at once and deleted each other's folders**: 11 zones came out with "0 faults" that nobody had read, among them the
  Piottino. One instance only (`flock`), a folder of its own, and FAILED where the log has no `drive_check: {` line.
- **"All zones built" was said while ti_1_0 still ran**: a zip that is missing gives drive_check nothing to read and the comparison then prints "v39 0".
  Count the zips in the draft against the 87 names before the check, and look for a Traceback in every log.
- Tried and dropped: one height for two parallel carriageways whose widths overlap (a slip road beside the A13 at San Bernardino, ti_3_8, 24771, 60537 and
  24642, 60433: steps of 0.6 to 1 m). The heights are right, swissTLM3D has them too (a street 1.8 m over the motorway was pulled down to it at 25080, 60504); it
  is the class width that is too wide where a wall or a verge parts the two. A fix has to narrow the widths there.
- **Ground under a tunnel floor**: lying 10 cm under it is not enough. The grass of a lawn layer grows through the asphalt (San Bernardino north), and the game draws the
  ground coarser from afar, so it came up as a green band just inside the mouths. Squares all under the floor are holes now, the ones at its edge have the Asphalt layer.
- **Passages under a station (passaggi.py, Lugano, 2026-12-26)**: the measures are in OpenStreetMap, not in swissTLM3D: footways and steps with `level`,
  `step_count`, ramps with `incline`; swissTLM3D gives good heights only where a passage comes out (its 326.7 for the southern floor would need 50 steps, there are 28).
  The wells painted on the platforms stood in the wrong places. `tunnels.Terrain` has to be read again after `stazioni_sotto.clear` (it writes the .ter), and
  `clear` keeps every flight of steps that climbs over a deck (`landings`): the heap of paving of the survey in the northern exit went only with
  a Deck that has `hi`. A deck with `ceil` cuts a wall only between floor and ceiling. To try it: copy (`cp -al`) of the released zone, 70 s.
- **A wall across the lake road (Morcote, ti_1_m1, 5508, -7000, 2026-12-26)**: `Tube.under` measured the height of an underpass by the ground over it. Where
  the road above stands on a bridge the ground lies on the floor of the way below: the box took its full 4.6 m and stood 1.6 m out of the
  road. The roads over it count too now (`roads_over`). drive_check had said `void`, 8.5 m, in v3.7 already: a `void` of a main road is always to be looked at.
- **Sky through the vault beside a service access (Vedeggio-Cassarate, 7463, 4493)**: `open_junction` dropped whole faces by their middle, and the ground
  closed round the branch stood across the main tube. `carve` cuts them in 0.25 m pieces; the branch ends on the wall of the tube (margin 0) and the
  opening in that wall is 0.2 m smaller than the branch, or a slit of sky stays all round it.
- **Trying `tunnels` on a released zone**: it reads Collada and a released level has .cdae. A small script that reads the .cdae through `cdae.py`, keeps only
  the lines near one place and stores what the step would cut for the render does it in 45 s instead of a 3 h build.

About 25 houses from Piazza Luini to Villa Ciani: `lugano_vela.py` (Piazza Luini, Riva Vela), `lugano_manzoni.py` (Piazza Rezzonico, Piazza
Manzoni, the Casino, Villa Ciani), `lugano_riva.py` (shared helpers and the step). 113,000 triangles, zone ti_1_0 only.

- **Do not take the centre of a tower or a dome from the orthophoto**: its roof is shifted by the height (3 m at the hotel of Piazza Luini) and the
  survey's own turret showed beside the new one. Take the centre from the wall pieces of the survey shell.
- **A house with several fronts needs one polyline through its true corners** (`lugano_riva.wrap`): fronts laid only on the longest wall pieces
  left the old yellow walls showing at the corner of the stone house.
- **`balconies=True` only where the survey shell has balconies**: elsewhere it cuts the soffit of the eave, and the fascia hangs in the air as a bar.
- **Railings come out solid black in a render of a single step**: `opacity_maps` has not run yet. Run it on the bench copy before the picture.
- **Text wider than its atlas cell was cut off** ("CASINONE LUGANO"): `lugano_riva.text` shrinks the font. An atlas that is full raises an error.
- **OSM trees stood inside the new fronts** (18): `clear_trees` drops the forest items on and just before them. The automatic house had hidden them.
- **The sign of the Casino was hidden by the canopy the level already had**: look at what stays of the old house before placing a sign.
- The kit's shop window looked like library shelves from the road: `boutique` draws a lit shop with goods and dummies.
- Yellow plaster in the shade looks greenish in render3d: choose warmer yellows and compare with the photo in sunlight.
- The new houses need their polygons in `dati/luoghi_ticino.json` (kind `lugano`), or `case_auto` dresses the walls behind them a second time;
  `tests/test_lugano.py` checks each front against them.
- **An old wall can stand further out than `PUSH_MAX` (0.9 m)**: the lift shaft of the Casino is 1.2 m before the glass boxes, so its yellow wall stayed
  between the new columns and was only seen in a last look from close by. Lay the front on the shaft itself. Look at every house from the
  front with the trees hidden (`trees=False`), not only from the six views of the driver's seat, where a tree covers half of it.

## The two high schools of Lugano by hand (2026-12-25, step `licei_lugano`; renders and tests only, not seen in the game)

Liceo 1 with the cantonal library and the science building (liceo_uno.py), Liceo 2 at Savosa (liceo_due.py), 44,000 triangles; licei_kit.py draws
whole flat-roofed buildings volume by volume. Zone ti_1_0, only buildings.

- Positions typed from memory were 250 m and 780 m off and the first photo search looked at the wrong streets. Take the
  building from the federal register (GWR) or the survey first, then search photos round it.
- The outline of a building taken out must come from the survey's ROOFS and walls, not from an orthophoto reading: the library
  was 1.2 m deeper than drawn and its old coping hung in the air; the notch of the Savosa pavilion, the end of the gym's glass
  ridge and a wall behind the science building stayed in their old colours. Render every side after a swap and look for the old colour.
- With new fronts on a kept shell (KEEP_WALLS) every little step of the wall line needs its own front, up to the full height
  of the higher part: a side of 0.7 m left at the height of the wing showed as a white slit over its roof.
- The panoramas of Mapillary with compass 0 are not turned to the north: the `_b000` cut shows another direction than its name says. Try all four.
- Tests run with MAGLIASO_ZONE set fail in test_nothing_outside_lugano and test_malcantone_has_no_places: unset it for pytest.
- Not modelled: the gym and canteen of the Liceo 1 (only its roof is on a free picture), the prefabs beside it.
## The arena, the campus and the funicular of Lugano (2026-12-25, `lugano_tre`)

- **Look for the news of a place before the model**: the survey still has the old stadium of Cornaredo and only the raw volume of the new arena. Asked of the
  web, the old one came down from July 2026 and the new one opened. The survey's ring had become plastered houses with shutters round a yard.
- **Coordinates guessed for the photo run were wrong** (the lower station of the funicular 130 m off): 648 pictures of the wrong street. Take the place from the
  OpenStreetMap data of a first small run, then ask for the photos.
- The dressing of case_auto stands up to 1.5 m before a wall: the outline of a building made anew needs 1.4-1.8 m round it, or shutters and
  window frames stay in the air. `FACADES` that keep the walls take 2.2 m already.
- A camera of render3d set at "ground + 1.7 m" is UNDER a floor laid above the ground (the pitch, 0-2 m over the terrain): it shows the asphalt below.
- `Frame(a, b)`: v is on the left of a -> b. The rows of solar panels of the hall went over the pitch because they were laid at negative v (outside).
- One shape for the whole funicular would be 1.3 km long and never culled: three groups (`lugano_funi_basso`, `_medio`, `_alto`), each with its own atlas.
- An atlas overflows sooner when tall and flat pictures come mixed: `lugano_tre.packed` puts them in by height (2,310 rows became fewer than 2,048).
- `from comp import *` in a scratch script brought the pipeline's `osm` module in place of my own `osm.py`: never name a scratch file like a pipeline module.
- The track of the funicular was in the level already (railway.py): look with `level_shapes` before modelling something that "is missing".
- The first trial of the swap left 162 collision triangles of the old stands in the arena (invisible walls on the pitch): `swap_buildings.py` did
  not touch the `_col.cdae` shapes before commit 8108cde2. After a swap count the `_col` triangles inside the new outlines: it must be 0.
- Street props (drums, bins) are in `main/**/items.level.json`, not in the forest, while the level is built: `clear_trees` takes them there too.
- `level_check.py` started before the swap had ended listed 200 shapes "not compiled": they are the swap's stand-ins. Wait for the line `swap: `.
- The tests run with the variables of a zone in the shell (MAGLIASO_ZONE...) fail 8 of 500: run them in a clean shell.

## Melide by hand, the Swissminiatur (2026-12-25, step `melide`; renders and tests only, not seen in the game)

- What it is: `melide_parco.py` (ground, ponds, creeks, mountains, about 130 models, trains, plants), `melide_mini.py` (the kit of the miniatures),
  `melide_case.py` (18 buildings), `melide_dati.py` (writes `dati/melide.json` and `melide.npz` from OSM and the survey), `melide.py` (the step). Two shapes
  carry the park, about 180,000 triangles, 104,000 of them with collision; cost when it streams in: not measured in the game.
- **The park's ground is a mesh, the terrain under it is lowered by 0.4 m and gets a layer without ground cover.** With 1.5 m terrain squares neither
  the paths nor the creeks can be terrain, and the level's grass would be taller than the models.
- **A level slab on a rolling lawn shows the lawn through it** (port, airport, station): `under_slabs` presses the lawn 7 cm under every slab, so the
  models are built before the ground. Bushes on the banks are kept off the paths and the water.
- **Everything whose outline touches the fence is cut by `run_step`**: the old entrance houses and the sheds on the fence went with it and had to be
  modelled too. A canopy modelled together with a hall but left out of its outline stayed twice (the old one round the new one): each roof its own building.
- The height model cuts the tops of the miniature mountains flat (0.5 m squares): `PEAKS` adds the summits by hand.
- OSM outlines are dense: edging them stone by stone gave 71,000 triangles. Simplify the line first, then cut it in steps.
- A cell with alpha in an opaque atlas is drawn black: nets are bars, or use the cut-out material.
- `osm.json` of the data workflow is a dict with `elements`; iterating the dict gives strings. First photo search 250 m off, in the lake: check the
  centres on the map before starting the photo workflow. A download started in the background after `mkdir && cd` landed in the repository.
- After changing an outline in `melide_case.py` or the fence, write `melide.footprints()` into `dati/luoghi_ticino.json` again (a test compares them).
- Not modelled: the causeway's roads and bridges (rebuilt by the roads round of v38), the slatted fence beside the maintenance centre, the trains do not move.
## The Ospedale Civico of Lugano (2026-12-26, `ospedale_civico`)

- **The place guessed from memory was 500 m off**: found as the tallest building of the level (`level_shapes`), checked on the orthophoto afterwards.
- `civico_kit.py` builds a complex out of blocks (frame polygon, roof height, a function that draws one side): it finds by itself which walls show and
  from what height. Two blocks that end in the SAME plane both drew the wall there (slot windows of the podium over the bands of the tower): now
  only the higher one does.
- An open ground floor needs a cross wall where it meets the neighbour, otherwise the sky shows through its end.
- A lettering beside a picture with a coloured ground bleeds in the atlas (red dashes round the letters from far away): leave empty rows round it.
- The helicopter pad was laid at the height of the lawn: the stone wall along the road (0.5 m higher) came up through it.
- Cameras of `perf_view.py`: the hill beside the hospital rises 10 m in 20 m, seven street views were under the ground (green ceiling, sky below). Ask
  `Terrain.at` for the ground at the eye first.
- **Photo workflow**: one large Mapillary box came back empty (ask square by square); Wikimedia answers 429 without pauses; the script hit its
  own time limit BEFORE writing the index of the pictures, so the credits were lost: write the index after every search. Author and licence of
  known files need only one request with `pageids` (job `credits` of `foto_civico.yml`).
- `tre.area_of` takes one polygon: an outline of two pieces (a shed apart) stopped the step after the shapes were written.

## Only the changed buildings, without building the zone again (2026-12-25, michi's ask; `swap_buildings.py`)

A few hand-made houses used to cost a whole zone: Lugano (ti_1_0) 5 h 20 min from start to zip, 3.8 h of them finishing steps. Now the hand-made step
runs on the FINISHED level: Lugano 44 s, Cadenazzo 62 s, the released Malcantone 37 s, plus downloading, checking and packing.

- **Use it**: write the zone (or `malcantone`), the steps and the groups to make again into `beamng/swap/list.txt`, change `beamng/swap/stamp.txt`, commit
  with `[swap]` in the message and push, from any branch. Result: `<zone>.zip` on the draft `ticino-zones-swap`, the Malcantone on `malcantone-swap`.
  The source is always the last full build, so the list names EVERY step that build lacks. `ticino_all.yml` (slices, base) takes the swapped zone while
  it is newer than the full build: put the zone alone into `all_list.txt`. On a level folder: `python swap_buildings.py ROOT --steps x [--redo group]`.
- **A new hand-made step needs**: its entry in `build_level.FINISH` and its box in `zone_steps.PLACES`. The step itself needs nothing special as long as it
  only takes triangles out of the old shapes (or moves vertices) and writes its own group. Writing an old shape anew stops the swap with an error.
- **Still a full build**: changed ground, roads, junctions, AI graph, working lights; a step that builds with the walls of the old houses
  (`pura_cantonale`); a building smaller than its last version (the gap of the old one stays); changes of the pipeline for all houses.
- **Proof**: the two groups of Lugano taken out and made again on the finished zone, against the full build: 68 written files identical, 9 differ in the order of
  bytes or in 4 triangles / 10 vertices; the same view of `perf_view.py compare` 0.0 % changed. `level_check` finds no fault on any of the three levels.

Errors on the way:
- The first Cadenazzo run hung for 9 minutes: a hand-made step reads every shape of a group as Collada and met a `.cdae` (UnicodeDecodeError), and the
  pool of tilepool kept Python from ending. Compiled shapes without a stand-in are hidden from the item lists while the step runs; `main` ends with `os._exit`.
- `perf_far` joins the walls and roofs of the far levels into `mp_far_blur`. A step that keeps `bld_roof*` took the roofs out of the far view with the walls
  (Pura: 1,150 m2). The stand-in calls the faces of that material that look up `bld_roof_far`.
- `--redo pura_cantonale` gave back 2,011 of 11,382 m2 without a word: the step puts the old houses' walls into its own shape, and they are gone. Under 70 %
  (`REDO_AREA`) it is an error now.
- `--redo caslano_giro2`: another group (distributori_magliaso) shows its atlas, already cropped by perf_textures; a new uncropped one under the same name
  would have broken it. Pictures others show stay as `<name>_old`. Its two petrol stations stood in the lists twice: `one_each`.
- Merging another thread's branch into mine and pushing started ITS workflows on my branch (zone build and probe: their stamp files were new there). Cancelled
  after 9 minutes, nothing uploaded by the build. Before such a push look at `git diff --name-only origin/<mine>.. -- '*stamp*'`, or commit with
  `[skip ci]`. For the same reason `swap_buildings.yml` starts only with `[swap]` in the message.
- A merge of a zone branch brings its `zone_retry_stamp.txt` along: pushed together with a commit without `[skip ci]` it started a whole zone
  build into the draft of the final zones (2026-12-25, cancelled after 20 s). Push the merge alone with `[skip ci]`, then the next commit.
- A base stopped with `HTTP Error 404` while it read a zone's zip: a zone build was replacing that zip in the same minutes (2026-12-25). Repeat the
  base; the final one starts only when no zone is still being uploaded.

## Banks without their pictures in the joined level (2026-12-26, first game test of v38)

- The game's log had 640 lines "Missing Terrain texture": `t_bank_fall0..7_b/_nm.png` and `t_grey_h.png`. `region.window_materials` wrote only the
  BASE pictures of the terrain materials (`w/`), and `copy_shared` leaves `art/terrains/` out; the bank layers of v3.6 are the first with DETAIL
  pictures of the level's own. Now every `...Tex` that points into the level is copied (tests/test_window_materials.py). The version of 24.12 has the
  fault too: it is a likely cause of the "Failed to create resource TERRAINMATERIALCACHE" lines (not proved). My check of the shapes' materials did not look at the
  terrain materials: read the files that `art/terrains/main.materials.json` names as well.
- A picture of 4 x 4 pixels (`t_semaforo_white`) is refused by the game: 16 x 16 at least.
- A car moved by a script stands on its brakes (`postCrashBrake` of the etk800): switch that controller off before the drive.
- The account's usage limit stopped the night's work at 02:30 and nobody took it up again for four hours: start the long downloads and the
  test in the game early, not after the last build.
- **The old houses stayed as invisible walls (found 2026-12-25 with Trevano)**: a collision shape (`x_col.cdae`, perf_collision.py) has only a collision
  detail, `level_meshes` put its mesh into the second list, and the steps read only the first geometry of a stand-in. So the drawn walls went and the ones
  a car hits stayed: 990 upright triangles inside the new outlines at Trevano. `level_check` showed it, unseen: the same `collision_triangles` before and after.
  Now the collision mesh comes first when a shape draws nothing. A zone swapped with the tool of before (commit 335e3e9f) has the fault: swap it again.

## Trevano by hand, the professional school and its campus (2026-12-25, step `trevano`; renders and tests only, not seen in the game)

`trevano.py` with trevano_cpt, trevano_centro, trevano_scuola and the shared pieces of trevano_kit; zone ti_1_0, about 24,000 triangles. It changes no
ground, road or AI road, so `swap_buildings.py` puts it on a finished zone (36 s): line `ti_1_0 steps=trevano` in `beamng/swap/list.txt`.

- There is no free street photo on Via Trevano (Mapillary, Panoramax and KartaView have none): Wikimedia Commons, press pictures and a plan of the
  Canton of Ticino were looked at. `www4.ti.ch` answers 403 to the container: `foto_trevano.yml` fetched the pages on GitHub.
- Pictures taken out of a PDF with `pdfimages` came out as inverted CMYK: render the page with `pdftoppm`.
- An atlas over 2,048 px raises in `cadenazzo_kit.files_of`: the tall picture of the stairs was made smaller.
- `json.dump` on `luoghi_ticino.json` rewrote 8,000 lines: put a new place in as text, one line.
- The outline of the survey (roofs) is smaller than the walls of the generic houses: with a cut of 0.9 m whole facades with shutters stayed standing 1 m in
  front of the new concrete, seen only from the side nobody had rendered. `edificio(cut=...)` is 1.8 m now, 4 m where a canopy or balcony stood. Look for
  what is left with a scan of all shapes for triangles within 1.5 m of the outlines, not only with renders.
- Two bodies were missing in the outlines from OpenStreetMap (the low kitchen yard below the wings, the canopy of the pavilion): lay the old roofs over
  the new outlines on a plan before calling the footprints complete.
- Windows of the lower storeys lay under the grass on the uphill side: `campate(z=...)` leaves out a bay with half a metre of ground over its sill.

## The centre of Bellinzona by hand (2026-12-25, step `bellinzona_centro`, zone ti_1_3)

Collegiata, Piazza Collegiata, Piazza Nosetto with Palazzo Civico, Castelgrande's plaster and tower openings: four parts, a group each.
Tried on the finished zone v38 with `swap_buildings.py` (62 s); checked with renders, `level_check` and rays, not in the game.

- **Collision shapes come back as drawn ones**: since `swap_buildings` shows the steps the `x_col` shapes too, a step that takes triangles and writes
  them AGAIN (`bellinzona_kit.take`, `take_ground`) got every wall and paving stone twice (paving 5,502 triangles instead of 3,707). Cut `_col.dae`,
  never collect from it. Without that version of swap_buildings 10 of 720 rays at bumper height met an invisible old wall; with it none.
- To find invisible walls without the game: cast level rays 1.2 m over the ground from a few points, once at the collidable triangles, once at the
  drawn ones; a nearer collidable hit is one. Test `endswith("_col.cdae")`: the text "_col" is also in "bellinzona_collegiata".
- **Roofs written again on a finished level are white**: the stand-ins carry no uvs or colours. Take walls and openings only, leave roofs in their shape.
- **The ground came through the lower church steps**: the terrain rises towards the old door. The flight was moved out and its fan made wider;
  compare every step's top with the terrain below it.
- `buffer(-r)` with a radius larger than half a thin step gives an empty polygon: the step was gone without an error.
- `push_back = None` still counts for `hasattr`: a piece with no facade to push must not have the attribute.
- **A facade line taken 0.4 m too far in** left the old party wall standing in front of two new houses: measure the line on the shell, not on the ortho.
- Porphyry first covered Piazza Nosetto too: the photos show grey setts there. Look at the ground of each square, not only at the walls.
- A facade cut as deep as the whole wing took the curtain walls of Castelgrande: keep the outline narrow (0.9 m) and the props' outline apart.
- Tower squares from the hull of all triangles include eaves and merlons, and the window frames stood off the wall: check them in a render from two sides.
- Render cameras inside houses gave empty pictures: check the eye against the building outlines first.

## Locarno centre by hand (step `locarno_centro`, 2026-12-26)

Castello Visconteo and the four sides of Piazza Grande with its paving, zone ti_m1_2. Group shapes `locarno_castello`, `locarno_ovest`,
`locarno_nord`, `locarno_sud`; photo credits in docs/locarno_foto.md.

- **Paving pieces that vanished**: `shapely.constrained_delaunay_triangles` gives CLOCKWISE triangles. Written as they come they face
  down and the road shows a hole (here the whole strip along the granite slabs). Turning only the normal is not enough, the order of
  the corners counts. `bellinzona_kit.take_ground` had the same mistake for the triangles cut at the edge of the square: fixed there
  too, so the porphyry of Bellinzona needs its step run again on a fresh zone.
- **Open arcades** (`locarno_case.portico`): `facciate.building` leaves the survey's wall behind the new front, so an open arch shows
  a wall 10 cm behind it. `house()` takes the old wall out instead. The survey's walls stand 0.1 to 1.3 m behind the edge of the roof:
  move the front back (`back`, `inset`) and look how far with a plan of the walls first.
- **A height limit on `takes` works on the middle of a triangle**: a gable wall is often one triangle from the ground to the ridge, its
  middle lies far below the eaves. "Only what is above 210 m" left it in its old colour over the new house.
- **The survey makes a tower of a terrace** (the little shop before the corner house at Largo Zorzi: 16 m of wall over a one-storey
  shop). Compare with a photo and take it out (`Bottega`).
- The castle's place guessed from the map was wrong by 60 m; OpenStreetMap's outline gave it. The broken curtain wall had been closed by
  a flat roof of the survey, taken out in `Castello.takes`.
- u = 0 of a front is at its first corner, the viewer's RIGHT: a slope written from the left came out mirrored.
- `zone_steps.PLACES` must hold the whole outline of every piece: the palace reached 10 m past the first box, found by
  tests/test_locarno.py.
- Throwaway scripts named like a pipeline module (`walls.py`, `osm.py`) in the same folder as the running script hide the module.
- Wikimedia Commons answers 429 to fast downloads: the photo workflow needs about 20 minutes for 180 pictures.
- **Glass is only drawn**: with the survey's wall taken out, a shop window at street level is a hole into the empty house (81 of 720 rays went
  through). `house()` now puts a solid plate behind every ground floor that is not an arcade; a test asks for it.
- Checked with `swap_buildings.py` on the finished zone v38 (about 95 s), renders, `level_check` (no fault), 720 rays (no invisible wall), pytest.
  Not seen in the game: look at the arcades, the café tables beside the lanes of the square and the fps there (about 125,000 triangles).

## Madonna del Sasso and its funicular by hand (step `madonna_sasso`, 2026-12-26)

Church, convent, terrace and stairs (`sasso_santuario`), the funicular in three groups (`sasso_funi_bassa`, `_mezzo`, `_alta`), the Via Crucis
(`sasso_cappelle`) and the Cappella della Resurrezione (`sasso_resurrezione`), zone ti_m1_2; photo credits in docs/madonna_sasso_foto.md.

- **A compiled tunnel shape cannot be cut in a swap**: `NO_STAND_IN` left "tunnels" out, the step saw no `.dae` and the footpath's tunnel stayed in
  the terrace. "tunnels" gets a stand-in now; the triangles go in `madonna_sasso.old_pieces`.
- **One dictionary of rewritten shapes, two rules for the same shape**: the second rule starts again from the file and undoes the first. One rule per
  folder of the scene; "buildings" contains "buildings/relief" too.
- **Posts and walls of a canopy sit in the house shell** (`bld_plaster`), others in `relief_*` (`mp_post_*`), low walls in `walls`: look at all the
  triangles in the box (group, file, material) before saying where a leftover comes from.
- **`Reskin` writes the old walls again** in front of new ones: a class that draws all its walls itself must not call `Reskin.build`.
- **The ground came through the niches of the chapels** on the steep path (it looked like a hole with sky, it was the painting's upper edge): raise the
  foot by the ground at the BACK of the niche, and keep the niche flat.
- **The survey's ground under a station roof is not the pit** (0.5 to 1 m higher than the rail would be): the lower station has a flat platform and
  steps at its end instead of a pit going down.
- **The level's own passage through a house was already there** (OSM building_passage): a painted passage beside it was wrong. Look at the shell for
  walls inside the house first; the front opens where the passage comes out.
- Rail heights from a straight interpolation were up to 1.3 m off at a stop (the level's track dips there) and the new stone deck covered the rails:
  fit the heights to `mp_rail_head` every 5 m.
- A curved viaduct: draw walls, arches and vaults in (length, height), triangulate in strips of 3 m and bend each corner to the line.
- Two render cameras in three stood in a tree or a house: ask the ground's height and the triangles in the box first, use `perf_view --no-forest`.
- A test run with the zone's environment variables set fails in test_luoghi (`test_malcantone_has_no_places`): run pytest in a clean shell.
- A ray check must read `_col.cdae` with `cdae.mesh_arrays` for every mesh: their primitives have no material, `LevelShapes.tris` skips them.
- Checked with `swap_buildings.py` on the finished zone v38 (about 60 s), renders, `level_check` (no fault), 960 rays (no invisible wall), pytest.
  Not seen in the game: look at the path inside the terrace, the passage to the lower station and the fps at the crossing.
## The centre of Chiasso by hand (2026-12-26, step `chiasso`, zone ti_2_m3)

The customs with the Italian side, Corso San Gottardo, Piazza Indipendenza, San Vitale and the town hall: four parts, a group each. Tried on
the finished zone with `swap_buildings.py` (110 s); checked with renders, `level_check` and 1,140 rays, not in the game.

- **Run a step on a finished zone only through `swap_buildings.py`**: `case_kit.run_step` on the raw released level cuts nothing and says nothing
  (its shapes are .cdae, the cutter reads .dae).
- **Grey patches in a repaved street** had two causes. The drape's grid was coarser than the terrain (1 m): use a node of 1-1.5 m and a lift of at
  least 0.03 m. And `take_ground` leaves the big old triangles that run under the houses: `chiasso_kit.Paving` has REACH and ALONG to take them whole.
- **The low walls of the survey are in the group `walls`**, which `case_kit.CUT_GROUPS` does not hold: a "cleared" piece over them does nothing.
  `chiasso_kit.cut_walls` takes them out, drawn and collision shapes.
- **A second flat roof hung over the street** in front of the office tower, on no walls, 3 m under the real one; a spike 7 m long ended the real
  one. Seen only when the camera looked up: render each new front once from the pavement upwards, and draw walls and roof triangles in plan.
- `balconies=True` cuts the shell 2.4 m deep: right where old balconies and awnings float before a new front, wrong beside a party wall (torn).
- Posts of an earlier step stayed under the new canopy: cut them by a polygon round each post, not by the canopy's outline.
- `mp_kit_cloth` has no alpha: flags and signs with holes need the cut-out material.
- OSM and the orthophoto lie 2-4 m off the shells: take the facade lines from the shell. A self-intersecting portico outline: convex hull.
- The compass angles of some Mapillary photos of 2018 are wrong: recognise a house by what is on it, not by the angle.
- The step's boxes in `zone_steps.PLACES` left two fronts out, and `luoghi_ticino.json` five more: the test
  `test_the_new_fronts_are_kept_from_case_auto` found them. Write that test before the last build.
- Collision shapes (`_col.cdae`) have no material: `LevelShapes.tris` gives nothing for them, read the meshes with `cdae.mesh_arrays`.
- Shell: jobs started with `( ... &)` inside one Bash call die when the call ends; end the call with `wait`.

## The school of commerce of Bellinzona by hand (2026-12-25, step `icec`, zone ti_1_3; renders and tests only, not seen in the game)

- **The survey can show a building site.** swissSURFACE3D of the new wing was flown during the works (formwork 2 m over the slab): the heights come
  from its slab and from the photos. No 1 of Via Chicherio stands in scaffolding on the only free photos (2020): its look is a guess.
- **An outline as wide as the new house leaves a strip of the old one.** The automatic workshop stood 2 m nearer to the avenue: a yellow wall stayed in
  front of the green one. Look for what is left with the vertices of the compiled shapes (position of the row + verts), not by eye.
- **The automatic build had laid asphalt over the steps of the Franscini building** (a gated path through the arch): steps built from the pictures
  alone lay under it. Read the ground (`breno.Ground`) under every step or yard first, then cut the road *and* wear triangles there
  (the wear lies in `roads/markings`).
- **Rows of street trees make an avenue recognizable, and the survey shows them**: dots every 6 m, 4.5 m high, in surface minus terrain
  (flown in winter, pollarded). Without them the houses were right and the street was not.
- A hedge that hides a sign in the render hid it in the photo too: compare before lowering it.
- `perf_view.py` draws no back faces: a camera inside a house or under the ground sees through. Take the eye's height from the ground (+1.9 m).
- Tests run in a shell with the zone's MAGLIASO_* variables fail (`test_malcantone_has_no_places`): use a clean shell.
- **Merging `ticino` into this branch started a build of 20 zones by mistake** (run 51864806682, 23:32Z, cancelled 50 minutes later; it held up the
  night's version and would have written over final zones in the draft): my commit had `[skip ci]`, the merge commit on top of it did not, and it
  carried the stamp files of `ticino`. The LAST commit of a push counts: `git merge -m "... [skip ci]"`, and look at
  `actions/runs?branch=` after every push.
## Mendrisio, the old centre by hand (step `mendrisio_centro`, 2026-12-26)

The church on its hill, Piazza del Ponte, Corso Bello, Via San Damiano, Via Stella and San Giovanni, zone ti_1_m2. Group shapes
`mendrisio_chiesa`, `mendrisio_ponte`, `mendrisio_stella`, what they share in `mendrisio_case.py`; photo credits in docs/mendrisio_centro_foto.md.

- **The photo workflow first looked 250 m off**: its coordinates were guessed. Find the place on the zone's own plan or on OpenStreetMap first.
- **The step run straight on a finished zone took 0 triangles**: its shapes are `.cdae`, `bellinzona_kit.take` reads `.dae`. Always go
  through `swap_buildings.py`, which makes the stand-ins.
- **The terrain came through the new staircase**, and the level's own blank steps (`mp_road_wall`, `mp_hard_asphalt`) stood in it: raise the
  flights over the ground and take those pieces with `take_ground(..., wear=...)`.
- **Advertising boards stayed before the new fronts**: `props/cartelloni` is not in `case_kit.CUT_GROUPS`, `mendrisio_case.take_props` takes them.
- **A facade line can be the wrong one of two parallel walls**: in Via San Damiano the shell has two walls about 1 m apart (the upper floors
  stand out). List all long walls near the line and take the outer one, `back` large enough for the inner one.
- **`fc.Front.relief` draws only the side it looks at.** A piece seen from both sides (the lanterns over the street) is drawn from two
  frames, a->b and b->a, and merged; the picture is then never mirrored either.
- A plinth in one piece ran across the shop doors on sloping streets: `casa` cuts it at the doors (`f.doors`).
- The palm model is 11.7 m tall (scale 0.6 used); an arcade whose back wall has the colour of the front looks closed: make it darker.
- **Renders taken while the swap still runs show no houses at all**, and a module changed while it runs breaks the import of the next part:
  wait for the last line of the log ("swap: ... shapes of the level changed") before either.
- A test on flat ground at one height put the street under the foot of the higher houses: give each front its own ground (`ZLO`).
- **Compare from the photo's own spot before the last render.** Written from notes, the orange palace was yellow, the chemist's had a green
  ground floor, the corner house was a jeweller's and the oratory's door was on the wrong side. Photo, before and after side by side showed it at
  once. Mapillary positions are 2-3 m off, often inside a house: move the camera into the street by hand.
- Checked on the finished zone v38 with `swap_buildings.py` (about 95 s): renders, `level_check` (no fault), 1,020 rays at bumper height (no
  invisible wall, no hole; only café furniture, plants and awnings let a car through), pytest. NOT seen in the game: look at the lanterns with a
  lorry, the café tables beside the lane, the stairs of the church and the fps in Via Stella (about 162,000 triangles in three groups).

## The Liceo of Mendrisio by hand (2026-12-25, step `liceo_mendrisio`; renders and tests only, not seen in the game)

- One drone picture and the survey were enough: a camera fitted to the picture (about 20 points: roof corners of
  swissBUILDINGS3D, skylights) turns every pixel on a known wall into its height, to 0.2-0.3 m. Fitting it to the edges of the
  surface model at half height was worse: the edges of a 0.5 m raster are smeared. Take the outlines of swissBUILDINGS3D.
- The decks of a half sunk car park are GROUND in the terrain model (last pulses): the level's terrain already lies at the
  height of the decks, and the house builder had put a house on top. Only the walls, the paving and the lines were missing.
- A step that puts new walls where the old house was smaller must take the plants out too: 232 grass clumps and trees stood
  inside the walls and under the pillars, an oak in the escape stair (`clear_plants`). The first render showed it.
- Small covered stairs drawn as buildings in OpenStreetMap give odd leftovers beside a hand-made house (a slab on one
  pillar at the terrace): look at the free sides of a new building too, and add their outline to what is cut.
- perf_view.py (reads the compiled shapes) draws the tree crowns as big solids: a camera beside a tree sees only green,
  use `--no-forest`. render3d cannot read a finished zone (UnicodeDecodeError on .cdae).
- The photo search round a point 200 m apart (three runs, 40 minutes, 420 MB) found nothing of the school itself: ask first
  how many photos lie within 100 m, then download.
- 14,800 + 5,200 triangles for the whole campus; the swap on the finished zone takes 30 s.

## Mendrisio by hand: the KFG and the FoxTawn (2026-12-25, step `mendrisio`; renders and tests only, not seen in the game)

- **Old pieces stay beside the new walls when the outline is only the new building.** `run_step` cuts what stands inside `outline()`: a lean-to
  roof, an OSM bridge polygon built as a house, a porch and flower boxes just outside it stayed. List the triangles left in a ring of 6 m round
  the outline after the swap and widen the outline with boxes where they are. A blanket buffer of 2.2 m cut into the neighbour: 0.9 m there.
- **An outline can have a hole (the plaza)**, `luoghi_ticino.json` holds outer rings only: compare exteriors. Both are in level coordinates (no ORIGIN shift,
  unlike `cadenazzo.footprints()`; the first test shifted them and failed).
- **Letters wider than their cell lose the first and last one** without any error: `lettere()` lowers the size until the text fits. The kit's atlas has
  opaque white gaps, which drew a white line at the edge of cut-out pictures: `atlante()` makes them clear.
- **Pale plaster comes out yellow-green when `tint` goes over 255** in one channel (clipped at 255, the hue shifts): pick a colour under the
  plaster's mean (227, 226, 224).
- Thin decoration vanishes from the road: the casino's horses had to be 3 m high and thick. The boulders of the game need a bank under them: with
  a box behind the water they hung in the air; `monte(u, v)` gives both the bank's mesh and the boulders' height.
- The free photos of the restaurant are from 2017, before it opened: where its signs hang is a guess. GPS positions of the car photos are up to 30 m off.
- Run pytest in a shell without the `MAGLIASO_*` variables of a zone: 7 tests that expect the Malcantone defaults failed only for that.
- `perf_view.py` draws the game's plants as blobs and the game's rocks not at all: judge the garden and the waterfall in the game.
- A new branch cut from `ticino` must be pushed with `[skip ci]` first and the stamp in a second push. In `index.json` of the photo sets a panorama's file name
  holds a literal `{bearing:03d}`: format it for each of its `views`.
## Morcote by hand, the lake front and the church (step `morcote`, 2026-12-26)

Zone **ti_0_m1**, `ti_0_m1 steps=morcote` in beamng/swap/list.txt. Group shapes `morcote_ovest`, `morcote_centro`, `morcote_est`,
`morcote_riva`, `morcote_sasso`; photo credits in docs/morcote_foto.md.

- **The zone was first guessed wrong** (ti_1_m1): work it out from the level coordinates before looking at a zone's zip.
- **Old walls right behind the new arches**: the first guess was a second, recessed wall in the survey, and the arcades were cut 3.3 m
  deep for nothing. The cause was `case_kit.run_step`, which knows nothing of `Reskin`: the old walls were never taken out. A module
  with `Reskin` or `locarno_case.house` classes goes through `bellinzona_kit.step`.
- **Walls between the houses run through an arcade**: `morcote_kit.casa(inset=...)` takes them out up to the first floor. Use it only
  behind arcades: used on every front it cut a triangle out of the next house (Annesso).
- **A white wall with holes shaped like triangles** after a `Reskin`: the survey's walls are not all wound outwards. Write them again in a
  material with `WALL_TWO_SIDED`, not in `mp_kit_sasso`.
- **`Reskin` takes the parapet of a roof terrace too** (the kit cuts what stands on the outline): the balustrade was drawn again.
- **`Frame.uv` gives (u, v) as two arrays**, not rows: `[0]` is the u of all points.
- **Heights for a quay beside a road**: the ground under the edge of the road dips by up to 1 m before the lake, a paving that follows it
  looks like waves. The heights of the AI road's nodes are smooth (the asphalt lies about 0.09 m under them): use those.
- **A railing that was not to be seen** stood inside the quay wall: its top is higher than the road's ground. Measure the top of the wall
  (dump of `mp_wall_stone_top`) instead of guessing "ground + 0.14".
- **Keep every piece of a polygon difference** (`strip - road`), not only the largest: 10 m of quay were missing at the end.
- **The level's material names carry a hash on a finished zone** (`mp_wall_stone__1b96...`): a step for a swap brings its own stone.
- **Teeth of ground in the water** before a quay: the ground up to 26 m out and 0.7 m behind the crest goes under water
  (`morcote_riva.sink`); a vertex just behind the wall is enough to push a tooth through it.
- **No umbrella pine among the game's models found so far**: drawn here (trunk, limbs, a dark body, crossed pictures of needles), about 1,600
  triangles each. `cypress_tree` is 7.18 m high at scale 1 (ristoranti.CYPRESS); 4.4 was a guess and gave cypresses of 27 m.
- **Drawn glass and drawn passages do not stop a car**: tests/test_morcote.py looks for solid at bumper height along every front.
- **Mapillary panoramas set square on a wall** work only where the camera drove along that wall: west of the hotel they are from the lane
  behind the houses, and the photos of the road were used by eye.
- **The `riva` photo job never made a zip** (cause not proven; probably Commons' 429, `with_subcategories` does not try again).
- **Tests of `luoghi` fail when `MAGLIASO_LEVEL` is a zone** (test_malcantone_has_no_places): run pytest in a shell without the build's `MAGLIASO_*` variables.
- **A second `swap_buildings.py` with the same step stops with "the level has them already" and leaves the folder half unpacked** (grey
  walls without materials in the renders): throw that copy away and start from a fresh one.
- Checked with `swap_buildings.py` on a copy of the finished zone, renders, `level_check` (no fault), pytest. **Not seen in the game**: look at
  the step between asphalt and slabs, the arcades, the tables on the two lake terraces, the light on the pines, and the fps (about 125,000
  triangles in all).
## The Gotthard Pass by hand (2026-12-26, step `gottardo`; renders and tests only, not seen in the game)

- Files: `gottardo.py` (step), `gottardo_kit.py` (roofs as the lower of planes, walls, materials), `gottardo_case.py` (ten buildings),
  `gottardo_dintorni.py` (monuments, chapel of the dead, square, snow wall), `gottardo_laghi.py`, `gottardo_rocce.py`. Zone ti_m3_8, goes on
  a finished zone with `swap_buildings.py ROOT --steps gottardo` in 18 s. Photos: `docs/gottardo_foto.md`.
- **Small lakes have no water in ANY zone**: water.build fills only the largest one, the others are bare ground with the lake's outline.
  `gottardo_laghi.lakes(root, box)` digs the bed and puts the water blocks for every flat patch of the layer Mud in a box; it has nothing
  of the Gotthard in it and can be used elsewhere. Lone high vertices of the measure near a quay stood out of the water as a row of
  small islets: dry spots under 20 m2 go under now.
- At 2,100 m the forest steps had put trees and shrubs; the step takes the trees above 1,950 m out in its box.
- The survey draws terraces, court walls and snow walls as houses of their own, not as parts of the house: cutting by the house's
  outline left strips standing (a salmon wall before the hotel, ends of the barracks). After the first run list what is left of the old
  shapes in the place, by connected pieces, and give the houses an extra area to cut (`OLD`).
- Two huts and the chapel of the dead were first placed by eye from the orthophoto, 2 to 5 m off: take the position from the
  survey's own pieces, which stand in the level.
- Boulders: the height of the ground at the stone's centre is not enough, on a slope the low side floats. Take the lowest ground under
  the stone's width.
- render3d drew `italy_rockface_*` forest items as 10 m trees (unknown name = tree). They are lumps of their true box now
  (render3d_models.py), so rock steps can be judged in the renders.
- gottardo.py alone on a compiled level cuts nothing, because the houses are .cdae: always through swap_buildings.py.
- Wikimedia Commons answers 429 after some tens of pictures: foto_libere.py waits and goes on. A run without the wait gave a
  release with half the photos and no error.
## Lavertezzo and the Ponte dei Salti by hand (2026-12-26, step `lavertezzo`; renders and tests only, not seen in the game)

- Files: `lavertezzo.py` (step, pictures), `lavertezzo_gola.py` (gorge: rock, cliffs, water, ground), `lavertezzo_ponte.py`, `lavertezzo_chiesa.py`,
  `lavertezzo_case.py` (28 houses), `lavertezzo_kit.py`; `lavertezzo_dati.py` made the two data files once from the survey (0.5 m points, 10 cm picture).
  Zone ti_0_4, on a finished zone with `swap_buildings.py ROOT --steps lavertezzo` in 25 s. Photos: `docs/lavertezzo_foto.md`.
- **Rivers were not reachable from a swap**: the .cdae of `/shapes/water/` were left out of the item lists, so a step found no river to cut (0 triangles
  removed). `swap_buildings.py` keeps them in the lists during the steps now.
- **Trees in the surface model become grey rock spikes**: where the surface lies more than 0.6 m over the terrain model take the terrain model, unless the
  picture is pale grey there (a boulder). Forest shadows look like water by colour: a pool is flat, drop what spreads in height. The deck of the bridge
  was taken for a plant and left a hole in the pool under it.
- **Triangulation (RTIN)**: errors set to zero outside the polygon stopped all splitting and gave empty meshes. The error of a point must be the greatest of all
  that hang on it, and the rim must be forced to split.
- **Teeth where the rock comes out of the 1.5 m ground**: a rim of 1.8 m and the ground lowered from 0.4 m inside, by the LOWEST rock of the neighbourhood. Tried and
  worse: lowering by the point's own height near the rim (longer teeth), sinking both deeper (no change). A few are left on the west bank under the trees (-3080, 29735).
- **A vertex colour cannot make a texture brighter than it is**: the sides of the church came out too dark until the wall picture itself was made brighter (mean 190).
- **Old pieces that stick out of the new outline**: podium, parapet, quoins and umbrellas of the generic houses. `GROW`, `OLD` (more polygons to cut), a lower `ZLO` and
  `prop_outline` on the piece; list what is left in a box by connected components, a render from one side does not show it.
- Rafters that stood over a hipped roof: they must go down by the roof's slope over their own length.
- The coordinates of `outline()` are those of the place's frame (u = x + 2846, v = y - 29588); `luoghi_ticino.json` wants level metres (written in the frame at first, seen
  by reading the diff; `test_houses_are_kept_from_case_auto` checks it now).
- `MAGLIASO_ZONE` wants the path of the zone's .json, not its name; with it set, `test_luoghi.py::test_malcantone_has_no_places` fails: run pytest without it.
- Photos: the broad Commons categories (Verzasca river, valley) made the job longer than 20 minutes: only the village and the bridge.
- `perf_view`/`render3d` draw trees as blobs and water without reflections: colour of the pools and the bridge between the trees must be judged in the game.
## The Verzasca dam by hand (2026-12-26, step `diga_verzasca`, zone ti_0_3; renders and tests only, not seen in the game)

`diga_verzasca.py` (the dam) and `diga_dintorni.py` (information building, car park, railing, barrier). Works with
`swap_buildings.py` in about 20 s; 23,600 triangles, one shape with collision and one without. Credits: docs/verzasca_foto.md.

- **Everything on a circle goes in a polar frame** (degrees, metres out of the crest's circle). The aerial picture unrolled in the
  same frame gave the piers and lips of the spillways at once; the height model is empty there (it only interpolates).
- **First version of the spillways was wrong**: one wide slide a side, drawn before the photos came. The real ones are six slides
  between ribs whose lips step down towards the arch, each with a flared wall. Do not finish such a detail before the photos.
- **No terrain inside a thin hand-made body** (2026-12-27, seen in the game in version 2: dark prisms 100-200 m high out of the front).
  The first version kept a ridge of the terrain inside the dam so that the valley stays shut from afar, with the ground at the foot read
  11 m before the crest. Right on the zone it was made on; the next build of the zone (roads v39, `off_the_cliff`) left the old crest as a
  plateau 14 m out, so that line read 473 m and the ridge came out. Only the joints of the roads had been measured again on the new
  zone, nobody rendered the front. Now the foot is read at 17-22 m, everything under the dam goes, and the step up to the bed of the
  lake stands BEHIND the body, under water (`core`). Under the slides the terrain stays below the lowest floor within 8.5 m
  (`slide_roof`), because the game draws the terrain from afar with every 2nd or 4th vertex. The test runs the step on such a plateau
  and looks at it with every 1st, 2nd and 4th vertex.
- **A step that reads the old terrain or roads must be rendered again after every full build of its zone**, from all sides.
- What stood inside also hid things: without it a slit beside the last pier showed the lake through the dam (`body`, closed ends), and
  torn plates of the survey's paving hung on the right bank at the foot (`old_pieces`, now down to d = -26).
- **"The car sinks through the crest" (reel kit, 2026-12-27) was not the dam**: the collision cells of the published slice are whole there
  (1 surface at 473.52 along the whole crest). `ticino_stream.followCamera(true)` moves the collision cells with the camera; the shot
  `auto_diga_alto` jumps to a camera 160 m from the car after 17.5 s, exactly where the car sank. A shot with the camera more than about 50 m
  from a driving car must call `ticino_stream.setFocus(car.x, car.y)` every frame (nil at the end).
- **The lake's last WaterBlock came out of the front.** Blocks are upright boxes: it is cut into strips that end inside the
  body (`pieces`). `region.py unify_water` keeps a zone's own blocks only where a 25 m square is wet and dry: look at the
  water in front of and behind the dam once the base is made.
- **The level's roads lean 7 % towards the valley at the dam's ends**: a level crest made a step of 0.3 m on one side. Sample the
  old road's surface at the joint and blend (`deck`).
- **`zone_steps.PLACES` must hold everything the step cuts**: swap_buildings gives a stand-in .dae only to the shapes near that
  box, and the step silently leaves the others as they are (the paint on the car park).
- **Paint on a sloping yard is laid on the yard's own triangles** (`lot_z`): a table of heights sank under it in half of the bays.
- Mistakes that cost a run: `for Y in ...` over the terrain window's `Y`; one name for a material and a tuple; a step placed before
  `rock_faces`, which would have put its rocks on the dam; an atlas of 1024 px too small (`Atlas.put` does not complain, the cells
  overlap and signs show pieces of others).
- Reservoir: 416.9 m as in the survey (it was low then); full is 470 m. Not changed: the shores of the zone would have to follow.
- Not from this step: the gap in the stone wall east of the tunnel mouth (-1820, 22585) was there before.

- **The joints have fixed heights** (`LEAN`, `WALKS`, `YARDS` in diga_verzasca.py), measured again on the full build of 2026-12-26 (draft
  `ticino-zones-v39`). After a later full build of ti_0_3 measure them again and render both ends and the front.
  Done for `ticino-zones-v39` (2026-12-27): the lanes moved by 1 cm at the joints (`LEAN`, `WALKS` stay), the right bank's lay-by is flat now, 0.1 to
  0.4 m lower at its outer end (`YARDS` changed). So the step fits v39, no longer v38. How: heights of the road shapes of both zones at the
  points of the tables (`cdae.finest_meshes`, `polar`), then the swap on a local copy, drive_check and four renders.
- Cameras given in the dam's own (angle, offset) end up inside the hill beyond 135 degrees: the road does not follow the circle there.

## The lake road of Lugano by hand (2026-12-25, step `lugano_riva`; renders and tests only, not seen in the game)

About 25 houses from Piazza Luini to Villa Ciani: `lugano_vela.py` (Piazza Luini, Riva Vela), `lugano_manzoni.py` (Piazza Rezzonico, Piazza
Manzoni, the Casino, Villa Ciani), `lugano_riva.py` (shared helpers and the step). 113,000 triangles, zone ti_1_0 only.

- **Do not take the centre of a tower or a dome from the orthophoto**: its roof is shifted by the height (3 m at the hotel of Piazza Luini) and the
  survey's own turret showed beside the new one. Take the centre from the wall pieces of the survey shell.
- **A house with several fronts needs one polyline through its true corners** (`lugano_riva.wrap`): fronts laid only on the longest wall pieces
  left the old yellow walls showing at the corner of the stone house.
- **`balconies=True` only where the survey shell has balconies**: elsewhere it cuts the soffit of the eave, and the fascia hangs in the air as a bar.
- **Railings come out solid black in a render of a single step**: `opacity_maps` has not run yet. Run it on the bench copy before the picture.
- **Text wider than its atlas cell was cut off** ("CASINONE LUGANO"): `lugano_riva.text` shrinks the font. An atlas that is full raises an error.
- **OSM trees stood inside the new fronts** (18): `clear_trees` drops the forest items on and just before them. The automatic house had hidden them.
- **The sign of the Casino was hidden by the canopy the level already had**: look at what stays of the old house before placing a sign.
- The kit's shop window looked like library shelves from the road: `boutique` draws a lit shop with goods and dummies.
- Yellow plaster in the shade looks greenish in render3d: choose warmer yellows and compare with the photo in sunlight.
- The new houses need their polygons in `dati/luoghi_ticino.json` (kind `lugano`), or `case_auto` dresses the walls behind them a second time;
  `tests/test_lugano.py` checks each front against them.
- **An old wall can stand further out than `PUSH_MAX` (0.9 m)**: the lift shaft of the Casino is 1.2 m before the glass boxes, so its yellow wall stayed
  between the new columns and was only seen in a last look from close by. Lay the front on the shaft itself. Look at every house from the
  front with the trees hidden (`trees=False`), not only from the six views of the driver's seat, where a tree covers half of it.

## The Casinò of Lugano and its surroundings by hand (2026-12-26, step `lugano_casino`; renders and tests only, not seen in the game)

`lugano_casino.py` (Casinò, Palazzo dei Congressi, Piazza Castello, monument, wall of the Parco Ciani) and `lugano_indipendenza.py` (long house,
hotel, two palaces, arcade, San Rocco, corner palace behind the Casinò). 107,000 triangles, zone ti_1_0 only. The Casinò moved here from
`lugano_manzoni.py`: a level that has lugano_riva already needs `steps=lugano_riva,lugano_casino redo=lugano_vela,lugano_manzoni`.

- **`--redo` of one group of a step with two groups stopped at the end** ("the level has a file of this name already"): the step runs whole and makes
  its other group again beside the compiled one. Name every group of the step in `redo` (lugano_riva: lugano_vela and lugano_manzoni).
- **A modern building of the survey is better taken out whole** (Congressi: a class with its own outline() and KEEP_WALLS = False) than dressed:
  the survey's body had house windows, plaster and white copings at six heights. The first cut (outline + 1.2 m) left the copings and a wing
  standing: long roof edges have their middle outside the walls. Cut 2.4 m round it and list what is left with the triangles of the new level.
- **A measured wall line may join two walls 0.1 m apart**: the west side of the hotel came out 2.7 m too far out, an open arch in the air. Check a
  line against the openings of the level (their x, y) before laying a front on it.
- **The end of the long wall of the Casinò lay 0.7 m before the old one** (a corner of the roof taken for a corner of the wall): from the lake one saw
  the old yellow wall through the gap. Take wall corners, never eaves.
- **Text on a banner is mirrored from one side**: turn the sheet so that it reads from the road.
- `run_step(..., wide=(...))`: buildings with WIDE = True also cut fences, garden walls and roadside boards; the others leave them alone.
- The orthophoto of the thread (places `congressi`) is right within 0.5 m, the one of `lungolago_nord` lies 4.3 m too far south at the Casinò.
## Via Nassa and the cathedral of Lugano by hand (2026-12-26, step `via_nassa`; renders and tests only, not seen in the game)

Files: `via_nassa.py` (the step), `san_lorenzo.py`, `via_nassa_nord.py`, `via_nassa_sud.py`, `portici.py` (houses on arcades one can enter: `house(...)`).
Swap line: `ti_1_0 steps=lugano,via_nassa redo=lugano_riforma` (the step `lugano` makes only the group again that was taken out).

- **The wrong house for two days**: `lugano_riforma` had put the white house of Via Nassa 3 on the block of Piazza della Riforma 5, and the coral bank of
  number 5 on the small white house beside it. The photos were right, the block was guessed from the view. Check a house number against the address points
  (OSM `addr:housenumber`, the federal register) before modelling; a panorama gives the ORDER of the houses along a square, count them from a sure corner.
- **Arcades**: the street wall goes from the pavement to the eaves, the roof stays. Four things stood in the first arcades: the party walls (one triangle runs
  from the street to the courtyard: cut the whole wall and draw it again, `Party` with the roof line measured on the shell), the level's own LOW walls with
  their collision (`wall_outline()`, case_kit cuts MissionGroup/walls too), the ground (slabs take the highest ground within 0.6 m + 3.5 cm), and a piece of
  the old front that bends 0.4 m inward (`BAY`). Look from inside every arcade in both directions: a missing end wall shows as see-through (`close`).
- **A front somebody has made already**: the white hotel at the end was in `lugano_vela`. Two fronts in one plane flicker through each other. Print the group of the
  shapes on the plan (red = hand-made) before writing a list of houses.
- One picture of a show window on forty shops reads as a copy at once: `via_nassa_nord.shop()` draws bags, shoes, jewellery, suits and books; use them mixed.
- A camera of the check stood inside a house four times and showed a wall: take the point from the plan, 1.5 m off the fronts.

## The bus terminal of Lugano by hand (2026-12-25, step `pensilina`; renders and tests only, not seen in the game)

- What it is: Botta's canopy on Corso Pestalozzi (OSM "Lugano Centro"), 13 buildings round it, the hotel garden, 21 trees. `pensilina.py` (canopy),
  `pensilina_case.py` (houses). Photos and survey: workflow `foto_pensilina.yml`, draft release `foto-pensilina`.
- Wrong place first: the photo job was started for a guessed point 100 m to the north. The right one took a minute with a top render of the level and the
  OSM names. Look the place up in the level before starting a job that waits for GitHub.
- Sizes from a photo: with seven known corners of the surface model the camera of a Commons photo comes out by least squares within 2 pixels; then columns,
  kerbs and lamp posts can be read off the picture. That is how the four pairs of columns were found (the first guess was a column every 12 m).
- Photos of different years contradict each other: in 2009 the kiosks stood under the nave, since 2012 under a canopy of their own. The survey decides.
- The level's canopy left a white triangle: its wall went down to 271.3 m, 3 m under the ground, and the cut (`ZLO`) judges a triangle by its middle.
  Put `ZLO` 4-5 m under the ground, then look for what is left with a list of the triangles in the area, not only with renders.
- Traffic lights stood inside the beams (the map has them at the stop line under the roof). They are moved, and again after `traffic_lights`, which
  sets them up anew in a full build (step `pensilina_lights`).
- Kerbs of the platforms reached 0.2-0.3 m into the width of the AI lanes: check every raised thing against the AIRoads nodes and their widths.
- New hand-made houses need their outline in `dati/luoghi_ticino.json`, or `case_auto` dresses them a second time in the next full build.
- `case_kit` must not import `buildings_mesh` (it loads cv2 and rasterio): the fast tests run without them.
- perf_view draws no daylight through the milky roof: it looks grey there. In the game the soffit has a faint light of its own; to be judged in the game.
## The Cinestar of Lugano by hand (2026-12-26, step `cinestar`; renders and tests only, not seen in the game)

`cinestar.py` with cinestar_palazzo and cinestar_intorno on the pieces of trevano_kit; zone ti_1_0, about 28,000 triangles. No ground, road or AI road
changes: line `ti_1_0 steps=cinestar` in `beamng/swap/list.txt` (25 s). The south front is the north one mirrored: no photo shows it whole.

- Crops of the orthophoto laid on the level with a straight scale of the box in `ortho.json` were up to 6 m off away from the centre: the picture is in
  web mercator, turned against the Swiss grid. Take every pixel through `site_photos.to_merc` (or a homography of the four corners).
- Low stone walls of the survey (group `walls`) stood in the lane before the cinema and under the stairs. `case_kit.run_step` cuts only the buildings and
  the shop props, and a wider `cut=` changes nothing: `cinestar.clear_walls` takes them out of the wall shapes, the compiled collision included.
  A list of the shapes with triangles near a point (cdae.read on every TSStatic) found the shape in seconds, after a wrong guess.
- The first cream was picked from sunlit photos and came out brown, the second greenish: the level's plaster picture has a yellow cast, so keep the red of
  the tint well over the green (241, 219, 174) and judge it in a render beside the photo.
- The building looks like a palace, not a cinema: it is a former power station. Without photos the automatic front gave it five storeys of green shutters.

## The technical school of Locarno and its surroundings by hand (2026-12-25, step `cpt_locarno`; renders and tests only, not seen in the game)

Twelve buildings of Via alla Morettina and round it, 38,000 triangles in four groups. Only buildings change: it goes in with a swap.

- **Outlines from the map stand beside tall buildings.** The OSM outlines here were drawn on the leaning roofs of an aerial
  photo: 1.75 m off for the school (15 m tall), 2.5 m for the emergency centre (19 m), 0.25 m for a garage. The survey (dsm above
  a height) gave the place, the photo only the shape: `best shift of the outline against dsm > z`, one number pair a building.
- The lean is of use too: a north front in the shade shows in the aerial photo as a strip of 0.11 m for each metre of height.
  Brightened (gamma 0.45) it gave the seven fields of the glass front and the curved canopy.
- **Pieces of the old houses stay when they stood off the outline**: the old school hung 2.6 m before the new stair bay (half
  windows in the glass). Look for them by numbers, not by eye: list the triangles of `buildings/*` within 6 m round the new outlines in
  the swapped level; then widen `cut` of that building alone (cpt_kit.edificio).
- Letters wider than their picture lose the first and last one without an error ("ENTRO PROFESSIONALE TECNIC"): the test
  `test_the_letters_are_not_cut_off` looks at the first and last column of the cell. Same for every new sign.
- A terrace in a dug court: the terrain of the level falls more gently than the real wall, so its bank covers what stands more than 4 m out.
- `config` wants MAGLIASO_ZONE as the PATH of the zone's json, not its name; but the tests must run without it: two tests about
  "not in this build" fail with it set.
- No free photo shows the facades of the school (nobody drove Via alla Morettina for Mapillary or Panoramax); pages of the canton
  and newspapers do, but are not free. What was chosen is listed in docs/cpt_locarno_foto.md; a photo from michi would settle it.
- Fast loop: `cp -al` of the finished zone, `swap_buildings.py` (30 s), `perf_view.py` in three processes (4 views each, 1 min).

## The restaurant beside the station of Locarno (2026-12-25, step `mcd_locarno`; renders and tests only, not seen in the game)

michi: "puoi modellare manualmente il mcdonalds a locarno?". Via Stazione 1 in Muralto, zone ti_m1_2: arcade with the restaurant,
portal of the old Grand Hotel, second arcade, low shop, 11 street trees. Photos and credits: docs/mcd_locarno_foto.md.

- **Wrong place first**: the restaurant is not in the station building; the OSM node says Via Stazione 1. Look up the node before
  the photo job starts (the first job was cancelled).
- **`swap_buildings.py` stopped with "road_m3...: 80024 vertices for 79895"**: a step that cuts the old paving under its floors
  (`stazioni_sotto.clear`) makes new triangles, and a stand-in can only lose or move them. Now clear() puts those cuts off
  (`PUT_OFF`) and the swap does them on the compiled shape (`cut_put_off`).
- **A swap that stops leaves the level full of stand-ins**: its renders show the neighbours' houses gone and the asphalt grey.
  Two rounds of renders were taken for good before the last line of the log was read. Look at the exit code first
  (`|| tail` hides it), and at a "before" picture beside every "after".
- **render3d does not read .cdae** (UnicodeDecodeError): patch `_read_dae_parts` and `_read_dae` with `cdae.read` +
  `cdae.mesh_arrays`. Keep the material name WITH its hash for the textures (all pictures white otherwise) and without it only
  for `mat_color`.
- **Atlas over its edge**: the pictures put in by subject needed 2,378 px of 2,048. Sorted by height they take 1,836. Cut-out
  letters showed a thin frame: the atlas is opaque white between the pictures; this one starts see-through.
- **`negozi_magliaso._humps` fills only the lowest quarter of its picture**: crop it, or the mark comes out tiny.
- **Depths measured from the OSM front were 1 m short** once the frame had moved to the wall: old walls stuck out at the back.
  After a cut, list the old triangles left round the new building (bld, relief, details, auto) before the last render.
- **Inner walls that start at u = 0 lie in the plane of the end wall** and flicker through it: start them inside its thickness.
- A "nothing outside its zone" test fails with MAGLIASO_ZONE set in the shell: run pytest without the zone's variables.

## Ascona by hand, the lake front (2026-12-26, step `ascona`; renders and tests only, not seen in the game)

`ascona.py` (+ `_kit`, `_ovest`, `_centro`, `_est`, `_riva`), zone ti_m1_2, kind "ascona" of `luoghi_ticino.json`: 72 pieces (house fronts and side walls,
bell tower, castle), about 60,000 triangles, and the quay with its trees, terraces and benches. No terrain, road or AI change: on a finished zone use
`ti_m1_2 steps=ascona` (`swap_buildings.py`, 45 s on the unpacked zone). Photos: `docs/ascona_foto.md`. The step also takes away the automatic street objects
before the fronts and the billboards of the old town (`cartelloni.NO_BOARDS`).

- **The paving lies up to 0.15 m over the terrain**: a quay laid 2 cm over the ground of `Ground` vanished under the sett mesh in the middle. The deck is
  0.13 m up (`OVER`) with a ramp of 1.2 m (`RAMP`) behind it.
- **The terrain rises inside houses on a slope**: 2 to 4 m of grass bank came through the front of the row of cafés, which was also cut by the survey's porch roof.
  Take the height at 0, 2, 4... m before a wall (not only at its middle) before placing the front; that one stands 2.6 m forward (`CAFFE_OUT`).
- **Two fronts that are not in line leave the old wall between them** (Carcanio / Hotel, 2 m, bare grey plaster): look at every joint from the side and
  close it with `side()`.
- **A house behind a low one shows**: the wall over the roof of the cafés was a blank panel; a front needs its house in `luoghi_ticino.json` too (test).
- **Pale yellow and cream look green in the renders** (sky light on them): G 10-14 lower than the photo gives (cream 252, 220, 180).
- **Signs over windows**: a sign goes between two rows of windows; take the free height from `floors()`, not from the photo.
- `perf_view` draws trees as green stand-ins and no cafe tables: judge the fronts with `--no-forest`.
- Open: the shore between the harbour ramp and its wall at x < -8210 still has terrain teeth; steps at the ends of the quay and the flagpoles by the castle are not
  modelled (place unknown); lamps give no light at night.

## Centro Lugano Sud and the shops of Grancia by hand (2026-12-25, step `lugano_sud`, zone ti_1_m1; renders and tests only, not seen in the game)

About 27,000 triangles in four groups (`lugano_sud_centro`, `_tondo`, `_parco`, `_nord`), put in with `swap_buildings.py`. The frame is the
level itself. Outlines and heights were read from swisstopo's surface model and orthophoto, faces from free street photos.

- **Old low wings stayed round the new buildings** (a white ring with house windows round the Centro Centro, pale blocks by the park): the old
  model's canopies and annexes stood outside the new outline, and case_kit cuts only inside it. List the old wall pieces within 9 m of each
  outline and add boxes for them (`impronta(..., vecchi=[...])`).
- **An old road deck lay inside the new ramps.** The build makes a bare deck with parapets (`mp_bridge_parapet`, `mp_road_wall`,
  `mp_road_asphalt`, wear strips) from the OSM ramp of a multi-storey car park, up to 1.6 m off the real slope. Its parapets would have stood
  in the lane. `clear_ground` cuts the deck materials more than 0.3 m above the terrain, before the height function of the paved ground is made.
- **Garden walls, trees and tufts inside the halls and across a ramp**: the wall across the way up to the roof parking (0.4 m) was only seen from the
  driver's eye. Always render from the start and from the middle of every ramp.
- **The posts of the big totem stood taller than its boards**: their top was taken from the thin rim strips too; only boards higher than 0.5 m count.
- **Doors in the air on the sheds' gables**: a fixed ground height (296.4) on a sloping yard. Ask the height function at each face.
- `run_step(near=...)` is measured from the outline's centroid: a 290 m long mall needs `near=260`.
- Solar rows: the depth goes to the left of the row's direction (the panels lay outside the round roof at first).
- `luoghi_ticino.json` written with `json.dump(indent=...)` changed 8,700 lines: write one place in the file's own style.
- `catene` leaves the place alone (`luoghi.places("lugano_sud")`), or a full build would put a second set of chain signs on the shops.
- Open: the AI road to the covered car park runs 72 m under the mall behind closed fronts (as before); the AI nodes on the round centre's ramp lie up
  to 1.6 m under the new deck.

## Rivera by hand: the water park and the Monte Tamaro gondola (2026-12-26, steps `rivera`, `tamaro_linea`; renders and tests only, not seen in the game)

- What was wrong before: the survey's domes had stone walls and flat grey tops, the slides were not there at all (swissSURFACE3D and
  swissBUILDINGS3D both leave them out), the gondola had no line.
- **The orthophoto leans with the height**: here 0.13 m to the west and 0.03 m to the south for each metre above the ground. Things the
  survey does not have (slides, posts) must be moved back by their own height, or they miss the dome they come out of.
- Heights of the slides: from the length of their shadows on the orthophoto and from street photos. They are estimates (about 1 m).
- **Round things need a normal at every corner** (`rivera_kit.soft`): `Mesh.tri` has one normal a triangle and shows every facet. The
  panels of the membrane add the slope of their own bulge to the normal; the crease at the seam stays sharp.
- The fitted height curve of the big dome mixed the free edge of the membrane with the gutter under it (r 1.1 to 1.2): the glass band
  came out 0.7 m high instead of 2.5 m. Only the photo from the train showed it. Look from the ground at every side before drawing.
- The first line of the gondola let the cabins pass 2.9 m over the motorway: a clearance of the ROPE is not the clearance of what hangs on
  it (3.6 m more). `ROADS` names the spans over a road.
- The chimney was not drawn: the vector across an upright line is zero (`rivera_kit.frames`), so the pipe had no width. Test in test_rivera.py.
- The bollards stood 2.5 m inside the lane: the photo's camera position is not the road axis. Check hand-placed props against the nodes of
  the AIRoads of the level.
- The middle and the top station are houses of the level already: halls drawn over them were hidden in their walls and were taken out.
- `tamaro_linea` writes to MG/landmarks, a **static group** of the streaming level (`static_groups`): each object goes whole into the slice of
  the zone its position is in, and its shape is copied into the base. After it both slices (ti_0_2, ti_0_1) AND the base must be made again.
- Wikimedia Commons answers 429 to the photo workflow for many minutes: ask for one place a job, the ones without Commons end first.

## Gandria by hand, the village on the lake (step `gandria`, 2026-12-26)

Zone **ti_1_0**, `ti_1_0 steps=gandria` in beamng/swap/list.txt, before `citta`. Group shapes `gandria_ovest`, `gandria_est`,
`gandria_alto`, `gandria_riva`; photo credits in docs/gandria_foto.md; plans of the 122 houses in beamng/dati/gandria_piante.json (OSM).

- **The photo job died on Commons' HTTP 429**: `foto_libere.with_subcategories` did not try again. `ask()` does now. This is probably also
  why Morcote's `riva` job never made a zip.
- **Doors floating over the quay**: the ground is pressed down under the slabs, so `gandria_riva.sink` has to run before the fronts are
  built, not after them.
- **Cones and smears of ground through the slabs**: the ground behind the crest needs a flat strip 7.5 m wide (one terrain cell more than
  the slabs), with no limit on how much it is lowered.
- **Boat sheds and stairs of the survey hid the arches**: they are "houses" in the survey. `gandria_kit.gone(name, poly, z1)` takes them out
  up to a height. Look at the "before" render for boxes before the first front is drawn.
- **A strip of rubble on the pink house**: a wall between two houses was given the wrong house's colour. The taller house wins; the plan
  heights (`top`) come from the survey's walls, two of them (64, 67) were set by hand.
- **One `Reskin` over the whole village has a MultiPolygon as plan** and `Reskin.outline` fails on it: `gandria_kit.Tinte` has a tiny outline
  of its own and an open height range.
- **Large roofs stayed pale**: they are `bld_roof_metal`, not `bld_roof`. Both are written again with barrel tiles.
- **`lr.clear_trees` does nothing for `locarno_case.house` classes** (no `push_back`): use `bk.clear_plants`, as `gandria_riva.clear` does.
- **Half of the quay's paving was missing**: `largest(difference)` again (see Morcote). Keep every piece that touches the crest.
- **Colours far too bright at first**: the values read off sunny photos go through `muted()`.
- **`perf_view` with more than four 1200x700 views does not fit in 120 s**: two calls.
- Checked with `swap_buildings.py` on a copy of the finished zone, renders, `level_check`, pytest. **Not seen in the game**: look at the fps
  from the lake and from the Cantonale above (about 131,000 triangles in all), at the landing stage and at the water before the quay.
- Files: `airolo.py` (both steps, pictures), `airolo_kit.py` (the measured roof `Survey`, `Casa`), `airolo_paese.py` (the table of the
  houses and the one class that draws them), `airolo_stazione.py` (station, canopies, dairy, monument), `airolo_portale.py`,
  `airolo_dintorni.py` (gallery, monuments round the portal), `airolo_misure.py` (made `dati/airolo_case.json`, run once). Zone ti_m3_7:
  `swap_buildings.py ROOT --steps airolo airolo_portale`, 36 s, 167,000 triangles. Photos: `docs/airolo_foto.md`.
- **A whole street from a table**: outline and roof of each house come from the survey, a row of `airolo_paese.TABLE` says what the photos
  show (wall, shutters, where the front looks, the ground floor from left to right, signs, balconies). Storeys are counted from the
  eaves down, doors and shops stand on the ground before them. Another village needs only airolo_misure.py and a new table.
- The portal cannot be part of `airolo`: `tunnels` runs much later in FINISH and the two mouths do not exist before it.
- `swap_buildings.py` took the compiled tunnel shapes out of the lists during a swap, so the step found no mouth: it keeps the rows of
  `/tunnels/` now. The origin of a tunnel shape is kilometres from its portal: look for vertices, never for the object's position.
- The front of a mouth is where its arch stands: the apron of the second tube sticks out 1.6 m and the outermost vertex gave a front too far out.
- The gallery and the monuments first stood inside the bank: place such things on the measured edge of the road.
- **The survey's roof can end inside the outline**: then `Survey.under` found no roof behind the wall and the wall was left out, silently (Bar
  Simone had no front, seen only from the driver's seat). It looks further in now; test_airolo.py asks every side of every house for its wall.
- OpenStreetMap's outline and the survey's roof differ by metres for hotels with annexes (Hotel Motta, Hotel des Alpes): roofs hung over
  nothing. Compare every roof with the height model first (share of points more than 1.2 m off) and draw those houses as `BLOCKS`.
- Where two roofs of a house meet at different heights the survey has no wall between them: `Survey.risers()` finds the edges.
- A neighbour hides a window only up to its own roof: "no window where a neighbour stands" left tall walls blank over low houses.
- The colours read from photos come out louder in the level: `soft()` takes 16% of the colour out and lightens by 12%.
- What is left of the old houses after the cut (porches, roofs with long triangles whose centre lies outside the outline): list the pieces of
  the old shapes within 7 m of the new houses and look at the ones on the street side (`MORE_OLD`).
- **A ghost in the survey**: a roof of 47 x 21 m hung 25 m over the meadow south of the station, with nothing in the height model. Taken out
  (`Fantasma`). Other zones may have some: a roof more than 6 m over the surface model and without walls is one.
- Cameras given by eye stood inside houses three times and the picture looked like a hole in a wall: take the height from the terrain model and
  check that the point is not inside an outline before looking for a fault.
- An atlas of 2048 px was too small for 60 signs: `airolo.pack` sorts the pictures by height and shrinks them all by the same share.
- An asset of a draft release answers 404 with a JSON body while the workflow still uploads it: check the size, try again.
- The monument on the station square stood 1.5 m off and turned by 11 degrees when placed from a street photo, its terrace in the edge of the AI road.
  The orthophoto gave place, size and direction at once. Free-standing things: orthophoto first, then the distance to the AI roads.

## The Fiore di pietra on Monte Generoso (2026-12-26, step `generoso`)

- **Files**: `generoso_kit.py` (slanted planes `Pane`, floors over uneven ground `cloth`, mesh railings, banded stone), `generoso_fiore.py` (tower,
  terrace, stairs), `generoso_dintorni.py` (station, trains, plaza, chapel, houses, summit, transmitter), `generoso.py` (pictures, the step).
- The first place taken for the tower, from memory, was 230 m off: read it from the OpenStreetMap extract before measuring anything.
- **An orthophoto fetched as web map tiles is not aligned with the level**: about 1 degree of turn and up to 5 m off at its corners. Resample it
  through EPSG:2056 to level coordinates before reading a position from it.
- A slanted wall needs its courses in z, not along the slope (`Pane.panel` takes v from the height): only so the bands of stone go round the corners.
- `RUBBLE` (mean 110) cannot give a light stone: a vertex colour only darkens. The chapel came out nearly black; it has its own light texture.
  The same limit turned grey tiles on the red `bld_roof_tegole` cyan: grey roofs need a grey texture.
- The inner face of an arched wall drawn at the wrong side of its thickness closed the arches again: look at every opening from outside.
- **Old houses stood on in pieces** (a pink wall before the new one) where the level's outline is larger than the new one: when a whole group of
  houses is replaced, cut the area of the group (`Foresteria.OLD`), not outline by outline.
- The level's own survey walls ("walls") are not cut by `case_kit.run_step`: `generoso_kit.clear_walls` takes them out of an area.
- `run_step` stops with "need at least one array to concatenate" when a group has no decor at all.
- The text on the side of the trains came out mirrored where the picture was flipped to put the door at the other end: letters get a plate of their own.
- `perf_view.py --views` wants a list of views. Three renderers at once, each with a third of the views: 25 s in place of 70.
## Biasca by hand (2026-12-26, step `biasca`; renders and tests only, not seen in the game)

- Files: `biasca.py` (step, pictures), `biasca_kit.py` (stone in courses, recesses, friezes), `biasca_pietro.py` and `biasca_carlo.py` (the
  churches), `biasca_paese.py` (table of the houses on the classes of `airolo_paese.py`, the palaces side by side). Zone ti_1_5:
  `swap_buildings.py ROOT --steps biasca`, 40 s, about 165,000 triangles. Photos: `docs/biasca_foto.md`. Only buildings change.
- **The survey's outline of a house is the edge of its roof, not its wall** (up to 1.4 m, 2 m at Casa Pellanda). Walls built on it narrowed
  every street of the old centre: 250 m of wall inside the AI lanes, 6 m after the fix, half widths of 1.0 m instead of 2.2. No render showed
  it, a slice of old and new shapes 1 m over the ground did. `airolo_misure.walls` finds the wall behind the eaves of each side and writes it
  as `wall` beside `poly`; `Casa` builds on it and the measured roof keeps its own eaves (`Survey.reach`: no second overhang there). Airolo's
  data have no `wall` yet: run airolo_misure.py on ti_m3_7 again to see whether its lanes are narrowed too.
- **White shutters**: the material of the atlas has no vertex colours, so the colour given to a panel of it is lost in the game. render3d
  multiplies it all the same and hid it; perf_view.py shows it. Coloured pictures use `mp_kit_tinta` (`airolo_portale.TINTA`). Airolo's
  branch before this one has the fault: swap ti_m3_7 again.
- A vertex colour can only darken: a dark stone texture never becomes the light granite of San Carlo. Draw a light one (`biasca_kit.corsi`)
  and tint it down. A dark tint on red tiles turns teal: use the slate texture for brown roofs.
- Roofs of the survey can end in a sliver as steep as a wall: the overhang in its plane hung down before the wall and the gutters floated
  (`Survey.inner` takes the plane 0.6 m further in), or it climbed over the roof like a horn (`Survey.reach` leaves it out).
- Flower boxes and balconies of the old houses stay unless the cut goes 1.9 m round the old outline, less the neighbours that stay.
- The orthophoto leans up to 6 m at the roofs: positions come from the survey. Cameras given by eye stood in houses again: look at the
  picture before looking for a fault.
- **Sky through the hills for half a minute after a jump (Bellinzona, PC 2026-12-26).** A coarse far tile of the old place that also reached into the new
  terrain window was hidden, but it still held back every new tile over its square (up to 12 km) until all of them were made. Now such a tile goes at once and
  each empty level 2 square gets its coarse tile first (objects.farCovers); tests/far_lod.lua bounds the frames with a hole after a teleport. Seen in the
  simulation only: 86 frames of 3 shapes, without the covers more than 150. Look at it in the game.
- **Swapped zones need the plan too (2026-12-26):** Rivera's water and glass brought the ground types WATER and GLASS, which `ticino_plan.json` did not have, and the
  slice stopped after five minutes. A place that uses a new ground type, layer or forest type: `region_plan.py --add` (or the name at the END of the list) before the slices.
- **drive_check on the swapped zones** (compare with the list of the full build) shows where a hand-made house stands in the carriageway. 2026-12-26: only narrow lanes
  (Locarno north of the Piazza Grande 3.3 m free, Mendrisio Santo Stella 2.3 m at a post, x 9500, y -13278), flights of steps and squares without cars.
- **20 jobs at a time on GitHub for all the threads together:** a round of zones with `max-parallel: 20` keeps every short job in the queue for hours. Leave eight free.

## Plain walls in front of real houses after a jump (2026-12-26)

- PC test of version 1: a minute after a jump 90 to 130 tiles still had their far houses (plain walls) over the real ones, and at
  Bellinzona and Locarno some stood right in front of the camera for 30 to 60 s. No fault of the drop: a far tile goes when ALL its
  streamed houses are made (`bldMade`), and the queue made each ring's houses mixed with its walls, dressing, road pieces and lamps.
  Counted on the published tiles round the centre of Lugano: 9,200 objects, 2,500 of them houses; about 40 objects a second in the
  first 30 s, 13 a second after that.
- `objects.lua` HOUSES_AHEAD (1.5 rings): beyond the near ring the houses come before the rest of their ring and of the one before.
  Rings 2 and 3 have all their houses after ~2,200 objects instead of ~4,800. Test `tests/houses_ahead.lua`. NOT measured in the
  game yet: look at "far houses ... over real ones" 10, 30 and 60 s after the jumps to Lugano, Bellinzona and Locarno.
- The object tiles (`tiles/o_*.json`) are in the LAST zip of a zone (`ticino_ti_1_0_2.zip`), not in the base: read them with HTTP
  ranges (zipfile on a seekable reader), in seconds, instead of downloading 2 GB.

## Smaller zips without losing detail (2026-12-26)

- Measured on the public nightly (94 zips, 40.8 GB, 697,000 files): shapes 24.7 GB packed (74.7 unpacked; roads alone 12.4), terrain blocks 7.7
  and their colour maps 4.8, both stored WITHOUT compression, collision 1.7, tile lists 1.1, textures 0.5. Repeated files are only 1.0 GB, nearly
  all of it colour maps of one colour.
- `pack_region` deflates `blocks/` now: 12.6 -> about 4.6 GB (sample of 90 terrain blocks 0.50, 250 colour maps 0.15), the same bytes once read.
  They were stored since October because a 4.9 MB block was read in one frame; terwin reads 256 KB at a time since 2026-12-23 and unpacking a whole
  block takes 20 ms, about 1 ms a piece. NOT measured in the game yet: compare the frames at the terrain moves (Lugano, 120 km/h) before publishing.
- The slices' `far/` tiles (1.2 GB) were in every player's zips although the game draws the base's `farlod/l0_*` since `farFine`: they go in
  `far_<zone>_1.zip`, which stays on the draft. region_base stops when a far tile is missing. A draft with old slices still works.
- `cdae.round_directions`: normals and tangents in steps of 1/4096 (at most 0.012 degrees; measured 0.0118), the rest of the shape bit for bit: shapes
  of the zones about 19 % smaller. Rounding positions and uvs too would give 1 to 3 % more: not worth touching the geometry.
- Real zones packed again: ti_1_m1 826.6 -> 613.6 MB, ti_0_4 212.2 -> 112.9 MB, ti_m1_m1 (sliced again from its zone) 205.3 -> 48.6 MB.
  All of the Ticino, by these shares: 40.8 -> about 27 GB (31.7 without the rounding).
- **Updates:** the blocks and the far tiles cost players nothing (update file 0.6 MB for ti_1_m1: the launcher packs its own copy again). The rounding costs
  once: 175 MB for ti_1_m1, 17 MB for ti_0_4. So it goes out together with a version whose zones change anyway.
- Looked at and left out: zstd inside the .cdae (the format has it, `compression: true`) packs 13 to 40 % better than deflate on shapes, but zip_patch
  cannot make the same bytes again on the player's PC, so every changed shape would be downloaded whole; heights as two byte planes (about 1.5 GB more)
  need a loop over 1.6 million samples in Lua at each block.

## Meshes over 65,535 vertices in the finished zones of v39 (2026-12-27)

- The first swap on v39 stopped at Mendrisio, Locarno, Bellinzona and Chiasso: `level_check: mesh over 65535 vertices`. The zones came with it: 12 of 87 had
  29 such meshes (houses, walls, two collision shapes of roads). House shapes are packed up to the limit, and `lane_clear` cut its gates into them
  (`level_shapes.mended`), which adds vertices. The game's indices have 16 bits: such a mesh is drawn with torn, stretched surfaces.
- `mended` cuts such a mesh in two now (`cdae.split_oversize`, every triangle bit for bit); `swap_buildings` and the slices' `pack_region` repair
  zones that have them already.
- The zone build only WARNS about faults of level_check (zone_finish_part.yml), so "all zones ready and checked" did not say it. After a build of the zones read
  the `level_check.log` in every `<zone>_logs_<n>.zip` of the draft (by HTTP range, half a minute for all 87) before anything is made from them.
- The hand-made places on v39, `drive_check` before and after the swap (2026-12-27; same models as in version 1). New places where a line of the AI roads hits them, all left:
  Chiasso: the trees and benches of the square (tlm_845, 3.2 m) and a flower bed at 12786, -17257 (tlm_817); Bellinzona: the school of commerce stands over tlm_4024
  (10755, 22823) and steps in the old centre; Locarno: a house corner on Piazza Grande (-5982, 19690, tlm_5261) and the footpath's tunnel at the Madonna del Sasso
  (`madonna_passaggio` runs only in a full build); Lugano: the edge of a flower bed at 7008, 1507 and the emergency lane of the Civico; Mendrisio: the
  stairs of the old centre; Grancia: ramps of the car parks and tlm_1973. Verzasca: none. Moving the beds and the school's corner is work for the next round.
- `region_plan.py --add` while slices or swaps upload: 404, an asset replaced between the list and the read. Run it when no run writes the drafts.
- Two zones unpacked with a third at once filled the disk; `unzip` then waits for an answer and the check runs on half a zone. `df` first, results of such a run
  are worth nothing.
- **A player: jerks on the A2 at Lugano towards Grancia, and every texture blurred as soon as they start, the car's dashboard too (2026-12-27).** Read from two
  pictures and the text (the video's host is closed to the cloud): the blurred direction signs and dashboard fit a graphics card with its memory full; not
  measured. Shapes round the car, summed from the slices (vertices and indices, MB): A2 at Paradiso (4950, -990) 1,497, at Grancia (4590, -2127) 1,240, Lugano centre 2,882. On top 31 large atlases kept loaded (~0.76 GB) and up to 400 MB of shop signs. The preset "light" existed, but only in a
  settings file no player opens, and it kept all of that. Now: `auto` is the default and gives `light` to cards below 9.5 GB; `light` caps the houses at
  4 tiles, their details and walls too, and keeps no atlas; past 85 % of the card's memory the kept textures are let go (stream.lua watchMemory).
  The player's card has perhaps 4 GB (michi, 27.12): light keeps 1,157, 833 and 2,129 MB of shapes at the three places, too much; the preset `compact` (below 6.5 GB)
  504, 324 and 724. (The first points were guessed and lay beside the motorway:
  take test points from the AI roads, percorsi_strade.json.) Whether that fits 4 GB with the game's own share is not known. To measure on the PC: ISTRUZIONI_STRADE.md point 7. A preset's table (GROUP_R) replaces the whole default table: repeat its entries.
  The player's card has perhaps 4 GB (michi, 27.12): light keeps 752, 814 and 2,129 MB of shapes at the three places, too much; the preset `compact` (below 6.5 GB)
  270, 311 and 724. Whether that fits 4 GB with the game's own share is not known. To measure on the PC: ISTRUZIONI_STRADE.md point 7. A preset's table (GROUP_R) replaces the whole default table: repeat its entries.

## Dead ramps in Lugano, and the car park one can drive into (step `rampe_lugano`, 2026-12-27)

- A player's two pictures (Riva Caccia at the LAC, the crossing of Paradiso) showed walls and steps at the lane that `drive_check` had passed in v38
  and v39: it looks along the AI line and `EDGE` m inside the road's edge, so what stands ON the edge or on the pavement is not seen. "0 faults" is not
  "looks whole": look at renders of the main streets of the cities as well.
- Cause: swissTLM3D and the survey show a ramp under the ground only as far as it is open to the sky. The build made a pit with its walls and nothing after it.
  Such a pit is either closed (a floor of `Rampe.closed`) or gets the storey it leads to.
- `passaggi.put_down()` does the work for any place made of `Cell`s (tunnel or storey, open ramp, spiral of wedges); `Cell.floor` picks the material.
- **An open cell needs its floor cleared too** (`old`): the deck at the height of the ground takes only what stands out of it, a survey wall inside the ramp stayed.
- **Floors beside the top of a survey wall need `Deck.round = 0`**: walls are cut 0.5 m round a deck, and where the paving IS the top of a wall that leaves a ditch.
- `lugano_casino` with `--redo` also needs `lugano_indipendenza` (the step writes both groups), or the swap stops with "a file of this name already".
- Two renders of ti_1_0 at the same time ran out of memory: one after the other.
- The storey under Piazza Castello (its floor at 271.15 m, 51 bays, the pillars) is made up; the places of its two ramps are measured.
- **In the game a wall closed the south aisle** (2026-12-27): the walls of the hall of the Palazzo dei Congressi had their foot at 270 m, under the floor of the
  storey. My check had driven ONE line, along the north aisle. A storey is checked whole: a line every metre in both directions (153 lines: 26 walls before,
  none after), and every triangle of the other shapes that stands between its floor and its ceiling. `passaggi.put_down()` cuts only the generated roads, paint and
  walls: a hand-made building over a new storey ends at its ceiling in its own step (`lugano_casino.wall_feet`).
- A swap that stopped half way leaves the stand-in `.dae` files in the folder: the checks run and the render is without pictures. Read the last line of the log first.
- A scrap of yard wear (1.5 m, no collision) hangs at the mouth of the storey, 6709,1631. Cutting it with one more deck also cut the road and lowered the
  ground beside the parapet: left as it is.

### The list of the graphics cards costs ~125 ms a call (2026-12-27)

- `Engine.Platform.getGPUAdaptersInfo()` takes 103-150 ms on the main PC. The test kit read it every 2 s on the A2: all the
  frames over 100 ms of those runs (86/72/105) came 0.12-0.18 s after such a read, so they were the kit's, not the map's.
- The same mistake was in the mod: `stream.watchMemory` (version 2, never published) read it every 10 s, a jerk for every
  player. Now the list is read once, at the start, for the preset; while driving only `Engine.Render.getMemoryInfo()`, and that
  one stops by itself after a call of more than 3 ms. test_video_memory.py counts the reads of the list.
- Rule: time every engine call before putting it in onUpdate or in a test kit, and repeat a run without the kit's own reads
  before blaming the map.

## No ground at Airolo in a player's picture (2026-12-27)

- The picture, "in front of the station", shows lilac and pale green beside the road. First reading: a wrong ground texture. It is no
  texture: the house walls go on down to their feet, tree trunks end in the air, and through the gap one sees the far mountains and the haze.
  **The terrain was not drawn; the roads and houses (meshes) were.** Look for the feet of the houses before looking for a texture.
- The files are good. Zone ti_m3_7 of version 1: its 16 terrain blocks are the v38 terrain within 0.03 m, the only holes in the village
  are the 24 squares at a tunnel mouth 300 m west of the station. Version 2 has no hole at the station either.
- Before the log came the cause was not known. `apply()` gave the new .ter to the block without looking whether the file was
  whole (a full disk) or the ground there afterwards. Now `terFault` measures the file before the swap and `checkGround` compares five
  heights of the game with the file 5 frames after it; the window is made again in Lua, at most TER_TRIES times, with an E line in the log
  ("the ground of window ..."). A terrain that is in the physics but not drawn stays unseen: Lua cannot see what is drawn.
- `tests/test_ground_lost.py` (simulation only, not run in the game). Without `lupa` all the Lua tests are skipped, not failed: read the count.
- **Cause, from the player's whole log (another run, at Magliaso and Ludiano): an old Ticino server.** The signs, in this order: no zone zip among
  the `mountEntry` lines, "zone files from the Ticino server", "jump: window at ..." without "(helper)", and "car and ground (jump): car at
  z 467.0, terrain 150.0: fine". 150.0 is `z0`, the height of a sample that is 0: **the window was made of zeros.** The far ground is hidden
  under it, the houses and roads (near tiles, waited for) are there: the picture of Airolo. That run was not logged; it is the same set-up.
  - Since 2026-12-21 the game's window is 1024 samples. The server program was last built on 2026-11-01: it makes 2048 ones and writes no
    "W" in the manifest, so `helper.take` refused every one without a word, while `helper.wait` said "there".
  - The window was then made in Lua from `temp/ticino/srv/blocks`, at once, before the server had written the blocks. A missing block is
    filled with 0 and `terwin.Cache` kept "missing" for good, so the ground did not come later either.
  - `checkGround` could not see it: it compares the game with the .ter, and the .ter itself was empty.
- Now (`tests/test_late_blocks.py`, which gives 1024 empty rows of 1024 on the old code): `files.lateBlocks` knows the blocks the level has, a
  jump waits for them (SERVE_WAIT_MS), a move is held back (SERVE_HOLD_MS), a window made without them is made again when they come
  (`lateGround`), the log says that the helper or server is old, and a car over ground at z0 is a W line, not "fine". Not run in the game.
- **Still to do: build the server program again** (server/exe_stamp.txt) whenever the helper's files change: it carries its own copy of
  ticino_helper.py. The public release has no server_ticino.zip; the launcher installs in packs mode, which moves the zones into mods.
- Wrong turns: BeamNG.Earth was active in the log (rebase every 15 km) and was suspected first. Nothing in the log needs it: the ground was
  already 0 at the first jump, 2.8 km from the origin. Whether the two mods get on together far from the origin was not tested.
  A cut log hid the lines that mattered: ask for the file, not a paste. `objects.init` empties `cfg.far`: read it in `files.init`.
- Joined with the motorway fix of the same day (35603c7c): git merged one contradiction without a word. That fix drops a window job when the car
  no longer needs to move; the job that makes the ground of the PRESENT window again looked the same and was dropped every time. It now
  drops only jobs of another window (`test_ground_lost.py` and `test_late_blocks.py` see it).

## Freezes on the motorway above 200 km/h (thread "Eliminare gli scatti in autostrada sopra i 200", 2026-12-27)

- michi: freezes of 0.5-1 s now and then above 200 km/h. **The cause is the Forests, see FOUND below.** Version 1 (public) driven on the main
  PC, A2 Lugano Nord-Grancia, two passes at 215-256 km/h, no traffic, helper on, stretch already driven: 100 fps, one frame of
  103 ms each, no jump. The fix below removes a defect seen only in the simulator; it is a safeguard, not the proven cure.
- WRONG ASSUMPTION: the simulator's engine costs were taken for the game's. It made 2 pauses at 200 km/h and 4-6 at 250 (1.2-2.5 s
  each) where the game makes none; with the costs brought to the game's (cheaper shapes, Lua twice as fast) it makes none up to 400.
  Compare a simulated defect with one real drive before calling it the cause.
- The other 0.36-1 s frames of the logs of 2026-12-27 are not of a drive either: "engine Lua 770-990" is the kit putting a new
  car on the map (core_vehicle_manager lines just before), 2-4 s are the jumps of its teleports, "Render 240-450" is the first
  drawing 1-2 s after a teleport. Read the lines before a slow frame, not only the slow frame.
- Version 2, same stretch, two passes at ~225 km/h (2026-12-27): 87 fps, no frame over 100 ms, longest 84 ms.
- Traffic is not the cause: nothing in the streamer looks at other vehicles, and the AI map is off.
- **FOUND in the game (2026-12-27, version 2, A2 Bellinzona-Biasca, 19 km without a stop, median 228 km/h):** nothing over 100 ms for
  18.5 km, then 4 frames of 202-212 ms in 1.2 s, `new Forest 195-202` in the slow-frame line. retarget makes a new queue at every tile
  crossed and only the near ring gets done, so the trees left behind never went (81 -> 248 tiles; gone at once when the car stops),
  their blocks kept the 48 Forests of the pool (forest.POOL_WARM) and each new block made one in the drive, ~200 ms. Short
  tests (9.5 km) end before the pool does. Fix: GONE_MAX (a block left behind goes with the near passes, at each queue)
  and POOL_SHARE (pool empty: the block shares a Forest in use, none is made). tests/forest_behind.lua. Simulator, 225 km/h, 150 s:
  145 -> 52 tiles, same long frames; not flown yet.
- MISTAKES on the way: the growth of the tiles was seen in the logs an hour before and put aside because the fps did not
  fall: ask what a growing number uses up. A first try put the removals between the farther passes: no effect, not even the first
  farther pass is reached at speed.
- "gc full 0" in the counts line proves nothing while driving: gcpace counts a full collection only when the heap falls 20 %, and
  with live data growing it falls 1-9 % (simulator). Read "LuaGC" in the slow-frame line instead.
- To test: a stretch driven for the first time, the first load of a tree's second spelling (SPLIT_ITEMS), no helper, a long session. michi's own log is the best evidence, but the game
  keeps only four: read it before the next tests overwrite it.
- The defect (simulator): a window of 4 tiles starts to move when the car enters its last tile, 384 m from the edge (5.5 s at 250 km/h). In
  onUpdate that work came after the collision cells, the near objects, the near trees and the grass, and at that speed those
  never end. The car reached the edge, `outAt` was true and the streamer made a "jump": game paused, all made at once. The log
  line is `jump to (x, y)` in the middle of a drive. Our flights (up to 120 km/h) could not show it.
- Fix (stream.lua WINDOW_FIRST_S, WINDOW_URGENT_S, WINDOW_COL_S, WINDOW_LATE_S): the seconds to the edge at the car's speed decide who
  comes first; with no time left, files and swap in one frame without a pause. No such freeze from 200 to 350 km/h on Lugano (both ways),
  Piottino and Biaschina.
- MISTAKE of the first version: with the window first, the rebuild of the collision cells waited (150 ms after a swap, and for the
  colliders of the queue) and the car was on cells that were made but not in the physics, up to 9 s of a drive with slow Lua: on a
  bridge that is a fall, worse than the freeze. Now a hurried rebuild (objects.colHurry) waits for neither, and the window lets it
  pass. Whoever changes the order in onUpdate: count the seconds without the car's own cell too, not only the long frames.
- A frame of 0.6 s at 250 km/h moves the car more than HOP_M (40 m): taken for a teleport, it paused the game again. The threshold
  now grows with the speed and the frame time.
- What is left: with fast objects more of the near ring comes late (car's tile unfinished 13 % of the time at 250 km/h, 38 % at 350;
  3-7 % before, when the pauses made it). With Lua three times slower than luajit in the cloud, garbage collection steps make frames of
  100-220 ms while the window's files are made in Lua (the helper off) and at 350 km/h 3.6 s of 98 lack a cell.
- **A measuring script can make the stutter it measures.** 66 of 112 long frames of the test of version 2 came every 2.0 s on the
  clock: the kit's own `Engine.Platform.getGPUAdaptersInfo` (100-170 ms a call). 14 more came every 10 s: the same call in the
  streamer's watchMemory (fixed in 6eb41c3c). First look at the time between the long frames: a fixed step is a timer, not the map.
- tests/sim_stream.lua: COST (every engine call takes its time, a slow frame moves a fast car farther), ROUTE (a real road), HITCH (one
  long frame). tests/test_window_speed.py drives a made-up level at 250 and 350 km/h; it fails on the old streamer.
## The dome of Chiasso that hung in the air (`chiasso_cupola.py`, part of the step `chiasso`, 2026-12-27)

- swissBUILDINGS3D gives the wall of the round hall at (12944, -16810), zone ti_2_m3, only as a band of 3 m at the eaves, 8 m over the ground.
  The band's foot was read from the finished level and the wall goes on from there; the piers and the doors are made up.
- Walls that hang are common in the survey and nearly always right (penthouses, stair heads): a first count found 358 in this zone, 48 with nothing right
  under their foot. Only this one is large and over open ground, so it got a wall of its own and no general rule.
- **A shape drawn in level coordinates with `Frame((0, 0), ...)` gets the position (0, 0)**: render3d leaves it out, because it looks at the position. Take the frame's
  origin in the middle of the building.
- `Mesh.quad` keeps the corners as given and a wrong turn makes the wall invisible from outside: `Mesh.face` turns them by the normal.
- A trial in a shell needs the zone's environment (`MAGLIASO_ZONE`), or `LEVEL_NAME` is the one of the last zone and the step does not find the level.
- render3d draws a `.cdae` without its vertex colours: piers and doors look white after a swap, right in the `.dae` before it. The colours are in the file
  (`cdae.read(f)["meshes"][i]["colors"]`).

## AI lines beside the islands of a roundabout (2026-12-27, seen in the game test of version 2, not changed)

- At the roundabout by the LAC (ti_1_0, 6147,892) and in about 30 other places of a city zone the AI line of an arm parts into `_i1` and `_j1` ON the nose of the
  island (1 to 2 m of line over it), and both pieces end in the one node on the ring. The way from the ring into `_j1` is then a turn of more than 90 degrees
  within 6 m: a test car that follows the nodes at more than walking pace cuts over the island. The carriageway itself is wide enough and free.
- It is `islands.island_lanes` that splits so. A change needs new zones (the AI lines are part of the build): do it with the next full build. The two points: start
  the split before the nose, and join the exit piece to the ring 5 to 8 m earlier than the entry piece.
- Until then a test route goes round at a roundabout with a node of its own on the ring, not over the common node. At Bellinzona Nord (9988, 22350) the lines are right:
  the test route ran along the middle of the two-way road.

## Paradiso and Monte San Salvatore by hand (steps `san_salvatore`, `paradiso`, 2026-12-27)

- Two zones: the street station, the bridges, Pazzallo and the lake front lie in ti_1_0, Pazzallo (its 100 m margin) and the summit in ti_1_m1. Each group is built
  where its classes lie, so the same step name goes into both swap lines; `citta` stays last in ti_1_0. The mast is in MG/landmarks: slices AND base again.
- **The outline that takes the old house away must reach over what `citta` hung on it**: with 1 m round the walls the balconies, awnings and gutters of the dressed
  house stayed in the air before the new front (new block, big hotel, church: a whole yellow facade). 2.6 m took them all. In a full line `citta` runs after
  the step and skips the outline, but a swap on a level that has it needs the width.
- A mean colour that is guessed gives a wrong hue: `bld_roof_tegole` taken as (176,120,100) made red roofs teal. Measure the texture (187,176,167).
- `breno.Mesh` has no `prism`: antennas and trials use `case_kit.Mesh`. `Roof.build` wants a material of `gottardo_kit.TILE` (SHEET for metal, not METAL).
- A group that draws with `mp_kit_sasso` (SMOOTH) or `mp_kit_muro` must keep that texture in GROUPS: else the swap says "materials nobody defines" and the
  render shows plain grey.
- The DSM of the survey file has its FIRST row in the south; read upside down it gives heights that look believable.
- `np.interp` holds the end value outside its points: the track's height stood still past the last measured point. Lengthen the line first.
- A level platform beside a bend that also climbs does not work: `paradiso_riva.Marciapiede` follows the rail in plan and height, and `lay()` ends it where the bank
  rises over it, or the grass comes through the asphalt.
- `palms._place` opens the forest file to ADD to it: on a `cp -al` copy that writes into the original too. Give the copy a file of its own first (`paradiso.plant`).
- `perf_view` wants an absolute path for the views, and the environment of the zone. Look up a free place for the camera: tree crowns of the preview are solid.
- Not on the photos, made up or left: the back fronts of the lake houses, the inside of the stations; the round building behind the bank stays as `citta` dresses it.
- **An outline that reaches over a neighbour's wall opens that neighbour**: the station's outline went 1 m into the tall white house beside it, the step cut its wall
  and `citta` then dressed an open shell (window holes with the sky behind). An outline ends at the neighbour's wall line; look at the houses beside it after a full
  line with `citta` last.
- Roofs without walls in a render of a folder in which `citta` is still running are only the unfinished swap: wait for the end of the log.
- The platform's lift tower stood in a small access road (a `wall` of `drive_check`): compare its events by road and place before and after, not only the counts.

## The service areas of the A2 by hand (`aree_a2.py`, `_kit`, `_bellinzona`, `_coldrerio`, 2026-12-27)

- Four areas in one step: Bellinzona Sud (northbound, with the hotel, ti_1_2), Bellinzona Nord (southbound, ti_1_3), Coldrerio west and east (ti_1_m2). Each has its
  own group `aree_a2_<name>` and is left alone when its shape is there. `Pianta` gives a building its own plan, so one drawing serves the twins.
- **"The AI roads are fine" does not say that a player gets in.** drive_check found only a `void` of 6 m on the entry ramp of Coldrerio west (9154, -15512). In fact the
  right half of the ramp stood 0.8 m lower and then hung open over the way out, just where the lane runs on OpenStreetMap; the AI line of the build runs 6 m beside it. A flood
  fill of what a car 2 m wide can reach (0.25 m cells, collision faces 0.25-1.9 m over the floor, steps over 0.3 m) from the pumps out to the motorway shows such a
  thing on one picture. `aree_a2_kit.soletta` closes the hole with a slab (`RAMPA_O`); its heights are the ones of v39: measure them again when ti_1_m2 is rebuilt.
- **Look for what is left of the old building**, not only at the new one: corners outside the new outline (0.5 to 3 m), a parapet hanging in the air. List the
  faces of `bld_*` and `relief_*` within 4 m of the outlines and give `impronta` a box (`vecchi`) for each. A big wall face whose middle lies under the height range of
  the building stays too: start the range at the foot of the terrain.
- A survey roof under trees can take the crown for the roof: a hut of 6 x 8 m at Bellinzona Nord was a tower of 20 m. It is taken out.
- Atlas: cells are 4 px apart on opaque WHITE, so cut-out letters got a dotted line at their edge. `aree_a2_kit.atlante` puts 6 clear px round
  them, and lays the pictures down by height (the atlas packs in rows: unsorted, 40 % of it was empty and it overflowed).
- `Mesh.blob` wants a random generator with `random` and `standard_normal`: a stand-in for a smooth ball needs both.
- The solar panels of the lorry canopy lay across it: the axis was typed with the wrong sign. Take directions from the outline, not by hand.
- drive_check of three whole zones takes 4 minutes, nearly all of it on roads far away: for a place by hand look at a box round it.

## The airport of Lugano at Agno (2026-12-27, step `aeroporto`; renders and tests only, not seen in the game)

- What it is: `aeroporto_pista.py` (one slab of 87,755 m2 with its paint), `aeroporto_case.py` (terminal, tower, hangars, masts, lights, fence),
  `aeroporto_aerei.py` (planes, tanker, tugs), `aeroporto_dati.py` (writes `dati/aeroporto.json` and `.npz` from the survey), `aeroporto.py` (the step).
  It works in the zone ti_0_0 and in the Malcantone, where the airfield was a bare meadow. No AI roads on it.
- The asphalt is a mesh, not terrain (1.5 m squares cannot hold its edge): the terrain goes 0.14 m under it and 0.04 m under its edge. Measured on both
  levels after the swap with 34,000 points: nothing pokes through (at least 3 cm), edge step 4 cm. At (3341, 1641) the slab's corner is 0.4 m under a bank.
- **The paint is cut on the triangles of the slab and lies 2 cm above them**: no decal, no fight with the slope, 27,000 triangles.
- `site_photos.ortho` tiles are web-mercator boxes slightly turned in the level frame: pasted straight they are metres off over 400 m. Warp each tile.
- Street photos: none exists of the terminal. Mapillary returned nothing for boxes of 150-170 m, KartaView has a certificate error, Panoramax answered 429
  to 100 m squares and its 350 photos are all on the motorway. The facades come from Commons aerial photos and the orthophoto: guesses at eye level.
- The OSM point of the tower was 3 m off: take towers and masts from the surface model (`swissSURFACE3D`).
- A board as low as the eave was hidden behind the eave and the door rail: put a sign in front of everything that sticks out (0.44 m here).
- `run_step(wide=...)` takes group names that must exist in the level: list `main/MissionGroup/props` first, invented ones are ignored silently.
- `stazioni_sotto.clear(..., terrain=False)` cuts the old paving, paint and walls and leaves the terrain to the caller.
- A translucent colour without a picture is drawn opaque by render3d: the dark patches of the runway are opaque asphalt now.
- `Terrain.height` of stazione_ponte_tresa takes one point and needs `lay` first; to check a finished level interpolate `Terrain.window`.
- **The first fence crossed four lanes** (tlm_1766, tlm_4766, tlm_959, tlm_5622; found by `drive_check` in the joining thread, not by the renders): it was
  drawn by eye up to 10 m outside the real one. Now traced on the orthophoto and kept 0.6 m off every AI road's edge. A fence, wall or parked car made by
  hand: compare it with the DecalRoads of the level, and run `drive_check.py` on the bare level and on the swapped copy before handing over.
- After changing an outline in `aeroporto_case.py` write `aeroporto.footprints()` into `dati/luoghi_ticino.json` again (a test compares them).
- `swap_buildings.py --redo` does not know the shapes in `aeroporto_pista` (they are road items): swap from the last full build.
## The arena of Ambrì and the old aerodrome by hand (2026-12-27, step `ambri`; renders and tests only, not seen in the game)

- `ambri.py` (arena, platform, stairs, mast on the motorway, 12,000 triangles) and `ambri_campo.py` (runway 1,970 x 40 m, taxiways, driving yard, 22,000 triangles),
  zone ti_m2_7: `swap_buildings.py ROOT --steps ambri`, 16 s. Photos: `docs/ambri_foto.md`. ASSUMED, no free photo: the south front and its lettering.
- **The crops of `site_photos.ortho` are turned by about 0.9 degrees against the level**: they come from web mercator tiles, `ortho.json` gives level coordinates
  for the corners as if the picture were square to them. In the middle nothing shows; at the edge of a 480 m crop a point is 4 m off, and the runway jumped by 7 m from one crop to
  the next. The right way: level point -> LV95 -> EPSG:3857 -> pixel, with the crop's corner = the smallest x and the largest y of the four corners in EPSG:3857, and
  2 * 20037508.34 / 256 / 2^zoom m a pixel. Then crops fit together to a pixel. Up to about 100 m of side the error is under 1 m.
- The survey's surface model (swissSURFACE3D) is of the building site: no arena in it. Heights came from swissBUILDINGS3D in the level and from photos.
- **The survey knows no runway**: OpenStreetMap's `aeroway` is not read by the pipeline, the level had a meadow. Locarno and Agno: check theirs.
- Large paving as a mesh over the terrain (`campo.ground`, `campo.drape`): smooth the terrain inside the area only (its steps are 3 cm here), lay the mesh 3 cm over that, put the
  terrain 6 cm under the mesh. Checked at random points of every triangle: 5.9 to 7.7 cm between the two everywhere, the ground comes through nowhere. Paint is cut along the
  triangles of the mesh and lies 1.2 cm over them.
- Such a mesh goes in pieces of 384 m, like the street shapes: the streamed level loads by the place of a shape, one 2 km long would be missing at its ends.
- Streets that cross it keep their own mesh: `dati/ambri_campo.json` holds their area (read from art/shapes/roads of the zone), the paving leaves it out.
- `MAGLIASO_ZONE` is the PATH of the zone's json, not its name (ConfigError). `luoghi` needs cv2 (`pip install opencv-python-headless`), or the swap stops at the import.
- A release asset that is still uploading downloads as a broken zip: look at `state` (`uploaded`) first.
- The workflow's third set of photos (`foto_ovest`) never got to the release although the run ended green: its loop only warns. Look at the list of assets, not at the run's colour.
## Montebello and Sasso Corbaro (step `castelli_bellinzona`, zone ti_1_3, 2026-12-27)

- The survey's outer walls are right and stay as the base: `castelli_kit.take_stone` takes them out of the luoghi shape, the parts put them back with
  the castles' own rubble texture (`again`), and gates, towers, keep, corbels, merlons and courts are modelled on them. Merlons of the old shape are
  components of exactly 14 triangles: their bounding box does not tell them (a rotated one is up to 1.65 m long).
- `bld_roof_tegole` in a castle is both a real roof and the sloping top of a wall: told apart by polygons at Montebello, by height at Sasso Corbaro.
- Windows, shutters, gutters and flower boxes on a palace come from buildings/relief, details and extras, not from luoghi: cut there too, or a castle has geraniums.
- The path network had put concrete parapets (`mp_bridge_parapet`) before the medieval gates; the two decks are planks now, at the same height.
- Textures: straight courses look like tiles and the big gneiss blocks of luoghi are out of scale. What works is a flattened Voronoi with warped edges, and
  noise that wraps (`clouds`), or the tile shows its seams. The first limewash was too yellow and had too much contrast.
- **Two walls that cross poke out through each other**: the side walls of the passage began 0.3 m behind the front and have a depth of their own, so strips of
  limewash stood on the terrace front and across the sign. Look at every door from both sides, close up.
- **The ground of the level came through the floor of the passage and lay green in the court** (460.8 to 461.0 m against a floor at 460.92). A floor laid on
  terrain that is not flat follows it (`Ground` at the corners of a 1 m grid, 35 mm up), it is not one flat slab.
- The Mapillary compass was 10 to 13 degrees off and the positions metres: camera found again from known corners before measuring.
- `foto_libere` found no Commons photo for Sasso Corbaro (cause not looked for); the category of Montebello gave 150.
- Pipeline modules in a shell need the zone's variables first (ConfigError MAGLIASO_ROOT otherwise), pytest needs them NOT set (test_luoghi fails).
- Checked on the finished zone with `swap_buildings.py` (about 50 s): renders, `level_check` (no fault), 960 rays at 1.2 m (no invisible wall), the four
  passages of the two castles free at 1.3 m. NOT in the game. Merlons and rails are partly in the shapes without collision.

- 2026-12-27: a swap with `entrance_signs` alone ended red after its zip was already on the draft: swap_buildings.py wrote its report only for hand-made steps
  and the workflow uploads it. Now the report is always there. A step tried only together with others in a copy has not tried the workflow's last steps.

## Giornico by hand (2026-12-27, step `giornico`, zone ti_0_6; renders and tests only, not seen in the game)

- Pieces: San Nicolao (`giornico_nicolao.py`), the two medieval bridges and the stone arches of the Via Stazione bridge
  (`giornico_ponti.py`), the chapel at the west bridge and
  the grotto's terrace (`giornico_isola.py`), 19 houses on the survey's outlines and roofs
  (`giornico_paese.py`, rows of a table as in Airolo), shared textures and `Casa` (`giornico_kit.py`).
- OpenStreetMap has the two bridges' names the wrong way round: the one beside the chapel (west) is the narrow one, the one to the
  village (east) the wide one (IVS TI 402.3). Check a bridge by its place in the survey, not by its name.
- OpenStreetMap has `building:colour` and `roof:colour` on most houses of Giornico; the level's own houses do not use them and had
  loud oranges where the village is grey stone and cream. Look for these tags before asking for photos.
- A bridge whose paving carries AI lanes keeps the level's paving (`ROAD = False`): only what lies under it and the parapets are cut,
  by height against the deck, and the new walls follow the measured edges.
- A fault of the zone, not changed: at the village end of the east bridge the old deck ended 1 m over the cobbled street, which is
  0.7 m lower in the level than in reality. The new deck comes down to the street in its last 6 m (20 %).
- `House.base` with a height over 2 m took its lower edge from the highest ground: on a street that falls a strip of wall showed
  under it. The house of Giornico takes the lowest ground.
- The first shapes were made before the photos came, from the survey alone: right in place and height, wrong in kind (the Via Stazione
  bridge has open round arches over its two spans and an iron railing, not solid walls; the west bridge is one flat arch of 20 m with
  a small one beside it, not a half circle; the grotto is plastered, not of bare stone). The survey does not see what is under a deck: wait for a photo.
- The chapel first stood the wrong way round: the survey gives its roof, not which end is the room. A photo with a known direction settled it.
- White boulders fill both arms of the river. `giornico_sassi.py find` reads them from the orthophoto (pale grey patches, middles of
  the distance transform, only where the ground is within 2.4 m of the lowest within 22 m) and lays BeamNG's rocks. With a radius of 9 m
  the test took roofs and roads far from the river for the river bed.
- `perf_view.py` drew no rocks at all (they are the game's models): it draws the boulders as grey lumps now.
- `lavertezzo_kit.materials` leaves out the slate (`_scaglie`): a House of Airolo with a SLATE roof has a material nobody defines there;
  the swap stops and says so. `bld_roof_tegole` tinted dark grey turns blue, because its own picture is less red than its mean says: tint it brown.
- A photo job over a village of 330 m radius with every panorama in four views ran for more than 25 minutes with nothing to show
  until its end. Ask for small places (60-90 m), one zip each.

## Mogno by hand (step `mogno`, zone ti_m2_6, 2026-12-27; renders and tests only, not seen in the game)

- `mogno_chiesa.py` (church, court, square, garage mouths opposite), `mogno_case.py` (45 houses on the measured roofs, torba, mill, shed), `mogno_kit.py` (textures).
  62,000 triangles, `swap_buildings.py ROOT --steps mogno`, 30 s. Photos: `docs/mogno_foto.md`. ASSUMED: houses no free photo shows have the look of their
  neighbours (logs on stone, limewash, piode). The inside of the church is not made.
- The first coordinates of the church were a guess, 730 m off: read the place from the level or OpenStreetMap first.
- **Brown spikes through roofs.** A wall takes its height from the measured roof, and the survey has slivers steeper than any slope (ridge caps, bevels at the verge): a wall up to
  the plane of a sliver stands metres over the roof. Failed: dropping the slivers alone (the walls then took the height 0.3 m further in and stood out along the eaves).
  Right: `Tetto.z` asks only triangles wide enough and goes on with the nearest slope up to 0.3 m outside; `test_no_wall_stands_through_its_roof` watches it. Look at
  roofs from above and close: from the street these looked like stove pipes.
- `slopes()` drops ridge caps (narrow strips a hand above a slope). Its first version also dropped a real small slope: only strips narrower than 0.35 m now.
  A measured roof can leave a corner of the outline open (house 27): `filled()`.
- **Leftovers of the old houses stand further out than the walls**: roofs on posts 2 to 4 m out. The cut is 1.9 m round the outline, `WIDE` gives more to six houses, `KEPT` spares
  an annex that has no house of its own. Search the swapped level for connected pieces near the outlines; do not trust the pictures.
- `stazioni_sotto.lower_terrain` leaves ground that lies more than 2 m over a floor (a cliff is meant to stay): a deck dug on purpose sets `carve`.
- The passage beside the church kept its grass because the outline cut did not include it: every floor belongs in `outline()`.
- `drive_check` found the stone oven of house 12 in a lane (-16672.8, 48590.4); no render showed it. Moved. After the last change: 0 faults of every kind.
- The level's piode and dry wall textures looked blue and tan here: own grey ones. Limewash with strong bare spots looks like a cow: few, faint, no large repeat.
- PIL's `regular_polygon` needs Python ints, not numpy ones.

## Santa Maria degli Angeli and Alpe Foppa on Monte Tamaro (step `foppa`, zone ti_0_1, 2026-12-27; renders and tests only, not seen in the game)

- Files: `foppa_kit.py` (walls with holes, round walls `bent`, arches `voussoirs`, porphyry), `foppa_chiesa.py` (walkway, stairs, cylinder, square), `foppa_case.py`
  (station, restaurant, terrace, meadow), `foppa_figure.py` (signs), `foppa.py` (the step). About 40,000 triangles. Photos: `docs/tamaro_foto.md`.
- It runs AFTER `tamaro_linea`: the ropes come in at 1,527.7 m, so the open bay of the hall starts lower (1,524.2) than on the photos, or the cabins hit the wall.
- The level's paving (`road_m3_*`) and up to 0.5 m of ground stood over the new square. Paving alone is cut with `stazioni_sotto.clear(terrain=False)` (FLOORS), the
  ground with `terrain=True` (SUNK); the two need different outlines, the ground cut must stay inside the walls or the 1.5 m grid dents the meadow outside.
- For the same reason the passage under the walkway does not dig: its floor follows max(design, ground + 0.06).
- **`Side.rims` lays the texture along the edge**: on upright ends of a wall the stone courses stood on end. `foppa_kit._edges` uses the height there. Look at
  the ends of piers and at door jambs in a close view, a view from afar does not show it.
- A box with `skip=("-z",)` that sticks out over a wall is seen from below: the covering stones of the stairs seemed to float over a gap.
- A curved wall cut at a floor height keeps a rim there: cut 6 cm under the floor, or a strip crosses the paving.
- An outbuilding of the old station stayed beside the new one: the outline that takes the old houses away reaches 9 m further (OLD).
- The orthophoto leans (1 degree, 1.3 m) against the survey up here: the frames are fitted to the surface model, not to the picture.
- Commons answers 429 when one job makes every search: the job hung for 9 minutes. One search per job of a matrix took 2 minutes (`foto_tamaro.yml`).
- Not on the photos, made up: the inside of the station, the rear of the kitchen. Church inside: closed door, not modelled.
## Faido by hand (step `faido`, zone ti_m1_7, 2026-12-27; renders and tests only, not seen in the game)

- `faido_paese.py` (table of the ordinary houses), `faido_case.py` (timber houses, public buildings, square), `faido_chiese.py` (three churches), `faido_kit.py`
  (log wall, setts), on the classes of Airolo and Biasca. 94 buildings, 240,000 triangles, `swap_buildings.py ROOT --steps faido`, 50 s. Photos: `docs/faido_foto.md`.
  GUESSED: the colours round Piazza Franscini (only black and white pictures of 1988/98 were found).
- **Look at the roof of the survey before adding a gable or a dormer.** The Casa comunale got a second gable beside the one swissBUILDINGS3D already has, and its walls had
  a jog of 0.2 m that split one front of 19.5 m in two. Draw the roof triangles with their heights in a plan first; put the drawn face 0.3 m in front of the survey's.
- The survey's wall ring can stick out of its own roof (house 280, 0.55 m2): cut it with the roof polygon. `test_walls_stand_under_the_roof` finds it.
- A place box in `zone_steps.PLACES` must hold every house of the table: two houses added late lay outside it; the test of the place says so.
- `case_kit.run_step` takes the first point of every building's `outline()`: a prop with an empty outline stops the swap (IndexError). Give it a small disc.
- `biasca_paese.House.outline` used the frame of Biasca for every village: it uses the house's own now.
- `Ground` is in `breno`, not in `da_renato`. The crossed log ends in the middle of a timber front ran over the middle window: left out where a window is.
- The first square of photos held no picture of the piazza: compare the photo positions with the map before starting to model.
- Checked: `drive_check` before and after (the same events), 1,620 level rays from 18 points of the street (no invisible wall), `level_check`, pytest.
- See in the game: the way past Tavolini and gazebos before the church, the pavement of the square, fps on the piazza.
- A kink of a few centimetres in a wall ring left a bright slit between the log walls that stand out (house 169): simplify the ring of a timber house (0.35 m).
- `test_melide.py::test_the_park_builds_with_its_pictures` fails on plain `ticino` too where numpy no longer takes 2D vectors in `np.cross` (found here, not changed).

## Centro Serfontana at Morbio Inferiore by hand (step `serfontana`, zone ti_1_m2, 2026-12-27; renders and tests only, not seen in the game)

- Files: `serfontana_centro.py` (mall, tower, roof car park, ramp), `serfontana_silo.py` (four storeys, two spirals), `serfontana_piazzale.py` (footbridges, trolley
  shelters, chargers, old filling station, a lane), `serfontana_kit.py`, `serfontana.py` (the step). About 41,000 triangles. Photos: `docs/serfontana_foto.md`.
- **Ask for the look before modelling a place that was renovated lately.** The free photos (up to 2025) show the white and black centre, the renovation of 2026 made it red
  with a green net. The white one was built first and thrown away (it is in git, commit aa1feba7).
- **Take the zone from the coordinates, not from memory**: ti_2_m3 (Chiasso) was assumed, everything lies in ti_1_m2.
- Drive a car's box (1.9 m wide, 1.95 m high) along every way of a car park, in both lanes. Renders looked right while the red wall stood 0.8 m high across the roof ramp;
  with the wall cut a hole of 1.8 m showed beside it, because the ramp meets the roof at a slant. `test_a_car_gets_from_the_ramp_onto_the_roof` watches both.
- A new slab that joins an AI lane must stay on the ground as far as that lane goes: `drive_check` before and after found a step of 0.6 m on tlm_7851.
- The old footbridges of the build were solid walls across the lanes under them, and the ground there is up to 1.7 m too high: the decks went up to 256.05.
- The kit's ground function reads the paving too, so under a bridge it gives the old path on top: use `breno.Ground` (bare terrain) there.
- OpenStreetMap's outline lies a few metres off the aerial photo: pieces of the old mall, tower and car park stayed. Outlines that only cut (`VECCHIO...`) take them;
  list the leftover triangles inside the area of the place, do not trust the pictures.
- **White strips round an opened terrain were only in the render**: `perf_view` painted the vertices beside a hole white (fixed there). The rim's colour was changed first, for nothing.
  `ground_colours` gives multipliers of `steep_skin.TEX_MEAN`: on a white texture multiply by TEX_MEAN, not by 255.
- survey.npz rows start in the south: index (y - y0) * 2. Read upside down it gives plausible but wrong heights.
- BUILDINGS: the frame is the sixth entry (index 5). `lugano_sud_kit.totem` boards are (foot, height, cell, share). A picture on a floor is mirrored when its uv run the other way.
- Newspaper sites answer 403 through the proxy: a workflow on GitHub fetches the pages. A release asset can be listed while it still uploads: ask for `state == "uploaded"`.
- `swap_buildings.py --steps a b` takes spaces, the line in `swap/list.txt` commas.
- A block on the roof that stands on the outer wall had no wall of its own there and one saw inside; the outer wall stops at the parapet. `test_the_blocks_on_the_roof_are_closed`.
- Estimates: the renovated look follows the project's pictures, not photos of the finished building. Left out: the lower hall in the north, the Tesla chargers.
- See in the game: the ramp and both spirals, driving under the footbridges (2.2 m), the climbers' fps, the night lamps.

## Corippo and Sonogno by hand (steps `corippo` in ti_0_3, `sonogno` in ti_m1_5, 2026-12-27; renders and tests only, not seen in the game)

- What: 104 and 232 houses, every one in the outline and under the measured roof of swissBUILDINGS3D; grey gneiss, roofs of piode, white frames, wooden
  balconies. By hand from photos: in Corippo church, bell tower, house of the burghers, inn; in Sonogno church, bell tower, museum (old and new), oven,
  the shop with the outer stairs, inn, square. No free photo shows most of the other houses: they get a look drawn by their number (`Casetta`).
  Only shapes: no ground, no road, no AI.
- For the next stone village: `rustici_kit.py` (class `Rustico`, `village()`) and `pietre.py` (the stone pictures, moved out of `mogno_kit.py`); a village
  is a TABLE of what differs and the classes of its landmarks.
- **An overhang that was never built.** `airolo_kit.Tetto.z` answers up to 0.3 m outside a roof, and `Survey.build` looks 0.25 m out for "another
  roof" and leaves the eaves out where it finds one: it always found the roof itself. `Lose.z` answers up to 0.12 m only. Mogno still has the fault.
- A house beside the bell tower was given the tower's roof triangles and a wall up to them: TABLE key `tetto` (triangles above that height are not its
  roof). Look for a wall far higher than its eaves where a tower touches a house.
- A coursed stone picture looked like bricks from a car: dry-stone walls are cells (`pietre.secco`), not rows.
- A house under a single slope has no gable: with a wooden gable it got a whole wooden wall (`Rustico.half`).
- **Huts without a building number stay behind** (a yellow hut on Corippo's path, a red tiled one beside Sonogno's oven): the list of houses came from
  the building numbers. Afterwards list the roof triangles left in the village's box and give the pitched ones an entry too (20 of them, numbers 900
  and up). The first run of that list missed some: its height limits cut off the houses at the edge.
- The square's setts lie 3.5 cm over the road's surface. Where the ground is over that surface they came out in green slivers: such cells are left
  out, with 0.6 m round them. The test then showed that the coloured round in the middle did not follow the same cut.
- A test must fail on the fault it is for: the first two tests of the overhang (share of points outside the walls, largest reach of each house) passed
  with the fault put back in. Try each new test on a copy with the fault.
- A plank that hung in the air before the oven was a flower box: the render's camera stood inside a house. Check the camera's place before looking for
  a fault.
- `swap_buildings.py --steps` takes names with spaces between them; the comma form of the swap line is the workflow's.
- The first middle of Sonogno was 130 m off: take the village from the outlines, not from a map name's point.
- Not ours, left as it was: a small grey pyramid on the pavement of Corippo's square (-2650, 27070), there before too.
- Checked: `drive_check` in the box of each village before and after (0 events), `level_check` (no fault), tests. Triangles, near and far detail:
  63,700 + 48,800 and 155,900 + 172,400.
## Bosco Gurin by hand (step `gurin`, zone ti_m4_4, 2026-12-27; renders and tests only, not seen in the game)

The church with its tower, 191 houses and barns, the row of stables at the river, the chapel. Buildings only, about 217,000 triangles, 60 s.

- **A photo job that asks for too much gives nothing for a long time.** One job with a radius of 230 m, broad searches and every panorama ran over 20
  minutes without a file. Two jobs for one place each (radius 60 to 70 m, no search words) gave their zips in 1 to 2 minutes. The third, with a whole
  Commons category, had not finished after 20 minutes: ask for a category in a job of its own and do not wait for it.
- **OpenStreetMap misses buildings.** Barn 200 and the stables 203 came out of the survey: roofs over the ground that no outline covers. Look for them
  before calling a village complete.
- **A road can go through a building.** The road to the other bank passes under the roof of the stables (in OSM a short way with `tunnel=yes`). The first
  version closed it with a wall. The renders did not show it, `drive_check.py` did (2 events `wall`): run it before and after also when only buildings
  change.
- **Another village on the same classes:** `mogno_case.Baita` read Mogno's table from the module. It is now `TAB`, `WIDER`, `SPARED` and `SEED` of the
  class; `zones(s)` lets a village add its own bands (boards in the gable, a plinth along the ground).
- **One plinth height for a whole house** made the lower storey of the plastered houses on the slope bare stone. The plinth is taken for each wall.
- **Remnants of the old houses** lie outside the outline plus 1.9 m where the build had joined an annexe (yellow strip by the houses 152 and 153). To find
  whose a coloured piece is, send a ray through the pixel of the render and ask every shape.
- **Left as it is:** the big mossy boulders between the Ferder and the village are only mounds of the terrain; the lanes keep the build's grey instead of
  slabs of granite.
## The Brissago islands by hand (step `brissago`, zone ti_m1_2, 2026-12-27; renders and tests only, not seen in the game)

- Files: `brissago_villa.py` (villa, terraces, greenhouse, wheel garden, sail bastion, boathouse, moles, landing stage), `brissago_parco.py` (Roman bath, pergola, hut,
  lake walk, bastion with the well, kiosk, basin), `brissago_isolino.py` (Sant'Apollinare, custodian's house, kitchen garden, breakwater), `brissago_kit.py`, `brissago.py`
  (the step). About 61,000 triangles. Photos: `docs/brissago_foto.md`.
- **Trees the level took for houses**: a pink house by the bath and a tile tower by the villa stood where the survey has only tall trees. Outlines that only cut (`OLD`) take
  them. The first outlines were too small and left a second house inside the custodian's, a plinth on the lawn, a wall by the kiosk.
- **Ask the level what a strange piece is, do not guess from the render**: a script that lists group, file, material and height of every triangle in a small box (over the
  .cdae files, with `swap_buildings.corners`) named in 1.5 s what stuck out: gravel of the old path 0.9 m under the bastion, old walls under the landing stage,
  `mp_hard_asphalt` behind the villa. Reading only .dae finds nothing on a finished zone and gives no error.
- `stazioni_sotto.clear` cuts what lies under a floor, not the edge of it that sticks out beside: take those with `take_ground` on the floor grown by 1.8 m.
- New walls that stand in the lake need the old shore before them taken out (`shallows()`), or mounds of the terrain come out of the water in front of them.
- The paths of the park were drawn as asphalt: taken out and written again as gravel at the same height.
- `gandria_riva.boat` draws in the material `mp_<group>_calce`: a group that uses it must define it (the swap says "materials nobody defines").
- `lavertezzo_kit.muro` returns (colour, normal map), not one picture.
- An inner ring made with shapely `buffer` can turn the other way round: `gk.ccw` it before pairing it with the outer one (the bastion's gate opened to the lake).
- Photos: eight jobs of one matrix that each create the release made **two drafts with the same tag**; create it in a job before the matrix. Commons answers errors inside a
  200: `foto_libere.ask` tries again. KartaView costs 2 minutes a job (TLS), `ORTHO_HALF` 0 skips it. The 1600 px copies were too small to count the windows: `FOTO_SIDE`.
- `perf_view --views` wants a list of {name, eye, look}; its trees are plain blobs that hide the houses: look at the buildings with `--no-forest` first.
- ASSUMED: the rear of the villa, the inside of the walls of the Roman bath and the sheds of the smaller island follow the aerial photo and the heights, no free photo
  shows them. Colours of the villa from photos of different years. The botanical garden is planted with the level's own plants, not species by species.
- The islands have no road: a player gets there only with the free camera or by placing the car (F7).
- See in the game: walls of the lake against the water, the translucent roofs of greenhouse and pergola, the palms, collision of moles and stairs, fps from the villa.
## Foroglio and its waterfall by hand (step `foroglio`, zone ti_m3_5, 2026-12-27; renders and tests only, not seen in the game)

- `foroglio_case.py` (45 houses on the measured roofs, oratory, sheds, two boulders), `foroglio_piazza.py` (square, lanes, bridge railing, terrace, walls), `foroglio_cascata.py`
  (rock, falling water, stream, mist), `foroglio_dati.py` (survey -> dati, once), `foroglio_kit.py`. 118,000 triangles, 67,000 of them the rock; `swap_buildings.py ROOT --steps
  foroglio`, 45 s. Photos: `docs/foroglio_foto.md`. ASSUMED: the houses not in `foroglio_case.SEEN` look like their neighbours.
- Reused by class attributes: `mogno_case.Baita` (HOUSES, YARDS, KEEP, SEED, FLOWERS, `zones()`) and `lavertezzo_gola.Gorge` (AREA, AT, STEEP, RIM, weight, `read`, `along`,
  `colour`). Lavertezzo's meshes are byte for byte the same after it (md5 of the .dae before and after): do that check after every change of a shared class.
- **A cliff is not a gorge.** With the height error of Lavertezzo a wall of 100 m would be cut into the finest triangles everywhere: the error counts times the upward part of the normal (`weight`).
- **The survey reads falling water as rock**: spikes 10 m high along the fall. A grey opening (5.5 m) beside the axis takes them out, and the rock is held 0.6 m behind the water
  (`test_the_water_runs_down_over_the_rock`).
- The orthophoto drawn out over steep faces gave white and dark smears: everything steeper than STEEP 0.84 has the drawn gneiss. Its colour first came from the orthophoto too (green
  and white stripes from the lip to the foot): now patches of grey and ochre from a noise in space, wet and dark near the water. The banded gneiss of Lavertezzo looked like layers of
  slate on the boulders: own picture without beds (`parete`).
- **The level lays asphalt round every house of a village without roads.** `old_yards` takes it out together with the old garden walls; look at a lane from eye height, from above it is not seen.
- The white parapets of the level's bridge: some of their triangles reach from the coping to below the roadway, a rule "middle above the roadway" leaves them. The rule needs two cases.
- Beam ends under steep eaves came out through the roof (Mogno's are flat enough): `Rustico.rafters` follows the slope.
- Two lanes read from the orthophoto by eye ran through houses: check lines against the outlines (`test_the_lanes_stay_out_of_the_houses`).
- Small old houses of the level stayed beside the new sheds (they are in no list of `airolo_misure`): list what is left of `buildings/` in the village after the swap.
- An attribute named like a method (`self.front`, a vector set in `__init__`) hides it: "tuple is not callable".
- `ter.height()` of `stazioni_sotto.Top` only answers inside its own box: read a wider area with `Terrain.window`.
- The survey's half metre rounds the blocks below the fall into waves: 266 of BeamNG's own rocks (forest items, `blocks`) lie on them. render3d draws them as pale lumps, in the game they are rocks.
- `read` became a method of `Gorge`: `test_lavertezzo.py` still called the module's function and failed. After moving a function grep the tests too, not only the pipeline.
- NOT KNOWN: whether the game slides the water's pictures (`animFlags` 1, `scrollDir`, `scrollSpeed`: Torque's names; the vanilla materials in dati show only `animFlags` 16, the docs say
  animation is "not fully supported"). If not, the water stands still. Look also at the order in which the three sheets of the fall and the mist are drawn.

## Three villages on one house class, made at the same time (2026-12-27)

- Bosco Gurin and Foroglio were made in parallel and each made `mogno_case.Baita` reusable in its own way (other attribute names, another
  `zones` hook): both merged alone, together they did not. Joined on one set: `TAB, WIDER, SPARED, SEED, FLOWERS` and `zones(s, z0, zb, fc, foot)`,
  which returns all the bands (a village adds to `super().zones(...)`). When several threads get villages of the same kind, make the shared
  class ready first, on `ticino`, and name it in their task.
- Conflicts in luoghi_ticino.json: "keep both sides" leaves out the comma between the two last entries; load the file with json after a merge.

## Riva San Vitale by hand (step `riva`, zone ti_1_m2, 2026-12-27; renders and tests only, not seen in the game)

- Files: `riva_battistero.py` (baptistery, court, yard, garden wall), `riva_chiese.py` (San Vitale, Santa Croce), `riva_paese.py` (72 houses, 14 of them with a class of
  their own), `riva_piazza.py` (paving, bollards, lamps, tables), `riva_kit.py` (textures), `riva.py` (the step). 191,000 triangles, half of them details. Survey:
  `dati/riva_case.json`. Photos: `docs/riva_foto.md`. Swap about 80 s. No terrain, AI road or marking is changed.
- **A new paving 0.045 m over the ground was not to be seen.** `Ground` gives the terrain; the asphalt of a finished zone is a mesh 0.04 to 0.09 m over it, its worn patches
  reach 0.10, the raised pavements 0.18. Measure what lies on top (`level_shapes.pairs` over a grid of points) before choosing a height: 0.115 m here (`riva_kit.TOP`,
  `riva_kit.pave`, which also closes the edge).
- **The level's raised pavements ran into the square as grey wedges.** `run_step(wide=("roads/sidewalks",))` with a building that has `WIDE = True` and its own `ZLO`/`ZHI`
  (270 to 273.2: nothing but the ground floor of the street) takes them out. **There is no asphalt under a pavement**: the hole showed the terrain with a dark
  edge. `riva_piazza.GAPS` closes the five holes with the level's own `mp_road_asphalt`; the outlines came from pavement minus road surface.
- Low walls of the level stood across the yard and the new cobbles: `wall_outline()` of the baptistery takes them out.
- `gottardo_kit.MEAN` has a colour for the roof tiles darker than their picture: ask with `riva_kit.tegole()`. `Mesh.tube` takes one radius, not a list.
- Yellow walls turned lemon green in the render: blue under 125 is too little for plaster in the shade ((240, 204, 134) looks like the ochre of the photos). An arc under
  two eyes on a door knocker makes a smiling face: draw the whole ring.
- `drive_check.py` on this whole zone takes over two minutes: filter its stations and rows to the village (a wrapper that replaces `stations` and `read_rows`).
- `faido_kit.LEGNO` needs the picture `legno` in the step's files: `faido_case.bench` was replaced by a bench of the step's own ("materials nobody defines").
- The survey's wall ring stuck out of the roof here too (house 170, 0.7 m2): cut in the data.
- OpenStreetMap has no outline of the red house beside the town hall (number 300): drawn from the aerial photo.
- Checked: `level_check` (no fault), `drive_check` round the village before and after (no event), 780 rays from 13 points at 1.2 m (no invisible wall), pytest, ruff.
- GUESSED: backs of the houses, courtyards, roofs' chimneys; the house behind the scaffolding of 2017. See in the game: the lamp and bollards at the edge of the paving, fps on the square.

## Manno by hand (step `manno`, zone ti_0_0, 2026-12-27; renders and tests only, not seen in the game)

- Files: `manno_cantonale.py` (62 buildings, one row of `BLOCKS` each: storeys, window strips, bands, joints, roof edge, signs), `manno_paese.py` (San Rocco, 98 houses of the
  core), `manno_strada.py` (globes, totems, flags, fountains), `manno_kit.py`, `manno.py`. Survey: `dati/manno_case.json`. Photos: `docs/manno_foto.md`. No terrain, AI road or marking is changed.
- **Look first at what is already made by hand in the place**: besides the fuel stations and `nd_manno`, four restaurants of `dati/ristoranti.json` stood on houses of the
  table (253, 1, 4, 390). `run_step` does not cut their fronts. House 253 went out of the table, a second sign for the same inn went away.
- **Flat roofs of the survey had holes round the lift shafts, and an idea to fill them made a spike**: slivers as steep as a wall lie across the gap, so the plan looks closed, and
  a sliver's plane carried on goes into the sky. `manno_cantonale.closed` drops everything steeper than 41 degrees first, then fills with the largest piece next to the gap.
- The louvres of a top storey were drawn at the height of the main eaves on a lower wing too, in the air: take the top of the wall itself.
- **A paving 0.115 m over the terrain was pierced by the asphalt of the yards** of the Casa comunale (yards lie higher than streets). Taken out again.
- A totem placed by eye beside the road stood on a slip lane: `drive_check` found it. Measure against all AI roads, not the middle of the main one.
- The survey gave nothing to stand on for two canopies (189, 255: no side over 2 m under a roof) and a low terrace (148): they stay as the level has them.
- A scratch script called `osm.py` beside another scratch script was imported by the pipeline instead of its own `osm`: keep scratch names off the module names.
- `foto_manno.yml` asked for municipal bulletins and ISOS sheets was refused by the session's permission check: the core stays guessed until michi has photos.
- Checked: `level_check` (no fault), `drive_check` round Manno before and after (no event), 2,700 rays from 45 points of the roads at 1.2 m (no invisible wall), the whole swap line on the
  zone of v39, pytest, ruff. See in the game: fps before the long office fronts, the globes and the column on the roundabout, the fountains at the edge of the lanes.
- **In the Malcantone too (2026-12-28, michi)**: all 161 buildings lie inside its area; only the motorway and its slip roads east of Manno are missing there. The step asked
  `luoghi.places`, which is empty without a zone, and would have done nothing without a word: it asks `zone_steps.here` over its boxes now. On v3.6.3 with
  `aeroporto manno shore zebra_photo`: 192 s, `level_check` no fault, no event of `drive_check`, no invisible wall.
- **`perf_view.py` and scripts that read only the scene show the FAR versions of the released Malcantone** (broken windows, no road paint): its near shapes are in `stream/t_*.json`,
  where `s` may be a LIST of shapes. A look at such pictures says nothing about old walls left in the near shapes. For renders and drive_check put the near shapes near the
  place into the scene of a hard-linked copy as TSStatic rows (`p`, `m`, `k`, `f`) and take the rows named `n` out.
- **Water objects all over the canton in the scene (nightly of 2026-12-28, michi: "very low fps" when looking towards Lugano and the mountains).** The step `acqua` gave
  every zone small lakes, in the scene of all Ticino 5,491 `WaterBlock`s and 734 wide `River`s (version 2: 347 blocks), because only the narrow rivers were streamed. The engine's log said
  `D3D12: occlusion query ring exhausted (start=0, end=8191), dropping query` thousands of times; no log of version 2 has it. `rivers.lua` now streams all rivers and
  small lakes by distance, only the big lakes stay. Before a base goes out compare the counts of the classes in its `items.level.json` with the last one's: this was
  visible in the files, and the log line "in it: 734" counted the rivers only.
- **`acqua` is out of both maps since 2026-12-28 evening** (michi: "lascia perdere l'acqua intanto"). It had carved the beds, cut the river sheets and taken plants out, so
  removing its objects is not enough: all 87 zones and the Malcantone were mounted again from the last full build. It is commented out in `build_level.FINISH`. When it comes back: try ONE zone and a base in the game first.

## The exit of Chiasso Centro and roofs in the viaduct at Balerna (michi's pictures, 2026-12-28; renders and tests, not seen in the game)

- **Half of the A2 bridge at Chiasso Centro was missing** (ti_2_m3 13100, -16760): walls across the exit lane, holes, a step of 0.4 m to the ramp, wavy paint. A viaduct of
  30 m carries the exit lane too and is 23 to 27 m wide; `carriageways.measure` believes 1.9 x 11 m at most, so not one point was measured and the deck fell back to the nominal
  11 m. A bridge with no measured point (`FEW`) is measured again up to `RAMP_MAX`. A width "measured on 0% of the points" is a guess: look for the lines where it happens on a bridge.
- **`twin_pairs` took the parapet from the outer side of a ramp**: "near the twin" was a distance only, and near the twin's end the other side is near too. A ray
  from the edge must meet the twin (zones only).
- **A sliver of the survey's polygon beside a deck counted as a road that goes on** (`no_parapet_at_joins`): a carriageway must still be there `CORNER_ROAD` m out.
- `bridges.corners` closes the few metres between the parapets of two decks (floor, side, parapet); `bridges.one_seam` gives two decks that follow one another one line across the
  road: with a normal each a slit 0.25 m wide opened at the edge of a wide deck. A first version looked for exactly two ends at the point and missed the place, where a link ends too.
- **The roofs of two houses stood out of the A2 at Balerna** (ti_1_m3 10980, -16290, NOT ti_1_m2, whose core ends at y -16251: look up `core_local` in `beamng/ticino/zones/ti/`
  before naming the zone to swap). Step `under_decks`: squeezed in height with windows, relief and collision; a corner over the edge steps aside.
- Its first version ran on every raised road and moved 25 houses of Mendrisio, whole blocks of 8,000 m2 for a corner of 4 m2. Now only bridges (a parapet near) and only roofs
  up to 3 m over the asphalt. Whole-block results are a sign that "touching roofs" was followed too far.
- `part == k` over all faces for every piece took minutes on ti_1_m2: sort once, then slice.
- Trying it: zone zips of a draft change their asset ids while a swap runs (404), and an asset in the state `starter` is still being uploaded: ask for the ids just before each download.
- To repair on a finished zone: `steps=under_decks` in the swap line (ti_1_m3, ti_1_0, ti_2_m3). The bridge itself needs the full build of ti_2_m3.
## A pit beside the AI line, and the A2 on its structure (2026-12-28, renders and measures only, not seen in the game)

- **A pit in the lane at Mendrisio (a player's report): the western exit of the roundabout north of the FoxTown (8907, -12517), 3 x 7 m and 4.6 m deep.** The deck of the
  bridge over the stream ends square at the last station of its line, the road begins at the survey's edge; where the road widens into the roundabout the two edges part. In
  version 2 and in the nightly alike (the road meshes there are byte-identical). Closed by the step `deck_notches` (a table of corners per place, swap only).
- **`drive_check` did not see it: it samples the AI line and one lane to each side, and that line runs beside the hole.** With extra lines through the place: 30 faults before, none
  after. For such pits look for closed gaps between the outlines of the road meshes at the ends of decks. All of ti_1_m2 was searched so (398 gaps, 40 at decks): this is the
  only one in a lane. The other zones were NOT searched.
- `breno.Frame(o, a)`: `a` is a POINT on the u axis, not a direction. `Frame(origin, (1, 0))` gave a turned mesh. `run_step` fails with "need at least one array to
  concatenate" when a building puts nothing in the decor mesh.
- **The A2 between Capolago and Maroggia (y -10625 to -8740) really is staggered**: in swissTLM3D the northbound carriageway lies 3.5 to 4.7 m higher than the southbound one. The
  map had it up to 7.7 m, as the southbound one was up to 3.7 m too low and wavy for 760 m (y -9296 to -10006): it stands on a structure along the slope that swissTLM3D does not mark
  as a bridge, and the solver took the height of the slope.
- `network.hanging` was written for this place and never marked it: it measured the air under the TLM line, which is the LEFT EDGE of a one-way carriageway, here the foot of
  the wall (0.28 m of air), before `carriageways.fit` moves the line. It measures `HALF_A` (5 m) to the right now. Heights solved again for ti_1_m2: motorway stations more than 1 m
  off swissTLM3D 406 before, 0 after. **Say that a rule handles a place only after looking at the place in the built level.**
- It needs a full build of zone ti_1_m2 (AI heights, ground, deck), then the zone's swap line on top. Look then at the new deck: its parapets, and the wall towards the other carriageway.
- **Built whole again on 2026-12-29 and checked**: motorway heights 0 stations over 1 m off swissTLM3D (163 AI nodes before), no event of `drive_check` on the A2, renders of the
  deck, both ends and the lake side good. The old build had three "narrow" events there (tlm_26, 9 m free of 12): gone. The numbers of the AI roads move by a few in a new build
  (tlm_5440 is tlm_5444): compare events by place, and look at the zip's date first.
- **The new build put a concrete block in the lane at the FoxTown.** `bridges.no_parapet_at_joins` now gives an edge its parapet where no road is found 2.2 m beyond it (Chiasso
  Centro); beyond this edge is the hole that `deck_notches` fills later. The step takes it out itself now (`clear`), also on a level that has the floor. All parapets that are new in the
  zone were compared with the last build: it was the only one in a lane. **A place filled by a table must be looked at again after every full build.** `drive_check` alone did not show the
  block, for the same reason as the hole: use lines of your own through the place.
- A step that `swap_buildings` runs sees Collada stand-ins: faces go out with `da_renato.rewrite_dae`. `level_shapes.mended` writes the shape anew ("the step wrote this shape anew").
- The same comparison (built against swissTLM3D) for the other motorway zones whose nets are kept in the draft: no stretch like it.

## Round the station of Locarno by hand (step `muralto`, zone ti_m1_2, 2026-12-28; renders and tests only, not seen in the game)

- Files: `muralto_case.py` (30 houses, one row of `ROWS` each on `manno_cantonale.Blocco`, classes of their own for what the table cannot say), `muralto_kit.py` (arcades, posts,
  pediments), `muralto.py` (pictures, names, the step). Survey: `dati/muralto_case.json`. Photos: `docs/muralto_foto.md`. No terrain, AI road or marking is changed. The
  station, the restaurant with the portal, the lower station of the funicular are other steps and stay.
- **`ROWS` came from the class, so a second place could not use `Blocco`**: the table is a class attribute now.
- **A tower over a low front had no windows, or rows of them 0.1 m apart.** `storeys()` divides up to the eaves, and the eaves of such a house are those of the low front (houses 13, 15, 23,
  131, 133, 138). Such a row says `pitch`, the height of a storey. A printed list of ground, eaves and highest roof of every house showed all six at once: do that before the first render.
- **Old shop boards stayed under the new canopies** (a real shop name was still there beside its parody): the automatic shop fronts and awnings hang up to 2 m before the wall, `run_step` cuts
  1.1 m. `muralto.old_shops` takes them out over 2.3 m, but not before a neighbour that stays. A wider `prop_outline` would have cut road signs too.
- **Names cut off at the edge of their picture** ("OLD MILD WES"): `cut()` does not shrink a text that is too wide. `test_no_name_is_cut_off` measures the ink.
- The survey's roof of house 138 lies in slivers over the shops and `closed` carried one up into a spike: a plain hipped roof of its own from the four measured corners.
- The flat roof of house 37 lay in steps and slivers too (plates in the air at a corner): `flat` in its row gives one plain roof. Look at every roof once from the air.
- **The bearing of a Mapillary picture taken sideways from a car can be 90 degrees off**: the orange house (11) was first taken for the one across the street. Compare two pictures of the
  same drive before a house gets its look.
- Plants inside the outlines go out (`green`), street objects only when they stand in the wall itself: the outline reaches 1.1 m out and first took a lamp and bins with it.
- Checked: the whole swap line of the zone from v39 (exit 0, about 20 min), `level_check` (no fault), `drive_check` round the station (the same events as before, all on the tracks), 2,184 rays at
  1.2 m (nothing invisible at these houses; 8 at houses of `citta` round about, not looked into), pytest, ruff. 132,000 triangles in 8 shapes with 7 materials. See in the game: fps on the square.


## A shape without triangles stops `citta` in a full build (2026-12-28, ti_1_m2)

- After 4 h of build `citta` ended with "unsupported shape version word 0x6d783f3c" (that is `<?xm`): one shop front had no triangles left, compile_shapes leaves such a shape as
  .dae ("left as .dae: triangles") and citta read every shop front as .cdae. A step that runs after compile_shapes must accept a .dae too, or skip it.
- Goes on from the failed step: `[zone finish <run id>] [zone retry]` with zone_retry.txt holding only that zone (artifacts are kept 2 days).

## The sights: starts, marks on the M map, the drive (`spots.py`, base only, 2026-12-29; renders and tests, not seen in the game)
A player drove the whole map without meeting one place made by hand: the spawn list held some 450 village names and nothing said where to look.
- `spots.py` holds the table (38 places with a start, 4 summits and islands without a road, the drive Lugano-Morcote). `python spots.py make BASE TAG [id ...]`
  looks for a free lane near each point that faces the sight and freezes `dati/spots.json`; `region_base.py` checks every frozen start again on the new
  zones (`install`): it moves one that is no longer free and leaves out one with no lane, with a line in the log. A new place = a line in the table, `make`,
  `spots_pictures.py`, a new BASE; no zone.
- The start of the level is `spots.DEFAULT` (lake front of Lugano). The game remembers the start a player chose last (its game state), and that wins over the
  level's: only who never chose one gets the new start by itself.
- The drive has no clock: `worldmap.lua` names the stops, `minimap.lua` draws the green line.
- **"Free lane" is not "good start".** The search passed all 38, and the pictures showed seven that saw nothing: the Collegiata start stood in a side lane before
  a sandwich board, Montebello looked for the castle 250 m from where it stands (a wrong point in the table), Locarno stood in the lane behind the arcades, Chiasso behind a
  block of flats, Mogno before the church's neighbour. Take the point of a sight from the step that made it or `dati/luoghi_ticino.json`, and look at a render of every one.
- A lake front has a footpath beside the road, and the junction test counted it: the first start landed in a side street. Roads under `CROSS_DRIVE` do not count.
- The way of the drive follows the AI roads, whose one-way pieces the shortest path does not respect: check the line against them (`Riva Paradiso` is one-way
  northbound; one more waypoint keeps the drive off it), and put a car's box along it.
- `perf_view.py` draws a tree as one green lump: near the start it hid the lake. `spots_pictures.py` swaps the near crowns for clouds of leaves.
- `import races` takes the pipeline's `races.py` when `region_plan` was imported first (it puts the pipeline in front): import `spots` / `races` before it.
- Lugano's lake front has about twice the objects of the old start at Magliaso (3,250-3,590 against 1,840 within two tiles): measure load time and fps there.

## After a zone was built whole again (2026-12-29)

- Its line in beamng/swap/all_lines.txt no longer holds: the new build has every step in it, and `citta`, `dirt_roads` or a hand-made step a second time is an error. The line keeps
  only the steps written or changed after the build (ti_1_m2: `deck_notches`).
- The older swapped zip stays in the draft `ticino-zones-swap`. The slices take the newer of the two (region_plan.zone_assets); a check by hand must do so too: a drive_check of
  ti_1_m2 read the old one and gave three false alarms on the A2. Compare events by place, the road numbers (tlm_...) change with every build.

## A parapet across the exit lane of the A2 at Chiasso (2026-12-29, step `deck_notches`, zone ti_2_m3; renders only, not seen in the game)

- Compared all parapets of the whole new build of ti_2_m3 with v39: none of the new ones stands in a lane. The deepest is the end of the ramp's parapet at Chiasso Centro
  (13107.5, -16765), 0.4 m inside the nominal width, where the paving ends beside it. It stays: the edge drops there.
- The same look found an OLD one, in v39 too: 2.8 m of parapet 2.2 m deep in the exit lane at 13209, -16684, and 3 m of open edge past it. `deck_notches.Chiasso` takes it out and
  closes the edge. drive_check gave no event for it: its AI line passes 1.3 m beside the end. "No event" is no proof that a lane is free.
- How to look: every point of the faces of `mp_bridge_parapet` against the AI stations whose height lies between its foot and its top; inside half the road's width = in the
  lane. With a loose height (1 m) the lanes under a bridge count too: 35 places instead of 5.

## Walls in the lanes of all 87 zones: a search, nothing to cut (2026-12-29; renders only, not seen in the game)

- Searched: every upright face of `mp_road_wall` and `mp_bridge_parapet` against the AI lanes, 0.8 m and more inside. 172 places in 38 zones, each looked at on a map from above, the
  worst in renders. Apart from the exit at Chiasso (`deck_notches`) no wall stands free in a lane. The rest: edges where the road is drawn narrower than its AI line says, dividers
  between two roads (Locarno -6900, 18900), kerbs already level, the stone side of a road higher up. **`mp_road_wall` is the side of a surface, never a wall of its own.**
- What the search did find is a **ledge**: a bridge's deck, with its parapet, ends across the mouth of a side road and stands 0.4-0.9 m above it, over half of the lane. docs/problemi_noti.md,
  29. To take the parapet away would leave the step: it belongs in bridges.py (deck and side road at one height) and needs a full build of those zones.
- A finish step that cuts such walls by rule was written and dropped the same night. Version 1 cut the stone sides too: a road higher up with nothing under it. Version 2 cut the corner
  of the higher road with them: most corners carry a road of their own. Version 3, parapets only: of its six places one was right (Chiasso, mended by hand already), one made a hole in
  the parapet of a bridge, the others stood at the edge of the road. A rule for one place is a hand-made place.
- The road's surface is not only in /shapes/roads: a tunnel brings its own (ti_1_6 9033, 46721).
- Asset ids of the draft change while zones are swapped: a download by an id from an hour ago gave 404, the script went on with an empty folder and wrote "0 changed" for the zone.
  Ask for the id just before each download, and count a zone without `main/` as failed.

## The car to any point of the M map (`landings.py`, `ticino/landings.lua`, base only, 2026-12-29; tests and a browser, not seen in the game)
michi: "poter trasportarti dove vuoi, non solo nei landmark". A click on the bare map did nothing before; now it marks the nearest road and one button takes the car there.
- The AI roads are kept out of the game's map (stream.AI_MAP false) and `roads.bin` has no heights, so the game cannot find a safe place by itself. `landings.py make BASE TAG`
  does it beforehand: about every 40 m of every road a lane that passes `spawns.check` with nothing over it (no tunnel, house or deck), frozen in
  `dati/landings.bin`. `region_base.py` drops the points that are no longer on an AI road ("landings of the M map: n of m still on a road" in the log).
- Run `make` again after new roads or new houses beside a road: the base does not look at the collision cells again.
- Why every point is checked: of 700 random lane points along the AI roads 21% had a wall, post or tree in the car's box (0.5 m margin). The nearest point of
  the road's line is not good enough.
- The heights of the AI roads are within 0.33 m of the surface (700 points); the file keeps the surface's own.
- Thousands of small range reads would take hours: read a zone's cells in the order of the zip (`header_offset`), then the 4 MB buffer serves most of them.
- A car looks along its -y: `quatFromDir(-direction, up)` for `spawn.safeTeleport`; a SpawnSphere's rotation needs `quat(0, 0, 1, 0) *` first.

## Real woods to 2 tiles, joined woods and lone trees beyond (2026-12-29, with pipeline step `one_tree`)

- Rings 0-2 whole; the woods of rings 3 and 4 are the canopy (fartrees.py), which now starts at 0.8-1.1 km instead of ~1.5 km. Counted on the released
  tiles, live trees round the car: Lugano 18,042 -> 17,187, Bellinzona 24,942 -> 16,701, Magliaso-Pura 27,704 -> 21,847, Faido 43,295 -> 31,831, Bosco Gurin
  51,237 -> 37,905. Not yet seen in the game.
- First version: forest.RADIUS 2 and nothing beyond. The canopy stands only for woods, so the gardens and avenues of
  the plains would have lost their trees from 1 km on. (The render that showed it, Caslano, was made with the rows of ti_0_0 alone, without the zone beside it: bald
  for that reason too. Take every zone in view.) Now the slice marks the trees that stand alone (fartrees.mark_single: yaw + 1080, the same turn, so older readers do not notice) and
  forest.lua keeps them (share SINGLE) in ring 3, 30 % of them in ring 4. All of them in ring 4 too gave more trees than before in the plain of Agno.
- A slice made before has no marks: rings 3 and 4 then show no tree at all outside the canopy. Slices, base and Lua go out together.
- Checked on ti_0_m2 (532,063 far trees): the whole region_slice.py and region_base.py before and after: 42 scene objects both, 222,117 forest rows both, 99 -> 103 item
  types, no row without its type, canopy 673,314 -> 675,804 triangles. `region_base.py --slices` still takes the zone's small files from the release: for a zone changed by hand put its
  managedItemData.json into <cache>/src/<zone>/ first, else the new types look missing.
- forest.made says yes only when the woods of a tile are there, else the canopy would go while only its lone trees stand.
- The canopy measures the crowns by the models' boxes x CROWN. Our far models' boxes were wider than their crowns' nominal size, the game's chosen for a
  tree are exactly as wide: with 0.6 the woods of ti_0_0 lost 41 % of the far trees' crown area. CROWN_FAR 0.78 for `far_<model>`: wood vertices 264,200 -> 264,629.
- tests/forest_behind.lua sets the old shares itself: it needs full outer rings to fill the pool.

## The ledge at the mouth of a side road on a bridge (`mouth_ramps.py`, 2026-12-29; measures and renders, not seen in the game)

- Cause: bridges.py lays the deck of the main road flat across. A side road that begins at a node on the deck falls along its own line from the node, hidden
  under the deck; where it comes out it is 0.7-1.2 m lower over a part of the mouth. Five places in 87 zones, so a finish step by hand, no full build.
- The road is lifted, not covered: a wedge laid over it would hide paint and wear and flicker where it runs out. One lift for everything (road, paint, wear,
  kerbs, walls, collision, far copies, ground, plants, AI line) keeps all of it together.
- What did not work, in this order:
  1. Laplace's equation for the spread: beside the free end of the mouth it falls within 2 m, a ramp of 25 %. The thin plate (the operator twice) gives 10-20 %.
  2. Outlines of the deck read off a picture, 10-20 cm wrong: corners of the deck went up with the road, corners of the road stayed down. Read the open edges of
     the top faces from the mesh (level_shapes.open_edges).
  3. "Inside the outline = deck": the corners lie on the outline, half of them outside by a rounding. What is as high as the deck within 0.3 m of it is the deck's.
  4. The side road's faces are up to 10 m long and go on under the deck: lifted at the mouth they came 15 cm through it. Holding the hidden corners down pulled the
     visible part down too (0.5 m). Now they are cut at the deck's edge first (`clip_under`). A deck of two overlapping pieces hides a part of itself: only faces
     that reach out of the outline are cut.
  5. The place's border held the side road, but the lift spreads 3 m aside: a higher road beside it went up 0.9 m. Road surfaces outside the AREA stay.
     Found by comparing the heights of all surfaces before and after, not in the renders.
  6. Ground lifted as much as the road beside a steep change stood through the asphalt: road_humps.cap_terrain with the new faces.
- Check of such a step: height just inside and outside the edge, surfaces on the deck (0), roads outside the area (0), square metres of ground over the road (not
  more than before), a second run that changes nothing.
- A check by code found what five pairs of renders did not show (4 and 5): measure first, look afterwards.

### After a Malcantone release the swap line starts empty (v3.7, 2026-12-29)

- The Malcantone's swap reads the latest stable release, a zone's swap the last full build. So the zone lines stay whole, and the `malcantone` line of `all_lines.txt` holds
  only the steps newer than the stable zip: since v3.7 it is empty. Its old line on v3.7 would lay trees, dirt roads and houses a second time.
- `ticino-completo` was already ahead of the approved nightly (`mouth_ramps`): version 4 went out from `ticino-next` (`zips=ticino-next`).

## Three places of Lugano from a player's pictures (`lugano_corsie.py`, `rampe_lugano.py`, 2026-12-29; measures and renders, not seen in the game)

- Find the place first: the minimap in the picture against the AI roads gave all three to a metre or two; a render from the same spot confirms it.
- Causes: (1) bridges.py lays a deck as wide as the class of its road, the survey's wall before it may say less: at Paradiso 2.5 m, over the lane beside it, and the
  parapet was left out there because a lane was "beside" the deck. (2) A survey wall (`mp_wall_stone`) in a crossing: the earlier looks for walls in lanes knew only
  `mp_road_wall` and `mp_bridge_parapet`, and drive_check looks KNEE (0.45 m) over the floor, so a wall of 0.2 m is no fault for it. (3) `rampe_lugano` closed the ramp
  but took the outline of the ramp, not the edge of the road: the strip between the two stayed a pit. A paving that closes something goes up to the carriageway.
- The search for more walls (upright `mp_wall*` faces 0.12-3 m over the AI line, 0.8 m inside its width) gave 218 places in ti_1_0. The twelve worst on wider roads were
  looked at in renders: two real ones, mended; in the others the asphalt lies over the AI line or the wall stands at the edge. The rest was not looked at one by one.
- What went wrong on the way:
  1. The edge of the asphalt is not the edge of its top: the broken edge falls 0.1-1 m aside. A paving laid along the first asphalt found leaves slits; measure where the
     height is that of the lane (here 0.1-0.8 m further in), then look from the driver's side and from behind.
  2. A ring for cutting that ends exactly on the wall's side leaves a sliver as thin as paper: make it wider than the wall.
  3. New faces for level_shapes.New: triangles with `corners=3`. Quads with corners=1 break the tangents.
  4. A height map with a palette that repeats showed the wall in the colour of the pavement. Ask a ray for the material instead.
  5. LevelFiles on a folder that is not there gives an empty level without a word (HOME was not where the level was).
  6. A loop over triangles in Python for the wall search ran out of 5 minutes; with numpy 30 s.
- `rampe_lugano` on a level that has it: `swap_buildings.py --steps rampe_lugano --redo rampe_lugano` (1 min 40 s). Good for trying, the swap from the full build needs no redo.

## Multiplayer after BeamNG.Earth's (`mp.lua`, `beammp/`, 2026-12-30; tests outside the game, not seen in it)

- What it does and how a server is set up: beamng/ticino/beammp/README.md. BeamNG.Earth's code read at v1.11.6-beta (MIT).
- **BeamMP switches off every mod the server does not send**, the 87 zones too, and nobody downloads 27 GB from a home server:
  the server sends the base only, the zones come from `ticino_server.exe` on the player's PC. The public release had no such
  program: `ticino_tools.yml` now makes `online_ticino.zip`. It is not called `server_ticino.zip` on purpose: with that name on
  the release the installer's `-Mode auto` moves everybody's zones out of mods.
- BeamMP deletes its copies in `mods/multiplayer` when the player leaves; Windows refuses while the helper or the server holds
  them open. `LevelFiles` leaves that folder out when there is another base.
- The streamer's pause at a jump would stop the other players' cars on this screen: in a session `simhold.authority()` holds the
  own car instead. New code that pauses must go through it, never through `simTimeAuthority`.
- "Is there ground under this car" is `ticino_stream.solid(x, y)`: inside the terrain window and, where the level has a
  collision cell, that cell in the physics (`objects.solidAt`). The window alone is not enough: a bridge outside the nearest
  cells is drawn and holds nothing.
- Mistakes on the way: (1) a packet with `nan` is no JSON, and the first version handed it to BeamMP as it came (as
  BeamNG.Earth does): now dropped. (2) `tests/hop.lua` counts a frame at every `getPlayerVehicle()`: a second call in the frame
  that holds the car looked like three frames without ground. (3) A page without `<meta charset>` breaks the map's search
  regex in a test render; the mod's file is right.
- **Traffic and multiplayer together** (joined on 2026-12-30, read through, not seen in the game): the look after the traffic cars
  (`magliaso/traffico.lua`) took every car of the game's traffic list that is AI, and nothing there told another player's car
  apart: it could have been teleported on this PC. `othersCar` leaves them out. `map.reset` in a session is local (roads of this
  game only) and does not pause.

### The mod's Lua and a swap of the Malcantone (2026-12-30)

- `rezip.py` puts back only what a step changed: Lua that is newer than the stable zip does not come along by itself. "Package the Malcantone" in
  swap_buildings.yml copies the four files of the traffic (the only ones of `beamng/mod/lua` and `scripts` that differ from v3.7). New Lua of the mod: add it there.
- "[all base]" reads the small files of every zone: a zone built again in the meantime changes the base a little (two parking spots) before its slices are made.

## Via Zurigo at Lugano and its tunnel by hand (`via_zurigo*.py`, 2026-12-30; renders and measures, not seen in the game)

82 houses, the street's things and the road tunnel under the station in ti_1_0. On a finished zone: `swap_buildings.py ROOT --steps via_zurigo via_zurigo_tunnel`,
about 3 min (before `citta`). Photos: docs/via_zurigo_foto.md.

- **OpenStreetMap outlines up to 5 m off the roofs of the survey**: ten houses (4, 6, 9, 10, 13, 22, 23, 25, 40, 66), some with a corner on the carriageway. Lay the
  outlines over the surface model and over the road mesh before drawing. The outlines were moved by hand; the old ones stay in `MOVED`, or parts of the old
  houses stay beside the new ones. luoghi_ticino.json holds old and new together, so that `citta` leaves both alone.
- **The terrain is no floor beside a road on a slope**: it lies up to 4 m under the pavement (retaining walls). Railings, boards and posts take their height from the
  road and pavement meshes (`via_zurigo_kit.Floors`), measured at each run: the zone was being built again with other heights in the same evening. The heights in
  the tables only say which of two surfaces is meant.
- **The tube of the step `tunnels` is a box 4.7 m high; the real one is a vault of 6.5 m.** Its road, pavements, paint and lights stay, the rest is made again. What came
  through the new vault at first:
  1. the old rim (`mp_steep_bank`): slivers up to 8 m long with their centre outside the tube. A test on centres misses them: `banks()` looks at 45 points of each
     (`rewrite_dae(..., corners=True)`).
  2. squares of the ground behind the mouths that were outside the box but inside the vault: `open_ground` makes them holes, `lid` closes the top above them.
  3. a green post in the carriageway that was not there: perf_view drew the skirt of a terrain block along a hole. Mended in perf_view.
- On the zone built again (31.12, floor 324.75 instead of 323.53 at the east mouth) the step read the new floor by itself. New there: three strips of the survey's wall
  beside the mouth stood 2 m into the opening (`clear_walls` takes them out) and the sky showed through a joint of a few cm between the tube's road and the street's
  (a dark plate 15 cm under it). A step tried on the old zone only is not tried: look at the mouths again on every new build.
- Mistakes on the way: (1) a cornice at the height of the gable's top hung in the air at the eaves (church, 96): take the roof's height at the corner. (2) Corner stones over a
  lower wing stood free (35): only where the wall is. (3) The survey's own tower inside the new one (89): cut the roof triangles above the eaves. (4) Renders taken
  while the swap still ran showed a level without roads: wait for "level changed" in the log. (5) Two names cut off at the edge of their picture ("HOTEL
  ZURIGHETTO", "GARAGE SCARAMUCCIA"): found by the test, not in the renders.
- A petrol price pillar stood in the exit lane of the station: no render showed it as a fault. `drive_check` on the whole zone runs out of memory beside other work
  (8 GB): run its `check` with `stations` filtered to the roads of the place, 40 s, before and after, and compare.
- The swap prints "level changed" and goes on with `citta` for two minutes: wait for the end of the process. (Two of them and a drive_check together: out of memory.)
- `Floors` reads both `.dae` (build, stand-ins of a swap) and `.cdae` (a finished level); without a surface within 1 m the table's height holds.
- Remains of the old houses beside the new ones (found 2026-12-31, only after the first swap): the cut takes a triangle when its centre lies in the outline
  (+1.1 m), so annexes, awnings, balcony glass and eaves that reach further stay behind torn or in the air. level_check and drive_check do not see
  them. How to find them: compare the buildings of the zone before and after, join triangles that share a corner, and list (a) the pieces that
  lost only some of their triangles, (b) the pieces near a new house that hang more than 1.2 m over the ground. Then `RESTS` in `via_zurigo_case.py`
  (polygons that go with the house beside them) and the same outlines in `luoghi_ticino.json`.
- Wrong turn: a `RESTS` polygon round eaves that touch a garage that stays cut the garage's walls off too (floating area rose from 26 to 118 m2).
  Keep the polygon to the strip along the new house and run the comparison again.

## A deck over the lower road beside it (`carriageways.py`, `bridges.py`, `network_mesh.py`, 2026-12-29; measures and renders, not seen in the game)

A picture of the same player (supervince07): start of the bridge at Lugano Sud (ti_1_0, 5372, -344), a single block of parapet to crash into
and a ledge of 1 m across what looks like the left lane. michi: mend it in the pipeline, not by hand. No finish step: it needs the zone built
whole. The same fault made the ramp of Paradiso (`lugano_corsie`, mended by hand that morning) and a ramp at Chiasso (ti_2_m3 13258, -16807).

- Cause: the survey draws the road beside a bridge as a polygon of its own, its border on the wall between the two. The width was measured
  in the UNION of the polygons, the lower road counted as carriageway: 15.2 m for 12.4, 17.2 for 12.4. `carriageways.Beside` left out bridges
  and steps under 1.5 m; the deck then lay over most of the lower road (`network_mesh` cuts the survey's polygons out under a deck, 1 m wider).
- Rule: `network.step_beside`: metres to the border of the polygon of a road that runs alongside 0.5-3.5 m higher or lower. The one-way lines
  (`carriageways.fit`) and the edges of the decks (`bridges.deck_edges`) stop there, and the lower road is not cut back there.
- Parapet: (a) two decks out of one node have the same outer edge for some stations, each found the other just INSIDE its edge and neither had
  a parapet: only what lies outside counts now; (b) the ray to a twin began on the edge, where the next deck ends; (c) `between_decks` gave
  a height to a road whose own height is known; (d) the drop was that to the terrain model, which has the foot of the wall 0.4 m under
  the deck where the road beside is 2 m lower: `_low` takes the lower one. (e) `no_stubs`: a piece under 5 m on its own over a drop under
  2.5 m is left out: 65 in ti_1_0, 5 in ti_2_m3.
- Measured before and after with the work data of the draft `zone-probe` (network, surface and all the decks in 3 minutes, no build): ti_1_0 16 of
  10,630 lines change (most by centimetres), ti_2_m3 1 of 1,335; no new parapet inside a carriageway.
- Wrong turns: "the lane takes the heights of the footpath": no, the aerial photo shows the road really lower. The first try put the rule
  in `network.measure_width`: 197 stations changed and not the bridge, whose line is a one-way one (`carriageways.fit`). As a limit INSIDE
  `measure` it made a width believable that had been refused as too wide (customs at Chiasso, 21 m of A2 for 13): it only narrows now.
- `lugano_corsie` on a zone built with this finds only slivers of the lower road at Paradiso and cut them, with a second parapet: `Ramp.LEAST` (5 m2).
- `parapets_on`: the parapet goes on with the road before the deck, on the border of the two roads, while the lower one is 0.3 m below or more, and
  comes down to 0.25 m at its end (9 m at Lugano Sud, a ledge of up to 0.9 m stood open there; 2 m at Paradiso; none in ti_2_m3).
- `parapet_runs`: no gap of up to 8 m where the drop is still over 0.3 m (0.55 m between two of 0.8 had left 4 m open on the other side of Paradiso).
- The asphalt changed its grain in a straight line where the deck begins (same picture, overlooked in the first report): the decks repeated the
  texture every 6 m, the roads every 4 (`italy_mats.ASPHALT_TILE` since v3.0; bridges.py kept a 6.0 of its own). Now one constant, so the
  texture also runs on without a joint. Shared code: every bridge of the Malcantone and the Ticino has it until its next build. render3d does
  not show it: measure metres per repeat from the texture coordinates of the shapes. Wear and tangents were the same on both sides.

## Five more places of Lugano from the same player (`openings.py`, `paved_walls.py`, `tunnels.py`, `network.py`, 2026-12-30; measures and renders, not seen in the game)

Three pictures and two videos, all in ti_1_0, all rules of the pipeline (michi: not by hand). They need the zone built whole.

- **Finding the place**: the minimap in the picture against the AI roads of the level (`main/MissionGroup/AIRoads` or `ai/roads.json`), by masked
  correlation: heading from the N mark, scale 1.3 m a pixel (1918 px wide picture) while driving and 0.7 standing. The right place scores
  0.66-0.89, everything else under 0.6. Take a frame with a dark background; the first try with a fixed range of scales missed the
  picture taken standing. A video: stills with ffmpeg, 16 over the whole, then 6 a second round the crash.
- **Gaps in the parapet over the Cassarate** (7084, 1705): no new fault. Zones built before d19ef837 (2026-12-28) lost the parapet round a node two decks share;
  about 18 more gaps of 3-8 m in ti_1_0. The code of v39 (fb25eb15) reproduces them, today's closes them.
- **Pit in Piazza Manzoni** (6397, 1416): the terrain model has the open stair of an underpass as a hole of 2-3 m, the paving of the square
  followed it, smoothed to 12 m width. `openings`: the paving goes over it (16 places in ti_1_0, 12 in ti_2_m3). Closing the terrain model
  was half of it: the footpath down the stair is a line of the network and gave its height to the square, and its GRADE carried on
  past its end (`Network._lines_over` lifts both). The first try also closed the doors of garage ramps, with the ramp left outside: the `OPEN` test.
- **Ridge across the street at the station** (6057, 1326; first video): the vault of the Ponte Tresa line stood up to 0.45 m out of the asphalt.
  `under_roads` lowered a railway tube by 0.6 m at most and did nothing at all where that was not enough. Now down to
  `LOW_RAIL` (4.3 m inside, 5.4 on the main line: with 4.3 for both a test found the main line's tube bending for roads at its own height).
- **Ramp at the mouth of the underpass of the station** (5972, 1819; second video): two causes. swissTLM3D has the end point of the line 0.83 m too
  high (12 % up, 11 % down): `network.portal_spikes` brings such points down (one road in 11,597 lines of ti_1_0, none in ti_2_m3; footpaths
  left alone). And `Tube.under` took the slope of the terrain model just behind the portal for a road over the box and dug the floor
  0.5 m deeper there. The floor falls evenly now, 4 %.
- **Bank of grass on both sides of a wall in a yard** (6456, 1726): the terrain model draws the 3 m between the yard and the garage lane as a slope, the
  smoothing widened it to 5 m and `steep_yards` took its asphalt off. `paved_walls`: with a survey wall (`muro`) between two level parts of
  the paving each keeps its height up to the wall. Two sides of ONE surface were not told apart: `wall_sides` cut the filled squares in
  blocks of 8 m that reached over the wall; a block is now what hangs together in it.
- Measured on four tiles of 512 m: 16 of 36,000 points on the lanes move by more than 8 cm, all towards their line; no road surface lost.
- A trap: `tunnels_step` on a `cp -al` copy writes `art/shapes/tunnels/main.materials.json` in place, so in the original too (restored from the zip).
- render3d draws no tunnels: add "tunnels" to its `GROUPS` for a picture of one.
- To look at after the build: `rampe_lugano` and `lugano_corsie` were measured on the old ground of ti_1_0.

## Five places of Lugano from michi's own pictures (`paved_walls.py`, `network_mesh.py`, `wall_teeth.py`, 2026-12-30; measures and renders, not seen in the game)

All faults of the ground beside a wall. Rules, no list of places; every zone gets them at its next whole build.

- **Humps of asphalt and pavement in the lane** (Via San Gottardo, 5960, 2215): the terrain model has the wall 2-4 m nearer to the road than the
  survey, and the pavement climbed on the terrace behind it. `paved_walls.beside`: pavement and road that the lane reaches without crossing a wall,
  while the ground is as high as BEHIND the wall, stay level with the lane.
- **Island 1 m over the lane, crack in the asphalt** (5990, 1845): cells took their height from a line on the other side of a wall
  (`Walls.between`, `_not_over_walls`), and two lines that disagree by less than 1 m were left as a step (`even`: spread where the ground has none).
- **Teeth of terrain out of a wall** (5975, 1820): a terrain vertex was held up by the paving behind an exposed wall. `wall_teeth.behind_a_wall`:
  such paving holds nothing. Samples with a tooth over 1 m: 486 before, 370 with the old step, 67 with the new one.
- **Dark patches on the stone, broken top**: the paving on a retaining wall ended exactly on its face. `off_the_face` sets it back 6 cm, `terrace`
  keeps it flat up to the wall (it hung 2 m down over the stone).
- **Pavement in a ring that ended in a cliff** (6250, 2085): already gone with `paved_walls.level` (section above).

What went wrong on the way:
- `beside` for yards too brought the yard over the portal of a tunnel down to the road in the tunnel (5970, 1815: 334 to 325). Roads and
  pavements only. Look at a portal whenever a height is handed on from cell to cell: the lane goes on under the terrace.
- `_not_over_walls` made teeth along the top of a wall: a point ON a wall is on neither side of it (`ON_WALL`).
- `beside` stopped at the line of the wall and left slivers of high pavement: the edge of a pavement lies half under the wall, the last two
  rounds go into it.
- `wall_teeth` cannot read the .cdae of a released zone: try it on a copy through a wrapper that converts first.
- render3d wants the level folder (`.../levels/ti_1_0`), not the folder of the unpacked zip (IndexError in TerrainBlock).
- A pavement kept down on the lane drew the whole yard on the terrace 0.6 m down (`harmonic_fill` took it for the yard's edge; 6150, 1430), and
  `terrace` filled the stairs and ramps between two parallel walls (5960, 574): found only by comparing old and new on 212 tiles, not at the
  five places. After a height rule compare a few hundred tiles against the terrain model: new cells more than 1 m over both the ground and the
  old surface, and the number of steps over 0.5 m.
- The survey draws whole pits and yards as `muro` polygons too (900 m2): "on a wall" holds only for thin ones (`THICK`).
- Tried and dropped: leaving the terrain model's height in a ramp between two walls (one ramp better, 13 % more steps in the whole city).
- Left: a narrow ramp in a yard is closed, level with the yard (6704, 1630; problemi_noti 47).
- The first whole build of ti_1_0 (run 52775725683) lost its runner after 78 minutes in the stages ("lost communication with the server", no log:
  probably memory, not proven) at 16:33Z, and this was seen only at 17:45Z: the job was still taken for running, and michi had been told so. Now the
  stages put their log and the memory on the release every 5 minutes (`<zone>_live.txt`) with NET_WORKERS 2. Read the state of the JOBS, not of an
  earlier check, before saying "no failure", and look again an hour after the start.
- Whole build of ti_1_0 with these rules (run 52806269946, 2026-12-31 02:07Z), `drive_check` against the version before: obstacles in lanes 172 -> 94 m,
  walls 15 -> 9, steps 27 -> 29; `wall_teeth` leaves 47,581 samples over 1 m for 60,592. Two places got worse, both outside the 212 tiles compared
  (problemi_noti 48, 49): compare tiles in the hills too, not only the ones nearest to the pictures.
- A whole build of ti_1_0 takes 8 h 10 (stages 1 h, `pavements` alone 1.5-2.5 h), not 5.5 h: add up the `[finish ...: s]` lines of the last logs before giving a time.
- `level_check` of the new zone: two collision shapes of roads over 65,535 vertices (road_m3_+21_+03, +22_+03); `swap_buildings` and the slices split them.
- Two slices of 86 failed at the upload (2026-12-31): GitHub had deleted the old zip, but its answer was cut ("unexpected end of JSON input"), so every new try got 404 and the job gave up
  with the zip missing from the draft. A 404 to a DELETE now counts as done. After such a failure the zone's slice must be made again before a base or a publish.
- The same push started "ticino zone build": the merge before it had `[skip ci]`, but the push also held the merged branch's `zone_retry_stamp.txt`, and GitHub looks at the files of the
  whole push and at the message of its LAST commit only. Without "[zone retry]" there it would have built all 87 zones over ticino-zones-v39; cancelled in its setup, nothing written.
  Push a merge alone, with `[skip ci]` in its message, and the stamp in a second push. After a push with a merge look at every run it started.

## A branch wrote into the common drafts (2026-12-31)

- A push of a branch that carried `zone_retry_stamp.txt` / `zone_stamp.txt` changes, without `[skip ci]`, started "ticino zone build" at 17:07Z. The workflow wrote to the first draft of
  zones_release.txt whatever the branch, so three finished zones of `ticino-zones-v39` were replaced (ti_0_4, ti_2_4, ti_m1_3) and two were left without a zip (ti_0_3, ti_m2_3: the upload
  deletes the old file first and was cut off when the run was cancelled). GitHub keeps no copy of a replaced asset.
- What was online did not change: `ticino-completo` and `ticino-next` are copies. But `region_plan.zone_assets` takes the zip with the higher asset id, so the next slices, **and a run of
  the base alone**, would have used the wrong zips instead of the newer steps in `ticino-zones-swap`. After an accident like this: no "ticino all" and no swap of those zones until it is repaired.
- Now `beamng/ticino/draft_guard.sh` stops a run of any other branch that names a draft of the list on `ticino`; it must put a draft of its own on the first line of zones_release.txt
  (zone_patch: zone_patch_release.txt). A swap of another branch writes to `ticino-zones-swap-prova` / `malcantone-swap-prova`. A branch gets this only once it has merged `ticino`: until
  then its old workflows still write everywhere.
- Repair (michi's yes, 31.12 23:33Z): `zone_copy.yml` copies the five zips of `ticino-zones-swap` into v39. They hold every step up to clean_ground already, so they have no line in
  all_lines.txt, and a later, better `house_looks` cannot run on them: for that these five need a whole build from `ticino`.

## A zone that has the old house_looks takes the new line (2026-12-31)

- ti_0_4 of ticino-zones-v39 (a copy of the swap of 31.12, with house_looks version 1, low_tubes and clean_ground) went through its new line without a
  fault: house_looks takes version 1 off by itself. The five repaired zones and the three whole builds of 31.12 therefore need no full build, they have a
  short line in `beamng/swap/all_lines.txt`.

## Round of 2027-01-01 (PR 228), all 87 zones

- 80 of 87 zones at the first go, in 2 h; six stopped in the sign steps (docs/lezioni/segnaletica.md, "Six zones stopped"), ti_m3_9 because its checkout did
  not reach GitHub. A second run of those seven alone took 55 min. While a run goes on, a new stamp waits as the one pending run of its group and starts by
  itself; a later stamp replaces the pending one, so its list must name every zone still to do. `list.txt` went back to all 87 lines afterwards.
- "ticino all" read the zones only when all 87 were on the draft: a zone that failed would silently have been the one of the round before.
- Lugano with the whole line: 1 h 50 min. Slices 25 min, base 45 min.

## The multiplayer stays out of the public version until it is tested (2027-01-01)

- michi, on the summary of version 6: "beamMP non è ancora stato testato lascialo fuori". The notes of a nightly had been copied into the public notes, untested things included.
  Before a nightly becomes the public version: ask for every new part that has never run in the game whether it goes along, and name it in the question.
- `online=no` in publish.txt leaves out `online_ticino.zip` and "Start Ticino Online.bat", and takes the zip off the release. The Lua part (`ticino_mp`) is in the base
  zip, which is the nightly's byte for byte; it does nothing unless a BeamMP session runs (`mp.active()`).
