-- Ticino streaming (GE extension 'ticino_stream'): one TerrainBlock of 2048 x 2048 samples that follows the car,
-- put together from the zone's blocks, and the objects of the 384 m tiles around it (beamng/ticino/README.md).
-- Active only in the level 'ticino'.
--
-- Tried on michi's PC (2026-10-28): the window moves when the car's tile leaves the places
-- FOLLOW_LO..FOLLOW_HI of its 8, and then so far that the car lands at the other end of them (a move froze the game
-- ~1 s: once a tile was one every ~20 s of driving); every 5 s of frame times go to <user folder>/ticino_frames.csv.
--
-- The terrain window moves by whole tiles (cfg.cell samples, 384 m) so that the car's tile stays the 4th or 5th of
-- its 8: the car is always at least 3 tiles (1,152 m) from its edge. The next window is written to /temp/ticino/
-- over several frames (a coroutine, BUDGET_MS a frame: terwin.lua, png.lua) and then swapped in, in one frame, by
-- terrainFile + postApply with a new file name each time (BeamNG.Earth's .ter swap, 92 ms for 2048^2 there; collision
-- follows by the next frame with no reloadCollision: terrain.lua M.swap, docs/research/2026-10-12 section 7).
-- A spawn, a teleport or a car more than a tile out of the window is a "jump": the game is paused, the window and the
-- objects next to the car are made at once, and the game goes on two frames later.
--
-- Parts of this design and of the engine calls come from BeamNG.Earth (c) 2026 TecnaGamer, MIT licence
-- (github.com/TecnaGamer/BeamNG.Earth): terrain.lua (the .ter swap, base colour fields), groundcover.lua
-- (flushGroundCoverGrids after a block change), farfield.lua (runtime TSStatic, setPosRot's quaternion), simhold.lua.
--
-- Console:
--   ticino_stream.status()            what is loaded, the last moves' timings
--   ticino_stream.setFocus(x, y)      stream around (x, y) instead of the car (nil: back to the car); for tests
--   ticino_stream.followCamera(true)  stream around the camera always (tests; the free camera away from the car is
--                                     followed by itself, FOLLOW_FREE_CAMERA)
--   ticino_stream.dropAIRoads()       delete the AI DecalRoads once the AI map is built (each re-clips on every
--                                     terrain change: to measure)
-- With "diagnostics": true in <user folder>/settings/ticino.json every move is logged to <user folder>/ticino_perf.csv.

local terwin = require('ticino/terwin')
local objects = require('ticino/objects')
local forest = require('ticino/forest')
local png = require('ticino/png')
local bc7 = require('ticino/bc7')
local tercache = require('ticino/tercache')
local terkeep = require('ticino/terkeep')
local helper = require('ticino/helper')
local files = require('ticino/files')
local pace = require('ticino/pace')
local texwarm = require('ticino/texwarm')
local gcpace = require('ticino/gcpace')
local lamps = require('ticino/lamps')
local pieces = require('ticino/terpieces')
local simhold = require('ticino/simhold')

local M = {}

M.LEVEL = 'ticino'
-- The burst times below are variant P of the "pari" bench (tests/game/pari/varianti, PC 2026-12-23): with the objects
-- made dynamic first (objects.DYN_FLIP) a frame that makes some no longer redraws the sun's shadow map, so the work can
-- be spread thin: 6 ms every 50 ms instead of 20 every 200. Frames over 33 ms of the 205 s flight 595 -> 52 (the
-- Malcantone v3.5: 145), 89 -> 98 fps, and no longer a queue. With static objects small bursts are the wrong way.
-- Then variant P_pronte (Lugano, 2026-12-23): 4 ms every 34 ms, the work prepared ahead or split
-- (objects.COL_AHEAD_M, COL_PREPARE, SPLIT_MS, forest.PREPARE ...): 227 -> 136 frames over 33 ms, 67 -> 70 fps.
-- The old values: D_prima.json.
M.BUDGET_MS = 4            -- Lua time a frame for the next window's files
M.OBJ_BUDGET_MS = 3        -- and for the objects' queue
M.NEAR_BURST_MS = 6        -- for the objects of the near rings, in one frame (no one-heavy-object break)
M.NEAR_RINGS = 1           -- the objects of the tiles this near the car's (Chebyshev) come before the window's files
M.FAR_BUDGET_MS = 2        -- and for the far ground tiles
M.FOREST_BUDGET_MS = 3     -- and for the forest items (forest.lua, also at most forest.PER_FRAME items)
M.FOREST_JUMP_MS = 1000    -- forest items made at a jump, while the game is paused (3000 made the jump frame 6-7 s)
M.FAR_JUMP_MS = 500        -- far ground tiles made at a jump (the mountains round the new place; the rest comes after)
M.OBJ_JUMP_MS = 1500       -- objects of rings 1..NEAR_RINGS made at a jump (ring 0 is always made whole)
M.FAR_EVERY_MS = 1         -- far ground made each frame beside the objects' queue (it came only when all was idle)
M.FAR_BLD_JUMP_MS = 300    -- far houses made at a jump after the near rings: the town round the new place stands at once
                           -- (rings 2-6 as far houses, objects.lua F.fill) while its streamed houses come over a minute
M.FAR_BLD_BURST_MS = 1     -- of each burst, for the far houses first: behind a long queue (a jump, a fast free camera)
                           -- they got only what the objects left, i.e. nothing
M.FAR_BURST_MS = 1         -- of each burst, for the far ground and (in objects.stepFar) the far trees: they too got only
                           -- what the objects and the forest left, so after the jump's FAR_JUMP_MS no far level and no
                           -- far tree came while objects were queued (PC 2026-11-01 from San Salvatore: the ground ended
                           -- ~6 km out; sim with 3 ms a shape: 166 far tiles for a whole 150 s flight)
M.FAR_TREES_BURST_MS = 1   -- of each burst, for the far trees after the far houses: with only their minimum in turn
                           -- inside stepFar they made ~2 shapes a second, under the ~3 a 33 m/s flight needs, and the
                           -- coarse blocks never came (PC l_A of 1860ef2: 0 coarse after 250 s)
M.COUNTS_EVERY_MS = 10000  -- a line of counts in the log this often (0: none): what lives and waits, next to the fps
M.NO_DYNAMIC_CUBEMAP = false  -- turn off dynamicCubemap on the level's materials at the start (PC test 2026-10-30)
M.BURST_EVERY_MS = 1000    -- > 0: the far objects, trees and far ground come in bursts of BURST_MS once every this
M.BURST_MS = 4             -- many ms, not a few ms in every frame (each frame that changes the scene costs the engine:
                           -- PC test 2026-10-30, Lugano flight 47 fps with 3 ms a frame, 94 with 40 ms bursts a second;
                           -- 2026-10-31 flight: 40 ms 80.0 fps, 1,030 frames over 50 ms; 20 ms 86.3 fps, 672)
M.BURST_DEL_MS = 1         -- of each burst, for the deletions of objects out of range (the tail of the queue)
M.BURST_SPLIT = false      -- true: a burst's parts (deletions, far drops, far houses, far trees, far ground, objects,
                           -- forest) each get a gated frame of their own instead of one frame for all (settings
                           -- "burstSplit"). PC round 2 (2026-12-21): ~450 frames of 50-100 ms a flight once the far
                           -- trees and houses joined the bursts; BeamNG.Earth's governor runs one heavy step a frame
M.BURST_SLOW_MS = 4        -- a burst's objects budget while the car is slower than SLOW_MPS (settings "burstSlowMs"):
                           -- standing in a town at 30 fps the queue went at ~15 objects a second (4,400 queued at Lugano)
M.BURST_EVERY_SLOW_MS = 34   -- bursts this often while the car is slower than SLOW_MPS (standing: the queue of a
M.SLOW_MPS = 4               -- new place, ~8 ms an object in the game, took minutes at one burst a second)
M.ARRIVE_MS = 30000        -- this long after a jump, while the car is slower than SLOW_MPS, a burst is ARRIVE_BURST_MS long: of
M.ARRIVE_BURST_MS = 12     -- 4 ms the far houses, trees and ground took 3 and the town got one object a burst (Lugano, PC
                           -- 2026-12-24: 57 of 3,600 objects in the ten seconds after the arrival). Settings "arriveBurstMs"
M.BURST_QUEUE_REF = 300      -- objects queued over this shorten the time between bursts in proportion
-- objects.DYN_FLIP (settings "dynFlip"): the dynamic objects that came within objects.SHADOW_RING are turned static in
-- one gated frame of their own at most every FLIP_EVERY_MS ("flipEveryMs"), FLIP_MS of Lua at most: one shadow map
-- redraw per batch instead of one per burst (analisi_stream.md: ~20 ms of RenderShadows in each of ~880 burst frames)
M.FLIP_EVERY_MS = 2000
M.FLIP_MS = 10
M.COL_BUDGET_MS = 3        -- and for the collision cells (ProceduralMesh, ~1.7 us a triangle: a 2,500 piece is ~4 ms)
M.SWAP_QUIET_FRAMES = 3    -- no collision rebuild this many frames and ms after a terrain swap: a rebuild in between
M.SWAP_QUIET_MS = 150      -- took the block before its heights were in (BeamNG.Earth roads.lua, a car fell through)
M.FOLLOW_LO = 2            -- the car's tile may be the 3rd to the 6th of the window's 8 (0-based 2..5): the car is at
M.FOLLOW_HI = 5            -- least 2 tiles (768 m) from its edge, a straight drive moves the window every 4 tiles
M.FRAMES_FILE = '/ticino_frames.csv'
M.SLOW_FILE = '/ticino_slow.txt'  -- diagnostics: the slow-frame lines, with the time and the place
M.FRAMES_EVERY_MS = 5000
M.SLOW_FRAME_MS = 120      -- a frame longer than this is logged with what the streamer did in it
M.TB_BASE_TEX_SIZE = 0     -- > 0: the TerrainBlock's baseTexSize (the level has 1024), set at the start (tests)
M.FAR_APART = 0            -- frames between the swap of the terrain and the far tiles' showing (before it) and hiding (after
                           -- it): in flight the swap frame costs 80-106 ms of shadows whatever the block's size, standing
                           -- 35, and about 16 far tiles change in it (a test, 2026-12-23). 0: all in the swap's frame
M.BASE_FORMAT = 'cache'    -- the combined map's file. 'cache': the PNG and, cooked in the frames before (bc7.lua ~13 ms in all, or
                           -- the helper), the file the game would make of it in its own cache (tercache.lua): nothing to cook
                           -- at the move, 130 -> 81 ms on average (PC flight 2026-12-23). 'png': the game cooks it in the frame
                           -- of the move. 'dds' (the material names a .dds): that ground is BLACK, only for comparisons
M.TER_KEEP = true          -- the terrain's cooked textures kept loaded between two moves (terkeep.lua): a move 81 -> 66 ms
M.CACHE_CHECK = false      -- tests: list the game's cache folder (~1000 files) before and after each move, to log what the
                           -- game cooked; it costs a long frame itself
M.OLD_FILES_MS = 15000     -- the files of a window left behind are deleted this long after: the game keeps a texture some
                           -- seconds more and logs "Failed to create resource" when its file goes meanwhile
M.OLD_CACHE_MAX = 200      -- the cache files of left windows (87 kB each) stay till the level ends, at most this many: the game
                           -- keeps the first window's texture for good and complains when its file goes
M.CACHE_AGE_MS = 250       -- a cache file just written is given to the terrain only after this long (not at a jump)
M.BASE_MODE = 'swap'       -- base colour maps at a move: 'swap' (same frame), 'split' (a material a frame), 'jump'
M.POS_MODE = 'setPosition' -- how the block moves: 'setPosition' (0.1-0.16 s on its own) or 'field' (position field,
                           -- then terrainFile: checked after the swap, back to setPosition if the block did not move)
M.RELOAD_DEFER_MS = 3000   -- a rebuild only for props or trees waits for the next one of the collision cells, at most this
M.BASE_COMBINED = true     -- one base colour map for all the streamed materials (each pixel from the map of the material
                           -- under it): the game re-packs one texture at a move instead of 7 (~45 ms each)
M.SIGN_WARM = true         -- sign plates warmed a few a frame before their shape is made (texwarm.roll; "signWarm")
M.TEX_WARM = true          -- cook the level art's textures before the first object (texwarm.lua; settings "texWarm")
M.PREFETCH_MS = 3          -- Lua a frame for reading the next ring's tile files ahead, when nothing else is to do ...
M.PREFETCH_WAIT_MS = 1     -- ... and in the frames that wait for the next burst (0: not there, as before 2026-12-23): in
                           -- flight the queue is seldom empty, and the tiles not read ahead are all decoded in the one
                           -- frame of the tile change (retarget)
M.AI_MAP = false           -- no AI map at all (michi 2026-11-01, "disattivala completamente"): the 57k AI DecalRoads are
                           -- deleted at the start and the map read empty, never again at a jump (the 1.1 GB AI map was
                           -- the live Lua heap every garbage collection walked: the LuaGC frames). Settings "aiMap": true
M.DROP_AI_ROADS = true     -- delete the 12,639 invisible AI DecalRoads once the first jump has read the AI map: each
                           -- re-clipped itself at every terrain move (0.1-0.35 s of the swap); later jumps keep that map
M.CFG_FILE = '/ticino_stream_cfg.json'   -- optional: { "stream": {..}, "objects": {..}, "forest": {..} } fields to override
M.SETTINGS_FILE = '/settings/ticino.json' -- the player's settings (README "Settings"): preset, helper, diagnostics, ...
M.DIAG = false             -- write ticino_frames.csv and ticino_perf.csv (settings "diagnostics"; the log lines stay)
-- Presets of the settings file. "standard" is the level as built and tested; "light" is for PCs with little VRAM or
-- a slow CPU: trees drawn nearer, far ground less far, the houses beyond ~1.7 km as the plain far houses, house details
-- and walls gone sooner, no large texture kept loaded (the scene within a kilometre stays the same). With no preset in the
-- settings (or "auto") the graphics card decides: light below LIGHT_BELOW_GB of its own memory. The level took up to
-- 7.5 GB at Ultra 2560x1440 (PC 2026-12-24), so an 8 GB card has none left: the game then lowers the detail of every
-- texture, the car's dashboard too, and moves textures in and out in every frame (a player's report, 2026-12-27; that
-- this is its cause is a guess from the blurred signs in the pictures).
-- "compact" is for 4 and 6 GB: light still has ~2.1 GB of shapes round the car in the centre of Lugano, compact ~0.7
-- (summed from the slices, 2026-12-27; not measured in the game). The real houses to ~0.8 km, the roads to ~1.2 km, then
-- the far ground and the plain houses; the start draws only the textures the game has to cook.
M.LIGHT_BELOW_GB = 9.5
M.COMPACT_BELOW_GB = 6.5
M.PRESETS = {
  standard = {},
  light = { forest = { RADIUS = 3, SHARE = { [0] = 1.0, 1.0, 0.5, forest.SINGLE }, CACHE_TILES = 80 },
            objects = { CACHE_TILES = 250, FAR_TREES_RADIUS = 24, FAR_TREES_BLOCKS0 = 1, FAR_BLD_RADIUS = 24, VIEW_K = 2,
                        GROUP_R = { ['props/street_life'] = 1, ['props/delineators'] = 1, ['props/shopfronts'] = 1,
                                    ['props/osm/furniture'] = 1, ['roads/markings'] = 2, ['buildings'] = 4,
                                    ['buildings/case_auto'] = 3, ['buildings/house_looks'] = 2, ['buildings/relief'] = 2,
                                    ['walls'] = 4 } },
            texwarm = { KEEP = false, HOLD_MB = 120 },
            level = { farRadius = 10 }, stream = { VIEW_KM = 25 } },
  compact = { forest = { RADIUS = 2, SHARE = { [0] = 1.0, 0.7, 0.4, 0.25 }, CACHE_TILES = 60 },
              objects = { CACHE_TILES = 200, FAR_TREES_RADIUS = 16, FAR_TREES_BLOCKS0 = 1, FAR_BLD_RADIUS = 16,
                          FAR_BLD_BLOCKS0 = 1, VIEW_K = 1.5,
                          GROUP_R = { ['props/street_life'] = 1, ['props/delineators'] = 1, ['props/shopfronts'] = 1,
                                      ['props/osm/furniture'] = 1, ['roads/markings'] = 1, ['buildings'] = 2,
                                      ['buildings/case_auto'] = 1, ['buildings/house_looks'] = 1, ['buildings/relief'] = 1,
                                      ['walls'] = 2,
                                      ['roads/sidewalks'] = 2, ['roads/surfaces'] = 3, ['railway'] = 3,
                                      ['level_objects/vegetation/vineyards'] = 1 } },
              texwarm = { KEEP = false, HOLD_MB = 40, DDS = false },
              level = { farRadius = 8 }, stream = { VIEW_KM = 15 } },
  -- aerial shots (michi 2026-11-01, "riprese aeree comunque dettagliate"): the far trees and houses in their fine
  -- level one block farther (4.6-5.8 km) and both out to ~21 km, the 12 m far ground to ~7 km, 80 km of view, and the
  -- free camera taking the streaming from 200 m. More to draw: for recording, not for driving on a weak PC
  aerial = { objects = { FAR_TREES_RADIUS = 56, FAR_TREES_BLOCKS0 = 3, FAR_BLD_RADIUS = 56, FAR_BLD_BLOCKS0 = 3 },
             level = { farRadius = 20 }, stream = { VIEW_KM = 80, FREE_AWAY_M = 200, FREE_BACK_M = 160 } },
}
-- How far the camera sees (michi 2026-10-31, "io voglio vedere di più da lontano"): with the far levels of the base
-- (farlod.py, objects.lua FAR_LOD) the ground reaches the whole of Ticino, so LevelInfo.visibleDistance goes to VIEW_KM
-- (the level file has 12 km) and the haze thins to FOG_DENSITY (the level's 1.3e-4 hid 70 % at 10 km; 6e-5: 45 % at
-- 10 km, 70 % at 20 km, 90 % at 40 km). Both need postApply (BeamNG.Earth horizon.lua: the field alone does nothing).
-- Settings: "viewKm" (0: the level's own), "fog" (0: the level's own).
M.VIEW_KM = 60
M.FOG_DENSITY = 6e-5
M.HYST_M = 48              -- the car's tile changes only this far past its edge (michi's drive, 2026-10-26: the
                           -- window and the collision went back and forth along a tile edge)
