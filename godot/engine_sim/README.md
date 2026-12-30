# Engine sound, simulated live

A small GDExtension round [firing-order](https://github.com/Meenic/firing-order) by Meenic (MIT, `src/LICENSE`), which simulates the cylinders
and the exhaust of an engine. `src/firing-order.cpp` is its file as it was at commit c189b53, not changed; `src/engine_sim.cpp` gives it to
Godot as the class `EngineSim`. `godot/game/audio/car_sound.gd` uses it.

Needs godot-cpp (tag `godot-4.5-stable`), cmake, and for Windows the mingw-w64 cross compiler:

    git clone --depth 1 -b godot-4.5-stable https://github.com/godotengine/godot-cpp <gc>
    godot/engine_sim/build.sh <gc> linux windows

The libraries go to `godot/game/bin/` and are kept in git, so nobody needs a compiler to run the game.
