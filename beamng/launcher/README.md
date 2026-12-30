# MagliasinaNG Launcher

A small Windows program (`MagliasinaNG.exe`, WPF on .NET Framework 4.8, which every Windows 10/11 PC has) that
installs, updates and starts the maps of Ticino (the whole canton, experimental) and of the Malcantone.

- **Ticino first** (1.25, michi 2026-12-28): the tabs are Ticino, Malcantone, hill climbs. The window opens on the Ticino, then on the map tab
  clicked last (`MapTab` in launcher.json). Who has only the Malcantone finds «Play the Malcantone» beside the Ticino's «Install».
  The photo and the names on the left are those of the map shown.

- **Stable / Nightly**: the newest published release that carries a `magliaso_pura*.zip`, or the pre-release `nightly`.
  A version can be one zip or several (nightly v3.2: map + `_skin`); every `magliaso_pura*.zip` of the release is
  installed, reports are skipped.
- **Install / Update**: downloads into the game's `mods` folder as `<zip>.part` (goes on after a stop, sha256 checked
  against GitHub's digest), and only when every zip is complete removes the older `magliaso_pura*.zip` (also in
  `mods\repo`), renames the parts, clears `temp\levels\magliaso_pura` (shapes the game converted for the old zip) and
  fixes `mods\db.json` (entries of removed zips go, the map is turned on: BeamNG turns every mod off after a game
  update). A copy of the old db.json is kept in `%LOCALAPPDATA%\MagliasinaNG`.
- Zips already in `mods` with the release's names and sizes are hashed once and taken as installed (no download).
- **Only what changed** (1.18, `Core/Updates.cs`, `Core/ZipPatch.cs`): a release has an update file (`<zip>.<sizes of the old zips>.mngpatch`) beside
  each zip for each old version. It tells how to build the new zip from the installed ones: files that stayed are copied, changed ones are made
  from the old ones, the rest is taken from the release's zip in ranges. The result is the release's zip byte for byte
  (sha256 checked); it goes on after a stop. Without an update file, without an old version or when anything goes wrong,
  the zip is downloaded whole as before. The same for the hill climbs and, zone by zone, for the Ticino
  (`Core/TicinoUpdate.cs`, before its installer runs). The window says how much an update really downloads.
- **Play**: `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json` from the game folder (setting: open the
  map or not); Steam (`steam://rungameid/284160`) when the game folder is unknown. Before starting, the map is turned
  on again in db.json.
- **Where**: the game folder from Steam (registry + `libraryfolders.vdf`); the user folder from the game's
  `startup.ini` (`UserPath`), else `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current` (since BeamNG 0.37), else the newest
  `%LOCALAPPDATA%\BeamNG.drive\0.xx`. Both can be set by hand in Settings.
- **Previous version** (1.3): an update moves the zips it replaces to `<user>\magliasina_previous` (a rename on the same
  disk, outside `mods`, so the game does not load them) instead of deleting them; «Back to the previous version» swaps
  them back in seconds and holds that version (no automatic update away from it until the player installs another).
  Settings can turn the copy off (it is deleted) or install any other release with a map zip from GitHub.
