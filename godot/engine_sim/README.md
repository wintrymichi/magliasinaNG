# Engine sound, simulated live

A small GDExtension round [firing-order](https://github.com/Meenic/firing-order) by Meenic (MIT, `src/LICENSE`), which simulates the cylinders
and the exhaust of an engine. `src/firing-order.cpp` is its file as it was at commit c189b53, not changed; `src/engine_sim.cpp` gives it to
Godot as the class `EngineSim`. `godot/game/audio/car_sound.gd` uses it.

Needs godot-cpp (tag `godot-4.5-stable`), cmake, and for Windows the mingw-w64 cross compiler:

    git clone --depth 1 -b godot-4.5-stable https://github.com/godotengine/godot-cpp <gc>
    godot/engine_sim/build.sh <gc> linux windows

The libraries go to `godot/game/bin/` and are kept in git, so nobody needs a compiler to run the game.

`ourEngines()` in `engine_sim.cpp` adds engines that firing-order does not have: the singles of 350 and 125 cc, the two-strokes of 125 and 300 cc
and a 600 four, all for the motorbikes. A new one is a few lines there and a build for both systems; `tests/bike_sound_test.gd` checks its beat.
