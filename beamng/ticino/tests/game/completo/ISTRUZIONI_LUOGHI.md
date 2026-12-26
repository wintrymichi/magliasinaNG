# The version with the hand-made places and the races: test on the main PC before it goes out

At most 25 minutes of game. The draft `ticino-completo` differs from the installed version (26 December, morning) in 19 zips (14.3 GB): the four
base zips and the zones ti_0_1 ti_0_2 ti_0_3 ti_0_4 ti_0_m1 ti_1_0 (two zips) ti_1_3 ti_1_5 ti_1_m1 ti_1_m2 ti_2_m3 ti_m1_2 ti_m3_7 ti_m3_8. Compare
sha256 with the release's `digest`: every zip whose digest differs is downloaded, nothing else. The files replaced are kept aside, never deleted.

Rules: is the owner playing? Then nothing starts. Note the owner's mods and settings first, put them back at the end, Ticino mods OFF. Audio
and vibration off. 30 fps cap for pictures, no cap while fps are measured. Test files out of the user folder at the end. Order: 1, 2, 3, 4; stop at a
crash or a fall through a road and report it.

1. **Races** (each at least the first two checkpoints, driven by a script along the race's own checkpoints): start at the spawn points
   `race_101-Monte_Bre`, `race_111-Tremola`, `race_201-Valcolla`. The car stands on the marker, on the road, facing the way of the race. Mission 101 and 111 begin
   from M > Races (or the mission manager by script), a checkpoint counts, and for ONE short race (107-Sasso_Corbaro or the shortest) the finish is
   reached and a time is written: the car may be set just before the last checkpoints if the mission allows it, say so in the report.
   The list of races on the M map shows 22 with their lines.
2. **Fps** without cap, Ultra as the owner has it, car standing 15 s after the arrival, then 20 s of free camera: Via Nassa (6326, 1466), Piazza Indipendenza
   (6620, 1600), Locarno Piazza Grande (-6050, 19706), Chiasso (13182, -17389), Melide (6484, -4067), Morcote (3655, -7639), Mendrisio (9609, -13301).
   Report mean, 1 % low, frames over 50 and 100 ms. Under 50 fps mean = report it as a fault with the place.
3. **Jump** from Lugano to Bellinzona (11500, 22695, 226.4), looking west to Castelgrande: picture after 2, 5, 10, 20 s. Before, sky showed
   through the hills for up to 30 s; the hills must be closed within a few seconds and no old coarse ground may stay over the new one.
4. **Pictures**: car or camera on the road at the first point, 1.6 m over it, looking at the second; wait until loading has ended; if a wall or tree fills the
   picture, step aside along the road. In each look for: holes, black or white surfaces, floating pieces, things standing on the lane.

| Place | From (x, y, z of the road) | Look at |
|---|---|---|
| Lugano, Casino and lake front | road nearest to (6700, 1470) | (6638, 1507) |
| Lugano, Piazza Dante | road nearest to (6340, 1560) | (6279, 1598) |
| Lugano, bus terminal | road nearest to (6400, 1700) | (6368, 1743) |
| Lugano, cathedral | road nearest to (6170, 1520) | (6133, 1548) |
| Lugano, cinema and arena | (7237, 3825, 299.2) | (7245, 3773), then (7178, 3630) |
| Lugano, Ospedale Civico, drive under the roof of the emergency ward | (6420, 3098, 358.1) to (6405, 3080, 358.1) | (6447, 3063) |
| Trevano | (6978, 3959, 306.7) | (7075, 3991) |
| Gandria | (10527, 1911, 311.4) and from the lake (10340, 1640) | (10333, 1754) |
| Grancia, drive up the round ramp to the roof car park | (4488, -2076.6) to (4519.6, -2072.2) | (4517, -1916) |
| Melide, miniature park | (6484, -4067, 275.0) | (6406, -4124) |
| Morcote | (3655, -7639, 273.1) | (3635, -7565) |
| Monte Generoso, stone flower | from the air, 60 m away | (11747, -6839) |
| Mendrisio, old centre and outlet | (9609, -13301, 372.5); (8691, -12829, 308.4) | (9582, -13255); (8825, -12809) |
| Chiasso, Corso and customs | (13182, -17389, 230.0) | (13182, -17484) |
| Rivera, water park | (3710, 15089, 472.1) | (3773, 15030) |
| Bellinzona, Collegiata; Castelgrande | (11546, 22503, 228.5); (11500, 22695, 226.4) | (11549, 22448); (11386, 22587) |
| Locarno, castle; Piazza Grande; Madonna del Sasso | (-6187, 19429, 200.2); on the square; (-6234, 20359, 203.6) | (-6209, 19478); (-6050, 19706); (-6222, 20306) |
| Ascona | (-7884, 17727, 196.8) | (-7933, 17807) |
| Verzasca dam, drive over the crest: the joints with the road | (-1850, 22639, 473.9) | (-2004, 22725) |
| Lavertezzo | (-2806, 29533, 536.6) | (-2837, 29589) |
| Biasca | (7161, 41050, 305.1) | (7199, 41085) |
| Airolo | (-21047, 59234, 1142.3) | (-21102, 59255) |
| Gotthard pass | (-24325, 62275, 2091.2) | (-24269, 62267) |

Log at the end: errors by kind, missing textures and materials, RAM and VRAM peak, load time.
