-- MagliasinaNG launcher: loads the one-click join of «Gioca online» (lua/ge/extensions/magliasinaOnline.lua). It does
-- nothing unless the launcher left a fresh request in settings/magliasina/online_request.json.
load("magliasinaOnline")
setExtensionUnloadMode("magliasinaOnline", "manual")
