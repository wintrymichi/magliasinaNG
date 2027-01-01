# Tests of exported builds on a Windows PC

The scripts that measured the builds of Ticino Drive on an RTX 4070 while somebody works on the same PC. They are kept as
they were used: written quickly, for one machine.

Before use replace the placeholders: `TD_ROOT` (work folder, with `work/` for the scripts and `prova/` for builds, probes and
`out/`), `TD_DISK` (start of the other work folders on that disk), `TD_GAME` (start of the folders of the installed game).

| File | What |
|---|---|
| `probe41.gd` | Autoload put beside an exported build through `override.cfg`; `--plan=<name>` runs `_<name>()`: `ten`, `few`, `tour`, `left`, `joins`, `cross`, `start`, `pale`, `beam`, `seats2`, `shops`, `nights`, `edge`, ... |
| `dietro_x.py` | Runs a build on a desktop of its own: no window, no mouse, no keyboard, no focus. Ends its own copy when a game is started |
| `dietro_g.py` | The same, and also takes a full path, for the installed game |
| `b22.sh`, `gap.py`, `idle.py` | Turns between runs, waiting for a free PC, priority |
| `z37.sh`, `z37c.sh` | The run of build 37 with the 87 zones, against the packs of version 14 |
| `get87.py`, `zmap.py`, `ext.py` | Download of a draft release with checksums; which zone holds which tile; pieces of a file on the disk |
| `inst37.py`, `swap37.ps1` | Install: one pack after the other, hash of what was read and written; then build and packs change over together |
| `sheet.sh`, `tourpics.py` | Contact sheets of the pictures |
| `env.sh` | Everything on one disk; `gd` and `bl` start Godot and Blender |
| `earlier/` | Older and one-off scripts, also those that drive Blender (`try_car.py`, `export_one.py`, `mcp_call.py`) |

## Lessons

- Direct3D 12 only on that PC: Vulkan reset the driver eight times.
- Every run has a user folder of its own (`APPDATA`, `LOCALAPPDATA`), never the player's.
- A released build dies with 0xc0000005 when a script reads a field that is not there: guard with `"x" in obj`.
- Check that a probe parses before it replaces the one a queue uses.
- Packs downloaded six at a time loaded two to three times slower from a hard disk; copied one by one they were fast again.
- While the player plays on and off, a queue must not start again by itself between two games.