M.MAP_RESET_ON_JUMP = true -- read the AI map again at a jump, while the game is paused (1.9-2.5 s on the laptop)
M.RESET_HOLD_MS = 3000     -- after that map.reset the game stays paused this long while the streamer goes on: the
                           -- engine's next ~2 s are slow whatever is added (PC 2026-10-31: 8 frames of 125-483 ms
                           -- adding 4-8 objects each, GpuCull registry rebuilds; not shapes, materials or the AI
                           -- roads' deletion), so they pass in the pause instead of at the start of the drive
M.MAP_RESET_FRAMES = nil  -- frames after a terrain swap to read the AI map again (nil: never). A map.reset() fixed
                           -- the z 0 nodes near the car but froze the laptop 2-2.5 s every move (run 4); the AI roads
                           -- now have useSubdivisions off (blocks.py), so the graph takes their own heights
M.TEMP = '/temp/ticino/'
M.PERF_FILE = '/ticino_perf.csv'
M.TERRAIN_NAME = 'theTerrain'
M.TER_CHECK_FRAMES = 5     -- frames after a swap: is the ground of the new window there? (0: not looked at). A player's picture of
M.TER_TRIES = 2            -- Airolo (2026-12-27) had no ground at all round the car; the window is then made again in Lua, this often
M.WINDOW = 1024            -- default terrain window (samples) when the build's is larger; settings level.window wins.
                           -- PC A/B 2026-12-21 (Manno north, 33 m/s, 87 zones): 2048 -> 1024 frames over 100 ms 52 -> 29,
                           -- the swap's Lua ~100 -> ~26 ms, 10 moves and no jump
M.TER_MODE = 'window'      -- the drawn terrain: 'window' the one TerrainBlock that follows the car; 'pieces' that block for
                           -- the physics only and a grid of small blocks drawn, at most one placed a frame
                           -- (terpieces.lua; settings "terMode", "terPiece")
-- A window of 2 tiles (level.window 512, 768 m): the car's tile has no place in it that is a whole tile from the edge, so
-- the window follows the car's place in metres: it moves by one tile when the car is half a tile + HYST_M from its
-- middle (144 m from the edge), its files are made before the near objects, and nearer than EDGE_JUMP_M is a jump.
M.EDGE_JUMP_M = 24
-- A window of 4 tiles starts to move when the car enters its last tile, 384 m from the edge. The collision cells, the near
-- objects and the near trees came before that work, and above ~200 km/h they never end: the car reached the edge and the
-- window was made at a jump, the game paused for 1.4-2 s (sim of the A2 Lugano-Grancia, 2026-12-27: none at 120 km/h, 2 at
-- 200, 6 at 250). So the time to the edge at the car's speed decides who comes first (0: off, the old order):
M.WINDOW_FIRST_S = 8       -- less than this: the window before the near objects and trees
M.WINDOW_URGENT_S = 3      -- before the collision cells and their rebuild too
M.WINDOW_COL_S = 1.2       -- ... but collision cells that wait for their rebuild go first down to this
M.WINDOW_LATE_S = 0.6      -- its files ended and swapped in this frame (~100-200 ms, no pause), not a jump at the edge
M.HELPER = true            -- use the helper process's window files when it runs (ticino/helper.lua)
M.HELPER_WAIT_MS = 8000    -- at a jump, wait this long for the helper's window before making it in Lua
M.SERVE_WAIT_MS = 20000    -- at a jump with the Ticino server, wait this long for the tiles round the car (files.lua)
M.SERVE_HOLD_MS = 15000    -- a move of the terrain waits this long for blocks the server has not written yet
M.SERVE_LATE_MS = 180000   -- a window made without some of its blocks is made again when they come, looked at this long
M.SERVE_RINGS = 1          -- the rings of tiles round the car that must be there before the jump goes on
M.GROUP = 'ticino_stream'
M.GATE = true              -- frames that change the scene stay lone spikes between calm frames (pace.lua; settings
                           -- "frameGate": false turns it off)
M.GC_PACE = true           -- Lua garbage collection paced so the engine's full collections (100-300 ms frames) come
                           -- while paused or not at all (gcpace.lua, BeamNG.Earth; settings "gcPace")
