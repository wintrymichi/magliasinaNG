# The Ticino on a BeamMP server

Written 2026-12-30 after BeamNG.Earth's multiplayer. **Never run in the game yet**: only the tests outside it (`tests/test_beammp.py`,
`tests/test_hop.py`).

## How it works

BeamMP brings the other players' cars. The Ticino is larger than what one game holds at once (1.5 km of terrain and the
collision of the nearest bridges, walls and roads round the own car), so the mod adds:

| What | Where |
|---|---|
| Cars farther than 4 km are not spawned, or are switched off; back within 3 km | `mpcars.lua` |
| A car over ground that this game does not hold floats and follows its packets, and stands on its wheels again once the ground is there | `mpcars.lua` |
| Own parked cars left behind are held, so they do not fall out of the world | `mpcars.lua` |
| At a jump only the own car waits for its ground; the game, and so the others, goes on. The map (M) does not pause either | `simhold.lua` |
| The dents of the others' cars (BeamMP sends broken parts only) | `mpdamage.lua` |
| Players on the map (M) by name, "Go" beside each; who joins is taken to the others | `mp.lua`, plugin |
| One clock for the traffic lights, and the server's time of day if set | `mp.lua`, plugin |
| Time trials in the session | `mpraces.lua` |

Not taken from BeamNG.Earth: the conversion between each player's own origin (the Ticino has one for everybody), the
world building shared between players (our zones are built), its weather and its server list.

## The server

1. One BeamMP server holds one map: the Ticino needs its own (another port and AuthKey than the Malcantone's).
   `ServerConfig.toml`: `Map = "/levels/ticino/info.json"`.
2. `Resources/Client/`: the four `ticino_base_1.zip` ... `ticino_base_4.zip` of the release (2.8 GB; every player downloads
   them at the first join). **Not the zones** (27 GB).
3. `Resources/Server/TicinoNG/main.lua`: the file in `Server/TicinoNG/` here. Its settings are at the top (who joins goes to
   the others, time of day).
4. A new version of the map: put its base zips on the server on the same day. Base and zones of two versions do not fit.

## The player

BeamMP switches off every mod its server does not send, the zones too. They then come from the Ticino server program on the
player's own PC (`ticino_server.exe`), which reads the same zips where they are:

1. The Ticino installed as always, from a release that has `online_ticino.zip` (or `server_ticino.zip`), and BeamMP.
2. `ticino_tools\Start Ticino Online.bat` in the game's user folder starts the game at its menu with that program beside it.
3. Join the server in BeamMP. Without the program the map has no towns and no roads, and a message says so.

After the session BeamMP leaves the player's own mods off; "Start Ticino" turns the Ticino's on again.

## Traffic

The game's AI traffic (`ticino/traffic.lua`) works on each player's own cars only: the road map is this game's own, and
another player's car is never put back elsewhere here (`magliaso/traffico.lua`). BeamMP sends every car a player spawns
to the server, the traffic too (`onVehicleSpawned` in its MPVehicleGE.lua): each one counts towards the server's `MaxCars`
and is a car more on everybody's PC. First test **without traffic**, then with a few cars for one player.

## To look at in the first test with two players

- The base from the server together with the zones from `ticino_server.exe` (the log says "zone files from the Ticino server").
- One car follows the other over a viaduct of the A2 and through a tunnel, then drives 5 km away and comes back.
- "Go" on the map, a join while the other is far away, a crash seen from 200 m, a time trial.
- `dump(ticino_mp.status())` in the console: cars off, floating, kept.
