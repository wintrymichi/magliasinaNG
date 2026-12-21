-- MagliasinaNG: loads the streaming of the detailed shapes (lua/ge/extensions/magliaso/stream.lua) when the mod is on.
-- The extension does nothing on levels other than magliaso_pura, nor on a magliaso_pura without stream/index.json.
setExtensionUnloadMode("magliaso_stream", "manual")
load("magliaso_stream")