M.PACING = false           -- even frame pacing (pace.lua, BeamNG.Earth's framepacer; settings "pacing": true). Off:
                           -- PC flights 2026-11-01 showed no measurable difference (A/B twice at Manno)
M.MINIMAP_PREBUILD = true -- build the stock minimap's road tree in the hold after the map read (see the hold)
M.MINIMAP_WAIT_MS = 10000 -- at most this long past RESET_HOLD_MS for the new map (onNavgraphReloaded)
M.GC_STEP_MS = 40          -- Lua GC steps a frame during the hold (paused)
M.GC_HOLD_MAX_FRAMES = 400 -- the hold lasts until the collector ends its cycles, or this many frames of steps: a time
                           -- cap (3 s) let only 3 frames of 25 ms steps happen (PC 4a53bd1: "not all collected in 75
                           -- ms of steps", then LuaGC 210-370 ms in three frames of the drive)
M.GC_HOLD_MAX_MS = 30000   -- and at most this much longer than RESET_HOLD_MS
M.GC_AFTER_HOLD = true     -- a full Lua garbage collection at the end of the paused hold after a jump's map.reset
M.TERRAIN_SHADOWS = true   -- false: the TerrainBlock casts no sun shadows (BeamNG.Earth terrain.lua: every block move
                           -- redrew the cached sun shadow map for it, 250-340 ms of RenderShadows on a GTX 1060, and
                           -- its screenshots were pixel-identical without; settings "terrainShadows": false). Off only
                           -- after the same screenshot check in the Alps (mountain shadows over the valleys)
M.ENGINE_TOP = 6           -- slow-frame lines name the engine's this many largest subsystems of that frame
-- The free camera (Shift+C) farther than FREE_AWAY_M from the car takes the streaming along: the terrain window, the
-- objects, the trees and the far things follow the camera (michi 2026-11-01: "nello streaming puoi fare che segue anche
-- la cam libera quando schiaccio SHIFT + C?"). The car's ground (the window) and its collision stay behind, so the game
-- is paused meanwhile (the car and the traffic wait where they are) and goes on once the camera is back within
-- FREE_BACK_M or the free camera is off, and the car's surroundings are made again. Nearer than FREE_AWAY_M (drone shots
-- of the car) the streaming stays with the car and nothing is paused. Settings: "followFreeCamera": false turns it off,
-- "freeCameraAwayM" the distance.
M.FOLLOW_FREE_CAMERA = true
M.FREE_AWAY_M = 500
M.FREE_BACK_M = 400
M.FREE_BACK_FRAMES = 3     -- frames after the camera came back before the game goes on (the car's rings queued first)
M.FREE_FAR_M = 1500        -- any camera this far from the car takes the streaming along, free camera reported or not
-- ... but only once the camera has been at the car (within FREE_BACK_M) since the level's start or the car's last
-- teleport (more than CAR_JUMP_M in a frame): at the start the camera stood where the level put it, 6.2 km from the car
-- at Manno, and the streaming jumped there, paused the game and jumped back to the car (a 7.7 s frame; PC 2026-11-01)
M.CAR_JUMP_M = 150
-- A car put elsewhere inside the window (more than HOP_M between two frames: 40 m is 720 km/h at 5 fps) is no jump: its
-- collision cells came a few ms a frame while the game went on, and on a bridge or a wall it fell through. Now the game is
-- paused, the cells are made at once and it goes on after the rebuild, as at a jump. 0: off.
M.HOP_M = 40
-- After a jump or a hop, before the game goes on: a car under the terrain with no floor within FLOOR_M below it is put on
-- the terrain. A place read from the AI map outside the window has z 0, and the car falls for ever from there. A car in a
-- tunnel has the tunnel's floor under it and stays. 0: off.
M.FLOOR_M = 60
-- A car more than UNDER_M below the lowest height of the level (stream.json z0) is under the world, whatever a ray says:
-- put on the terrain also while driving, looked at every UNDER_S seconds (FLOOR_M 0: off)
M.UNDER_M = 5
M.UNDER_S = 2

local st = nil

-- ------------------------------------------------------------------ helpers
local function clockFn()
  local hp = rawget(_G, 'hptimer')
  if hp then
    local ok, t = pcall(hp)
    if ok and t and t.stopAndReset then
      local acc = 0
      t:stopAndReset()
      return function() acc = acc + t:stopAndReset(); return acc end
    end
  end
  return function() return os.clock() * 1000 end
end
local clock = clockFn()

-- the game's pause; in a BeamMP session the player's own car held instead (simhold.lua)
local function sta() return simhold.authority() end

local function pause(on)
  local s = sta()
  if not s or not s.pause then return end
  if on then
    if st.holdUntil then st.holdUntil, st.gcDone, st.gcMs, st.gcCycles, st.gcFrames = nil, nil, nil, nil, nil   -- a jump during the hold after a map.reset: keep its wasPaused
    else st.wasPaused = s.getPause and s.getPause() or false end
    s.pause(true)
  elseif not st.wasPaused and not st.carHold then
    s.pause(false)
  end
end

-- The game paused while the free camera has the streaming away from the car (st.away), and going on once it is back
-- and the car's near rings, collision cells and collision rebuild are made again. A jump's own pause (st.resumeIn, the
-- hold after a map.reset) runs as usual meanwhile, but never unpauses while st.carHold is set (pause(false)); the
-- player's own pause state is taken before either pause (st.wasPaused during a jump). Unpaused by hand while away (the
-- car has no ground under it there): paused again.
local function holdCar()
  local s = sta()
  if not s or not s.pause then return end
  local busy = st.resumeIn or st.holdUntil
  if st.away then
    st.backFrames = nil
    if not st.carHold then
      -- (not "busy and st.wasPaused or getPause()": with wasPaused false that gave the jump's own pause, true, and
      -- the game never went on again; tests/sim_stream.lua FREECAM during the hold after the start's map.reset)
      local userPaused
      if busy then userPaused = st.wasPaused or false
      else userPaused = s.getPause and s.getPause() or false end
      st.carHold = { userPaused = userPaused }
      if not busy then s.pause(true) end
      log('I', 'ticino', string.format('camera %.0f m from the car (%s): the streaming follows the camera, the game '
        .. 'is paused', st.awayM or 0, st.awayHow or '?'))
    elseif not busy and s.getPause and not s.getPause() then
      s.pause(true)
    end
  elseif st.carHold then
    if busy then return end            -- back during a jump's pause: the car's rings are checked after it
    st.backFrames = (st.backFrames or M.FREE_BACK_FRAMES) - 1
    if st.backFrames > 0 or objects.nearPending(M.NEAR_RINGS) or objects.colsPending() or objects.colDirty() then
      return
    end
    if not st.carHold.userPaused then s.pause(false) end
    st.carHold, st.backFrames = nil, nil
    log('I', 'ticino', 'free camera back at the car: the game goes on')
  end
end

-- Is the view the free camera? (as BeamNG.Earth core.lua freeCamera: commands.isFreeCamera, else the active camera's
-- name; each asked with the player 0 and without, any one saying so is enough). On the PC (2026-11-01) none of them
-- ever said so ("free camera on" never logged; the camera far from the car took the streaming by FREE_FAR_M alone):
-- what each call answers is logged whenever it changes, so the next test shows which one could tell.
local function says(f, a)
  local ok, v
  if a then ok, v = pcall(f, a) else ok, v = pcall(f) end
  if not ok then return 'error' end
  return v
end

local function freeCamera()
  local c, cam = rawget(_G, 'commands'), rawget(_G, 'core_camera')
  local a = c and c.isFreeCamera and says(c.isFreeCamera, 0)
  local b = c and c.isFreeCamera and says(c.isFreeCamera)
  local n0 = cam and cam.getActiveCamName and says(cam.getActiveCamName, 0)
  local n1 = cam and cam.getActiveCamName and says(cam.getActiveCamName)
  local r = st.camSays
  if not r or r[1] ~= a or r[2] ~= b or r[3] ~= n0 or r[4] ~= n1 then
    st.camSays = { a, b, n0, n1 }
    log('I', 'ticino', string.format('camera calls: commands.isFreeCamera(0) %s, isFreeCamera() %s, '
      .. 'core_camera.getActiveCamName(0) %s, getActiveCamName() %s', tostring(a), tostring(b), tostring(n0),
      tostring(n1)))
  end
  if a == true then return true, 'commands.isFreeCamera(0)' end
  if b == true then return true, 'commands.isFreeCamera()' end
  if n0 == 'free' then return true, 'core_camera.getActiveCamName(0)' end
  if n1 == 'free' then return true, 'core_camera.getActiveCamName()' end
  return false
end

-- The point the streaming follows: a set focus, the camera (followCamera(true); the free camera away from the car,
-- FOLLOW_FREE_CAMERA), else the car. The third value: the free camera took the streaming from the car (st.away).
local function focus()
  if st.focus then return st.focus[1], st.focus[2], false end
  local cx, cy
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, x, y = pcall(cam.getPositionXYZ)
    if ok and type(x) == 'number' then cx, cy = x, y end
  end
  if st.useCamera and cx then return cx, cy, false end
  local veh = getPlayerVehicle and getPlayerVehicle(0)
  if veh then
    local p = veh:getPosition()
    -- the car teleported: the camera has to come to it first (it may be left where the car was for a frame or two)
    local c = st.carXY
    if c and (p.x - c[1]) ^ 2 + (p.y - c[2]) ^ 2 > M.CAR_JUMP_M * M.CAR_JUMP_M and st.camAtCar then
      st.camAtCar = nil
      log('I', 'ticino', 'the car teleported: the camera takes the streaming only after it has been at the car again')
    end
    if not c then st.carXY = { p.x, p.y } else c[1], c[2] = p.x, p.y end
    if M.FOLLOW_FREE_CAMERA and cx then
      local d2 = (cx - p.x) ^ 2 + (cy - p.y) ^ 2
      local free, how = freeCamera()
      if not st.camAtCar then
        if d2 <= M.FREE_BACK_M * M.FREE_BACK_M then
          st.camAtCar = true
          log('I', 'ticino', string.format('camera at the car (%.0f m): from now on a free camera farther than %d m, '
            .. 'or any camera farther than %d m, takes the streaming', math.sqrt(d2), M.FREE_AWAY_M, M.FREE_FAR_M))
        end
      else
        -- a camera this far from the car is no camera of the car whatever the game says (a test's setPosRot, a
        -- free camera the calls above do not report): it takes the streaming too
        local lim = st.away and M.FREE_BACK_M or M.FREE_AWAY_M
        if (free and d2 > lim * lim) or d2 > M.FREE_FAR_M * M.FREE_FAR_M then
          if not st.away then
            st.awayM, st.awayHow = math.sqrt(d2), free and how or 'no free camera reported, farther than FREE_FAR_M'
          end
          return cx, cy, true
        end
      end
    end
    return p.x, p.y, false
  end
  if cx then return cx, cy, false end
  return nil
end

-- the verge grass goes round the camera when it is near the streaming's place (a drone shot of the car), else round that
local function grassAt(x, y, now)
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, a, b = pcall(cam.getPositionXYZ)
    if ok and type(a) == 'number' and type(b) == 'number' and (a - x) ^ 2 + (b - y) ^ 2 < M.FREE_AWAY_M ^ 2 then x, y = a, b end
  end
  return forest.updateGrass(x, y, now)
end

local function cellOf(x, y)
  local c = st.cfg
  local m = c.cell * c.square
  return math.floor((x - c.origin[1]) / m), math.floor((y - c.origin[2]) / m)
end

-- the car's tile, kept until the car is HYST_M past its edge
local function cellHyst(x, y)
  local cx, cy = cellOf(x, y)
  local c = st.cell
  if not c then return cx, cy end
  local cfg = st.cfg
  local m = cfg.cell * cfg.square
  local x0, y0 = cfg.origin[1] + c[1] * m, cfg.origin[2] + c[2] * m
  local h = M.HYST_M
  if x >= x0 - h and x < x0 + m + h and y >= y0 - h and y < y0 + m + h then return c[1], c[2] end
  return cx, cy
end

-- the window's tile origin that keeps tile c within the places FOLLOW_LO..FOLLOW_HI of n from wc; when it has to move,
-- c lands at the other end of them. Never nearer than 1 tile to the edge: closer is a jump (onUpdate).
local function followPlaces(n)
  return math.max(1, math.min(M.FOLLOW_LO, n / 2 - 1)), math.min(n - 2, math.max(M.FOLLOW_HI, n / 2))
end

local function follow(c, wc, n)
  local lo, hi = followPlaces(n)
  if c - wc < lo then return c - hi end
  if c - wc > hi then return c - lo end
  return wc
end

-- The same for a window of n tiles with the car at p (tiles from the grid's origin, one axis), also for n = 2 (above).
-- jump: the window's place when it is made anew.
local function followAt(p, c, wc, n)
  if n >= 4 then return follow(c, wc, n) end
  local h = M.HYST_M / (st.cfg.cell * st.cfg.square)
  if math.abs(p - (wc + 1)) > 0.5 + h then return math.floor(p + 0.5) - 1 end
  return wc
end

local function jumpAt(p, c, n)
  if n >= 4 then return c - (n / 2 - 1) end
  return math.floor(p + 0.5) - 1
end

-- Is the car (p, its tile c) so far out of its place in the window that it has to be made at once? n >= 6: more than a
-- tile out; a 4-tile window: out of the window, as its places 1..2 leave no tile between them and that margin (every move
-- was a jump, sim 2026-12-21); 2 tiles: EDGE_JUMP_M from the edge
local function outAt(p, c, wc, n)
  if n < 4 then
    local e = M.EDGE_JUMP_M / (st.cfg.cell * st.cfg.square)
    return p < wc + e or p > wc + n - e
  end
  local jm = n >= 6 and 1 or 0
  return c - wc < jm or c - wc > n - 1 - jm
end

local function tilePos(x, y)
  local c = st.cfg
  local m = c.cell * c.square
  return (x - c.origin[1]) / m, (y - c.origin[2]) / m
end

-- the helper guesses the next window from the follow places: a 2-tile window has none, and its files are small
local function useHelper() return M.HELPER and st.cfg.window / st.cfg.cell >= 4 end

-- what the last frame changed in the scene (objects made/deleted, colliders, the slowest spawn, forest passes and
-- items, collision rebuilds), for the slow-frame log line
-- What changed the scene in the last frame, as short tags (the frames over 50 ms are counted by them in the counts line:
-- PC round 2 had ~450 such frames a flight, under the slow-frame line's threshold, with no breakdown at all)
local function frameTags(o, f, o0, f0)
  if not (o and f and o0 and f0) then return 'start' end
  local t = {}
  if o.created > o0.created then t[#t + 1] = 'obj' end
  if o.deleted > o0.deleted then t[#t + 1] = 'del' end
  if o.colMade > o0.colMade or (st.reloads or 0) > (st.reloadsAt or 0) then t[#t + 1] = 'col' end
  if f.touched > f0.touched then t[#t + 1] = 'forest' end
  if (o.far or 0) > (o0.far or 0) or (o.farDel or 0) > (o0.farDel or 0) then t[#t + 1] = 'farGround' end
  if (o.ft or 0) > (o0.ft or 0) or (o.ftDel or 0) > (o0.ftDel or 0) then t[#t + 1] = 'farTrees' end
  if (o.fb or 0) > (o0.fb or 0) or (o.fbDel or 0) > (o0.fbDel or 0) then t[#t + 1] = 'farHouses' end
  if (o.flipped or 0) > (o0.flipped or 0) then t[#t + 1] = 'flip' end
  if #t == 0 then return st.act == 'terrain swap' and 'swap' or 'none/' .. tostring(st.act) end
  return table.concat(t, '+')
end

local function frameWork(o, f)
  local o0, f0 = st.snapO, st.snapF
  if not (o and f and o0 and f0) then return '' end
  local s = string.format(' | objects +%d -%d (colliders +%d), forest passes %d items +%d -%d, reloads %d, '
    .. 'far ground +%d -%d, far trees +%d -%d, far houses +%d -%d',
    o.created - o0.created, o.deleted - o0.deleted, o.colMade - o0.colMade, f.touched - f0.touched,
    f.made - f0.made, f.removed - f0.removed, (st.reloads or 0) - (st.reloadsAt or 0),
    (o.far or 0) - (o0.far or 0), (o.farDel or 0) - (o0.farDel or 0), (o.ft or 0) - (o0.ft or 0),
    (o.ftDel or 0) - (o0.ftDel or 0), (o.fb or 0) - (o0.fb or 0), (o.fbDel or 0) - (o0.fbDel or 0))
  if (o.flipped or 0) > (o0.flipped or 0) or (o.dynMade or 0) > (o0.dynMade or 0) then
    s = s .. string.format(', made dynamic %d, turned static %d', (o.dynMade or 0) - (o0.dynMade or 0),
      (o.flipped or 0) - (o0.flipped or 0))
  end
  if o.maxSpawn > 0 then
    s = s .. string.format(', spawns %.0f ms, slowest %.0f ms %s', o.spawnMs or 0, o.maxSpawn, tostring(o.maxShape))
  end
  -- the streamer's own Lua time in that frame: the rest of the frame is the engine (PC flight of ef915d5: frames of
  -- 120-460 ms adding 2-8 objects whose spawns took 10 ms at most)
  if st.luaMs then s = s .. string.format(', lua %.0f ms', st.luaMs) end
  if f.touched > f0.touched then s = s .. ' (tile ' .. tostring(f.lastKey) .. ')' end
  -- what a frame of no work ("gate", "wait burst", "nothing to do") may still be paying for: the engine cooks a texture,
  -- reloads it or draws a new shape in the frames after the one that asked (PC rounds r3/r4 of 2026-12-21: "gate" 84-103
  -- ms with lua 0-2, all Ticking and TextureCooker)
  if (o.tiles or 0) > (o0.tiles or 0) then
    s = s .. string.format(', tile files decoded %d (%d at once)', o.tiles - o0.tiles, o.tilesSync - o0.tilesSync)
  end
  if (o.colDel or 0) > (o0.colDel or 0) then s = s .. string.format(', collision pieces deleted %d', o.colDel - o0.colDel) end
  if (st.quadsNow or 0) > 0 then s = s .. string.format(', sign plates loaded %d', st.quadsNow) end
  local w = st.lastWork
  if w then s = s .. string.format(', last work: %s %.0f ms before', w.act, st.frameT0 - w.t) end
  local n = st.newShapes
  if n and st.frameT0 - n.t < 1500 then
    s = s .. string.format(', %d first-time shapes %.0f ms before (last %s)', n.n, st.frameT0 - n.t, tostring(n.name))
  end
  return s
end

-- once a frame, after its line: what the frame did is what the next ones may pay for
local function noteWork(o, now)
  local o0 = st.snapO
  if st.act and st.gate and st.gate.workedNow then st.lastWork = { act = st.act, t = st.frameT0 or now } end
  if o and o0 and (o.seen or 0) > (o0.seen or 0) then
    st.newShapes = { n = o.seen - o0.seen, name = o.lastSeen, t = st.frameT0 or now }
  end
end

-- frame times: every FRAMES_EVERY_MS one line of fps, the worst frame, frames over 50 and 100 ms, moves and rebuilds
local function frameStats()
  local now = clock()
  local f = st.frames
  if not f then
    st.frames = { t0 = now, last = now, n = 0, worst = 0, over50 = 0, over100 = 0, moves = st.moves, reloads = st.reloads,
                  lines = { 'time,seconds,fps,worstMs,over50,over100,moves,reloads' } }
    return
  end
  local d = now - f.last
  M.frameMs = d      -- the whole frame that ends now, its Lua and its render (tests/game/pari: any later clock cuts it in two)
  f.last = now
  f.n = f.n + 1
  -- the frames of the next window's files by the wall clock, start of onUpdate to start of onUpdate: a frame's Lua and its
  -- render together (the game's dtRaw splits them): the longest, and the one that ended the files
  local j = st.job
  if j and not j.helper and j.frames > 0 and not j.endMs then
    if d > (j.maxMs or 0) then j.maxMs = d end
    if j.done then j.endMs, j.endLua, j.endEngine, j.endFrame = d, st.luaMs or 0, pace.engineTop(4), st.gate.frame end
  end
  local oc, fc = objects.counts(), forest.counts()
  st.frameT0 = st.frameT0 or now                 -- when the frame that ends now began
  local tags = d > 50 and frameTags(oc, fc, st.snapO, st.snapF) or nil
  if d > M.SLOW_FRAME_MS then          -- what the streamer did in that frame (st.act, set by onUpdate)
    local eng = (M.ENGINE_TOP or 0) > 0 and pace.engineTop(M.ENGINE_TOP) or ''
    local line = string.format('slow frame %.0f ms, streamer: %s%s%s', d, tostring(st.act), frameWork(oc, fc),
      eng ~= '' and (' | engine ' .. eng) or '')
    log('W', 'ticino', line)
    -- the game's log stops at 15,000 lines and lost the middle of the long flights: with diagnostics a file of its own
    if M.DIAG then
      local sl = f.slow or {}
      f.slow = sl
      if #sl < 3000 then sl[#sl + 1] = string.format('%.1f s, %.0f %.0f: %s', now / 1000, st.lastXY and st.lastXY[1] or 0, st.lastXY and st.lastXY[2] or 0, line) end
    end
  end
  noteWork(oc, now)
  st.frameT0, st.quadsNow = now, 0
  st.act = 'idle'
  st.snapO, st.snapF, st.reloadsAt = oc, fc, st.reloads
  -- a line of counts every COUNTS_EVERY_MS: what lives and what waits next to the fps of those seconds (the far trees
  -- of 1860ef2 grew unseen along a flight: their lines came only at tile changes)
  if (M.COUNTS_EVERY_MS or 0) > 0 then
    local c = st.cnt
    if not c then
      st.cnt = { t0 = now, n = 0, over50 = 0, by = {} }
    else
      c.n = c.n + 1
      if d > 50 then
        c.over50 = c.over50 + 1
        c.by[tags] = (c.by[tags] or 0) + 1
      end
      if now - c.t0 >= M.COUNTS_EVERY_MS then
        local fs, gs = forest.stats() or {}, gcpace.status()
        local by = {}
        for k, n in pairs(c.by) do by[#by + 1] = k .. ' ' .. n end
        table.sort(by)
        log('I', 'ticino', string.format('counts: %.1f fps, %d frames over 50 ms in %.0f s (%s) | %s | forest %d items in %d '
          .. 'tiles (%d queued) | Lua %.0f MB | gc full %d (%d paused, %d provoked), paced %d ms', c.n * 1000 / (now - c.t0),
          c.over50, (now - c.t0) / 1000, table.concat(by, ', '), objects.countsLine(), fs.items or 0, fs.tiles or 0,
          fs.queued or 0, collectgarbage('count') / 1024, gs.fulls, gs.fullsHidden, gs.provoked, gs.paceMs))
        gcpace.resetStats()
        st.cnt = { t0 = now, n = 0, over50 = 0, by = {} }
      end
    end
  end
  local a = st.afterSwap               -- the frames right after a swap (the frame of the swap is next1Ms)
  if a then
    a.n = a.n + 1
    a.rec['next' .. a.n .. 'Ms'] = d
    if a.n >= 4 then st.afterSwap = nil end
  end
  if d > f.worst then f.worst = d end
  if d > 50 then f.over50 = f.over50 + 1 end
  if d > 100 then f.over100 = f.over100 + 1 end
  local span = now - f.t0
  if span < M.FRAMES_EVERY_MS then return end
  f.lines[#f.lines + 1] = string.format('%s,%.1f,%.1f,%.0f,%d,%d,%d,%d', os.date('%H:%M:%S'), span / 1000,
    f.n * 1000 / span, f.worst, f.over50, f.over100, st.moves - f.moves, st.reloads - f.reloads)
  if #f.lines > 2000 then table.remove(f.lines, 2) end
  if M.DIAG then
    pcall(writeFile, M.FRAMES_FILE, table.concat(f.lines, '\n') .. '\n')
    if f.slow then pcall(writeFile, M.SLOW_FILE, table.concat(f.slow, '\n') .. '\n') end
  end
  f.t0, f.n, f.worst, f.over50, f.over100, f.moves, f.reloads = now, 0, 0, 0, 0, st.moves, st.reloads
end

local function perfLine(t)
  st.perf[#st.perf + 1] = t
  local cols = { 'time', 'kind', 'wx', 'wy', 'buildMs', 'buildFrames', 'applyMs', 'grassMs', 'farMs', 'worstFrameMs',
                 'objsQueued', 'reloadMs', 'live', 'colliders', 'colCells', 'afterReloadWorstMs', 'afterReloadSlowFrames',
                 'baseMs', 'posMs', 'terMs', 'postMs', 'next1Ms', 'next2Ms', 'next3Ms', 'next4Ms', 'nearMs', 'helper', 'helperWaitMs' }
  local lines = { table.concat(cols, ',') }
  for _, r in ipairs(st.perf) do
    local v = {}
    for i, k in ipairs(cols) do v[i] = r[k] ~= nil and (type(r[k]) == 'number' and string.format('%.2f', r[k]) or tostring(r[k])) or '' end
    lines[#lines + 1] = table.concat(v, ',')
  end
  if M.DIAG then pcall(writeFile, M.PERF_FILE, table.concat(lines, '\n') .. '\n') end
end

-- ------------------------------------------------------------------ window files
-- the ao maps of the streamed materials, each once (part of the cache file's name); read before the first move changes a
-- field, and only the colour map ever changes
local function aoMaps()
  if not st.aos then
    local seen = {}
    st.aos = {}
    for _, bm in ipairs(st.baseMats) do
      local ao = tostring(bm.obj:getField('aoBaseTex', 0) or '')
      if not seen[ao] then seen[ao] = true; st.aos[#st.aos + 1] = ao end
    end
  end
  return st.aos
end

-- BASE_FORMAT 'cache': the cooked map (a string, or a function that makes it) of the PNG at p, into the game's cache; the
-- job's files grow by it. An error costs only the gain: the game cooks the PNG itself
local function putCache(job, p, data)
  local ok, res = pcall(function()
    local d = type(data) == 'function' and data() or data
    job.stage = 'cache file'
    return tercache.put(p, aoMaps(), d)
  end)
  if ok then
    job.cache, job.cacheAt = res, clock()
    if M.DIAG then
      for _, c in ipairs(res) do log('I', 'ticino', string.format('cache file written: %s for window (%d, %d), %s', tercache.name(c), job.wx, job.wy, p)) end
    end
    if M.CACHE_CHECK then job.cacheSeen = tercache.names() end
  elseif not st.cacheErr then
    st.cacheErr = true
    log('W', 'ticino', 'terrain cache file not written, the game cooks the map itself: ' .. tostring(res))
  end
end

-- A coroutine that writes the window at (wx, wy) and returns its files. yieldFn decides when to give the frame back.
local function makeJob(wx, wy, again)
  st.serial = st.serial + 1
  local serial = st.serial
  local job = { wx = wx, wy = wy, serial = serial, ms = 0, frames = 0, again = again }
  -- the helper's files, if it has the window ready (only the combined base map: the helper makes no other)
  local h = not again and useHelper() and M.BASE_COMBINED and st.layerKey and helper.take(wx, wy)
  if h then
    job.ter, job.base, job.helper = h.ter, { combined = h.base }, true
    if h.dds then job.extra = { h.dds } end
    job.co = coroutine.create(function(yieldFn)
      if M.BASE_FORMAT ~= 'cache' or not h.base then return true end
      local data = h.dds and tercache.read(h.dds)
      -- an older helper, or a window made before it was asked: cooked here, same pixels (not with the Ticino server: a
      -- block that it has not unpacked yet would be grey here)
      if data or not files.serving() then
        putCache(job, h.base, data or function()
          local Wp = st.cfg.window / st.cfg.basePx
          job.stage = 'layers of the .ter'
          local layers = terwin.terLayers(h.ter, st.cfg, yieldFn)
          job.stage = 'base map'
          local rows = terwin.combinedRows(st.bcache, st.cfg, st.layerKey, layers, wx, wy, yieldFn)
          job.stage = 'cooking'
          return table.concat(bc7.parts(rows, Wp, yieldFn))
        end)
      end
      return true
    end)
    return job
  end
  job.co = coroutine.create(function(yieldFn)
    job.stage = 'blocks'
    -- a block that the server has not written yet would be ground at height 0 for good (a player's log, 2026-12-27)
    if files.serving() then
      st.tcache:dropMissing()
      st.bcache:dropMissing()
      job.late = files.lateBlocks(wx, wy)
    end
    local parts = terwin.terParts(terwin.yieldingCache(st.tcache, yieldFn), st.cfg, wx, wy, yieldFn)
    job.stage = '.ter'
    job.ter = M.TEMP .. 'w' .. serial .. '.ter'
    assert(terwin.writeParts(job.ter, parts, yieldFn))
    job.base, job.stage = {}, 'base map'
    if M.BASE_COMBINED and st.layerKey then
      local ok, err = pcall(function()
        local Wp, rows = st.cfg.window / st.cfg.basePx, nil
        if st.slotPx and st.slotPx > Wp then  -- a 512 window: its map at the texture set's size
          rows, Wp = terwin.baseAt(st.tcache, st.bcache, st.cfg, st.layerKey, wx, wy, st.slotPx, yieldFn)
        else rows = terwin.combinedRows(st.bcache, st.cfg, st.layerKey, parts, wx, wy, yieldFn) end
        local dds = M.BASE_FORMAT == 'dds'
        local p = M.TEMP .. 'base_' .. serial .. (dds and '.dds' or '.png')
        assert(terwin.writeParts(p, dds and bc7.parts(rows, Wp, yieldFn) or png.parts(rows, Wp, Wp, yieldFn), yieldFn))
        job.base.combined = p
        if M.BASE_FORMAT == 'cache' then putCache(job, p, function() job.stage = 'cooking'; return table.concat(bc7.parts(rows, Wp, yieldFn)) end) end
      end)
      if not ok then
        log('E', 'ticino', 'combined base map failed, back to one map a material: ' .. tostring(err))
        M.BASE_COMBINED = false
      end
    end
    parts = nil
    for _, key in ipairs(job.base.combined and {} or st.cfg.baseTextures or {}) do
      local parts = terwin.basePngParts(terwin.yieldingCache(st.bcache, yieldFn), st.cfg, key, wx, wy, yieldFn)
      local p = M.TEMP .. key .. '_' .. serial .. '.png'
      assert(terwin.writeParts(p, parts, yieldFn))
      job.base[key] = p
      yieldFn()
    end
    return true
  end)
  return job
end

-- Run the job for budgetMs (nil: to the end). Returns true when it is finished.
local function runJob(job, budgetMs)
  local t0 = clock()
  -- the coroutine keeps the yield function of its first resume: it reads this frame's start and budget from the job
  job.t0, job.budget = t0, budgetMs
  local yieldFn = function() if job.budget and clock() - job.t0 > job.budget then coroutine.yield() end end
  local stage = job.stage or 'start'
  local ok, err = coroutine.resume(job.co, yieldFn)
  local ms = clock() - t0
  job.ms = job.ms + ms
  -- the longest frame and what it did (with a budget the yields should keep it near BUDGET_MS)
  if ms > (job.stepMs or 0) then job.stepMs, job.stepAt = ms, stage .. (job.stage ~= stage and ' to ' .. tostring(job.stage) or '') end
  job.frames = job.frames + 1
  if not ok then
    log('E', 'ticino', 'window files failed: ' .. tostring(err))
    job.failed = true
    return true
  end
  return coroutine.status(job.co) == 'dead'
end

-- The job's .ter on the disk: nil when it is whole, else what is wrong (a full disk, a file taken away by another program)
local function terFault(job)
  local W = st.cfg.window
  local f = io.open(job.ter, 'rb')
  if not f then return 'not there' end
  local n = f:seek('end')
  f:close()
  if n < 9 + 3 * W * W then return string.format('%d bytes of at least %d', n, 9 + 3 * W * W) end
end

-- The heights the game gives at five places of the window against those of its .ter. Returns the number of places that
-- differ (holes left out), the number compared and the first difference in words.
M.TER_OFF_M = 5
local function groundFaults(job)
  local cfg, W = st.cfg, st.cfg.window
  local f = io.open(job.ter, 'rb')
  if not f then return 0, 0 end
  local bad, seen, first = 0, 0, nil
  for _, p in ipairs({ { 0.5, 0.5 }, { 0.3, 0.3 }, { 0.7, 0.3 }, { 0.3, 0.7 }, { 0.7, 0.7 } }) do
    local c, r = math.floor(W * p[1]), math.floor(W * p[2])
    f:seek('set', 5 + 2 * (r * W + c))
    local h = f:read(2)
    f:seek('set', 5 + 2 * W * W + r * W + c)
    local l = f:read(1)
    if h and #h == 2 and l and l:byte() ~= 255 then
      local want = cfg.z0 + (h:byte(1) + 256 * h:byte(2)) / 65535 * cfg.maxHeight
      local x, y = cfg.origin[1] + (job.wx + c) * cfg.square, cfg.origin[2] + (job.wy + r) * cfg.square
      local ok, got = pcall(function() return core_terrain.getTerrainHeight(vec3(x, y, 0)) end)
      if not ok then f:close() return 0, 0 end                 -- no such function: nothing can be said
      seen = seen + 1
      if type(got) ~= 'number' or math.abs(got - want) > M.TER_OFF_M then
        bad = bad + 1
        first = first or string.format('at (%.0f, %.0f) %s instead of %.1f', x, y, tostring(got), want)
      end
    end
  end
  f:close()
  return bad, seen, first
end

local function removeFiles(job)
  if not job then return end
  local fs = { job.ter }
  for _, p in pairs(job.base or {}) do fs[#fs + 1] = p end
  for _, p in ipairs(job.cache or {}) do fs[#fs + 1] = p end
  for _, p in ipairs(job.extra or {}) do fs[#fs + 1] = p end
  for _, p in ipairs(fs) do
    if p and FS:fileExists(p) then
      pcall(function() FS:removeFile(p) end)
      if M.DIAG and job.cache and p == job.cache[1] then
        log('I', 'ticino', string.format('cache file deleted: %s of window (%d, %d)%s', tercache.name(p), job.wx, job.wy,
          FS:fileExists(p) and ', but it is still there' or ''))
      end
    end
  end
end

-- the same, OLD_FILES_MS from now: one window a frame (all: at once)
local function removeLater(job)
  if job then st.old = st.old or {}; st.old[#st.old + 1] = { t = clock(), job = job } end
end
local function removeOld(all)
  while st.old and st.old[1] and (all or clock() - st.old[1].t >= M.OLD_FILES_MS) do
    local job = table.remove(st.old, 1).job
    if job.cache and not all then
      st.oldCache = st.oldCache or {}
      st.oldCache[#st.oldCache + 1] = { cache = job.cache, wx = job.wx, wy = job.wy }
      job.cache = nil
      if #st.oldCache > M.OLD_CACHE_MAX then removeFiles(table.remove(st.oldCache, 1)) end
    end
    removeFiles(job)
    if not all then return end
  end
end

-- the base colour maps of the job's window on the terrain materials (all, or only those of list)
local function setBase(job, list)
  local cfg = st.cfg
  local unit = cfg.baseSizeUnit == 'metres' and cfg.square or 1
  local size = tostring(cfg.window * unit)
  if #st.baseMats == 0 then log('W', 'ticino', 'no terrain material takes the base colour map') end
  for _, bm in ipairs(list or st.baseMats) do
    local p = job.base.combined or job.base[bm.key]
    if p then
      if list == nil and not FS:fileExists(p) then log('W', 'ticino', 'base colour map missing: ' .. p) end
      bm.obj:setField('baseColorBaseTex', 0, p)
      bm.obj:setField('baseColorBaseTexSize', 0, size)
    end
  end
end

-- Swap the finished job's window in (one frame). BASE_MODE 'swap': the base colour maps in the same frame;
-- 'split': one material a frame after it (st.basePending); 'jump': only at a jump (a move keeps the old maps).
local function apply(job, kind)
  local cfg = st.cfg
  local t0 = clock()
  local mode = kind == 'jump' and 'swap' or M.BASE_MODE
  if mode == 'swap' then setBase(job) end
  local tBase = clock() - t0
  local tb = st.tb
  local px, py, pz = cfg.origin[1] + job.wx * cfg.square, cfg.origin[2] + job.wy * cfg.square, cfg.z0
  tb:setField('maxHeight', 0, tostring(cfg.maxHeight))
  if M.POS_MODE == 'field' then
    tb:setField('position', 0, string.format('%.3f %.3f %.3f', px, py, pz))
  else
    tb:setPosition(vec3(px, py, pz))
  end
  local tPos = clock() - t0 - tBase
  tb:setField('terrainFile', 0, job.ter)
  local tTer = clock() - t0 - tBase - tPos
  tb:postApply()
  local p = tb:getPosition()
  if math.abs(p.x - px) > 0.5 or math.abs(p.y - py) > 0.5 or math.abs(p.z - pz) > 0.5 then
    log('W', 'ticino', string.format('terrain at (%.1f, %.1f, %.1f) after the swap, not (%.1f, %.1f, %.1f): setPosition',
      p.x, p.y, p.z, px, py, pz))
    M.POS_MODE = 'setPosition'
    tb:setPosition(vec3(px, py, pz))
  end
  pieces.physicsMoved(job.wx, job.wy)
  local tPost = clock() - t0 - tBase - tPos - tTer
  local tApply = clock() - t0
  if mode == 'split' then
    st.basePending = { job = job, i = 1 }
  end
  local flush = rawget(_G, 'flushGroundCoverGrids')
  if flush then pcall(flush) end
  local tGrass = clock() - t0 - tApply
  st.window = { job.wx, job.wy }
  st.late = nil
  if job.late and #job.late > 0 then
    st.late = { wx = job.wx, wy = job.wy, t0 = clock(), at = clock() }
    log('W', 'ticino', string.format('window (%d, %d) has no ground in %d blocks that the Ticino server has not written yet: %s',
      job.wx, job.wy, #job.late, table.concat(job.late, ' ')))
  end
  local n = cfg.window / cfg.cell
  local cx, cy = st.cell and st.cell[1] or job.wx / cfg.cell + n / 2 - 1, st.cell and st.cell[2] or job.wy / cfg.cell + n / 2 - 1
  if kind == 'move' and M.FAR_APART > 0 and M.TER_MODE == 'window' then
    st.farIn = M.FAR_APART
  else
    st.farIn = nil
    objects.farBefore(nil)
    objects.updateFar(cx, cy, job.wx / cfg.cell, job.wy / cfg.cell, n)
  end
  local tFar = clock() - t0 - tApply - tGrass
  removeLater(st.prevJob)
  st.prevJob = st.curJob
  st.curJob = job
  st.moves = st.moves + 1
  st.quiet = { frames = M.SWAP_QUIET_FRAMES, ms = M.SWAP_QUIET_MS }
  if M.MAP_RESET_FRAMES then st.mapResetIn = M.MAP_RESET_FRAMES end
  st.terCheck = M.TER_CHECK_FRAMES > 0 and { job = job, frames = M.TER_CHECK_FRAMES } or nil
  st.watch = { frames = 10, worst = 0, rec = { time = os.date('%H:%M:%S'), kind = kind, wx = job.wx, wy = job.wy,
    buildMs = job.ms, buildFrames = job.frames, applyMs = tApply, grassMs = tGrass, farMs = tFar,
    baseMs = tBase, posMs = tPos, terMs = tTer, postMs = tPost, helper = job.helper and 1 or 0, helperWaitMs = job.waitMs } }
  st.afterSwap = { rec = st.watch.rec, n = 0 }
  if job.cacheSeen and mode ~= 'jump' then st.cacheCheck = { job = job, frames = 60 } end
  log('I', 'ticino', string.format('%s: window at (%d, %d): files %.0f ms in %d frames (longest %.1f: %s)' .. (job.helper and ' (helper)' or '') .. ', swap %.1f ms (base %.1f, '
    .. 'position %.1f, terrainFile %.1f, postApply %.1f), grass %.1f ms', kind, job.wx, job.wy, job.ms, job.frames,
    job.stepMs or 0, job.stepAt or '', tApply, tBase, tPos, tTer, tPost, tGrass))
  if job.endMs then
    log('I', 'ticino', string.format('window files: last frame %.1f ms (lua %.1f; engine %s), longest %.1f ms, swap %d '
      .. 'frames after it', job.endMs, job.endLua, job.endEngine, job.maxMs, st.gate.frame - job.endFrame))
  end
end

-- The drawn terrain's pieces (TER_MODE 'pieces'): the files of the next missing piece, budgetMs of Lua a frame, then the
-- piece on its block in a gated frame of its own. Returns true when the frame was used.
local function stepPieces(budgetMs, gate)
  if not pieces.pending() then return false end
  st.act = 'terrain piece files'
  if not pieces.prepare(budgetMs) then return true end
  if gate and not gate() then return true end
  local r = pieces.commit()
  if not r then return true end
  st.act = 'terrain piece'
  if gate then st.gate:worked() end
  local rec = { time = os.date('%H:%M:%S'), kind = r.created and 'piece made' or 'piece', wx = r.wx, wy = r.wy,
                buildMs = r.buildMs, buildFrames = r.frames, applyMs = r.ms, pieces = r.n }
  local flush = rawget(_G, 'flushGroundCoverGrids')   -- (any block's change empties the grass of the whole level)
  if flush then
    local t0 = clock()
    pcall(flush)
    rec.grassMs = clock() - t0
  end
  if not st.watch then st.afterSwap = { rec = rec, n = 0 } end
  if M.DIAG then st.perf[#st.perf + 1] = rec end      -- (written with the next line of the perf file)
  return true
end

-- ------------------------------------------------------------------ jump (spawn, teleport)
-- The terrain's height at (x, y), or nil and why. (core_terrain is an extension the game loads at its first use: rawget
-- on _G gave nil and the check below left without a word, PC 2026-12-24)
local function groundAt(x, y)
  local why = 'no core_terrain'
  local ok, h = pcall(function() return core_terrain.getTerrainHeight(vec3(x, y, 0)) end)
  if ok and type(h) == 'number' and h >= st.cfg.z0 then return h end
  why = 'core_terrain: ' .. tostring(h)
  ok, h = pcall(function() return be:getSurfaceHeightBelow(vec3(x, y, 3000)) end)
  if ok and type(h) == 'number' and h >= st.cfg.z0 then return h end
  return nil, why .. ', surface: ' .. tostring(h)
end

-- The car on the terrain if it stands under it with nothing below (FLOOR_M). When: 'jump' (after the collision rebuild,
-- still paused) or 'fall' (carFalls). Each way out says why in the log.
local function carToFloor(when)
  if M.FLOOR_M <= 0 then return end
  local function out(level, fmt, ...)
    log(level, 'ticino', 'car and ground (' .. when .. '): ' .. string.format(fmt, ...))
  end
  local ok, err = pcall(function()
    local veh = getPlayerVehicle and getPlayerVehicle(0)
    if not veh then return out('I', 'no car') end
    if st.away then return out('I', 'the free camera has the streaming, not checked') end
    if not simhold.own(veh) then return out('I', 'another player\'s car, not checked') end
    local cfg, p = st.cfg, veh:getPosition()
    local sx, sy = (p.x - cfg.origin[1]) / cfg.square, (p.y - cfg.origin[2]) / cfg.square
    if sx < st.window[1] or sy < st.window[2] or sx > st.window[1] + cfg.window or sy > st.window[2] + cfg.window then
      return out('I', 'the car at (%.0f, %.0f) is outside the terrain window, not checked', p.x, p.y)
    end
    local h, why = groundAt(p.x, p.y)
    if not h then return out('W', 'no terrain height at (%.0f, %.0f): %s', p.x, p.y, why) end
    if p.z > h - 2 and h < cfg.z0 + 0.01 then return out('W', 'car at z %.1f, terrain %.1f: the lowest height, no ground here', p.z, h) end
    if p.z > h - 2 then return out('I', 'car at z %.1f, terrain %.1f: fine', p.z, h) end
    -- under the lowest ground of the level there is no tunnel: no ray needed
    if p.z > cfg.z0 - M.UNDER_M then
      local d = castRayStatic(vec3(p.x, p.y, p.z + 1), vec3(0, 0, -1), M.FLOOR_M)
      if type(d) == 'number' and d > 0 and d < M.FLOOR_M then
        return out('I', 'car at z %.1f, terrain %.1f, a floor %.1f m below: a tunnel, it stays', p.z, h, d - 1)
      end
    end
    local v = veh:getDirectionVector()                    -- (vehicles face -Y)
    local q = quatFromDir(vec3(-v.x, -v.y, 0), vec3(0, 0, 1))
    veh:setPositionRotation(p.x, p.y, h + 1, q.x, q.y, q.z, q.w)
    out('W', 'the car was at (%.0f, %.0f) z %.1f, %.1f m under the terrain with no floor below: now on the terrain',
      p.x, p.y, p.z, h - p.z)
  end)
  if not ok then out('W', 'not checked: %s', tostring(err)) end
end

-- A car already under the world while the game goes on (it fell through, or was put there with no jump): looked at every
-- UNDER_S seconds, no ray and no line in the log unless it is there
local function carFalls(dt)
  if M.FLOOR_M <= 0 or st.away then return end
  st.underT = (st.underT or 0) + (dt or 0)
  if st.underT < M.UNDER_S then return end
  st.underT = 0
  local veh = getPlayerVehicle and getPlayerVehicle(0)
  local p = veh and veh:getPosition()
  if p and p.z < st.cfg.z0 - M.UNDER_M then carToFloor('fall') end
end

-- The car put elsewhere inside the window (HOP_M): paused till its tile and its collision cells are in the physics
local function hop(x, y, d)
  if not st.holdUntil then pause(true) end      -- (in the hold after a map.reset the game is paused already)
  local cx, cy = cellHyst(x, y)
  if st.cell[1] ~= cx or st.cell[2] ~= cy then
    st.cell = { cx, cy }
    objects.retarget(cx, cy)
    forest.retarget(cx, cy)
    local c = st.cfg.cell
    objects.updateFar(cx, cy, st.window[1] / c, st.window[2] / c, st.cfg.window / c)
  end
  local t0 = clock()
  objects.step(clock, nil, 0)
  objects.updateCols(x, y, true)
  objects.stepCols(clock, nil)
  st.hopReload = true
  st.resumeIn = M.SWAP_QUIET_FRAMES + 2
  log('I', 'ticino', string.format('the car moved %.0f m at once, to (%.0f, %.0f): paused till its ground is there (%.0f ms)',
    d, x, y, clock() - t0))
end

local function jump(x, y)
  local cfg = st.cfg
  local n = cfg.window / cfg.cell
  local cx, cy = cellOf(x, y)
  local px, py = tilePos(x, y)
  local wcx, wcy = jumpAt(px, cx, n), jumpAt(py, cy, n)
  local T = { t0 = clock() }
  local function mark(k) T[k] = clock() - T.t0 end
  log('I', 'ticino', string.format('jump to (%.0f, %.0f), tile (%d, %d), window (%d, %d)', x, y, cx, cy, wcx, wcy))
  pause(true)
  if st.job then removeFiles(st.job) end
  st.job = nil
  if useHelper() and M.BASE_COMBINED and helper.alive(true) then
    local w = { wcx * cfg.cell, wcy * cfg.cell }
    local lo, hi = followPlaces(n)
    helper.request(x, y, w, lo, hi, n, w)
    helper.wait(w[1], w[2], M.HELPER_WAIT_MS)
  end
  if files.serving() and not (useHelper() and M.BASE_COMBINED and helper.has(wcx * cfg.cell, wcy * cfg.cell)) then
    files.waitBlocks(wcx * cfg.cell, wcy * cfg.cell, M.SERVE_WAIT_MS)
  end
  local job = makeJob(wcx * cfg.cell, wcy * cfg.cell)
  if M.HELPER then job.waitMs = helper.stats().lastWaitMs end
  runJob(job, nil)
  local fault = not job.failed and terFault(job)
  if fault then
    log('E', 'ticino', 'jump: terrain file ' .. job.ter .. ' ' .. fault .. ', made again')
    removeFiles(job)
    job = makeJob(wcx * cfg.cell, wcy * cfg.cell, 1)
    runJob(job, nil)
    job.failed = job.failed or terFault(job) ~= nil
  end
  mark('files')
  -- a jump farther than the objects reach (Manno -> Bellinzona, PC 2026-10-30): the old place has nothing the new one
  -- needs. Its objects and trees go at once here, while paused; else their deletions queued behind the new rings and
  -- the new place filled in for minutes.
  local far = not st.cell or math.max(math.abs(cx - st.cell[1]), math.abs(cy - st.cell[2]))
    > math.max(objects.maxRadius(), forest.RADIUS) * 2
  local dropped, felled = 0, 0
  if far and st.cell then
    dropped, felled = objects.dropAll(), forest.clear()
  end
  mark('drop')
  st.cell = { cx, cy }
  pieces.focus(x, y, 0, 0, true)
  if not job.failed then apply(job, 'jump') else log('W', 'ticino', 'jump: the window files failed, terrain not moved') end
  mark('swap')
  if files.serving() then job.serveWaitMs = files.waitNear(cx, cy, M.SERVE_RINGS, cfg.tiles or {}, M.SERVE_WAIT_MS) end
  objects.retarget(cx, cy)
  -- ring 0 whole, then the near rings up to OBJ_JUMP_MS: with no cap the paused jump frame grew to 8-9 s (PC test of
  -- 79f0e61, every shape of a new zone is a COLLADA import); what is left comes in the next frames, nearest first
  objects.step(clock, nil, 0)
  local tObj = clock()
  while not objects.step(clock, math.max(1, M.OBJ_JUMP_MS - (clock() - tObj)), M.NEAR_RINGS)
    and clock() - tObj < M.OBJ_JUMP_MS and objects.nearPending(M.NEAR_RINGS) do end
  mark('objects')
  if not st.away then                 -- (the free camera away from the car: its cells stay where they are)
    objects.updateCols(x, y, true)
    objects.stepCols(clock, nil)
  end
  mark('cols')
  forest.retarget(cx, cy)
  forest.step(clock, M.FOREST_JUMP_MS, 1e9)
  grassAt(x, y, true)
  forest.stepGrass(clock, M.FOREST_JUMP_MS)
  mark('forest')
  objects.stepFarBld(clock, M.FAR_BLD_JUMP_MS)
  objects.stepFar(clock, M.FAR_JUMP_MS)
  mark('far')
  log('I', 'ticino', string.format('jump to tile (%d, %d)%s: %d objects and %d trees of the old place removed, far ground '
    .. '%s; ms files %.0f, drop %.0f, swap %.0f, objects %.0f, cols %.0f, forest %.0f, far %.0f', cx, cy,
    far and ' (far)' or '', dropped, felled, objects.farPending() and 'still queued' or 'made', T.files, T.drop - T.files,
    T.swap - T.drop, T.objects - T.swap, T.cols - T.objects, T.forest - T.cols, T.far - T.forest))
  -- the collision rebuild waits for the swapped terrain (SWAP_QUIET_FRAMES), the game stays paused till after it
  st.jumpReload = true
  st.resumeIn = M.SWAP_QUIET_FRAMES + 2
end

-- Rebuild collision if something collides anew or no more, unless a terrain swap is too recent; rec gets reloadMs
-- and is logged (with the frames after it). Returns true when no rebuild is pending any more.
local function tryReload(rec)
  local q = st.quiet
  if q then
    if q.frames > 0 or q.ms > 0 then return false end
    st.quiet = nil
  end
  local ms = objects.reloadCollisionIfDirty(clock)
  if ms > 0 then st.reloads = st.reloads + 1 end
  -- every rebuild has its row in the csv: one more for the same cells (objects.COL_HURRY_M), and one that comes while the
  -- frames after the last are still watched (its row was lost until 2026-12-23: 36 rows, 71 slow frames)
  if ms > 0 and not rec then
    rec = { time = os.date('%H:%M:%S'), kind = 'colagain', wx = st.window[1], wy = st.window[2], objsQueued = 0 }
  end
  if rec and st.rwatch then
    local w = st.rwatch
    w.rec.afterReloadWorstMs, w.rec.afterReloadSlowFrames = w.worst, w.slow
    perfLine(w.rec)
  end
  if rec then
    rec.reloadMs = ms
    local s = objects.stats()
    rec.live, rec.colliders, rec.colCells = s.live, s.colliders, s.colCells
    st.rwatch = { frames = 90, worst = 0, slow = 0, rec = rec }
  end
  return true
end

-- ------------------------------------------------------------------ hooks
-- Fields of the settings file and of CFG_FILE (tests): only fields that exist, of the same type. "level" fields
-- override stream.json (numbers only, e.g. farRadius).
local function applyFields(over, cfg, what)
  if type(over) ~= 'table' then return end
  for name, mod in pairs({ stream = M, objects = objects, forest = forest, pace = pace, gcpace = gcpace,
                           texwarm = texwarm, pieces = pieces, lamps = lamps, files = files,
                           lights = rawget(_G, 'ticino_lights'), base = rawget(_G, 'ticino_base'),
                           rivers = rawget(_G, 'ticino_rivers') }) do
    for k, v in pairs(type(over[name]) == 'table' and over[name] or {}) do
      if mod[k] ~= nil and type(mod[k]) == type(v) then
        mod[k] = v
        log('I', 'ticino', what .. ' ' .. name .. '.' .. k .. ' = ' .. (type(v) == 'table' and 'table' or tostring(v)))
      end
    end
  end
  for k, v in pairs(type(over.level) == 'table' and over.level or {}) do
    if type(cfg[k]) == 'number' and type(v) == 'number' then
      cfg[k] = v
      log('I', 'ticino', what .. ' level.' .. k .. ' = ' .. tostring(v))
    end
  end
end

local function readJson(path)
  local text = readFile(path)
  if not text then return nil end
  local ok, t = pcall(jsonDecode, text)
  if ok and type(t) == 'table' then return t end
  log('W', 'ticino', path .. ' is not valid JSON: ignored')
end

-- The graphics card's own memory (GB), nil when not known
local function videoMemory()
  local okN, name = pcall(function() return Engine.Platform.getGPUInfo().name end)
  local ok, list = pcall(function() return Engine.Platform.getGPUAdaptersInfo() end)
  local best
  for _, g in ipairs(ok and type(list) == 'table' and list or {}) do
    if okN and name and g.name == name then best = g; break end
    if not best or (g.dedicatedVideoMemoryBytes or 0) > (best.dedicatedVideoMemoryBytes or 0) then best = g end
  end
  local own = best and tonumber(best.dedicatedVideoMemoryBytes) or 0
  return own > 0 and own / 2 ^ 30 or nil
end
M.videoMemory = videoMemory

-- The preset of the settings, or the one for this graphics card
M.cardGb = nil
function M.choosePreset(s)
  local p = type(s.preset) == 'string' and s.preset or 'auto'
  if p ~= 'auto' and M.PRESETS[p] then return p, 'settings' end
  if p ~= 'auto' then log('W', 'ticino', 'unknown preset "' .. p .. '": auto') end
  local own = videoMemory()
  M.cardGb = own
  if not own then return 'standard', 'graphics memory not known' end
  return own < M.COMPACT_BELOW_GB and 'compact' or own < M.LIGHT_BELOW_GB and 'light' or 'standard',
    string.format('graphics card with %.1f GB', own)
end

-- Every MEM_EVERY_S the video memory still free: below MEM_FREE of the card's own the large textures kept only against
-- hitches are let go, once, before the game takes detail from all the others; a line in the log says so. The list of the
-- cards (videoMemory) costs ~125 ms a call (PC 2026-12-27: every frame over 100 ms of a motorway drive was one): asked once,
-- at the start. Engine.Render.getMemoryInfo is the renderer's own; a call of more than MEM_CALL_MS is the last one.
M.MEM_EVERY_S = 10
M.MEM_FREE = 0.12
M.MEM_CALL_MS = 3
local memT = 0
function M.watchMemory(dt)
  if not st or st.memFull or st.memOff or not M.cardGb then return end
  memT = memT + (dt or 0)
  if memT < M.MEM_EVERY_S then return end
  memT = 0
  local t0 = clock()
  local ok, r = pcall(function() return Engine.Render.getMemoryInfo() end)
  local ms = clock() - t0
  local known = ok and type(r) == 'table' and r.valid and type(r.availableBytes) == 'number'
  if ms > M.MEM_CALL_MS or not known then
    st.memOff = true
    log('I', 'ticino', string.format('video memory not watched any more (%s, %.1f ms)', known and 'slow' or 'not known', ms))
  end
  if not known then return end
  local own, free = M.cardGb, r.availableBytes / 2 ^ 30
  if free >= own * M.MEM_FREE then return end
  st.memFull = true
  texwarm.keepTexturesClear()
  texwarm.HOLD_MB = math.min(texwarm.HOLD_MB, 40)
  log('W', 'ticino', string.format('video memory nearly full: %.1f of %.1f GB free, kept textures let go. If the pictures get '
    .. 'blurred: lower the texture quality in the game\'s options, or "preset": "light" or "compact" in settings/ticino.json', free, own))
end

-- The player's settings (SETTINGS_FILE), then the test overrides (CFG_FILE), over the built stream.json (cfg)
local function readSettings(cfg)
  local s = readJson(M.SETTINGS_FILE) or {}
  local preset, why = M.choosePreset(s)
  local W = cfg.window
  cfg.builtWindow = W
  if M.WINDOW and M.WINDOW < W then cfg.window = M.WINDOW end
  applyFields(M.PRESETS[preset], cfg, 'preset ' .. preset .. ':')
  if type(s.helper) == 'boolean' then M.HELPER = s.helper end
  if type(s.diagnostics) == 'boolean' then M.DIAG = s.diagnostics end
  if type(s.slowFrameMs) == 'number' and s.slowFrameMs > 0 then M.SLOW_FRAME_MS = s.slowFrameMs end
  if type(s.arriveBurstMs) == 'number' and s.arriveBurstMs > 0 then M.ARRIVE_BURST_MS = s.arriveBurstMs end
  if type(s.burstSplit) == 'boolean' then M.BURST_SPLIT = s.burstSplit end
  if type(s.burstSlowMs) == 'number' and s.burstSlowMs > 0 then M.BURST_SLOW_MS = s.burstSlowMs end
  if type(s.dynamicObjects) == 'boolean' then objects.DYNAMIC = s.dynamicObjects end
  if type(s.dynFlip) == 'boolean' then objects.DYN_FLIP = s.dynFlip end
  if type(s.nightLamps) == 'boolean' then lamps.ON = s.nightLamps end
  if type(s.farDynamic) == 'boolean' then objects.FAR_DYNAMIC = s.farDynamic end
  if type(s.shadowRing) == 'number' and s.shadowRing >= 0 then objects.SHADOW_RING = math.floor(s.shadowRing) end
  if type(s.flipEveryMs) == 'number' and s.flipEveryMs >= 0 then M.FLIP_EVERY_MS = s.flipEveryMs end
  if s.flipMode == 'flip' or s.flipMode == 'remake' then objects.FLIP_MODE = s.flipMode end
  if type(s.noShadowGroups) == 'table' then
    local g = {}
    for _, n in ipairs(s.noShadowGroups) do if type(n) == 'string' then g[#g + 1] = n end end
    objects.NO_SHADOW_GROUPS = g
  end
  if type(s.pacing) == 'boolean' then M.PACING = s.pacing end
  if type(s.gcPace) == 'boolean' then M.GC_PACE = s.gcPace end
  if type(s.aiMap) == 'boolean' then M.AI_MAP = s.aiMap end
  if type(s.texWarm) == 'boolean' then M.TEX_WARM = s.texWarm end
  if type(s.signWarm) == 'boolean' then M.SIGN_WARM = s.signWarm end
  if type(s.texKeep) == 'boolean' then texwarm.KEEP = s.texKeep end
  if type(s.signHoldMb) == 'number' and s.signHoldMb >= 0 then texwarm.HOLD_MB = s.signHoldMb end
  if type(s.kindWarm) == 'boolean' then texwarm.KINDS = s.kindWarm end
  if type(s.texWarmDds) == 'boolean' then texwarm.DDS = s.texWarmDds end
  if s.grassCells == false then forest.NEAR_SPLIT, forest.NEAR_SOFT = 0, false end
  if type(s.forestPassMs) == 'number' and s.forestPassMs >= 0 then forest.PASS_MAX_MS = s.forestPassMs end
  if type(s.frameGate) == 'boolean' then M.GATE = s.frameGate end
  if type(s.terrainShadows) == 'boolean' then M.TERRAIN_SHADOWS = s.terrainShadows end
  if type(s.viewKm) == 'number' and s.viewKm >= 0 then M.VIEW_KM = s.viewKm end
  if type(s.fog) == 'number' and s.fog >= 0 then M.FOG_DENSITY = s.fog end
  if type(s.followFreeCamera) == 'boolean' then M.FOLLOW_FREE_CAMERA = s.followFreeCamera end
  if type(s.freeCameraAwayM) == 'number' and s.freeCameraAwayM >= 0 then
    M.FREE_AWAY_M, M.FREE_BACK_M = s.freeCameraAwayM, s.freeCameraAwayM * 0.8
    M.FREE_FAR_M = math.max(M.FREE_FAR_M, 2 * s.freeCameraAwayM)
  end
  -- "treeKm": how far the far trees reach (objects.lua far trees: fine tiles near, coarse blocks beyond; 0: none,
  -- only the Forest's ~1.5 km)
  if type(s.treeKm) == 'number' and s.treeKm >= 0 then
    objects.FAR_TREES_RADIUS = math.floor(s.treeKm * 1000 / (cfg.cell * cfg.square) + 0.5)
  end
  -- "bldKm": how far the far houses reach (objects.lua far buildings: the houses' own roofs near, boxes beyond; 0: none,
  -- only the streamed houses' ~2.3 km)
  M.bldKmSet = type(s.bldKm) == 'number' and s.bldKm >= 0
  if M.bldKmSet then
    objects.FAR_BLD_RADIUS = math.floor(s.bldKm * 1000 / (cfg.cell * cfg.square) + 0.5)
  end
  if s.terMode == 'window' or s.terMode == 'pieces' then M.TER_MODE = s.terMode end
  if type(s.terPiece) == 'number' then pieces.SIZE = s.terPiece end
  applyFields(s, cfg, 'setting')
  local over = readJson(M.CFG_FILE)
  -- the terrain move's two switches are read from both files (the test variants are copies of CFG_FILE)
  for _, f in ipairs({ s, over or {} }) do
    if type(f.baseCache) == 'boolean' then M.BASE_FORMAT = f.baseCache and 'cache' or 'png' end
    if type(f.terKeep) == 'boolean' then M.TER_KEEP = f.terKeep end
  end
  applyFields(over, cfg, 'override')
  log('I', 'ticino', string.format('terrain move: base map %s, textures kept %s', M.BASE_FORMAT, tostring(M.TER_KEEP)))
  -- a window size of the settings (level.window, samples: whole tiles of cfg.cell, a power of 2 for the TerrainBlock,
  -- at most the built one). 1024 (4 tiles) moves the block every 2 tiles with a quarter of the swap's work (BeamNG.Earth
  -- moves a 1024^2 block every 128-192 m: a short lone frame the engine's filter drops, not one long stall). 4 tiles were
  -- too few without the helper (sim 2026-10-30: the window files made in Lua came after the car left the window): the
  -- helper (ticino_helper.py) makes the size the request names since 2026-12-21, so the helper stays on.
  local pow2 = cfg.window > 0 and math.floor(math.log(cfg.window) / math.log(2) + 0.5)
  if cfg.window % cfg.cell ~= 0 or cfg.window / cfg.cell < 2 or cfg.window > W or 2 ^ pow2 ~= cfg.window then
    if cfg.window ~= W then log('W', 'ticino', 'window ' .. cfg.window .. ' not usable: ' .. W) end
    cfg.window = W
  end
  log('I', 'ticino', string.format('settings: preset %s (%s), helper %s, diagnostics %s, frame gate %s, pacing %s', preset, why,
    tostring(M.HELPER), tostring(M.DIAG), tostring(M.GATE), tostring(M.PACING)))
  log('I', 'ticino', string.format('shadows: dynFlip %s (ring %d, every %d ms, %s), farDynamic %s, no shadow %s',
    tostring(objects.DYN_FLIP), objects.SHADOW_RING, M.FLIP_EVERY_MS, objects.FLIP_MODE, tostring(objects.FAR_DYNAMIC),
    table.concat(objects.NO_SHADOW_GROUPS or {}, ' ')))
end

local function start()
  gcpace.reset()
  gcpace.resetStats()
  gcpace.setClock(function() return clock() / 1000 end)
  local cfg = readJson('/levels/' .. M.LEVEL .. '/stream.json')
  if not cfg then
    log('E', 'ticino', 'stream.json not readable: streaming off')
    return
  end
  readSettings(cfg)
  local tb = scenetree.findObject(M.TERRAIN_NAME)
  if not tb then
    log('E', 'ticino', 'no TerrainBlock ' .. M.TERRAIN_NAME .. ': streaming off')
    return
  end
  if not FS:directoryExists(M.TEMP) then FS:directoryCreate(M.TEMP, true) end
  -- the zone files: from the packs in mods, or from the Ticino server (files.lua) when it runs and they are not there
  helper.DDS = M.BASE_FORMAT == 'cache'
  if M.HELPER then helper.init(cfg, clock) end
  files.init(cfg, clock, M.HELPER and helper.info() or nil)
  local group = scenetree.findObject(M.GROUP)
  if not group then
    group = createObject('SimGroup')
    group.canSave = false
    group:registerObject(M.GROUP)
    scenetree.MissionGroup:addObject(group)
  end
  st = { cfg = cfg, tb = tb, group = group, serial = 0, moves = 0, reloads = 0, perf = {},
         tcache = terwin.newCache(files.map('/levels/' .. M.LEVEL .. '/blocks/terrain/'), 16),
         bcache = terwin.newCache(files.map('/levels/' .. M.LEVEL .. '/blocks/base/'), 12 * #(cfg.baseTextures or {})),
         window = { cfg.start[1], cfg.start[2] }, baseMats = {}, started = true,
         gate = pace.newGate(), pacer = pace.newPacer() }
  -- the terrain materials whose base colour is the window's map
  for _, bm in ipairs(cfg.baseMaterials or {}) do
    local o = scenetree.findObject(bm[1])
    if not o then
      for _, name in ipairs(scenetree.findClassObjects('TerrainMaterial') or {}) do
        local m = scenetree.findObject(name)
        if m and m:getField('internalName', 0) == bm[2] then o = m; break end
      end
    end
    if o then st.baseMats[#st.baseMats + 1] = { obj = o, key = bm[3] }
    else log('W', 'ticino', 'terrain material not found: ' .. bm[1]) end
  end
  if M.TB_BASE_TEX_SIZE > 0 then tb:setField('baseTexSize', 0, tostring(M.TB_BASE_TEX_SIZE)) end
  if not M.TERRAIN_SHADOWS then tb:setField('castShadows', 0, '0') end
  st.layerKey = {}                    -- terrain material (.ter name) -> its streamed base map (BASE_COMBINED)
  for _, bm in ipairs(cfg.baseMaterials or {}) do st.layerKey[bm[2]] = bm[3] end
  if cfg.window / cfg.cell < 4 then st.slotPx = pieces.slotPx(M.LEVEL) end
  if M.NO_DYNAMIC_CUBEMAP then M.dynamicCubemaps(false) end
  objects.init(cfg, M.LEVEL, group)
  lamps.reset()
  objects.farCover, objects.reloadWith = nil, nil
  if M.TER_MODE == 'pieces' then
    objects.farCover = pieces.init({ cfg = cfg, level = M.LEVEL, tb = tb, group = group, clock = clock, temp = M.TEMP,
      tcache = st.tcache, bcache = st.bcache, layerKey = st.layerKey, shadows = M.TERRAIN_SHADOWS,
      onCover = objects.refreshFarHide, onOff = function() objects.farCover, objects.reloadWith = nil, nil end,
      onTerrain = function(nb) st.tb = nb end })
    if pieces.active() then objects.reloadWith = pieces.reloadWith end
    if pieces.active() and pieces.CREATE == 'start' then
      local x, y = focus()
      local half = cfg.window / 2
      pieces.fill(x or cfg.origin[1] + (cfg.start[1] + half) * cfg.square,
        y or cfg.origin[2] + (cfg.start[2] + half) * cfg.square)
    end
  end
  forest.init(cfg, M.LEVEL, objects.markColDirty)
  objects.FAR_TREES_INNER, objects.forestMade = forest.woods(), forest.made   -- far trees from the Forest's edge
  -- far houses from the streamed houses' radius (a preset may cap it with objects.GROUP_R)
  local capB = objects.GROUP_R and objects.GROUP_R[objects.FAR_BLD_GROUP]
  if capB and capB < objects.FAR_BLD_INNER then objects.FAR_BLD_INNER = capB end
  -- the far houses to the view distance when the base has their coarser levels (michi 2026-11-01, "le case voglio che si
  -- vedono sempre! se mai usa un LOD per le case più lontane"): blocks of 3, 6 and 12 km, few shapes; settings "bldKm"
  -- still sets the reach
  if objects.farBldLevels() and objects.hasFarLod() and not M.bldKmSet and M.VIEW_KM > 0 then
    local r = math.ceil(M.VIEW_KM * 1000 / (cfg.cell * cfg.square))
    if r > objects.FAR_BLD_RADIUS then
      objects.FAR_BLD_RADIUS = r
      log('I', 'ticino', string.format('far houses to the view distance: %d tiles', r))
    end
  end
  M.applyView()
  if not M.AI_MAP then M.noAIMap() end
  if M.TEX_WARM then texwarm.start(M.LEVEL) end
  if M.TER_KEEP then
    local _, mats = pieces.slotPx(M.LEVEL)
    terkeep.start(tercache.levelFiles(mats, st.layerKey))
  end
  if M.SIGN_WARM then
    texwarm.rollInit(M.LEVEL)
    objects.warmReady = texwarm.shapeReady
  end
  log('I', 'ticino', string.format('streaming on: zone %s, %d blocks a side, %d tiles of objects, %d far tiles',
    tostring(cfg.zone), cfg.blocksPerSide or 0, tableSize and tableSize(cfg.tiles) or 0, cfg.farCount or 0))
  log('I', 'ticino', string.format('stream 2026-10-28: window places %d..%d, base maps %s, collision lazy %d, '
    .. 'frame times to %s', M.FOLLOW_LO, M.FOLLOW_HI, M.BASE_MODE, objects.COL_LAZY or -1, M.FRAMES_FILE))
end

-- visibleDistance and haze for the far levels (VIEW_KM, FOG_DENSITY); the level's own values without far levels
function M.applyView()
  local li = scenetree.theLevelInfo or scenetree.findObject('theLevelInfo')
  if not li then return false end
  if not objects.hasFarLod() then
    log('I', 'ticino', 'no far levels in the base: view distance and haze of the level')
    return false
  end
  local v, d = M.VIEW_KM * 1000, M.FOG_DENSITY
  if v > 0 then li.visibleDistance = v end
  if d > 0 then li.fogDensity = d end
  if li.postApply then li:postApply() end
  log('I', 'ticino', string.format('view %s m, haze %s', tostring(li.visibleDistance), tostring(li.fogDensity)))
  return true
end

local function stop()
  if not st then return end
  pieces.clear()
  objects.farCover, objects.reloadWith = nil, nil
  objects.clear()
  forest.clear()
  removeOld(true)
  for _, j in ipairs(st.oldCache or {}) do removeFiles(j) end
  removeFiles(st.prevJob)
  removeFiles(st.curJob)
  if st.job then removeFiles(st.job) end
  helper.stop()
  files.stop()
  texwarm.clear()
  texwarm.keepClear()
  texwarm.rollClear()
  terkeep.clear()
  objects.warmReady = function() return true end
  simhold.stop()
  st = nil
end

-- the frame gate (pace.lua): may this frame change the scene? changed() after a step that did
local function mayChange()
  if not M.GATE then return true end
  if st.gate:open() then return true end
  st.act = 'gate'
  return false
end
local function changed() st.gate:worked() end

-- the Lua time of a burst: more while the car stands, most of all where it has just arrived
local function burstMs()
  if (st.speed or 0) >= M.SLOW_MPS then return M.BURST_MS end
  local ms = math.max(M.BURST_MS, M.BURST_SLOW_MS)
  if st.arrived and clock() - st.arrived < M.ARRIVE_MS then ms = math.max(ms, M.ARRIVE_BURST_MS) end
  return ms
end

-- One part of a split burst (M.BURST_SPLIT): the parts with nothing to do are skipped in the same frame, the first
-- with work runs and ends the frame; st.burst ends after the last part. Returns the part's name for st.act. Alone in
-- its frame, each part gets the whole burst budget (with 2 ms of a split burst the far trees fell behind in the sim).
local BURST_PARTS = {
  { 'deletions', function(clock) if objects.delsPending() then objects.stepDels(clock, M.BURST_DEL_MS); return true end end },
  { 'far drops', function(clock) return (objects.dropFarBld(clock) or 0) + (objects.dropFarTrees(clock) or 0) > 0 end },
  { 'far houses', function(clock, b)
      if objects.farBldPending() then return objects.stepFarBld(clock, b.ms) ~= 0 end end },
  { 'far trees', function(clock, b)
      if objects.farTreesPending() then return objects.stepFarTrees(clock, b.ms) ~= 0 end end },
  { 'far ground', function(clock, b)
      if objects.farGroundPending() then objects.stepFar(clock, b.ms, true); return true end end },
  { 'objects', function(clock, b)
      if objects.pending() then
        objects.BURSTING = true
        objects.step(clock, b.ms)
        objects.BURSTING = false
        return true
      end
    end },
  { 'forest', function(clock, b) if forest.pending() then forest.step(clock, 1000, nil, b.ms); return true end end },
}
local function burstPart(clock)
  local b = st.burst
  while b and b.i <= #BURST_PARTS do
    local p = BURST_PARTS[b.i]
    b.i = b.i + 1
    if p[2](clock, b) then
      changed()
      if b.i > #BURST_PARTS then st.burst = nil end
      return p[1]
    end
  end
  st.burst = nil
  return 'none'
end


-- Read the next ring's tile files ahead for ms of Lua: the objects' first, then the trees'. True when it did something.
local function readAhead(cx, cy, ms)
  if objects.prefetch(1, clock, objects.PARSE_MS > 0 and ms or nil) > 0 then
    st.act = 'prefetch objects'
    return true
  end
  if forest.prefetch(cx, cy, 1, clock, ms) > 0 then
    st.act = 'prefetch trees'
    return true
  end
  return false
end

-- With the Ticino server: may the window (wx, wy) not be made yet, because blocks of it are still to come and the server
-- has no window of its own for it? (looked at every 200 ms, held back for SERVE_HOLD_MS at most)
local function holdForBlocks(wx, wy)
  if not files.serving() then return false end
  local h, now = st.hold, clock()
  if not h or h.wx ~= wx or h.wy ~= wy then
    h = { wx = wx, wy = wy, t0 = now, at = -1e9 }
    st.hold = h
  end
  if now - h.at < 200 then return h.on end
  h.at = now
  h.on = now - h.t0 < M.SERVE_HOLD_MS and not (useHelper() and M.BASE_COMBINED and helper.has(wx, wy))
    and #files.lateBlocks(wx, wy) > 0
  return h.on
end

-- The window in the game was made without blocks that the server had not written: made again once they are there
local function lateGround()
  local l, now = st.late, clock()
  if now - l.at < 500 or st.job then return end
  l.at = now
  if #files.lateBlocks(l.wx, l.wy) == 0 then
    st.late = nil
    log('I', 'ticino', string.format('the ground of window (%d, %d) has come after %.1f s: made again', l.wx, l.wy, (now - l.t0) / 1000))
    st.job = makeJob(l.wx, l.wy)
  elseif now - l.t0 > M.SERVE_LATE_MS then
    st.late = nil
    log('E', 'ticino', string.format('the ground of window (%d, %d) has not come from the Ticino server', l.wx, l.wy))
  end
end

-- Seconds until the car is at the edge of the window, at its speed straight to it, when the window has to move for it; nil
-- when it stands well in the window (or stands still).
local function windowEdgeS(px, py, cx, cy, wcx, wcy, n)
  local v = st.speed or 0
  if v < M.SLOW_MPS then return nil end
  local d
  local jm = n >= 6 and 1 or 0           -- (outAt: the big windows jump a tile earlier)
  if followAt(px, cx, wcx, n) ~= wcx then d = math.min(px - wcx, wcx + n - px) - jm end
  if followAt(py, cy, wcy, n) ~= wcy then d = math.min(d or 1e9, py - wcy - jm, wcy + n - py - jm) end
  return d and math.max(0, d) * st.cfg.cell * st.cfg.square / v
end

-- The terrain window: its next place's files, a few ms a frame, then the swap. Returns true when the frame was used.
-- late: no time left (WINDOW_LATE_S), all of it in this frame.
local function stepWindow(px, py, cx, cy, wcx, wcy, n, late)
  local cfg = st.cfg
  local tx, ty = followAt(px, cx, wcx, n), followAt(py, cy, wcy, n)
  if tx ~= wcx or ty ~= wcy then
    if (not st.job or st.job.wx ~= tx * cfg.cell or st.job.wy ~= ty * cfg.cell) and not holdForBlocks(tx * cfg.cell, ty * cfg.cell) then
      if st.job then removeFiles(st.job) end
      st.job = makeJob(tx * cfg.cell, ty * cfg.cell)
    end
  elseif st.job and (st.job.wx ~= wcx * cfg.cell or st.job.wy ~= wcy * cfg.cell) then
    -- the car turned back meanwhile: that window would leave it at the other edge (a job of the window in the game stays:
    -- its ground made again, checkGround and lateGround)
    removeFiles(st.job)
    st.job = nil
    if M.FAR_APART > 0 then objects.farBefore(nil) end
  end
  if not st.job then return false end
  if late then
    -- (its blocks still to come from the Ticino server: no window yet, the jump at the edge waits for them)
    if st.job.wx ~= tx * cfg.cell or st.job.wy ~= ty * cfg.cell then return false end
    local job, t0 = st.job, clock()
    st.job = nil
    if not job.done then runJob(job, nil) end
    st.act = 'terrain swap'
    if job.failed or terFault(job) then removeFiles(job); return false end
    if M.FAR_APART > 0 then objects.farBefore(nil) end
    apply(job, 'move')
    changed()
    log('W', 'ticino', string.format('the window moved %.1f s before its edge at %.0f km/h: files and swap in one frame, %.0f ms',
      late, (st.speed or 0) * 3.6, clock() - t0))
    return true
  end
  -- the files in Lua, a few ms a frame (no scene change); the swap itself waits for the gate, alone in its frame
  if not st.job.done then
    st.act = 'window files'
    if runJob(st.job, M.BUDGET_MS) then
      st.job.done = true
      local fault = not st.job.failed and terFault(st.job)
      if fault then                  -- (not whole: the old window stays and the next frames make it again, without the helper)
        log('E', 'ticino', 'terrain file ' .. st.job.ter .. ' ' .. fault .. ', made again')
        local old = st.job
        removeFiles(old)
        st.job = (old.again or 0) < M.TER_TRIES and makeJob(old.wx, old.wy, (old.again or 0) + 1) or nil
      end
    end
    return true                      -- the objects wait for a frame without window work
  end
  if M.FAR_APART > 0 and M.TER_MODE == 'window' and not st.job.failed then
    if not st.job.farAt then
      st.act = 'far before the swap'
      st.job.farAt = M.FAR_APART
      objects.farBefore({ st.job.wx / cfg.cell, st.job.wy / cfg.cell, n })
      return true
    elseif st.job.farAt > 0 then
      st.job.farAt = st.job.farAt - 1
      return true
    end
  end
  if st.job.cacheAt and clock() - st.job.cacheAt < M.CACHE_AGE_MS then return false end
  if not mayChange() then return true end
  local job = st.job
  st.job = nil
  if not job.failed then st.act = 'terrain swap'; apply(job, 'move'); changed() else removeFiles(job) end
  return true
end

-- Diagnostics, 60 frames after a move: did the game cook a terrain map after all (a file in its cache that is new since our
-- file was written, under a name that is not ours)?
local function checkCache()
  local c = st.cacheCheck
  c.frames = c.frames - 1
  if c.frames > 0 then return end
  st.cacheCheck = nil
  st.ourNames = st.ourNames or {}
  for _, j in ipairs({ c.job, st.curJob or c.job, st.job or c.job }) do
    for _, p in ipairs(j.cache or {}) do st.ourNames[tercache.name(p)] = true end
  end
  local new, now = {}, tercache.names()
  if not now[tercache.name(c.job.cache[1])] then
    log('W', 'ticino', 'terrain cache: our own file is not in the list of the folder, nothing can be said')
    return
  end
  for n in pairs(now) do
    if not c.job.cacheSeen[n] and not st.ourNames[n] then new[#new + 1] = n end
  end
  c.job.cacheSeen = nil
  log(#new > 0 and 'W' or 'I', 'ticino', #new == 0 and 'terrain cache: nothing cooked by the game at this move'
    or string.format('terrain cache: %d files cooked by the game at this move: %s', #new, table.concat(new, ' ', 1, math.min(#new, 4))))
end

-- TER_CHECK_FRAMES after a swap: the window is made again when the game has other ground than its file, or none
local function checkGround()
  local c = st.terCheck
  c.frames = c.frames - 1
  if c.frames > 0 then return end
  st.terCheck = nil
  if c.job ~= st.curJob then return end
  local bad, seen, first = groundFaults(c.job)
  if bad * 2 <= seen then return end
  local again = (c.job.again or 0) + 1
  log('E', 'ticino', string.format('the ground of window (%d, %d) is not the one of its file: %d of %d places, %s; %s', c.job.wx,
    c.job.wy, bad, seen, first, again <= M.TER_TRIES and 'made again' or 'left as it is'))
  if again <= M.TER_TRIES and not st.job then st.job = makeJob(c.job.wx, c.job.wy, again) end
  if again > M.TER_TRIES then M.TER_CHECK_FRAMES = 0 end           -- (no use: no more second swaps at every move)
end

local function onUpdate(dtReal)
  if not st then return end
  simhold.frame(dtReal)
  frameStats()
  if st.terCheck then checkGround() end
  if st.late then lateGround() end
  if st.cacheCheck then checkCache() end
  removeOld()
  if M.TER_KEEP and st.moves > 0 and not st.resumeIn and not terkeep.done() and (not M.GATE or st.gate:open()) then
    local ok, err = pcall(terkeep.step)
    if ok and err then st.gate:worked() end
    if not ok then
      M.TER_KEEP = false
      log('W', 'ticino', 'terrain textures not kept: ' .. tostring(err))
    end
  end
  -- the textures of the level art are cooked before any streamed object binds them (texwarm.lua), the game paused
  if texwarm.running() then
    if not st.warmPaused then pause(true); st.warmPaused = true end
    if texwarm.step() then return end
    st.warmPaused = nil
    pause(false)
  end
  M.retryEmptyMap()
  -- the sign plates of the shapes held in the queue, a few a frame (texwarm.lua rolling warm-up)
  if M.SIGN_WARM then st.quadsNow = texwarm.roll() end
  M.watchMemory(dtReal)
  do
    local now, s = clock(), sta()
    st.gate:beginFrame(st.gateT and (now - st.gateT) or nil, s and s.getPause and s.getPause() or false)
    st.gateT = now
  end
  local settled, nSettled = objects.settle(clock)
  if settled and M.DIAG then log('D', 'ticino', nSettled .. ' objects made static') end
  if st.basePending then              -- BASE_MODE 'split': one terrain material's base colour map a frame
    local bp = st.basePending
    local bm = st.baseMats[bp.i]
    if bm then setBase(bp.job, { bm }) end
    bp.i = bp.i + 1
    if bp.i > #st.baseMats then st.basePending = nil end
  end
  if st.quiet then                   -- frames and real time since the last terrain swap
    st.quiet.frames = st.quiet.frames - 1
    st.quiet.ms = st.quiet.ms - (dtReal or 0) * 1000
  end
  if st.farIn then                    -- the far tiles under the new window hidden, FAR_APART frames after its swap
    st.farIn = st.farIn - 1
    if st.farIn <= 0 then
      st.farIn = nil
      st.act = 'far after the swap'
      local c = st.cfg.cell
      if st.cell then objects.updateFar(st.cell[1], st.cell[2], st.window[1] / c, st.window[2] / c, st.cfg.window / c) end
      return
    end
  end
  pieces.frame()
  if st.resumeIn then
    -- the pieces round the new place while the game is paused, one a frame, before the count goes to its end
    if st.resumeIn == 1 and pieces.unsettled() and (st.pieceWait or 0) < pieces.JUMP_WAIT_FRAMES then
      st.pieceWait = (st.pieceWait or 0) + 1
      stepPieces(nil)
      return
    end
    st.pieceWait = nil
    if st.resumeIn == 2 and st.hopReload and not st.jumpReload then
      if objects.reloadCollisionIfDirty(clock) > 0 then st.reloads = st.reloads + 1 end
      st.quiet = nil
    end
    if st.resumeIn == 2 then st.hopReload = nil end
    if st.resumeIn == 2 and st.jumpReload then
      st.jumpReload = nil
      st.quiet = nil
      local ms = objects.reloadCollisionIfDirty(clock)
      if ms > 0 then st.reloads = st.reloads + 1 end
      if st.watch then st.watch.rec.reloadMs = ms end
      -- the AI DecalRoads are clipped to the terrain, which exists only in the window: the AI map's nodes outside
      -- the window it was read with lie at z 0. Read it again here, hidden in the jump's pause (never on the fly:
      -- 2 s frozen at every window move, laptop run 4; control points instead of subdivisions crashed map.lua or,
      -- with that fixed, kept z 0 too and drove the AI a third as far, runs 5-7)
      if M.MAP_RESET_ON_JUMP and not st.aiDropped then
        local t0 = clock()
        if ticino_lights then pcall(ticino_lights.beforeMapReset) end
        local ok = pcall(function() map.reset() end)
        if st.watch then st.watch.rec.mapResetMs = clock() - t0 end
        log('I', 'ticino', string.format('AI map read again at the jump: %.1f ms%s', clock() - t0, ok and '' or ' (failed)'))
        if ok and (M.RESET_HOLD_MS or 0) > 0 then st.holdUntil = clock() + M.RESET_HOLD_MS end
        if ok then st.minimapPending, st.navReady = M.MINIMAP_PREBUILD, nil end
      end
      if M.DROP_AI_ROADS and not st.aiDropped then
        local ok, res = pcall(M.dropAIRoads)
        if ok and type(res) == 'string' and res:find('deleted', 1, true) then st.aiDropped = true end
        log('I', 'ticino', 'AI roads after the jump: ' .. tostring(res))
      end
    end
    st.resumeIn = st.resumeIn - 1
    if st.resumeIn <= 0 then
      st.resumeIn = nil
      carToFloor('jump')
      st.arrived = clock()
      if not st.holdUntil then pause(false) end
    end
    return
  end
  carFalls(dtReal)
  -- (only once the new map is there: map.reset lands a few frames after its call, laptop run 9; map.lua hooks
  -- onNavgraphReloaded then, and the hold waits for it up to MINIMAP_WAIT_MS)
  if st.holdUntil and st.minimapPending and not st.navReady and clock() > st.holdUntil + M.MINIMAP_WAIT_MS then
    st.minimapPending = nil
    log('W', 'ticino', 'minimap roads not built in the hold: no onNavgraphReloaded')
  end
  if st.holdUntil and st.minimapPending and st.navReady then
    -- the stock minimap builds a kd-tree of every navgraph link at its first draw after the map read (roads.lua
    -- drawRoads, "if not kdNodes"): ~410 ms of Lua 2 s into the drive with the 57k roads (PC flights of 00e48dc, the
    -- "wait burst" frame with streamer lua 0). Built here in the pause, in a frame of its own; reset first, or a tree
    -- built before the map read would stay (it is reset only at mission start and end)
    st.minimapPending = nil
    local mr = rawget(_G, 'ui_apps_minimap_roads')
    if mr and mr.drawRoads then
      local t0 = clock()
      local ok, err = pcall(function()
        if mr.reset then mr.reset() end
        mr.drawRoads(vec3(0, 0, 0), 100, {}, {}, vec3(0, 0, 0), 1, 1)
      end)
      log('I', 'ticino', string.format('minimap roads built in the hold: %.0f ms%s', clock() - t0,
        ok and '' or (' (failed: ' .. tostring(err) .. ')')))
    end
    return
  end
  if st.holdUntil then
    -- the garbage of the map read (and of the jump) collected during the hold, while paused, in steps of GC_STEP_MS a
    -- frame: else the collector's steps came in the first seconds of the drive (PC 2026-11-01: LuaGC up to 520 ms in
    -- one frame after the map.reset), and one full collect at the end of the hold took 1.2 s in the frame the game
    -- went on (PC, fc13b35: "near objects 1342 ms, lua 1217")
    if M.GC_AFTER_HOLD and not st.gcDone then
      local t0 = clock()
      repeat
        -- a cycle that finishes is counted; the second one began after the map read, so its garbage is gone
        if collectgarbage('step', 0) then
          st.gcCycles = (st.gcCycles or 0) + 1
          if st.gcCycles >= 2 then st.gcDone = true break end
        end
      until clock() - t0 > M.GC_STEP_MS
      st.gcMs = (st.gcMs or 0) + clock() - t0
      st.gcFrames = (st.gcFrames or 0) + 1
    end
    local over = clock() >= st.holdUntil and not st.minimapPending
    if over and M.GC_AFTER_HOLD and not st.gcDone and (st.gcFrames or 0) < M.GC_HOLD_MAX_FRAMES
      and clock() < st.holdUntil + M.GC_HOLD_MAX_MS then over = false end
    if over then                     -- the hold after a map.reset is over: the game goes on in a frame of its own
      st.holdUntil = nil
      log('I', 'ticino', string.format('hold after the AI map read over (garbage %s in %.0f ms of steps, %d frames, %d cycles, %.0f MB)',
        st.gcDone and 'collected' or 'not all collected', st.gcMs or 0, st.gcFrames or 0, st.gcCycles or 0,
        collectgarbage('count') / 1024))
      st.gcDone, st.gcMs, st.gcCycles, st.gcFrames = nil, nil, nil, nil
      pause(false)
      return
    end
  end
  if st.rwatch then
    local w = st.rwatch
    local ms = (dtReal or 0) * 1000
    w.worst = math.max(w.worst, ms)
    if ms > 100 then w.slow = w.slow + 1 end
    w.frames = w.frames - 1
    if w.frames <= 0 then
      w.rec.afterReloadWorstMs, w.rec.afterReloadSlowFrames = w.worst, w.slow
      perfLine(w.rec)
      st.rwatch = nil
    end
  end
  if st.watch then
    local w = st.watch
    w.worst = math.max(w.worst, (dtReal or 0) * 1000)
    w.frames = w.frames - 1
    if w.frames <= 0 then
      w.rec.worstFrameMs = w.worst
      local s = objects.stats()
      w.rec.live, w.rec.colliders = s.live, s.colliders
      perfLine(w.rec)
      st.watch = nil
    end
  end
  if st.mapResetIn and not st.resumeIn then
    st.mapResetIn = st.mapResetIn - 1
    if st.mapResetIn <= 0 then
      st.mapResetIn = nil
      local t0 = clock()
      if ticino_lights then pcall(ticino_lights.beforeMapReset) end
      local ok = pcall(function() map.reset() end)
      local ms = clock() - t0
      perfLine({ time = os.date('%H:%M:%S'), kind = 'mapreset', wx = st.window[1], wy = st.window[2], applyMs = ms })
      log('I', 'ticino', string.format('AI map read again after the window move: %.1f ms%s', ms, ok and '' or ' (failed)'))
    end
  end
  local x, y, away = focus()
  if not x then return end
  st.away = away or nil
  holdCar()
  -- (not when the streaming passes from the car to the free camera or back: holdCar has that pause)
  local moved = st.lastXY and not st.away and not st.lastAway and not st.carHold and not st.focus and not st.useCamera
    and math.sqrt((x - st.lastXY[1]) ^ 2 + (y - st.lastXY[2]) ^ 2) or 0
  -- a fast car in a slow frame is no hop (40 m are 0.6 s at 250 km/h: the hop's pause doubled that stutter)
  local hopM = math.max(M.HOP_M, 2 * (st.speed or 0) * math.max(dtReal or 0, st.lastDt or 0))
  st.lastDt = dtReal
  -- the car's speed, smoothed over ~1 s (a focus or camera put elsewhere is no speed)
  local step = st.lastXY and math.sqrt((x - st.lastXY[1]) ^ 2 + (y - st.lastXY[2]) ^ 2) or 0
  if st.lastXY and dtReal and dtReal > 0 and step <= M.CAR_JUMP_M and not (M.HOP_M > 0 and moved > hopM) then
    local v = math.sqrt((x - st.lastXY[1]) ^ 2 + (y - st.lastXY[2]) ^ 2) / dtReal
    st.speed = (st.speed or v) + (v - (st.speed or v)) * math.min(1, dtReal)
    objects.speed = st.speed
  end
  if st.lastXY and dtReal and dtReal > 0 then
    pieces.focus(x, y, (x - st.lastXY[1]) / dtReal, (y - st.lastXY[2]) / dtReal)
  end
  st.lastAway = st.away
  st.lastXY = { x, y }
  lamps.update(dtReal, objects.nightLights, x, y, objects)
  local cfg = st.cfg
  local n = cfg.window / cfg.cell
  if useHelper() then
    local lo, hi = followPlaces(n)
    helper.tick(x, y, st.window, lo, hi, n)
  end
  -- the server finished tiles the streamer had to skip: ask again for what the car's tile wants
  local nearCame, farCame, ring = files.poll(false, st.cell and st.cell[1], st.cell and st.cell[2])
  if nearCame and st.cell then
    -- the collision only when a tile that came touches the cells round the car, the trees only within their radius
    objects.refresh(ring == nil or ring <= 1)
    if ring == nil or ring <= forest.RADIUS then forest.retarget(st.cell[1], st.cell[2]); grassAt(x, y, true) end
  elseif farCame then
    objects.refreshFar()
  end
  local cx, cy = cellOf(x, y)
  local wcx, wcy = st.window[1] / cfg.cell, st.window[2] / cfg.cell
  local px, py = tilePos(x, y)
  -- a jump: the first frame, or the car too far out of its place in the window (outAt)
  if st.started or outAt(px, cx, wcx, n) or outAt(py, cy, wcy, n) then
    st.started = nil
    st.act = 'jump'
    jump(x, y)
    return
  end
  if M.HOP_M > 0 and moved > hopM then
    st.act = 'hop'
    hop(x, y, moved)
    return
  end
  cx, cy = cellHyst(x, y)
  grassAt(x, y)
  -- the collision cells stay round the car while the free camera has the streaming (the game is paused meanwhile)
  if not st.away and objects.updateCols(x, y) and not st.objRec then
    local c = objects.colCell and objects.colCell()
    st.objRec = { time = os.date('%H:%M:%S'), kind = 'colcell', wx = c and c[1], wy = c and c[2], objsQueued = 0 }
  end
  if not st.cell or st.cell[1] ~= cx or st.cell[2] ~= cy then
    st.act = 'retarget'
    st.cell = { cx, cy }
    local q = objects.retarget(cx, cy) + forest.retarget(cx, cy)
    st.objRec = { time = os.date('%H:%M:%S'), kind = 'tile', wx = cx, wy = cy, objsQueued = q, t0 = clock() }
    objects.updateFar(cx, cy, wcx, wcy, n)
    return            -- the window work waits for the next frame
  end
  local edgeS = n >= 4 and M.WINDOW_FIRST_S > 0 and windowEdgeS(px, py, cx, cy, wcx, wcy, n) or 1e9
  if edgeS < M.WINDOW_LATE_S and stepWindow(px, py, cx, cy, wcx, wcy, n, edgeS) then return end
  -- (not while the car's next collision cells wait for their rebuild: it does not come for 150 ms after a swap; at 250
  -- km/h that was 9 m of motorway without them, sim 2026-12-27)
  local colFirst = objects.colDirty() and objects.colUrgent and objects.colUrgent()
  if edgeS < (colFirst and M.WINDOW_COL_S or M.WINDOW_URGENT_S) and stepWindow(px, py, cx, cy, wcx, wcy, n) then return end
  -- the collision cells round the car (ProceduralMesh pieces, a few ms a frame)
  if objects.colsPending() then
    if not mayChange() then objects.prepareCols(); return end
    st.act = 'cols'
    objects.stepCols(clock, M.COL_BUDGET_MS)
    changed()
    if objects.colsPending() then return end
  end
  -- a 2-tile window has 144 m left when it starts to move, and a drawn piece is missing next to the car: before the rest
  if n < 4 and stepWindow(px, py, cx, cy, wcx, wcy, n) then return end
  if pieces.urgent() and stepPieces(pieces.BUDGET_MS, mayChange) then return end
  -- the collision rebuild first, as soon as the cells and the colliders of the queue (it starts with them) are made
  -- and no terrain swap is too recent: the window's files and the drawn objects wait a frame. A rebuild only for props
  -- or trees waits (RELOAD_DEFER_MS at most) for the next one of the collision cells, which then takes them along.
  if objects.colDirty() and not st.away then
    st.dirtySince = st.dirtySince or clock()
    local due = (objects.colUrgent and objects.colUrgent()) or clock() - st.dirtySince > M.RELOAD_DEFER_MS
    -- a hurried one waits neither for the queue's colliders (they come with the next one) nor for the gate: behind them the
    -- car drove onto cells that were made but not in the physics (sim at 350-400 km/h, 2026-12-27)
    local hurry = objects.colHurry()
    if due and not objects.colsPending() and (hurry or not objects.collidersPending()) then
      if not hurry and not mayChange() then return end
      if tryReload(st.objRec) then
        st.act = 'reload'
        changed()
        st.objRec, st.dirtySince = nil, nil
        return
      end
    end
  else
    st.dirtySince = nil
  end
  if edgeS < M.WINDOW_FIRST_S and not colFirst and stepWindow(px, py, cx, cy, wcx, wcy, n) then return end
  -- the near rings first (michi, 2026-10-29, "a onda"): the objects and trees of the car's tile and the ones beside it
  -- come before the next window's files (a window starts moving with the car still 2 tiles from its edge) and before
  -- anything farther
  if objects.nearPending(M.NEAR_RINGS) then
    if not mayChange() then return end
    st.act = 'near objects'
    changed()
    -- a whole burst a frame: each frame that adds a building costs the engine ~160-480 ms whatever its spawn took
    -- (4-42 ms), and at OBJ_BUDGET_MS the near ring came one object a frame (PC flight D 2026-10-31, after the jump)
    objects.BURSTING = true
    objects.step(clock, M.NEAR_BURST_MS)
    objects.BURSTING = false
    return
  end
  if forest.nearPending() then
    if not mayChange() then return end
    st.act = 'near forest'
    forest.step(clock, M.FOREST_BUDGET_MS)
    changed()
    return
  end
  -- the verge grass round the camera (forest.lua NEAR_SPLIT), long before it is near enough to be drawn
  if forest.grassPending() then
    if not mayChange() then return end
    st.act = 'grass'
    forest.stepGrass(clock, forest.NEAR_PASS_MS)
    changed()
    return
  end
  if st.objRec and st.objRec.t0 and not st.objRec.nearMs then
    st.objRec.nearMs = clock() - st.objRec.t0
  end
  if stepWindow(px, py, cx, cy, wcx, wcy, n) then return end
  if stepPieces(pieces.BUDGET_MS, mayChange) then return end
  -- DYN_FLIP: the dynamic objects near enough for their shadows turned static, a batch in a gated frame of its own
  if objects.flipPending() and clock() - (st.lastFlip or -1e9) >= M.FLIP_EVERY_MS and not st.burst then
    if not mayChange() then return end
    st.lastFlip = clock()
    st.act = 'flip'
    objects.flip(clock, M.FLIP_MS)
    changed()
    return
  end
  -- a split burst goes on, one part a gated frame
  if st.burst then
    if not mayChange() then return end
    st.act = 'burst ' .. burstPart(clock)
    return
  end
  -- the objects
  if M.BURST_EVERY_MS > 0 and (objects.pending() or forest.pending() or objects.farPending()) then
    local every = (st.speed or 0) < M.SLOW_MPS and M.BURST_EVERY_SLOW_MS or M.BURST_EVERY_MS
    -- a long queue gets bursts more often (down to BURST_EVERY_SLOW_MS): at 33 m/s one a second left 2,776 objects
    -- waiting and the motorway without them (PC flight 2026-10-30)
    local nq = objects.addsQueued()
    if nq > M.BURST_QUEUE_REF then every = math.max(M.BURST_EVERY_SLOW_MS, every * M.BURST_QUEUE_REF / nq) end
    if clock() - (st.lastBurst or -1e9) < every then
      if M.PREFETCH_WAIT_MS <= 0 or not readAhead(cx, cy, M.PREFETCH_WAIT_MS) then st.act = 'wait burst' end
      return
    end
    if not mayChange() then return end
    changed()
    st.lastBurst = clock()
    if M.BURST_SPLIT then
      st.burst = { i = 1, ms = burstMs() }
      st.act = 'burst ' .. burstPart(clock)
      return
    end
    st.act = 'burst'
    local t0 = clock()
    objects.BURSTING = true
    -- the objects take the whole burst, the trees what is left: giving the trees a share (and one Forest a burst)
    -- made more slow bursts of ~220 ms (each frame that touches a Forest costs that much: PC tests H1, H2)
    -- every part gets its share only while the burst has time left: each part looks at the clock after a spawn, so
    -- five parts that each made one more shape after the budget made bursts of 66-79 ms of Lua (PC flights of 00e48dc,
    -- ~15 burst frames of 120-430 ms a flight once the far trees and houses came)
    local bms = burstMs()
    local function left() return bms - (clock() - t0) end
    if objects.delsPending() then objects.stepDels(clock, M.BURST_DEL_MS) end
    -- the far shapes whose cover is there go in every burst (each looks at most every 500 ms): the far trees' check ran
    -- only inside their own step, and over the real Forest their tiles stayed while other queues worked (PC photo
    -- under the Lema of 1860ef2: dark flat canopy pieces among the near trees)
    objects.dropFarBld(clock)
    objects.dropFarTrees(clock)
    if objects.farBldPending() and left() > 0 then objects.stepFarBld(clock, math.min(M.FAR_BLD_BURST_MS, left())) end
    if objects.farTreesPending() and left() > 0 then
      objects.stepFarTrees(clock, math.min(M.FAR_TREES_BURST_MS, left()))
    end
    if objects.farPending() and left() > 0 then objects.stepFar(clock, math.min(M.FAR_BURST_MS * (bms > M.BURST_SLOW_MS and 3 or 1), left())) end
    if objects.pending() and left() > 0 then objects.step(clock, left()) end
    objects.BURSTING = false
    local left = bms - (clock() - t0)
    if left > 0 and forest.pending() then forest.step(clock, 1000, nil, left) end
    left = bms - (clock() - t0)
    if left > 0 and objects.farPending() then objects.stepFar(clock, left) end
    return
  end
  if (objects.pending() or forest.pending() or (objects.farPending() and not st.objRec)) and not mayChange() then
    return
  end
  if objects.pending() then
    st.act = 'objects'
    objects.step(clock, M.OBJ_BUDGET_MS)
    if objects.farPending() then objects.stepFar(clock, M.FAR_EVERY_MS) end
    objects.dropFarBld(clock)
    objects.dropFarTrees(clock)
    changed()
  elseif forest.pending() then
    st.act = 'forest'
    forest.step(clock, M.FOREST_BUDGET_MS)
    if objects.farPending() then objects.stepFar(clock, M.FAR_EVERY_MS) end
    objects.dropFarBld(clock)
    objects.dropFarTrees(clock)
    changed()
  elseif st.objRec then
    perfLine(st.objRec)
    st.objRec = nil
  elseif not objects.farPending() then
    -- old far tiles whose cover came late (the Ticino server's far tiles)
    if objects.farDoomedLeft() and mayChange() and objects.dropCovered(clock) > 0 then
      st.act = 'far drop'
      changed()
      return
    end
    -- far houses whose streamed houses are made now, far trees whose tile the Forest has made now (objects.lua)
    if objects.farBldHeld() and mayChange() and objects.dropFarBld(clock) > 0 then
      st.act = 'far houses drop'
      changed()
      return
    end
    if objects.farTreesHeld() and mayChange() and objects.dropFarTrees(clock) > 0 then
      st.act = 'far trees drop'
      changed()
      return
    end
    -- (a slow frame of "nothing to do" is not the streamer's: up to 2026-12-23 it read "prefetch" too)
    if not readAhead(cx, cy, M.PREFETCH_MS) then st.act = 'nothing to do' end
  else
    st.act = 'far'
    objects.stepFar(clock, M.FAR_BUDGET_MS)
    changed()
  end
end

local function onClientPostStartMission(levelPath)
  stop()
  if type(levelPath) == 'string' and levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) then start() end
end

local function onClientEndMission()
  stop()
end

-- ------------------------------------------------------------------ console
function M.status()
  if not st then return 'off' end
  local s = objects.stats()
  return { window = st.window, cell = st.cell, moves = st.moves, job = st.job and { st.job.wx, st.job.wy } or nil,
           act = st.act, pieces = pieces.status(), freeCameraAway = st.away or false, carHeld = st.carHold ~= nil, objects = s, forest = forest.stats(), last = st.perf[#st.perf], helper = helper.stats(), files = files.stats(), tcacheMisses = st.tcache.misses, bcacheMisses = st.bcache.misses }
end

-- For ticino_mp (a BeamMP session): is the streaming on; the place it follows; is a place m inside the terrain window; is
-- the ground there whole (the terrain, and the collision cell where the level has one); is the first jump done
function M.running() return st ~= nil end
function M.place() if st and st.lastXY then return st.lastXY[1], st.lastXY[2] end end
function M.inWindow(x, y, m)
  if not st or st.started then return false end
  local c = st.cfg
  local sx, sy, e = (x - c.origin[1]) / c.square - st.window[1], (y - c.origin[2]) / c.square - st.window[2], (m or 0) / c.square
  return sx >= e and sy >= e and sx <= c.window - e and sy <= c.window - e
end
function M.solid(x, y) return M.inWindow(x, y, 0) and objects.solidAt(x, y) end
function M.ready() return st ~= nil and not st.started and not st.resumeIn end
function M.noZones() return files.missing() end

-- For traffic.lua. The ground there is now and the one being made: boxes { x0, y0, x1, y1 } in metres (nil: none), and
-- whether the game is paused by a jump.
local function boxOf(wx, wy)
  local c = st.cfg
  local x, y, w = c.origin[1] + wx * c.square, c.origin[2] + wy * c.square, c.window * c.square
  return { x, y, x + w, y + w }
end
function M.ground()
  if not st or not st.window or not st.cell then return nil end
  return boxOf(st.window[1], st.window[2]), st.job and boxOf(st.job.wx, st.job.wy) or nil,
    (st.resumeIn or st.holdUntil) and true or false
end

-- Runs fn in a calm frame that changes nothing else (the frame gate); false: not now, ask again in the next one.
function M.inCalmFrame(fn)
  if not st then return false end
  if M.GATE and not st.gate:open() then return false end
  fn()
  st.gate:worked()
  return true
end

-- Collision at run time (tests): radius in tiles, list of groups that never collide (e.g. {'level_objects/terrain_skin'}).
function M.setCollision(radius, groupsOff)
  if not st then return 'off' end
  local q = objects.setCollision(radius, groupsOff)
  st.objRec = { time = os.date('%H:%M:%S'), kind = 'collision', objsQueued = q }
  return q
end

-- Collision cells within r of the car's cell (-1: none), for tests; the rebuild follows as for a cell change.
function M.setColRadius(r)
  if not st then return 'off' end
  local ch = objects.setColRadius(r)
  st.objRec = { time = os.date('%H:%M:%S'), kind = 'colradius', wx = r, objsQueued = 0 }
  return ch
end

function M.setFocus(x, y)
  if not st then return end
  st.focus = x and { x, y } or nil
end

function M.followCamera(on)
  if st then st.useCamera = on and true or false end
end

-- Console (tests): how far the far trees and the far houses reach, in km, at run time (0: none, nil: unchanged); the
-- far sets are updated at once. An A/B of their frame cost standing still, without a restart:
--   extensions.ticino_stream.farSets(0, nil)   -- no far trees
function M.farSets(treeKm, bldKm)
  if not st then return 'off' end
  local tm = st.cfg.cell * st.cfg.square
  if treeKm then objects.FAR_TREES_RADIUS = math.floor(treeKm * 1000 / tm + 0.5) end
  if bldKm then objects.FAR_BLD_RADIUS = math.floor(bldKm * 1000 / tm + 0.5) end
  objects.refreshFar()
  log('I', 'ticino', string.format('far sets: trees %d tiles, houses %d tiles', objects.FAR_TREES_RADIUS,
    objects.FAR_BLD_RADIUS))
  return { trees = objects.FAR_TREES_RADIUS, houses = objects.FAR_BLD_RADIUS }
end

-- the materials with dynamicCubemap: listed (nil), or turned off (false), with a fixed cubemap so metal still shines
function M.dynamicCubemaps(on)
  local names = {}
  for _, n in ipairs(scenetree.findClassObjects('Material') or {}) do
    local m = scenetree.findObject(n)
    local v = m and m:getField('dynamicCubemap', 0)
    if v == '1' or v == 'true' then
      names[#names + 1] = n
      if on == false then
        m:setField('dynamicCubemap', 0, '0')
        if (m:getField('cubemap', 0) or '') == '' then m:setField('cubemap', 0, 'global_cubemap_metalblurred') end
        if m.flush then pcall(function() m:flush() end) end
        if m.reload then pcall(function() m:reload() end) end
      end
    end
  end
  log('I', 'ticino', string.format('%d materials with dynamicCubemap%s: %s', #names,
    on == false and ' turned off' or '', table.concat(names, ', ')))
  return names
end

function M.setDynamic(on)
  local n = objects.setDynamic(on)
  log('I', 'ticino', string.format('%d streamed objects made %s', n, on and 'dynamic' or 'static'))
  return n
end

-- objects of the base scene by class, for a render test: ticino_stream.sceneCount()
function M.sceneCount()
  local out = {}
  for _, c in ipairs({ 'DecalRoad', 'SFXEmitter', 'WaterBlock', 'River', 'GroundCover', 'TSStatic', 'ProceduralMesh', 'Forest',
                       'SpawnSphere', 'BeamNGGameplayArea', 'BeamNGPointOfInterest' }) do
    out[c] = #(scenetree.findClassObjects(c) or {})
  end
  dump(out)
  return out
end

function M.dropAIRoads()
  local m = map and map.getMap and map.getMap()
  if not m or not m.nodes or next(m.nodes) == nil then return 'the AI map is not built yet' end
  local g = scenetree.findObject('AIRoads')
  if not g then return 'no AIRoads group' end
  local ids = {}
  for i = 0, g:getCount() - 1 do
    local r = g:getObject(i)
    if r and r:getClassName() == 'DecalRoad' then ids[#ids + 1] = r:getID() end
  end
  local n = 0
  for _, id in ipairs(ids) do
    local r = scenetree.findObjectById(id)
    if r then r:delete(); n = n + 1 end
  end
  return n .. ' AI roads deleted (the AI map stays as it was built)'
end

-- No AI map (AI_MAP false): every AI DecalRoad deleted and the map read again, empty, so map.lua lets go of the graph
-- it built at the level load; st.aiDropped keeps the jumps from reading it again.
function M.noAIMap()
  local g = scenetree.findObject('AIRoads')
  local n = 0
  if g then
    local ids = {}
    for i = 0, g:getCount() - 1 do
      local r = g:getObject(i)
      if r and r:getClassName() == 'DecalRoad' then ids[#ids + 1] = r:getID() end
    end
    for _, id in ipairs(ids) do
      local r = scenetree.findObjectById(id)
      if r then r:delete(); n = n + 1 end
    end
  end
  local t0 = clock()
  local ok, err = M.emptyMap()
  if st then
    st.aiDropped = true
    -- PC 2026-11-01: the read at the start failed (map.lua not ready yet?): once more a few seconds later
    if not ok then st.aiRetryAt = clock() + M.AI_RETRY_MS end
  end
  local kb = collectgarbage('count')
  collectgarbage('collect')
  log('I', 'ticino', string.format('AI map off: %d AI roads deleted, map read empty%s, Lua heap %.0f -> %.0f MB (%.0f ms)',
    n, ok and '' or (' (map.reset failed: ' .. tostring(err):sub(1, 300) .. ', again later)'), kb / 1024,
    collectgarbage('count') / 1024, clock() - t0))
  return n
end

M.AI_RETRY_MS = 3000

-- map.reset with the AI roads gone: the navgraph read empty (ok, err)
function M.emptyMap()
  if not map or type(map.reset) ~= 'function' then return false, 'no map.reset' end
  return xpcall(function() map.reset() end, function(e) return tostring(e) .. ' ' .. debug.traceback('', 2):sub(1, 400) end)
end

function M.retryEmptyMap()
  if not st.aiRetryAt or clock() < st.aiRetryAt then return end
  st.aiRetries = (st.aiRetries or 0) + 1
  local t0 = clock()
  local ok, err = M.emptyMap()
  st.aiRetryAt = (not ok and st.aiRetries < 3) and clock() + M.AI_RETRY_MS or nil
  log(ok and 'I' or 'W', 'ticino', string.format('AI map read empty again (try %d): %s (%.0f ms)', st.aiRetries,
    ok and 'ok' or tostring(err):sub(1, 300), clock() - t0))
end

-- the AI map read by map.reset is in place (map.lua hooks this when it has built the new graph)
M.onNavgraphReloaded = function() if st then st.navReady = clock() end end

-- onUpdate with its own time kept for the slow-frame line of the next frame
M.onUpdate = function(dtReal)
  local t = clock()
  onUpdate(dtReal)
  pace.busy = st ~= nil and st.gate.workedNow and not st.gate.paused      -- (SKIP_BUSY of lamps, lights and base)
  if st then
    -- after the streamer's own work; not in the hold after a map read (it steps the collector itself)
    if M.GC_PACE and not st.holdUntil then
      local s = sta()
      local hidden = (s and s.getPause and s.getPause()) or st.warmPaused or false
      local ok, ms = pcall(gcpace.update, clock() / 1000, hidden)
      if not ok then M.GC_PACE = false; log('W', 'ticino', 'gc pacing off: ' .. tostring(ms)) end
    end
    st.luaMs = clock() - t
  end
end
-- even frame pacing (pace.lua): after physics, before the frame is drawn; the frame's own time without the wait
M.onPreRender = function(dtReal, dtSim)
  if not st then return end
  local now = clock()
  if M.PACING and st.paceLast and (dtSim or 0) > 0 then
    local wait = st.pacer:step(now - st.paceLast)
    if wait > 0 then
      if not pace.sleep(wait) then M.PACING = false; log('W', 'ticino', 'no socket.sleep: frame pacing off') end
      now = clock()
    end
  elseif (dtSim or 0) <= 0 then
    st.pacer:reset()
  end
  st.paceLast = now
end
M.onClientPostStartMission = onClientPostStartMission
M.onClientEndMission = onClientEndMission
M.onExtensionUnloaded = stop
-- for tests
M._follow = follow

return M
