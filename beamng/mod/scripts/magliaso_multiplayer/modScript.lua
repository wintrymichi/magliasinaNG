-- MagliasinaNG: loads lua/ge/extensions/magliaso/multiplayer.lua when the mod is on.
-- It turns the map's time trials on in a BeamMP session (BeamMP's "multiplayer" game state hides mission markers).
load("magliaso_multiplayer")
setExtensionUnloadMode("magliaso_multiplayer", "manual")