- **Other mods that change the map** (1.3): test overlays `zz_mng_*` and any other zip or `mods\unpacked` folder that
  carries `levels/magliaso_pura`. Every install turns them off: `active false` in `mods\db.json` (the game's own switch),
  or, when the game has not listed them yet, a move to `<user>\magliasina_disabled`.
- **Start point** (1.3): the spawn points of the installed zip's `info.json`; the choice goes where the game itself keeps
  the last spawn point of a level (`<user>\settings\cloud\game-state.json`, `levels.magliaso_pura.defaultSpawnPointName`,
  read by `spawn.lua` also when the level is opened with `-level`).
- **Graphics presets** (1.3): the game's own Lowest/Low/Normal/Ultra from `lua\ge\extensions\core\settings\settingsPresets.json`
  of the installed game (a copy of the 0.41 file when the game is not found), and "PC with 16 GB of RAM": Low, lowest
  meshes, no grass, `trafficAmount` 3, `trafficParkingAmount` 6, `trafficSimpleVehicles`. One backup before the first
  preset; «Restore» puts back every key any preset touched.
- **Release notes with screenshots** (1.3): the pictures of the notes (`![](url)`, `<img>`) as a strip above the text,
  big on a click (arrows, Esc).
- **Report a problem** (1.3): a zip on the Desktop (launcher.log, the last MB of beamng.log, settings.json, the mods list
  with on/off, Windows/RAM/GPU, optionally the 3 newest game screenshots) and a GitHub issue opened with the text and a
  summary; the zip is shown in Explorer to drag into it. Nothing is sent by the launcher.
- **Check the map files** (Settings): hashes the installed zips again; a damaged one is forgotten so «Install» fetches it.
- **News on the website** (1.3.1, beside «What's new»): opens wintrymichi.ch/news.html in the browser, in the launcher's language. No ads
  inside the launcher: the AdSense rules forbid ads in desktop apps (also through an embedded web view), and the
  website has none either since 2026-12-25.
- **Two versions of the Ticino** (1.24): Settings has a box of its own for the Ticino's nightly. Off: the pre-release `ticino-nightly`,
  the version of all players in spite of its name. On: the untested build on the pre-release `ticino-next`, when there is one. Both have the
  same file names, so one takes the other's place (whole download, asked first) and only the sizes and sha256 tell them apart.
- **Ticino (experimental)** (1.5; hidden from 1.5.1 to 1.18): the pre-release `ticino-nightly` (all of Ticino, ~89 zips, ~52 GB). The
  launcher fetches that release's `installer_ticino.zip` and runs `install_ticino.ps1 -Tag ticino-nightly -Mode packs`
  without a window since 1.10 (resumable, sha256 checked): the tab shows a bar, the speed and the time left
  (`Core/TicinoInstall.cs`: the installer's lines + the size of the .part), «Cancel» stops it and its curl; «Zones in» passes `-DataFolder` (another disk: the
  installer links it into `mods` with a junction). State from `<user>\ticino_tools\install.json` (its base zip's
  sha256 against the release); «Play» runs `<user>\ticino_tools\start_ticino.ps1`; «Remove» runs the installer with
  `-Uninstall`. The Malcantone install is never touched (the Ticino zips are `ticino_*.zip`).
- **No BeamNG.drive on the PC** (1.5.2): «Install» / «Play» look for the game again; when it is still not found a
  pop-up says the map needs BeamNG.drive, bought on Steam, with a button to the Steam store page and «I have the game:
  choose its folder». Nothing is downloaded. Statistics event `no_game`.
- **Ticino mods only when needed** (1.11, `Core/TicinoMods.cs`): the ~90 Ticino zips are off in `mods\db.json` by
  default (with them on every start of the game waits about 85 s). «Play» in the Ticino tab turns them on;
  `--ticino-watch`, a second process without a window, turns them off when the game ends (crash and closed launcher
  included); off again at the launcher's start and before every other map.
- **Ticino for everybody** (1.19, michi 2026-12-24): the tab, the line in the clean-up and the Discord status are there again, for who has
  not installed it too. `MagliasinaNG.exe --ticino-tab off` (or `on`) hides it on that PC. A start that fails says why, from
  `ticino_tools\start_log.txt`.
- **Recommended graphics** (1.12, `Core/Advice.cs`): reads the graphics card, its memory (the driver's registry key:
  WMI stops at 4 GB) and the RAM, and offers one of the presets above in Settings; once, a notice when the game is set
  heavier than that. Rules: under 4.5 GB of video memory Lowest; under 20 GB of RAM the 16 GB preset; under 7.5 GB Low;
  from 10 GB with 28 GB of RAM Ultra; else Medium. It knows the memory, not the speed of the card.
- **Fast start** (1.12, `Core/FastStart.cs`, off by default): a box under «Play», shown when other mods are on. «Play»
  and the hill climbs turn those off in `mods\db.json`, keep their paths in `mods_off.json`, and `--mods-watch`, a
  process without a window, turns exactly those on again when the game ends (crash and closed launcher included; after
  a PC switched off, the next start of the launcher). Mods the player had off stay off; the map, the Ticino, BeamMP and
  `mods\multiplayer` are never touched. Not used by «Play online»: BeamMP turns mods off and on by itself.
- **Your photos** (1.13, `Core/Photos.cs`): the newest 60 screenshots of `<user>\screenshots`; one opens big with «Copy»,
  «For a post» (1080x1350) and «For a story» (1080x1920): the whole photo over a blurred copy of itself with the
  MagliasinaNG sign, saved in Pictures\MagliasinaNG. Nothing is uploaded.
- **Notices** (1.13, `Core/Notices.cs`): on the time trials where the player is on the board, the drivers ahead are
  remembered (`BoardAhead`) and a new one is announced (12 s after the start, then every 10 minutes); the first players on
  the empty BeamMP server give a Windows notice when the launcher is behind other windows. Only while the launcher is
  open, never while the game runs; two boxes in Settings turn them off.
- **Free some space** (1.15, `Core/Cleanup.cs`, from Settings): old map zips, half downloads, the game's temporary copies (also
  of old game versions, only their `temp`), the kept previous version, the BeamMP copy of the map, the time trial levels,
  the Ticino, each with its size. Nothing goes before a click and a yes; links to other folders are not followed.
- **Check before playing** (1.15, `Core/Checks.cs`): less than 5 GB on the disk, less than 6 GB of free RAM or 11 GB with the
  page file, a graphics driver older than 18 months (shown under «Play»; the serious ones ask once when it is pressed);
  «Play online» asks when BeamMP's own servers do not answer.
- **Time left** (1.10): every download (map, hill climbs, Ticino, BeamMP, the launcher itself) shows speed and time left,
  from one class (`Core/Speed.cs`).
- **Anonymous performance data** (`Core/Perf.cs`, `Online/magliasinaPerf.lua`): one question at the start, off until the
  player says yes, switch in Settings, the exact text can be read there. After a yes the launcher adds the small mod
  `magliasina_perf.zip`, which measures sessions on the project's maps; with the game closed the launcher sends one
  record per session. After a no the mod is taken out and unsent records are deleted. Server
  and overview page: `beamng/prestazioni`. Rules: docs/lezioni/dati_prestazioni.md.
- Links in the footer: website, community Discord, PayPal donation, Instagram.
- **Self-update**: at start it reads `launcher_version.txt` on the release `launcher`; a newer `MagliasinaNG.exe` is
  downloaded, checked, put in place of the running one (renamed to `.old`) and started.
- **Automatic map updates** (on by default since 1.3, also for players whose launcher.json saved the old «off» once):
  at start a newer version of the installed channel is downloaded and installed, unless the game is running or the
  player went back to a version on purpose. Off in Settings.
- **Start points on a map** (1.17, `MainWindow.Map.cs`): click a village, see its picture, start there.
- **The driver's diary** (1.16, `Core/Diary.cs`, `Online/magliasinaDiario.lua`): the mod `magliasina_diario.zip` writes place,
  hours, kilometres and marked defects (Ctrl+Shift+D while driving) on our levels to `settings\magliasina`; the panel shows
  them, and a defect becomes a GitHub issue only when the player sends it. Nothing else leaves the PC.
- **Discord status** (1.16, `Core/Discord.cs`): the nearest village and a «Join the server» button, through Discord's local
  pipe while the launcher is open; since 1.20 also «In the launcher» with the game closed and «About to set off» while our
  level loads. On another map or in the game's menu there is none of ours. On our levels the diary mod turns BeamNG's own
  Discord status off while `settings\magliasina\discord.json` is fresh, and on again after.
- **It's a game** (`MainWindow.Safety.cs`): the notice at the first start and, since 1.20, before every start of a map from
  the window (Malcantone, hill climbs, Ticino, «Play online»): no start without «I understand». The button opens
  `web/online.html`, which calls `magliasinang://online` (`Core/Link.cs`): that only opens the Online panel.
- **Races of the Ticino** (1.21, `Core/TicinoRaces.cs`, `MainWindow.CronoTicino.cs`): the tab «Cronoscalate» has two maps,
  Malcantone and Ticino. The Ticino's list opens with the Malcantone's own five (1.25.1: the very same races and leaderboards), under its name.
  The races of the Ticino are missions inside the Ticino, nothing to download: the tab shows
  the road, the heights and the numbers of the race, says whether the installed base has it and which town's zones are missing,
  and «Play» starts the Ticino on the race's start (`Core/Spawns.cs`). The list is `Assets/ticino_races.json`, a copy of
  `beamng/ticino/dati/races.json` (branch `ticino`): copy it again when `races.py` changes.
- **Races on the aerial photo** (1.22): every race of both maps is drawn on swisstopo's SWISSIMAGE (`Assets/races/<id>.jpg`, a click makes it
  bigger), with its numbers and heights (`Assets/malcantone_races.json`, `Assets/ticino_races.json`). Made by
  `beamng/ticino/race_maps.py` (branch `ticino`) and its workflow: run both again when a route changes.
