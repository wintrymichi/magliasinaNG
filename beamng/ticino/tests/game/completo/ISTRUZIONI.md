# The complete Ticino before its release: one short test on the main PC (2026-12-24)

About 15 minutes of game. The level is the PUBLIC release `ticino-nightly`, installed the way a player gets it, no file of ours in it.

1. Before: no BeamNG and no launcher running (one that runs is the owner's: stop and report, never close it). Save settings.json,
   mods\db.json, settings\ticino.json and the targets of the junctions mods\ticino_d / ticino_zones. Master volume 0, vibration off.
2. Install: the release must be complete (its notes say "all 87 zones", ticino_base.sha256 matches). Note GB, minutes, MB/s, retries, errors.
3. Load the level at Lugano. Note the load time, whether the helper runs, the first errors of beamng.log.
4. Four towns, free camera at 20 m/s, 40 s each after 30 s of settling: Lugano (ti_1_0_spawn_ligiaun), Locarno (ti_m1_2_spawn_locarno),
   Bellinzona (ti_1_3_spawn_bellinzona), Mendrisio (ti_1_m2_spawn_mendrisio). Mean fps, frames over 33 / 50 / 100 ms.
5. Gotthard road tunnel, both ways through the zones ti_m3_7, ti_m3_8, ti_m3_9 (`gottardo.json`, centre line every 50 m): first the camera
   along the line, 2 m over the road at 60 m/s, with a ray down (road at the expected height, +-3 m) and one up (a roof) at every
   point; list the points without floor or roof. Then the car drives 40 s at each portal and 40 s in the middle (Uri/Ticino zone borders
   at y = 61,000 and 68,200 or so): it must not fall.
6. Three border zones: Mesocco (ti_3_5_spawn_mesocco), Andermatt (ti_m3_9_spawn_andermatt), Oberwald (ti_m5_7_spawn_oberwald). 30 s of
   driving each: ground solid, houses and roads there.
7. A picture at every stop (textures loaded, night not wanted), the log's errors counted by kind, crash dumps if any.
8. After: test mod and files gone, settings.json back, the Ticino mods switched OFF in db.json (the owner's wish), the complete level
   left installed. Old folders are never deleted.
