# Mac

Running the map on a Mac (2026-12-21, thread "Aggiungere il supporto per Mac"). Add new lessons on this topic here.

## How it works

- BeamNG.drive has no Mac build. BeamMac (github.com/jx-grxf/BeamMac, MIT, third party) runs the Windows game on
  Apple Silicon in a Wine 10 prefix with DXMT (D3D11 -> Metal) or Apple's D3DMetal. The map needs no change: it is a
  normal mod in the prefix's user folder
  `~/Library/Application Support/BeamMac/data/prefix/drive_c/users/<user>/AppData/Local/BeamNG/BeamNG.drive/current/mods`
  (BEAMMAC_HOME moves the whole thing; BeamMac itself takes the newest `mods` folder below a BeamNG folder in
  AppData/Local, and so does our script).
- The WPF launcher (.NET Framework 4.8) does not run on a Mac. `beamng/mac/install_mac.sh` does the launcher's install
  steps in bash 3.2 + curl + osascript (JavaScript for Automation edits mods/db.json: macOS has no python3 or jq by
  default). Channels: stable = releases/latest, nightly = tag nightly, lite = tag lite-test.
- Never tested on a real Mac (none available). The cloud test runs it on Linux with stubs for stat (BSD `-f %m`),
  sysctl, pgrep, curl downloads and osascript (node with a small `$`/ObjC shim): see the thread for the recipe.

## The launcher for macOS (2026-12-25, beamng/mac/launcher)

- SwiftUI app, one binary for Intel and Apple Silicon (two `swift build --triple`, then `lipo`), macOS 12+. What it does and how to
  build it: `beamng/mac/launcher/README.md`. There is no Swift compiler in the cloud container (download.swift.org is blocked): it
  is compiled and tried only by `launcher_mac.yml` on GitHub's Macs, both kinds.
- BeamMac refuses to install on Intel (`bin/setup` wants `arm64`). On an Intel Mac or hackintosh the app can be tried
  (any empty folder, «Choose the folder»), the game cannot.
- «Install everything» (michi: "deve essere un click and run"): the app installs BeamMac and drives its scripts (`Resources/BeamMac/bin`)
  itself. `bin/beamng` takes no `-level`: the app starts Steam with `--background`, waits for the login (`bin/wine reg query ... ActiveUser`),
  then `bin/wine steam.exe -silent -applaunch 284160 -gfx dx11 -level ...`; when the game does not come it falls back to `bin/beamng`.
  The user folder `BeamNG.drive/current/mods` is made before the game's first start (BeamMac writes its settings there the same way).
- Tested with the real BeamMac download, but with stand-ins for Steam and the game (`test_beammac.sh`): nobody has done the Steam login, the
  game's install or `-level` through it on a real Mac yet. With CrossOver the start into the level is untested too.
- The updates need zlib 1.3.1's exact output (level 6): the app carries its own zlib. macOS's own is not guaranteed to give the same bytes.
- Tried on GitHub's Macs with the real releases: v3.6.2 to v3.6.3 with 1.2 MB downloaded instead of 1.9 GB, in 20 s, sha256 right.
  Never tried with the real game.

## What the Ticino would need (read from the code of branch `ticino`, 2026-12-25; not tried)

- The map itself: nothing. Every `ticino_*.zip` in `mods` works without any program beside the game ("packs" mode, `ticino/README.md`).
  About 52 GB, plus 15 GB of cache, and 1-2 minutes to mount at each start.
- The program beside it is optional and talks to the game only through files in the user folder (`temp/ticino/`), so it can run as a
  normal Mac program next to the game in Wine. `ticino_helper.py` and `ticino_server.py` are Python + numpy with the
  Windows calls behind `os.name == "nt"`: they need a Mac build (PyInstaller on a Mac runner, one per chip) and `--user <folder>`,
  because the default folder is the Windows one. `--game-pid` must be left out: a Wine process id is not a Mac one.
- To write anew: the installer and the start script (PowerShell: download, sha256, `db.json`, `settings/ticino.json`).
- Unknown until somebody tries on Apple Silicon: speed and memory (32 GB advised on Windows, shared with the graphics on a Mac), and
  whether the streaming's tricks (cooked textures in the game's cache, `.cdae`) work under DXMT.

## Mistakes

- A function whose stdout is captured (`gone=$(remove_others ...)`) must print its messages to stderr: the first
  version put "Removed x.zip" lines into the list of removed zips.
- Splitting the GitHub API JSON with `tr '{' '\n'` to find an asset's size failed while the JSON still had its own
  newlines (grep works per line): `tr -d '\n'` first.
- `read </dev/tty` fails where there is no terminal (test runs): read from stdin. Players run it as
  `bash <(curl -fsSL URL)` (one line to paste, stdin stays the terminal); `curl ... | bash` would feed the script
  itself to `read`. `$0` is /dev/fd/NN then, so --help cannot print the script's own header.
- A push of `launcher_mac.yml` sat 15 minutes in the queue and was then cancelled by GitHub ("The job was not acquired by Runner of type
  hosted"): Apple Silicon runners were short. The build job runs on `macos-15-intel`, which compiles both kinds; only the
  test waits for the other machine.
- A command with a long heredoc was refused because the script inside ended with `rm -f "$M"/*.zip` (an empty variable would point
  at `/`), and with it every other file of that command was lost: write files in several commands, and never delete through a
  bare variable.
- `macos-14` runners do not exist any more ("The configuration 'macos-14-arm64-us-default' is not supported"): the second Apple Silicon
  machine in the test matrix is `macos-26`.
- BeamMac 0.1.1 could not be installed from scratch (seen 2026-12-25): its setup downloads `Template-1.0.24.tar.xz` from Sikarugir-App/Wrapper, which
  keeps only the newest ones (1.0.30 and 1.0.31 then): 404. Found only by the test with the real BeamMac on Apple Silicon. The app now takes the parts
  from a Template that is online (`BeamMac.libraries`). `install_mac.sh` and the guide on the site send people to BeamMac's own Install button: that
  still stops until its author updates it.
