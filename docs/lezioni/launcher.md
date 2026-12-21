# Launcher

The Windows launcher (beamng/launcher).

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Building the launcher

- WPF on .NET Framework 4.8 (380 KB exe, nothing to install) instead of a self-contained .NET 10 exe like Ticino
  Server (55 MB). Built only on the windows runner (launcher.yml): the cloud cannot get a .NET SDK (dot.net and
  builds.dotnet.microsoft.com answer proxy 403).
- JavaScriptSerializer (System.Web.Extensions) needs a reference to System.Web too, or the XAML compiler stops with
  MC1000 "Could not find assembly 'System.Web'" (first build).
- An implicit `TextBlock` style with a Foreground in App.xaml also styles the text a Button's ContentPresenter makes:
  the white label of the big blue button came out dark. Set Foreground/FontFamily on the Window (they inherit).
- Screenshots drawn through a VisualBrush of the window content were stretched to the content's bounds (the photo
  overflows its clip): the right edge of the window was cut. Render the content itself (RenderTargetBitmap.Render).
- JavaScriptSerializer.DeserializeObject returns JSON arrays as object[], not ArrayList: the launcher's first
  leaderboard code tested `is ArrayList`, read no runs and sent nothing ("sent 0") in the build test.

## Releases and channels

- The release "nightly" keeps its published_at (12 Dec) while its zips are replaced: the date of a version is the
  newest updated_at of its map zips.
- The launcher's release "launcher" is a normal release created with `--latest=false`: the map's newest release must
  stay "latest". The launcher picks the stable map as the newest non-prerelease release that has a magliaso_pura zip,
  so a release without a map never counts.
- The launcher read one page of 40 releases: with the build's token the many draft "foto-*" reference releases count
  too and pushed the nightly to place 44 (install test "no release for nightly", 2026-12-18). Players (no token) do not
  see drafts, but now the page is 100 and the nightly is read by its tag when the page misses it.
- launcher.yml's install test had the nightly's db.json entry hard-coded as magliaso_pura_v3.2_nightly: with the v3.4
  nightly "nightly not turned on" failed though the launcher was right. And it read 40 releases, a page the draft
  foto-* releases fill: "stable : 0 of 0 zips", so the switch to stable was silently never tested. Build such test data
  from the real release, 100 per page.

## Tests on the PC and game facts

- The 0.41 user folder could not be checked on the PC (shared, off): the launcher reads startup.ini UserPath, then
  %LOCALAPPDATA%\BeamNG\BeamNG.drive\current (the default since 0.37), then the older numbered folders; Settings can
  set it by hand. Check it on the first PC test.
- First PC test (the main PC, 0.41.0, 2026-12-17): user folder %LOCALAPPDATA%\BeamNG\BeamNG.drive\current confirmed
  (startup.ini UserPath empty); Play loaded the map in 85 s. Found: `--update-only` restarted the new exe with its
  WINDOW (the workflow test hid it with MAGLIASINA_EXIT_AFTER_UPDATE): now `--after-update --exit`, and the test checks
  no launcher is left open. A fresh config showed "Not installed" with a nightly in mods (adoption tried only the shown
  channel): it tries the other channel too. Downloads, cancels and failures were not logged at all (michi's own try
  left only two log lines and a half download): logged now. The v3.2 stable zips are the nightly's bytes under other
  names and the switch downloaded 2.3 GB again: an installed zip with the same sha256 is hard-linked into the .part.
- Lowest graphics after a crash (launcher 1.2.0): facts read on the main PC (0.41, lua/ge/extensions/core/settings):
  Texture has only Lowest/Low/Normal, Lighting has no Normal, Shadows also Disabled, GraphicPostfxQuality is deprecated,
  the game's Lowest preset does not touch the AA. The player's settings are <user>\settings\settings.json (only the keys
  the player changed). Crash dumps are Windows' %LOCALAPPDATA%\CrashDumps\BeamNG.drive.x64.exe.*.dmp, not in the user or
  game folder (temp\crashReports\Logs was empty); a normal exit ends beamng.log with "engine::MainLoop::shutdown".
  Keys whose exact names were not read from the code (Terrain/Clustered/DynReflection/...) are set only when the
  player's file already has them.
