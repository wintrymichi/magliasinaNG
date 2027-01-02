# The recorded voices

466 lines of 16 voices: 360 of the people on the street (`../people/script.py`) and 106 of the radio (`../game/audio/radio/programme.json`).
The game finds them by their id (`../game/audio/voices.gd`): `audio/voices/<id>.mp3` in the build, and before that `<id>.mp3` in the folder `voci`
beside the program. So one line can be tried or replaced without a new build.

| File | What it does |
|---|---|
| `cast.json` | Who speaks with which ElevenLabs voice. All chosen by the owner by ear |
| `batches.py` | Many lines of one voice as one text to generate (eleven_v4, one take) |
| `cut.py` | Cuts the sound into lines and hears each again with a speech recogniser that runs here |
| `level.py` | Equal loudness, mp3 for the game |

A changed or new line: change the script, generate only that line with the voice in `cast.json`, `level.py`, put the file in place. Costs one credit a
character, directions in brackets too.

The files themselves are not in this public repository but in the private one of the game (`godot/game/audio/voices/`). `../game/tools/put_voices.sh <tar>`
lays them in place before a build.
