# MagliasinaNG Launcher

A small Windows program (`MagliasinaNG.exe`, WPF on .NET Framework 4.8, which every Windows 10/11 PC has) that
installs, updates and starts the Malcantone map.

- **Stable / Nightly**: the newest published release that carries a `magliaso_pura*.zip`, or the pre-release `nightly`.
  A version can be one zip or several (nightly v3.2: map + `_skin`); every `magliaso_pura*.zip` of the release is
  installed, reports are skipped.
- **Install / Update**: downloads into the game's `mods` folder as `<zip>.part` (goes on after a stop, sha256 checked
  against GitHub's digest), and only when every zip is complete removes the older `magliaso_pura*.zip` (also in
  `mods\repo`), renames the parts, clears `temp\levels\magliaso_pura` (shapes the game converted for the old zip) and
  fixes `mods\db.json` (entries of removed zips go, the map is turned on: BeamNG turns every mod off after a game
  update). A copy of the old db.json is kept in `%LOCALAPPDATA%\MagliasinaNG`.
- Zips already in `mods` with the release's names and sizes are hashed once and taken as installed (no download).
- **Play**: `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json` from the game folder (setting: open the
  map or not); Steam (`steam://rungameid/284160`) when the game folder is unknown. Before starting, the map is turned
  on again in db.json.
- **Where**: the game folder from Steam (registry + `libraryfolders.vdf`); the user folder from the game's
  `startup.ini` (`UserPath`), else `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current` (since BeamNG 0.37), else the newest
  `%LOCALAPPDATA%\BeamNG.drive\0.xx`. Both can be set by hand in Settings.
- **Self-update**: at start it reads `launcher_version.txt` on the release `launcher`; a newer `MagliasinaNG.exe` is
  downloaded, checked, put in place of the running one (renamed to `.old`) and started.
- Italian and English (Windows language, or Settings). Settings, state and log: `%LOCALAPPDATA%\MagliasinaNG`.

Installing outside `mods` was left out on purpose: BeamNG only mounts levels from its mods folder (or `mods\unpacked`),
and the Ticino server showed what it takes to stream files in from elsewhere.

## Build

`.github/workflows/launcher.yml` (windows runner): build, screenshots of the window with the real releases, a real
install of the nightly into a made-up user folder (stopped and resumed), the self-update, then the upload: the draft
release `launcher-test` from a branch, the release `launcher` from main. Raise `<Version>` in the csproj for every
launcher that should reach the players.

Command line (for the tests): `--screenshots <folder> [--shots stable,nightly,progress,settings,en,playing]`,
`--install stable|nightly`, `--update-only`. `MAGLIASINA_LAUNCHER_DIR`, `MAGLIASINA_LAUNCHER_TAG`,
`MAGLIASINA_PRETEND_VERSION`, `MAGLIASINA_EXIT_AFTER_UPDATE` change where it keeps its files and what it updates from.

The heading font is Archivo Bold (SIL Open Font License), as on the website.