- Launcher 1.3 (2026-12-20, read on the main PC's 0.41 lua folder): the game's graphics presets are
  `lua/ge/extensions/core/settings/settingsPresets.json` (Lowest/Low/Normal/High/Ultra/SteamDeck; the real key names are
  GraphicDynReflectionQuality, GraphicDynMirrorsQuality, GraphicCloudsQuality, not the ...Reflection/Mirrors/Clouds the
  1.2 code guessed). The spawn point of a level is `<user>/settings/cloud/game-state.json`
  levels.<level>.defaultSpawnPointName (setSpawnpoint.lua, read by spawn.lua also with `-level`). `-level` goes through
  core_loadMapCmd (waits for the mod manager); `-lua <code>` and `-onLevelLoad_ext` exist too. Traffic keys of
  settings.json: trafficAmount (0 = auto by CPU), trafficParkingAmount, trafficExtraAmount, trafficSimpleVehicles.
- Report.Make fell back to the launcher's folder when the folder it was given did not exist yet (an Exists check before
  CreateDirectory): the build's report test found no zip.
- Report.GameVersion (1.3.0 PC test, 2026-12-20) took the first beamng.log line with "ersion" in it:
  `Version::saveStoredVersion| Saving version '0.41.0.0' to ini file 'C:\Users\<name>\...'`, so the user name went into
  the prefilled GitHub issue. It now takes only the number (regex). Anything written into a public issue: check it holds
  no path. The GPU line listed the virtual display drivers too (filtered), and the versions list showed the test
  pre-release optimization-test (only non-prereleases + nightly now).

## Settings, updates, statistics

- Launcher statistics (GA4 Measurement Protocol, PR #140): the api secret comes only from the repo secret
  LAUNCHER_GA_SECRET, written into StatsSecret.cs by launcher.yml at build time (never in git, never in chat). The first
  `--stats-check` failed: Google wants client_id as `<number>.<number>` ("ci-check" was refused); the build now checks
  every event against /debug/mp/collect. A new branch building the launcher must be added to launcher.yml's push
  branches, or nothing runs.
- Launcher 1.0.0 does not update itself without a click (or AutoUpdate on): on 2026-12-18 a 1.0.0 only logged
  "launcher on GitHub: 1.1.0, this one: 1.0.0.0" and sent no statistics. Do not tell michi that installed launchers
  update by themselves.
- Changing a default in Settings does not reach existing players: launcher.json stores every property, so the old
  AutoUpdate=false stayed. JavaScriptSerializer leaves a missing key at the initializer's value, so a migration flag
  cannot be told missing from the object: Settings.Load looks for the key ("AutoUpdateDefault13") in the text.
- Ads in the launcher (michi asked for Google Ads, 2026-12-20): AdSense forbids ads in desktop software, also in an
  embedded browser, and AdMob is for mobile apps only. The launcher's «Notizie sul sito» link opens web/news.html in the browser
  instead, where AdSense runs. A sixth item in the site's top bar (News) wrapped the 1280 px header onto two lines and
  pushed German past 1100 px: News is a footer link, not a top-bar item. Measure the header at 1100/1280/1440 after
  adding a page.

## Players without the game

- Players without BeamNG.drive pressed «Install», downloaded 2+ GB that could not run and asked michi on Instagram
  (2026-12-21). Since 1.5.2 the buttons first look for the game (Locate again, it may have been installed while the
  launcher was open) and otherwise show the NoGamePanel pop-up (Steam store link, pick the folder by hand). The footer
  line «BeamNG.drive non trovato» alone was not enough: people do not read the footer.
