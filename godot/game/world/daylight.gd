class_name Daylight
extends Node3D
## Sky, sun, moon and air. The hour of the day drives them all; the player's choices come from the autoload Graphics.

signal lamps_changed(on: bool)           ## street lamps and headlights

const COVERAGE := [0.0, 0.33, 0.56, 0.86, 0.90, 0.94, 1.0]   ## of the sky, by Graphics' weather
const ICE := [0.25, 0.14, 0.30, 0.0, 0.0, 0.0, 0.0]                       ## clouds of ice high above the others, by the same
const ICE_HIGH_UP := 0.5
const RAIN := [0.0, 0.0, 0.0, 0.0, 0.30, 0.65, 1.0]         ## how hard it rains, by the same
const GLOOM := [0.0, 0.0, 0.0, 0.0, 0.25, 0.50, 0.85]       ## how dark the clouds are then
const SOAKED := [0.0, 0.0, 0.0, 0.0, 0.70, 0.90, 1.0]       ## how wet the roads get
const HOURS := [7.45, 8.65, 13.4, 17.2, 19.0, 19.95, 23.5]   ## by Graphics' time, summer time
const SPEEDS := [0.0, 12.0, 60.0]
const LAT := 46.0
const LON := 8.9
const MOON := 0.022                      ## the moon's light at the ground: beyond the lamps and headlights it is dark
const PATTERN := 24000.0                 ## the clouds' pattern repeats: the same number as in sky.gdshader
const SUN_POWER := 11.0                  ## irradiance above the air: the sun at noon is then about 2.6 as a light
const EYE_OPEN := 1.45                    ## the most and the least that auto exposure makes of the light
const EYE_CLOSED := 0.8
const FILL := 0.33                       ## of the sun's light on level ground that lit things give back to the shadows
const NIGHT_LIFT := Vector3(0.033, 0.0317, 0.032)      ## what the towns' sky gives the dark beyond the lamps: shapes, no more
const DUSK_LIFT := 4.5                    ## how much light the shade gets with a low sun and in the blue hour
const DAY_EXPOSURE := 0.83               ## asphalt of 0.12 in the sun is a middle grey, 130 to 145 of 255
const TAA := 6                            ## the first of Graphics' edge smoothings that works over time
const WIND := Vector2(6.5, 2.5)

static var soft_noise: ImageTexture3D    ## also in the smoke (tyre_smoke.gd)
var _banks := FogVolume.new()
var _bank_mat := ShaderMaterial.new()
var _bank_drift := Vector3.ZERO
var _road := 0.0                         ## about the height of the road under the camera
var hour := 16.5:                        ## local summer time, 0-24
	set(v):
		hour = fposmod(v, 24.0)
		_dirty = true
var _shadow_soft := 1.0
var day := 258:                          ## of the year: the middle of September. In June the sun stood 46 to 67 degrees high from morning to afternoon: short shadows, flat light
	set(v):
		day = v
		_dirty = true
var time_speed := 0.0                    ## game seconds a second

const RANGE := 4000.0                     ## m, of the shadows while the sun is low
const LOW_SUN := 0.24                    ## the sine of its height: 14 degrees
const LONG := 1300.0                      ## m, of the shadows in Ultra while the sun is under 27 degrees
static var mountains := false             ## the far ground throws shadows too (world.gd)
static var wet := 0.0                     ## how wet the roads are, 0 dry, 1 with puddles
static var soaked := 0.0                  ## the same without the dew of fog, which wets neither tyres nor grip
static var rain := 0.0                    ## how hard it rains now, 0 to 1
var flash := 0.0:                         ## of lightning (world/weather.gd), 0 to about 1
	set(v):
		if v != flash:
			flash = v
			_light_up()
var _dew := 0.0
var _plain := [0.0, Color.WHITE, true, 1.0]    # the light without a flash
var sun := DirectionalLight3D.new()      ## the moon at night
var env := Environment.new()
var sky_mat := ShaderMaterial.new()
var night := 0.0                         ## 0 day, 1 night
var lamps_on := false
var changed_at := 0                      ## msec of the last change of the light
var horizon: Horizon                     ## only where there is a map (game.gd); tests give their own
var seen := 1.0                          ## 0: the sun stands behind a mountain, from where the camera is
var _scatter := 0.0
var _to_sun := Vector3.UP
var _effects: Array[CompositorEffect] = []
var _env_node: WorldEnvironment
var _attributes: CameraAttributesPractical
var _light := {}                         # for the ray traced reflections
var _dirty := true
var _waves: Texture2D
var _surface: Texture2D
var _clock := 0.0
var _drift := Vector2.ZERO
var _shown_hour := -1.0
var _long := false                       ## the sun so low that the shadows reach LONG
var _high_up := 0.0                      ## 1 in the mountains, where thin threads of ice stand over the passes also at noon
var _frame := 0