- **Start of the Ticino** (1.26, `Core/TicinoSpawns.cs`): the box beside «Play» lists the spawn points of the installed
  `ticino_base_1.zip` (sights, then villages) whose zone is on the disk; Lugano unless the player chose another. Written at every «Play».
- **Ticino by towns** (1.16, `Core/Ticino.cs`): the chosen towns with the zones round them; shown when the release's installer
  has `-Zones`. `--ticino-zones lugano` writes the zones and bytes of a choice to the log.
- 9 languages, those of the website (1.14; Windows language, or Settings): Italian and English in `Core/Text.cs`, the others in
  `Lang/<code>.txt`, checked by `python3 beamng/launcher/Lang/check.py`: a new text needs a line in each file. Settings, state and log: `%LOCALAPPDATA%\MagliasinaNG`.

Installing outside `mods` was left out on purpose: BeamNG only mounts levels from its mods folder (or `mods\unpacked`),
and the Ticino server showed what it takes to stream files in from elsewhere.

## Build

`.github/workflows/launcher.yml` (windows runner): build, screenshots of the window with the real releases, a real
install of the nightly into a made-up user folder (stopped and resumed), the self-update, then the upload: the draft
release `launcher-test` from a branch, the release `launcher` from main. Raise `<Version>` in the csproj for every
launcher that should reach the players.

