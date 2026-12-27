# Version 2, the corrected roads: test on the main PC before it goes out

At most 20 minutes of game. Every zone changed, so nearly every zip of the draft `ticino-completo` differs from the installed version (26 December,
afternoon): about 27 GB. Compare sha256 with the release's `digest` and download what differs. The files replaced are kept aside, never deleted.
Zips of a zone the draft no longer has (a second part, `_2.zip`) are moved aside too, or the zone is mounted twice.

Rules: is the owner playing? Then nothing starts. Note the owner's mods and settings first, put them back at the end, Ticino mods OFF. Audio and
vibration off. 30 fps cap for pictures, no cap while fps are measured. Test files out of the user folder at the end. The PC is NOT shut down. Order
as below; stop at a crash or a fall through a road and report it. Tell the owner the minute the test starts.

1. **Load**: time, RAM and VRAM peak. Then errors by kind in the log, missing textures and materials.
2. **Roads, driven** (script driver along the AI line, 60 to 80 km/h, one picture each; the wheels must never fall nor hit):

`percorsi_strade.json` beside this file has the lines to drive, in the direction of travel, nodes [x, y, z of the road, width] about 5 m apart, taken from the
AI roads of v39: `a2_from_lugano_nord` (9.5 km, past Paradiso and Grancia into the San Salvatore), `a2_piottino`, `a2_biaschina`, `a2_bellinzona_nord`,
`ascona_ronco`, `vedeggio_cassarate` (two-way: keep to the right).

| Place | At (x, y) | What was wrong or is new |
|---|---|---|
| Ascona - Ronco lake road | road along the lake west of (-7884, 17727) | the road is whole |
| Bellinzona Nord, roundabout and slip road of the A2 | (10205, 22407) | no 40 cm step |
| Piottino tunnel | the A2 at the Piottino | no ballast in the tunnel |
| Lugano | (7155, 5070) | whole |
| Lugano, car park of the Palazzo dei Congressi | in at (6676, 1629), through the storey, out on the spiral at (6781, 1666) | new: one drives through; its lights |
| Lugano, Riva Caccia and the crossing of Paradiso | (6190, 925) and (5765, 125) | slabs and walls stood in the lane (a player's pictures) |
| Furka pass, hairpin | (-23895, 60818) | the headwall no longer stands in the road; the edge may miss a little |
| Chiasso, under the motorway bridges | (12880, -16763) and (12152, -16657) | the 5 m asphalt wedges are gone |
| Biaschina, A2 | the A2 above Giornico | no white gap |
| Vedeggio-Cassarate tunnel, station passages of Lugano | through the tunnel; on foot or by free camera at the station | whole |

3. **One race to the finish**: 105-Chiasso_Pedrinate (2.5 km), started from M > Races > Go. Driven by the script along the checkpoints at a speed it can hold. The
   finish counts, a time shows and is written. If the script cannot, the car may be set before the last two checkpoints; say so.
4. **M map**: M opens it, the wheel and dragging are smooth, a click on a race flag and "Go" in the list bring the car to the start and the race is
   offered there, Esc and M close it. Two pictures.
5. **Jumps** to Lugano Casino, Bellinzona Collegiata (11549, 22448), Locarno castle (-6209, 19478): picture and the streamer's line "far houses ... over real ones"
   after 10, 30, 60 s. Version 1 had 89/124/121, 139/135/131, 105/99/93 and plain walls in front of the camera; now the houses come first (HOUSES_AHEAD).
6. **Terrain moves**: Lugano, a lap at 120 km/h of 90 s, frames over 20, 33, 50 and 100 ms and the longest frame, the same with version 1's zips when
   they are still at hand. The terrain blocks are packed now and unpacked while they are read (about 1 ms a piece expected).
7. **Fps** standing, 15 s after the arrival: Piazza Indipendenza (6620, 1600), Locarno Piazza Grande (-6050, 19706), Chiasso (13182, -17389), Mendrisio (9609, -13301).
   Version 1: 40, 51, 55, 58.
   Then the video memory of the game (GB, `Engine.Platform.getGPUAdaptersInfo()`, `localUsageBytes`), standing on the A2 at Paradiso (4950, -990) and
   Grancia (4590, -2127) and in the centre, and driving the A2 from Lugano Nord to Grancia at 120 km/h: frames over 33/50/100 ms, once with `"preset": "standard"`
   once with `"light"` and once with `"compact"` in settings/ticino.json; compact also with the game's graphics on Low at 1920x1080, as the player with the 4 GB card needs: it has to stay under 3.3 GB (a player with a small card has jerks and blurred textures there, 2026-12-27). Two pictures of the
   same place with both. Put the settings file back as it was.
8. **Pictures** at better points than last time: Ascona, Monte Generoso from the air, Castelgrande, Morcote, Chiasso Corso, the crest of the Verzasca dam from
   the road at both ends.
