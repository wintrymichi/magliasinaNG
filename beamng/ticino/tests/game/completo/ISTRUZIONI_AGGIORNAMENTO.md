# The first update of the complete Ticino: test on the main PC before it goes out

About 20 minutes of game. The level is the draft `ticino-completo` (base of 2026-12-24 evening), laid beside the installed one, never over it. If time is short: 2, 3, 8 (Lugano Nord) and 7 first.
Points 1 and 8 of ISTRUZIONI.md hold (nothing of the owner's is closed, settings back, Ticino mods OFF at the end).

1. Download every zip of the draft (about 40 GB) into a new folder on the big disk, check ticino_base.sha256, junctions and base moved there
   for the test. If the update is published after the test, this version stays installed (mods OFF); if not, the old one goes back.
   The owner's other mods are off during the test and come back as they were.
2. Gotthard by car, engine started first, about 80 km/h: 40 s from the south portal, 60 s in the middle on the Uri side (y = 68,000 to
   71,500, where the floor was missing), then from y = 74,000 out of the north portal (the fork at y = 74,835). It must not fall; note the
   car's z every 0.5 s and any jump of more than 0.3 m between two samples.
3. Arrivals, the CAR moved first and the camera with it, car standing: Lugano, Andermatt, Oberwald. A picture and the line `counts`
   10, 20, 30 and 60 s after the jump, and the fps in those 60 s (bursts of 12 ms for 30 s: frames over 33 / 50 / 100 ms).
4. Free camera at 20 m/s, 40 s: Lugano and Bellinzona, frames as in ISTRUZIONI.md (before: 86 and 85 fps, 1 and 5 frames over 33 ms).
5. Tyres: a kerb in Lugano at 60 km/h, four times: none may burst.
6. Log: "italy_cobblestone" must be gone, count the other errors by kind.
7. Cadenazzo (zone ti_1_2), by car both ways on the Cantonale from (5100, 17938) to (5900, 17926). At the station junction (5171, 17940),
   the Centro roundabout (5661, 17926) and Al Ponte (5845, 17925) only one lens of a light is lit at a time and it changes; no hole
   or step in the asphalt at the station junction. Five pictures from the driver's seat, two of them with a red and a green light.
8. Motorway and bridges, engine started, pictures from the driver's seat (game camera "driver"), 2-3 for each place:
   - Lugano Nord, driveway towards Bellinzona, driven in this order at 50-80 km/h: (4770.8, 4106.6, 305.4) after the roundabout, (4716.5,
     4130.1, 304.4), (4625.2, 4292.2, 303.3), (4528.3, 4466.4, 303.0), (4512.0, 4664.3, 302.6) beside the A2, (4541.5, 4805.2, 304.3),
     (4573.7, 5001.5, 306.8) on the A2. The owner asked for these: five pictures, one from the air.
   - Ceneri, the A2 out of the tunnel on the viaduct (6850, 17752, 348) looking at (6800, 17728, 343.5).
   - Bellinzona Centro, roundabout over the A2 (10275, 22330, 227) looking at (10250, 22400).
   - Viaducts of the Leventina (-7766, 54503); Biaschina, the Cantonale over the railway (-1849, 47904, 520) under the A2's viaduct.
   - Underpass of Taverne (4809, 8977).
   - Tunnel Vedeggio-Cassarate, driven through: portal of Vezia (4884.6, 4141.1, 307.7), the middle near x 6100 along the AI road
     tunnel_galleria_vedeggio_cassarate, portal of Cassarate (7487.3, 4466.7, 309.8). The owner asked for tunnel pictures.
   - Road under the station of Lugano, from (6000, 1826, 325.4) looking at (5940, 1809, 326.5).
   Guard rails stand on the ground, bridges are as wide as the road, exit signs are there, no hole in the road.
9. Vehicles: spawn the two police cars (etk800 mng_polizia_cantonale, vivace mng_polizia_comunale) and the bus (citybus
   mng_pastaauto) with the setting useSteamName as the owner has it. Livery whole on both sides and readable, plate "TI wintrymichi" with
   the Swiss cross on all three, flashing lights and siren on and off. A picture of each, front and side; no missing texture in the log.

Before the join: `ticino` has merged the branches claude/project-thread-qm6i3u (roads, all 87 zones) and claude/project-thread-lxn8rg
(Cadenazzo: region_net.py, lights.lua, the shapes in mod/levels/ticino/art/shapes/semaforo), or the lights of Cadenazzo stay dark.