func _ready() -> void:
	sun.name = "Sun"
	sun.shadow_enabled = true
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	sun.light_angular_distance = 0.0
	sun.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
	add_child(sun)
	sky_mat.shader = load("res://shaders/sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	sky.process_mode = Sky.PROCESS_MODE_REALTIME
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 1.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.fog_enabled = true
	env.fog_sky_affect = 0.0
	_env_node = WorldEnvironment.new()
	_env_node.environment = env
	add_child(_env_node)
	_bank_mat.shader = load("res://shaders/fog_banks.gdshader")
	_banks.material = _bank_mat
	_banks.shape = RenderingServer.FOG_VOLUME_SHAPE_WORLD
	add_child(_banks)
	_noise()
	for k: String in Graphics.OPTIONS:
		_on_option(k)
	Graphics.changed.connect(_on_option)
	_apply_hour()


func _on_option(key: String) -> void:
	var i := Graphics.get_option(key)
	match key:
		"scale", "aa", "textures":
			_apply_picture()
		"shadows":
			_apply_shadows(i)
		"ao", "reflections":
			_apply_screen_effects()
		"bounce":
			_apply_screen_effects()
			env.ssil_radius = 5.0
			env.ssil_intensity = 1.0
		"glow":
			env.glow_enabled = i == 1
			env.glow_normalized = false
			env.glow_intensity = 0.55
			env.glow_bloom = 0.0
			env.glow_hdr_threshold = 1.6
			env.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE
		"mist":
			_dirty = true
			env.volumetric_fog_length = 200.0
			_banks.visible = i >= 2
		"road":
			_dirty = true
		"clouds":
			sky_mat.set_shader_parameter("cloud_steps", [12, 20, 32, 48][i])
			sky_mat.set_shader_parameter("air_steps", [8, 10, 12, 16][i])
		"time":
			hour = HOURS[i]
		"time_flow":
			time_speed = SPEEDS[i]
		"weather":
			_dirty = true


## The clouds' patterns, made here in a moment from the engine's own noise.
func _noise() -> void:
	var n := FastNoiseLite.new()
	n.seed = 11
	n.noise_type = FastNoiseLite.TYPE_CELLULAR
	n.cellular_return_type = FastNoiseLite.RETURN_DISTANCE
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = 3
	n.frequency = 0.065
	sky_mat.set_shader_parameter("cloud_shape", _volume(n, 64))
	n.seed = 23
	n.fractal_octaves = 2
	n.frequency = 0.14
	sky_mat.set_shader_parameter("cloud_detail", _volume(n, 32))
	var m := FastNoiseLite.new()
	m.seed = 5
	m.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	m.fractal_octaves = 3
	m.frequency = 0.07
	soft_noise = _volume(m, 32)
	_bank_mat.set_shader_parameter("banks", soft_noise)
	m.fractal_octaves = 4
	m.frequency = 0.028
	sky_mat.set_shader_parameter("cloud_map", ImageTexture.create_from_image(m.get_seamless_image(256, 256)))
	# r: where the ice clouds are; g: their threads, a noise pulled sixteen times longer than wide
	m.seed = 71
	m.fractal_octaves = 3
	m.frequency = 0.005
	var ice := m.get_seamless_image(512, 512)
	m.seed = 83
	m.fractal_octaves = 3
	m.frequency = 0.022
	var threads := m.get_seamless_image(32, 512)
	# one more column on each side, so that the pulled picture still closes
	var wide := Image.create_empty(34, 512, false, threads.get_format())
	wide.blit_rect(threads, Rect2i(31, 0, 1, 512), Vector2i(0, 0))
	wide.blit_rect(threads, Rect2i(0, 0, 32, 512), Vector2i(1, 0))
	wide.blit_rect(threads, Rect2i(0, 0, 1, 512), Vector2i(33, 0))
	wide.resize(544, 512, Image.INTERPOLATE_CUBIC)
	threads = wide.get_region(Rect2i(16, 0, 512, 512))
	ice.convert(Image.FORMAT_RG8)
	threads.convert(Image.FORMAT_L8)
	var both := ice.get_data()
	var pulled := threads.get_data()
	for i in pulled.size():
		both[i * 2 + 1] = pulled[i]
	ice = Image.create_from_data(512, 512, false, Image.FORMAT_RG8, both)
	ice.generate_mipmaps()
	sky_mat.set_shader_parameter("cirrus_map", ImageTexture.create_from_image(ice))
	# the water's waves: the slope of a noise, in red and green
	m.seed = 3
	m.fractal_octaves = 5
	m.frequency = 0.02
	var w := m.get_seamless_image(256, 256)
	w.bump_map_to_normal_map(14.0)
	w.generate_mipmaps(true)
	_waves = ImageTexture.create_from_image(w)
	RenderingServer.global_shader_parameter_set("wave_normals", _waves)
	# b: wide spots, where puddles stand (surface.gdshaderinc); a: billows (smoke.gdshader)
	m.seed = 47
	m.fractal_octaves = 4
	m.frequency = 0.022
	var img := m.get_seamless_image(256, 256)
	m.seed = 59
	m.frequency = 0.03
	m.fractal_octaves = 5
	var billows := m.get_seamless_image(256, 256).get_data()
	img.convert(Image.FORMAT_RGBA8)
	var all := img.get_data()
	for i in billows.size():
		all[i * 4 + 3] = billows[i]
	img = Image.create_from_data(256, 256, false, Image.FORMAT_RGBA8, all)
	img.generate_mipmaps()
	_surface = ImageTexture.create_from_image(img)
	RenderingServer.global_shader_parameter_set("surface_noise", _surface)


static func _volume(n: FastNoiseLite, side: int) -> ImageTexture3D:
	var t := ImageTexture3D.new()
	# the billows are round where the distance to a cell's middle is small: inverted
	var im := n.get_seamless_image_3d(side, side, side, true)
	t.create(im[0].get_format(), side, side, side, false, im)
	return t


# ---------------------------------------------------------------- time
## Towards the sun at `h` o'clock (summer time) of `d`, in scene axes: x east, -z north.
static func sun_at(h: float, d: int) -> Vector3:
	var dec := deg_to_rad(23.44) * sin(TAU * (284 + d) / 365.0)
	var ha := deg_to_rad((h - 2.0 + LON / 15.0 - 12.0) * 15.0)
	var lat := deg_to_rad(LAT)
	var up := sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(ha)
	var east := -cos(dec) * sin(ha)
	var north := cos(lat) * sin(dec) - sin(lat) * cos(dec) * cos(ha)
	return Vector3(east, up, -north).normalized()


## What is left of the sunlight at the ground: linear red, green, blue.
static func sunlight(up: float, haze: float) -> Vector3:
	if up < -0.03:
		return Vector3.ZERO
	var deg := rad_to_deg(asin(clampf(up, 0.0, 1.0)))
	var mass := 1.0 / (sin(deg_to_rad(deg)) + 0.50572 * pow(deg + 6.07995, -1.6364))
	var tau := Vector3(0.0516, 0.1232, 0.2655) + Vector3.ONE * 0.0066 * haze
	return Vector3(exp(-tau.x * mass), exp(-tau.y * mass), exp(-tau.z * mass)) * smoothstep(-0.03, 0.02, up)


func _apply_hour() -> void:
	_dirty = false
	_shown_hour = hour
	var s := sun_at(hour, day)
	var was := mountains
	mountains = s.y < LOW_SUN and s.y > -0.03
	var was_long := _long
	_long = s.y > 0.0 and s.y < (0.47 if _long else 0.45) and not mountains
	if was != mountains or was_long != _long:
		_apply_reach(Graphics.get_option("shadows"))
	var cover: float = COVERAGE[Graphics.get_option("weather")]
	var haze := 1.0 + 0.9 * cover + 1.2 * smoothstep(8.4, 7.0, hour) * smoothstep(5.0, 6.5, hour)
	night = smoothstep(-0.03, -0.17, s.y)
	# a moon opposite the sun is always there when it is needed
	var moon := Vector3(-s.x, maxf(-s.y, 0.0) * 0.8 + 0.25, -s.z).normalized()
	var light := sunlight(s.y, haze) * SUN_POWER / PI
	var dir := s
	var gloom: float = GLOOM[Graphics.get_option("weather")]
	var dim := lerpf(1.0, 0.16, smoothstep(0.55, 0.86, cover)) * (1.0 - 0.75 * gloom)    # under a closed sky
	if light.length() < 0.01:
		dir = moon
		light = Vector3(0.68, 0.80, 1.0) * MOON * night
	# dust and damp over the valleys take more of the blue from a low sun than clean air does
	var warm := smoothstep(0.75, 0.15, s.y) * (1.0 - night)
	# that holds for the last hour before sunset. Higher up it only made the whole picture yellow: a white wall in the sun is a warm white
	var white := smoothstep(0.10, 0.23, s.y)
	light *= Vector3.ONE.lerp(Vector3(1.08, 0.97, 0.74).lerp(Vector3(0.98, 1.06, 1.16), white), warm) if s.y > -0.03 else Vector3.ONE
	var top := maxf(maxf(light.x, light.y), maxf(light.z, 1e-5))
	var tone := Color(light.x / top, light.y / top, light.z / top)
	sun.light_color = tone.linear_to_srgb()
	# a high sun a little weaker than it really is, for what FILL adds to road and plaster in the sun
	sun.light_energy = top * dim * lerpf(1.0, 0.90, smoothstep(0.35, 0.60, s.y) * (1.0 - smoothstep(0.55, 0.86, cover)))
	sun.visible = top > 0.002
	# nobody sees the shadows of the moon, and they cost as much as the sun's: everything drawn four more times
	sun.shadow_enabled = top * dim > 0.05
	# a closed sky: the light comes from everywhere, so shadows are pale with wide edges, and nothing glints
	var closed := smoothstep(0.55, 0.86, cover)
	sun.shadow_opacity = lerpf(1.0, 0.6, closed)
	sun.shadow_blur = lerpf(_shadow_soft, 4.0, closed)
	sun.light_specular = lerpf(1.0, 0.15, closed)
	sun.basis = Basis.looking_at(-dir, Vector3.UP if absf(dir.y) < 0.99 else Vector3.FORWARD)
	var level := tone.linear_to_srgb()
	level.a = top * dim * maxf(dir.y, 0.0) + 0.35 * smoothstep(-0.1, 0.4, s.y) + 0.01
	RenderingServer.global_shader_parameter_set("day_light", level)
	RenderingServer.global_shader_parameter_set("dark", night)
	RenderingServer.global_shader_parameter_set("homes", HomeLights.share(hour) * smoothstep(0.08, -0.02, s.y))
	RenderingServer.global_shader_parameter_set("sun_to", Vector4(dir.x, dir.y, dir.z, top * dim if night < 0.5 else 0.0))
	sky_mat.set_shader_parameter("sun_dir", s)
	sky_mat.set_shader_parameter("moon_dir", moon)
	sky_mat.set_shader_parameter("sun_power", SUN_POWER)
	sky_mat.set_shader_parameter("haze", haze)
	sky_mat.set_shader_parameter("night", night)
	sky_mat.set_shader_parameter("coverage", cover)
	sky_mat.set_shader_parameter("gloom", gloom)
	# a clear day has a clean sky; the threads of ice come towards the evening, when they glow
	sky_mat.set_shader_parameter("cirrus", maxf(ICE[Graphics.get_option("weather")] * lerpf(1.0, 1.9 if cover < 0.1 else 1.1, smoothstep(0.35, 0.12, s.y)) * (smoothstep(0.50, 0.25, s.y) if cover < 0.1 else 1.0), ICE_HIGH_UP * _high_up if cover < 0.5 else 0.0))
	# the clouds are higher and see the sun a little longer
	var high := sunlight(s.y + 0.03, haze * 0.6) * SUN_POWER / PI
	var hp := maxf(maxf(high.x, high.y), high.z)
	if hp < 0.01:
		high = light
		hp = top
	sky_mat.set_shader_parameter("cloud_light", Color(high.x / hp, high.y / hp, high.z / hp).linear_to_srgb())
	sky_mat.set_shader_parameter("cloud_light_power", hp * lerpf(1.0, 0.45, smoothstep(0.6, 0.86, cover)))
	sky_mat.set_shader_parameter("cloud_light_dir", s if hp != top or light != high else moon)
	# in a street about half of what lights a shadow is no sky but sunlit ground and walls: without it shadows had four times more
	# blue than red and 1/16 of the sun's light. Not under a closed sky, whose light is white, and not by night
	var fill := smoothstep(0.0, 0.25, s.y) * (1.0 - closed)
	var given := tone.lerp(Color.WHITE, lerpf(0.4, 0.8, white)) * (top * dim * maxf(dir.y, 0.0) * FILL)
	# with a low sun, and in the blue hour, a dark road has only the sky, and was nearly black: what the eye makes of the shade then
	var low := smoothstep(0.55, 0.15, s.y) * smoothstep(-0.36, -0.14, s.y)
	var lift := (Vector3(0.100, 0.115, 0.140) * smoothstep(-0.06, 0.20, s.y) + Vector3(0.060, 0.066, 0.085) * smoothstep(-0.36, -0.10, s.y)) * DUSK_LIFT
	lift *= lerpf(1.0, 0.725, smoothstep(0.04, 0.22, s.y) * (1.0 - closed))      # not while the sun itself gives the contrast
	var of_things := maxf(maxf(0.72 * fill, 0.3 * low), 0.5 * night)
	env.ambient_light_sky_contribution = 1.0 - of_things
	sky_mat.set_shader_parameter("clear", fill)
	var light_of_things := (Vector3(given.r, given.g, given.b) * 0.72 * fill + lift * 0.3 * low * (1.0 - night) + NIGHT_LIFT * night) / maxf(of_things, 0.001)
	env.ambient_light_energy = lerpf(1.0, 0.64, smoothstep(0.25, 0.09, s.y) * smoothstep(-0.17, -0.03, s.y))
	env.ambient_light_color = Color(light_of_things.x, light_of_things.y, light_of_things.z).linear_to_srgb()
	env.tonemap_agx_contrast = lerpf(lerpf(1.25, lerpf(1.25, 1.15, smoothstep(0.30, 0.66, s.y)), fill), 1.10, low * smoothstep(0.22, 0.02, s.y))
	# a white wall in the sun is nearly white: the curve's own value, 16, kept it at 180 of 255, and the day looked grey
	env.tonemap_agx_white = lerpf(16.3, 4.5, fill)
	# opened late: with the sun behind the mountain white houses in the shade shone as if lit from within
	env.tonemap_exposure = lerpf(lerpf(lerpf(DAY_EXPOSURE * lerpf(1.15, 1.0, smoothstep(0.30, 0.66, s.y)), 0.80, closed), 1.9, smoothstep(0.12, -0.12, s.y)), 1.9, night)
	env.tonemap_exposure *= 1.0 + 0.50 * gloom * (1.0 - night)
	env.fog_density = 0.0011 * RAIN[Graphics.get_option("weather")] + 0.000045 * haze * lerpf(1.0, lerpf(0.45, 0.6, smoothstep(0.30, 0.66, s.y)), fill)
	# by day only the sun itself and what it glints on glow: white walls in the sun laid a milky veil over the street
	env.glow_hdr_threshold = lerpf(1.6, 6.0, fill)
	if _attributes:
		# how bright a street is on average at this hour (measured), and how far the eye may go from it
		var usual := lerpf(lerpf(0.09, 0.55, smoothstep(0.0, 0.35, s.y)), 0.015, night) * lerpf(1.0, 0.87, smoothstep(0.6, 0.86, cover)) * lerpf(1.0, 0.62, gloom * (1.0 - night))
		_attributes.auto_exposure_scale = usual
		_attributes.auto_exposure_min_sensitivity = usual / lerpf(lerpf(EYE_OPEN, 1.25, fill), 1.1, night) / 0.00125
		_attributes.auto_exposure_max_sensitivity = usual / EYE_CLOSED / 0.00125
	# under storm clouds the eye opens for what is near: asphalt and cabin, not the sky, which the exposure alone would burn out
	env.ambient_light_energy *= 1.0 + 0.9 * gloom * (1.0 - night)
	_plain = [sun.light_energy, sun.light_color, top > 0.002, env.ambient_light_energy]
	_light_up()
	changed_at = Time.get_ticks_msec()
	var up_light := Vector3(0.20, 0.30, 0.48) * smoothstep(-0.12, 0.5, s.y) + Vector3(0.012, 0.018, 0.034) * (0.3 + night)
	_light = {"sun_dir": dir, "sun": Vector3(tone.r, tone.g, tone.b) * top * dim, "up": up_light,
			"down": Vector3(tone.r, tone.g, tone.b) * top * dim * maxf(dir.y, 0.0) * 0.14 + up_light * 0.25,
			"fog": up_light * 1.2, "fog_density": env.fog_density, "lamps": s.y < 0.02}
	for e in _effects:
		if e is ReflectionEffect or e is RayLight:
			e.light = _light
	_scatter = lerpf(0.12, 0.010, fill) * (1.0 - night) * (1.0 if gloom == 0.0 else 0.0)
	_to_sun = s
	# the haze in a mountain's shade has the light of the sky only
	# and by day far hills are blue, not grey
	var far_blue := Vector3.ONE.lerp(Vector3(0.72, 0.98, 1.28), smoothstep(0.10, 0.23, s.y) * (1.0 - closed))
	env.fog_light_color = Color(up_light.x * far_blue.x, up_light.y * far_blue.y, up_light.z * far_blue.z).linear_to_srgb() if s.y < 0.5 else Color(0.62, 0.70, 0.80)
	_haze()
	_apply_mist(s.y, haze)
	var sound := get_node_or_null("/root/Sound")
	if sound:
		sound.set("hour", hour)
	var on := s.y < 0.02
	if on != lamps_on:
		lamps_on = on
		lamps_changed.emit(on)


## The haze glows towards the sun, and takes the sky's colour there. The engine does not ask whether the sun reaches it: with the sun behind a mountain
## the glow lay over the slope before it, as if the mountain were not there.
func _haze() -> void:
	var lit := maxf(seen, smoothstep(0.0, -0.06, _to_sun.y))          # after sunset the whole sky lights the haze
	env.fog_sun_scatter = _scatter * lit
	env.fog_aerial_perspective = lerpf(0.35, 1.0, maxf(lit, smoothstep(0.35, 0.5, _to_sun.y)))


## The fog by hour: thin beams by day, thick in the early morning and by night, when it also glows a little from the towns' lights.
func _apply_mist(up: float, haze: float) -> void:
	var i := Graphics.get_option("mist")
	var dark := smoothstep(0.10, -0.10, up)
	var early := smoothstep(8.3, 7.3, hour) * smoothstep(5.0, 6.5, hour)
	var thick := maxf(dark, early)
	# the light level has the engine's fog only by day, for the sunbeams: at night the lamps' own glow and cones (lamp_halo) are enough,
	# and the fog of the engine costs the same however thin it is
	env.volumetric_fog_enabled = i > 1 or i == 1 and dark < 1.0
	env.volumetric_fog_density = [0.0, lerpf(0.0005, 0.0030, thick) * (1.0 - dark), lerpf(0.00005, 0.0034, thick), lerpf(0.0040, 0.0110, thick)][i] * lerpf(haze, 1.0, dark)
	env.volumetric_fog_anisotropy = lerpf(0.72, 0.45, dark)
	env.volumetric_fog_ambient_inject = lerpf(0.0, 0.6, early * (1.0 - dark)) if i < 3 else 0.8 * (1.0 - dark)
	env.volumetric_fog_emission = Color(1.0, 0.66, 0.52)
	env.volumetric_fog_emission_energy = 0.010 * dark
	env.volumetric_fog_sky_affect = lerpf([0.0, 0.0, 0.0, 0.4][i], [0.0, 0.0, 0.25, 0.7][i], thick)
	sky_mat.set_shader_parameter("veil", dark * [0.0, 0.0, 0.3, 1.0][i])
	_bank_mat.set_shader_parameter("amount", [0.0, 0.0, 0.022, 0.034][i] * lerpf(0.004, 1.0, thick))
	RenderingServer.global_shader_parameter_set("night_haze", dark * [0.0, 0.7, 1.0, 1.0][i])
	RenderingServer.global_shader_parameter_set("fog_near", 1.0 if i > 1 else 0.0)
	# dew: a road is a little damp in thick fog. Only the look, as the option itself
	_dew = [0.0, 0.0, 0.08, 0.34][i] * thick
	_rain_on()


## Chosen by the player, so it is there at once, roads and all: nobody wants to wait for puddles.
func _rain_on() -> void:
	var w := Graphics.get_option("weather")
	rain = RAIN[w]
	soaked = maxf(Graphics.get_option("road") / 2.0, SOAKED[w])
	wet = maxf(soaked, _dew)
	RenderingServer.global_shader_parameter_set("wet", wet)


## Lightning lights the street through the lamp that is there anyway: one more would be another program for every material.
func _light_up() -> void:
	sun.light_energy = _plain[0] + lerpf(2.2, 0.55, night) * flash
	sun.light_color = (_plain[1] as Color).lerp(Color(0.80, 0.87, 1.0), clampf(3.0 * flash / (_plain[0] + 0.05), 0.0, 1.0))
	sun.visible = _plain[2] or flash > 0.0
	env.ambient_light_energy = _plain[3] * (1.0 + 1.2 * flash)


# ---------------------------------------------------------------- quality
func _apply_picture() -> void:
	var vp := get_viewport()
	var aa := Graphics.get_option("aa")
	vp.msaa_3d = [0, 0, 0, Viewport.MSAA_2X, Viewport.MSAA_4X, Viewport.MSAA_8X, 0, Viewport.MSAA_2X][aa]
	vp.screen_space_aa = [0, Viewport.SCREEN_SPACE_AA_FXAA, Viewport.SCREEN_SPACE_AA_SMAA, 0, 0, 0, 0, 0][aa]
	var k: float = [0.5, 0.59, 0.67, 0.77, 1.0][Graphics.get_option("scale")]
	# TAA gathers the last pictures, each drawn a fraction of a pixel aside. With less than the full size FSR 2 does both, smoothing and enlarging
	var over_time := aa >= TAA
	vp.use_taa = false                     # FSR 2 warns if it is still on
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR if k >= 1.0 else \
			Viewport.SCALING_3D_MODE_FSR2 if over_time else Viewport.SCALING_3D_MODE_FSR
	vp.use_taa = over_time and k >= 1.0
	if over_time and k < 1.0:
		vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.scaling_3d_scale = k
	vp.anisotropic_filtering_level = [Viewport.ANISOTROPY_2X, Viewport.ANISOTROPY_4X, Viewport.ANISOTROPY_8X,
			Viewport.ANISOTROPY_16X][Graphics.get_option("textures")]


func _apply_shadows(q: int) -> void:
	RenderingServer.directional_soft_shadow_filter_set_quality([
			RenderingServer.SHADOW_QUALITY_SOFT_VERY_LOW, RenderingServer.SHADOW_QUALITY_SOFT_LOW,
			RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM, RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM][q])      # Ultra has the finer map: 16 samples on it look like 8
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if q == 0 else \
			DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	RenderingServer.global_shader_parameter_set("shadow_to", [1e9, 300.0, 500.0, 500.0][q] if q > 0 else 1e9)      # from there on FarWood's; the lowest level has none
	sun.directional_shadow_blend_splits = q >= 2
	# Edges that widen with the distance (light_angular_distance) cost 1 to 2 ms at 1440p: every pixel first looks for what shades it.
	# One width for all, set with the hour in _apply_hour, gives leaves their soft spots for nothing.
	# texels as wide as a hand: without more bias level ground shades itself in fine lines
	sun.shadow_bias = [0.10, 0.05, 0.04, 0.04][q]
	sun.shadow_normal_bias = [3.0, 1.6, 1.3, 1.3][q]
	_dirty = true
	_apply_reach(q)


## How far the shadows reach. With a low sun the last of the four maps takes in the mountains: a hillside beyond the end of the shadows
## was lit through the mountain, in bright slivers, while its foot lay in the shade.
## In the morning and in the afternoon the shadows of the houses are long, and a town seen from above looked flat from 500 m on: Ultra has them
## as far as LONG.
func _apply_reach(q: int) -> void:
	var near: float = [150.0, 300.0, 500.0, 500.0][q]
	var long := _long and q == 3
	var to := RANGE if mountains else LONG if long else near
	sun.directional_shadow_max_distance = to
	# A low sun sees all fronts of a town face on, and filling 8192 x 8192 with them took 5 ms more than 4096 (Lugano, 19:00, 44 instead of 59 fps; 45 at 8:39)
	RenderingServer.directional_shadow_atlas_set_size([2048, 4096, 4096, 4096 if mountains or long else 8192][q], true)
	_shadow_soft = [1.0, 1.3, 2.2, 2.2 if mountains or long else 2.6][q]
	if mountains:
		sun.directional_shadow_split_1 = [near, 20.0, 20.0, 20.0][q] / to
		sun.directional_shadow_split_2 = [near, 65.0, 70.0, 75.0][q] / to
		sun.directional_shadow_split_3 = [near, near, 380.0, 380.0][q] / to
	elif long:
		sun.directional_shadow_split_1 = 20.0 / to
		sun.directional_shadow_split_2 = 70.0 / to
		sun.directional_shadow_split_3 = 350.0 / to
	else:
		sun.directional_shadow_split_1 = [0.12, 0.05, 0.035, 0.040][q]
		sun.directional_shadow_split_2 = [0.3, 0.15, 0.12, 0.14][q]
		sun.directional_shadow_split_3 = [0.5, 0.4, 0.35, 0.40][q]


## The screen space effects of the engine. Traced reflections switch its own off: both would change the same picture.
## Traced light has its own shade and its own light from surfaces.
func _apply_screen_effects() -> void:
	var ao := Graphics.get_option("ao")
	var rays := _effects.any(func(e: CompositorEffect) -> bool: return e is RayLight)
	env.ssao_enabled = ao != Graphics.AO_OFF and not rays
	env.ssil_enabled = Graphics.get_option("bounce") == 1 and not rays
	env.ssao_radius = 1.5
	env.ssao_intensity = 2.8
	env.ssao_light_affect = 0.10
	RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_HIGH if ao == Graphics.AO_HIGH else
			RenderingServer.ENV_SSAO_QUALITY_MEDIUM, ao != Graphics.AO_HIGH, 0.5, 2, 60.0, 250.0)
	env.ssr_enabled = Graphics.get_option("reflections") >= Graphics.SCREEN and \
			not _effects.any(func(e: CompositorEffect) -> bool: return e is ReflectionEffect)
	env.ssr_max_steps = 64