Command line (for the tests): `--screenshots <folder> [--shots stable,nightly,progress,settings,settings2,report,viewer,en,playing]`,
`--install stable|nightly`, `--update-only`, `--graphics lowest|low|normal|ultra|ram16|recommended|restore`, `--rollback`,
`--spawn <id>|last`, `--report <folder>`, `--others-off`,
`--ticino-install 0|<seconds until it is stopped>`, `--ticino-play`, `--ticino-watch <pid>`, `--ticino-off`, `--ticino-spawn <id>|default`, `--ticino-tab on|off`,
`--perf-sync`, `--perf-off`, `--fast-play`, `--mods-watch <pid>`, `--mods-restore`, `--beaten-check`, `--photo-card <picture>`, `--cleanup list|<keys>`. `MAGLIASINA_PRETEND_PC` ("card|GB|GB of RAM") makes up a PC, `MAGLIASINA_PRETEND_FREE` ("GB of disk|GB of RAM|GB with the page file|days of the driver") its free memory. `MAGLIASINA_LAUNCHER_DIR`, `MAGLIASINA_LAUNCHER_TAG`,
`MAGLIASINA_NIGHTLY_TAG`, `MAGLIASINA_TICINO_TAG`, `MAGLIASINA_TICINO_NIGHTLY_TAG`,
`MAGLIASINA_PRETEND_VERSION`, `MAGLIASINA_EXIT_AFTER_UPDATE` change where it keeps its files and what it updates from.

The heading font is Archivo Bold (SIL Open Font License), as on the website.
