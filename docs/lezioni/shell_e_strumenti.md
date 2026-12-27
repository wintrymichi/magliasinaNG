# Shell, PowerShell and tools

Traps of pkill/pgrep, PowerShell, git, pip, numpy, PIL, ffmpeg and Python.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Shell: pkill and pgrep

- `pgrep -f`/`pkill -f` with a pattern that appears in your own command line stops your own shell (exit 144):
  `pkill -f build_level.py` also matches the shell running the pkill and kills it. Use `pkill -f "[b]uild_level.py"` /
  "[r]un_build" style patterns, but the bracket trick only helps if the plain name is nowhere else in the same
  command: `pkill -f "[s]core.py"; python3 score.py` and `pkill -f "[c]ompare.py /home"; ... compare.py /home/...`
  killed the shell twice in the buildings thread (2026-10-23), and `pkill -f "[s]hots.py /home/..."` in a command
  that also named that path later killed it again. Kill by PID (`ps aux | grep "[n]ame"` first, then `kill <pid>`
  in a separate call). `ps aux | grep "[c]ompare.py" | xargs kill` is no better: it lists the shell whose command
  line holds the name further on (a third kill). `pgrep -af "^python3 compare"` anchors on the process's own command.

## PowerShell

- PowerShell variable names ignore case (it happened three times): script parameters $B/$T collided with variables
  $b/$t and the first scripts sent the wrong Lua to the game; a script parameter `[string]$Plan` was overwritten by
  `$plan = Import-Csv`; `$w` and `$W` are one variable (see test_nel_gioco_pc.md, packing the results).
- PowerShell parses `"$var:text"` as a scoped variable: write `"${var}:text"`.
- `[System.Windows.Forms.Screen]::AllScreens` is cached inside a long-running PowerShell process: when the monitor went
  to standby the virtual screen moved to 0,0 and gdigrab failed for 40 minutes with the old offset. Compute the offset
  in a NEW process for every shot, and check the picture file exists after each one.
- A command started in the background by the PowerShell tool is not found by Get-CimInstance on its CommandLine: two
  shot runners ran at once and stole each other's teleports. Stop them with TaskStop and redo those points.

## git, pip and other tools

- `git commit` during an unfinished rebase folds the new commit into the one being picked: run
  `git rebase --continue` (check `git status`) before committing anything else.
- pip can hang with no output in the cloud: run it with `timeout` and `--progress-bar off`, kill and retry.
- `/usr/bin/time` is not installed in the cloud container (a background run died at once): use resource.getrusage.
- ffmpeg: `apad` with no length inside a filter graph (amix ... ,apad,atrim) ran forever at 100 % CPU in the reel voice
  mix. Give the pad a length (`apad=whole_dur=<s>`) and amix `duration=longest`, and wrap ffmpeg in `timeout`.
- `git stash` during an unfinished merge (conflicts resolved, not committed) stashes the files and drops MERGE_HEAD:
  the merge is gone (2026-12-22). Recover with `git merge --no-commit <same ref>` and `git checkout stash@{0} -- <the
  resolved files>`; better, never stash in the middle of a merge.

## Python

- numpy 2: np.cross of 2D vectors raises ValueError; write the 2D cross product out.
- PIL `save` onto a path that is a hard link (cp -al copy) writes into the original too: remove the file first.
- props_osm: a local helper named like the module-level box() shadowed it and would have crashed the build:
  grep for an existing name before adding a helper.
- PowerShell: `script.ps1 -Only $x` with an empty `$x` stops with "Missing an argument for parameter 'Only'", and a queue goes on with the
  next step (2026-12-24: the reel's filming was skipped and films were made from the scouting pictures). Build the argument list and
  leave the parameter out when it is empty; let a queue check that the step before really finished.
- `git merge` of a branch that already holds today's `ticino` is a fast-forward: a `git commit --amend` after it (to add "[skip ci]") rewrites the
  other thread's last commit, and that branch's next commit then conflicts although nobody changed the file (Serfontana, 2026-12-27). Use
  `git merge --no-ff -m "... [skip ci]"` instead of merging and amending.
