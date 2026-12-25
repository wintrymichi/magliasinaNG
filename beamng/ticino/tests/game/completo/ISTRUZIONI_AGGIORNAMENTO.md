# The first update of the complete Ticino: test on the main PC before it goes out

About 10 minutes of game. The level is the draft `ticino-completo` (base of 2026-12-24 evening), laid beside the installed one, never over it.
Points 1 and 8 of ISTRUZIONI.md hold (nothing of the owner's is closed, settings back, Ticino mods OFF at the end).

1. Download only the zips the test needs: ticino_base_1..4 and the zones ti_1_0, ti_m3_7, ti_m3_8, ti_m3_9, ti_m5_7, ti_1_3 and their
   neighbours ti_0_0, ti_1_1, ti_1_2, ti_m4_7, ti_m4_8 (own folder; junctions moved there for the test, put back after).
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
8. Motorway: 60 s by car through a junction near Lugano and over a bridge. Guard rails stand on the ground, the bridge is as wide as
   the road, exit signs are there, nothing of the road has a hole.
9. Vehicles: spawn the two police cars (etk800 mng_polizia_cantonale, vivace mng_polizia_comunale) and the bus (citybus
   mng_pastaauto) with the setting useSteamName as the owner has it. Livery whole on both sides and readable, plate "TI wintrymichi" with
   the Swiss cross on all three, flashing lights and siren on and off. A picture of each, front and side; no missing texture in the log.

Before the join: `ticino` has merged the branches claude/project-thread-qm6i3u (roads, all 87 zones) and claude/project-thread-lxn8rg
(Cadenazzo: region_net.py, lights.lua, the shapes in mod/levels/ticino/art/shapes/semaforo), or the lights of Cadenazzo stay dark.
