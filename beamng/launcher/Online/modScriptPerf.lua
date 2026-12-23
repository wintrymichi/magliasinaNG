-- MagliasinaNG launcher: loads the performance measurement (lua/ge/extensions/magliasinaPerf.lua). The launcher puts
-- this mod here only when the player agreed to send anonymous performance data.
load("magliasinaPerf")
setExtensionUnloadMode("magliasinaPerf", "manual")
