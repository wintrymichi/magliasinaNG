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

## Mistakes

- A function whose stdout is captured (`gone=$(remove_others ...)`) must print its messages to stderr: the first
  version put "Removed x.zip" lines into the list of removed zips.
- Splitting the GitHub API JSON with `tr '{' '\n'` to find an asset's size failed while the JSON still had its own
  newlines (grep works per line): `tr -d '\n'` first.
- `read </dev/tty` fails where there is no terminal (test runs): read from stdin. Players run it as
  `bash <(curl -fsSL URL)` (one line to paste, stdin stays the terminal); `curl ... | bash` would feed the script
  itself to `read`. `$0` is /dev/fd/NN then, so --help cannot print the script's own header.
