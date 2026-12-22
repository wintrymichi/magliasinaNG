# Performance optimisation (branch `optimization`, from v3.1.2)

Analysis of the released v3.1.2 zip and the plan: `/mnt/project-files/ottimizzazione/analisi_e_piano.md` (project files).
One commit per optimisation, so each can be measured in the game and reverted alone.

## Benchmark (mngbench.lua, not part of the mod)

A fixed camera tour: 8 points at eye height + 1 aerial view. At each point the camera makes one slow full turn
(10 s) while the frame times are recorded; the report gives average fps, 1 % low and the worst frame, the number of
TSStatic / GroundCover / forest items, and the time from the extension's load to the world being ready (when started
with `-onLevelLoad_ext`). Every point is visited twice: the first round only lets the textures stream in.

Measure every test zip with the same graphics settings (preset "Normal"/medium, 1920x1080, vsync off), and read
in the Windows Task Manager after the tour: Details -> BeamNG.drive.x64.exe with the largest memory (the game runs
several processes of that name) -> "Memory (private working set)"; Performance -> GPU -> "Dedicated GPU memory".
