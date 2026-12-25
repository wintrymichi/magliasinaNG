# The Mac launcher

`MagliasinaNG.app` for macOS 12 or newer, one app for Intel and Apple Silicon (SwiftUI, no other libraries than zlib). It installs the
Malcantone map and the hill climbs into the BeamNG.drive that runs on the Mac through another program:
[BeamMac](https://github.com/jx-grxf/BeamMac) (Apple Silicon only), a CrossOver bottle or a Wine prefix it finds, or any folder
chosen by hand. An empty folder is enough to try the launcher without the game.

On an Apple Silicon Mac without BeamNG the button **Install everything** does the whole way (`Setup.swift`, `BeamMac.swift`): BeamMac from its
author's newest release (sha256 checked), Rosetta if missing, BeamMac's own `bin/setup` (Wine, DXMT, Steam), Steam's login window, Steam's install window for
the game, the map meanwhile, then the game. The player signs in to Steam, confirms the game's install and, without Rosetta, types the Mac's password.
It goes on where it stopped when the app is opened again. *Play* uses BeamMac's scripts too, so its window is never needed.

It does what the Windows launcher (`beamng/launcher`) does with the map: stable and nightly, updates that download only what changed
(`.mngpatch`, `beamng/release/zip_patch.py`), resumed downloads, checks by sha256, the previous version kept, start points, hill climbs, the state
of the online server, the leaderboards, its own update, nine languages.
Not in it: usage statistics, performance data, Discord, graphics presets, the Lite map, a one-click «Play online», the Ticino.

| File | What |
|---|---|
| `Sources/MagliasinaNG/Places.swift` | Finds BeamNG (BeamMac, CrossOver, Wine, by hand) and starts it |
| `BeamMac.swift`, `Setup.swift` | BeamMac's scripts, its install, «Install everything» |
| `Installer.swift`, `Zip.swift`, `GitHub.swift` | Install, update, go back; zip files and patches; releases and downloads |
| `Online.swift`, `SelfUpdate.swift` | Server and leaderboards; the app's own update |
| `AppModel.swift`, `Window.swift`, `Pages.swift`, `Style.swift` | The state and the window |
| `Main.swift` | Start, and the jobs without a window used by the tests (`--install`, `--verify`, ...) |
| `Texts/mac.<lang>.txt` | Only the Mac's own texts; the rest comes from the Windows launcher (`make_texts.py`) |

Build on a Mac: `./build_app.sh`, then `./test_app.sh build/MagliasinaNG-mac.zip` (10 GB of disk, 5 GB of download, writes only into a
temporary folder). GitHub does both in `.github/workflows/launcher_mac.yml`: a branch puts the app on the draft release
`launcher-test`, main on the public release `launcher`, from which the players' apps update themselves. **Raise `VERSION` for each release.**

The app is signed ad hoc (no Apple developer account): the first time macOS refuses to open it, and the player has to press
*Open Anyway* in *System Settings*, *Privacy & Security*.
