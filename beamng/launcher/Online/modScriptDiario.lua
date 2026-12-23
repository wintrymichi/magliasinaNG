-- MagliasinaNG launcher: loads the driver's diary (lua/ge/extensions/magliasinaDiario.lua). The launcher puts this mod
-- here and takes it out again when the player turns it off in Settings.
load("magliasinaDiario")
setExtensionUnloadMode("magliasinaDiario", "manual")
