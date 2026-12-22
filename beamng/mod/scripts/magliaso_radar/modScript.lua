-- MagliasinaNG: loads the speed cameras' extension (lua/ge/extensions/magliaso/radar.lua) when the mod is on.
-- The extension does nothing on levels other than magliaso_pura.
load("magliaso_radar")
setExtensionUnloadMode("magliaso_radar", "manual")
