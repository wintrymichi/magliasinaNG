-- MagliasinaNG: loads the time trial recorder (lua/ge/extensions/magliaso/tempi.lua) when the mod is on.
-- It keeps the finished time trials of magliaso_pura in settings/magliasina/tempi.json for the launcher's leaderboards.
load("magliaso_tempi")
setExtensionUnloadMode("magliaso_tempi", "manual")