func set_attributes(a: CameraAttributesPractical) -> void:
	_attributes = a
	_env_node.camera_attributes = a


## The eye gets used to dark and light within EYE_CLOSED and EYE_OPEN.
func set_eye(on: bool) -> void:
	if _attributes:
		_attributes.auto_exposure_enabled = on
	_dirty = true


func add_effect(e: CompositorEffect) -> void:
	_effects.append(e)
	if e is ReflectionEffect or e is RayLight:
		e.light = _light
	_set_effects()


func remove_effect(e: CompositorEffect) -> void:
	_effects.erase(e)
	_set_effects()


func _set_effects() -> void:
	var c: Compositor = null
	if not _effects.is_empty():
		c = Compositor.new()
		c.compositor_effects = Array(_effects, TYPE_OBJECT, "CompositorEffect", null)
	_env_node.compositor = c
	_apply_screen_effects()


func _exit_tree() -> void:
	if horizon:
		horizon.stop()


# ---------------------------------------------------------------- frames
func _process(dt: float) -> void:
	if time_speed != 0.0:
		hour = hour + dt * time_speed / 3600.0
	if _dirty and (time_speed == 0.0 or absf(hour - _shown_hour) > 0.004):
		_apply_hour()
	_drift += WIND * dt
	_clock = fposmod(_clock + dt, 384.0)
	RenderingServer.global_shader_parameter_set("wave_clock", _clock)
	_frame = (_frame + 1) % 64
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var p := cam.global_position
	if horizon:
		horizon.update(p)
		var now := horizon.sees(_to_sun)
		if now != seen:
			seen = move_toward(seen, now, dt / 1.5)
			_haze()
	_road = p.y - 1.5 if absf(p.y - 1.5 - _road) > 40.0 else lerpf(_road, p.y - 1.5, minf(dt * 0.4, 1.0))
	if _banks.visible:
		_bank_drift = Vector3(fposmod(_bank_drift.x + 1.1 * dt, PATTERN), 0.0, fposmod(_bank_drift.z + 0.5 * dt, PATTERN))
		_bank_mat.set_shader_parameter("ground", _road)
		_bank_mat.set_shader_parameter("at", Vector3(fposmod(WorldOrigin.tile.x * 384.0, PATTERN), 0.0, fposmod(-WorldOrigin.tile.y * 384.0, PATTERN)) + _bank_drift)
	# the true place on the map, wrapped by whole tiles first: no large number in single precision
	var tx := fposmod(WorldOrigin.tile.x * 384.0, PATTERN)
	var tz := fposmod(-WorldOrigin.tile.y * 384.0, PATTERN)
	var high := snappedf(smoothstep(1300.0, 1800.0, p.y), 0.125)
	if high != _high_up:
		_high_up = high
		_dirty = true
	RenderingServer.global_shader_parameter_set("sky_clouds", Vector4(fposmod(tx + p.x + _drift.x, PATTERN), p.y,
			fposmod(tz + p.z + _drift.y, PATTERN), 0.0))
