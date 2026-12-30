-- Run by the game's mod manager once the mod is mounted: load the Ticino streaming extension and keep it loaded across
-- levels ('manual'). It does nothing outside the level 'ticino'.
setExtensionUnloadMode('ticino_stream', 'manual')    -- before the load: the game warned when it came after (laptop run 1)
extensions.load('ticino_stream')
-- the Ticino map on M (worldmap.lua): only in the level ticino
setExtensionUnloadMode('ticino_worldmap', 'manual')
extensions.load('ticino_worldmap')
-- the base scene's parts made by Lua (base.lua): the ambient sounds round the camera, the AI roads only with "aiMap"
setExtensionUnloadMode('ticino_base', 'manual')
extensions.load('ticino_base')
-- the narrower rivers round the camera (rivers.lua)
setExtensionUnloadMode('ticino_rivers', 'manual')
extensions.load('ticino_rivers')

-- the traffic lights (lights.lua): heads round the camera, their lamps, the signals for the AI cars
setExtensionUnloadMode('ticino_lights', 'manual')
extensions.load('ticino_lights')

-- the finished hill climbs and rally stages (tempi.lua): kept for the leaderboards of the launcher and the website
setExtensionUnloadMode('ticino_tempi', 'manual')
extensions.load('ticino_tempi')

-- BeamMP sessions (mp.lua): the other players' cars over ground that is not here, the players on the map
setExtensionUnloadMode('ticino_mp', 'manual')
extensions.load('ticino_mp')

-- the road map for the game's traffic, only of the ground round the car (traffic.lua)
setExtensionUnloadMode('ticino_traffic', 'manual')
extensions.load('ticino_traffic')
