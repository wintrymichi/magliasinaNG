class_name Weather
extends Node3D
## Rain and thunderstorms: the falling drops, what is under a roof, lightning with its thunder, and the sound of it all. How hard it
## rains, how wet the roads are and how dark the clouds, is the daylight's (world/daylight.gd), from Graphics' "weather".
## Tests: --bolt=1 a flash that stays, straight ahead.

const SIDE := 64                         ## squares of the picture of the roofs, a side; the same number is in rain.gdshaderinc
const CELL := 2.0                        ## m
const HALF := 60.0                       ## m, as far as it is used
const ASK := 140                         ## rays a frame at the most
const NOTHING := -1e4
const FALL := Vector3(1.3, -8.5, 0.6)    ## m/s, with the wind
const BOXES: Array[Vector3] = [Vector3(24, 16, 24), Vector3(64, 24, 64)]      ## near and far drops; 384 is a multiple of x and z
const STREAKS := [[1800, 2200], [4000, 5000], [8000, 10000]]      ## near and far, by Graphics' drops
const WIDTHS := [0.0034, 0.0075]
const SWEEPS := [0.0, 4.0, 2.0, 1.0]     ## s between two sweeps of the wipers; the clock of 64 s is a multiple
const CLOUDS := 2500.0                   ## m above the sea, as in sky.gdshader: above it is dry
const SOUND_MS := 340.0

static var open_air := 1.0               ## 0 when the player's car is under a roof or in a tunnel

var game: Game
var bolts := 0                           ## strokes so far
var _roof: ImageTexture
var _heights := PackedFloat32Array()
var _known: Array[Vector2i] = []         # which square of the map each number belongs to
var _order: Array[Vector2i] = []         # squares from the middle outwards
var _next := 0
var _last_mid := Vector2i(1 << 29, 0)
var _drops: Array[MeshInstance3D] = []
var _fallen: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var _eye := Vector3.INF
var _eye_v := Vector3.ZERO
var speed_of_test := Vector3.ZERO        # tests/rain.gd: as if the camera went so fast
var _clock := 0.0
var _car_wet := 0.0
var _wipe := 0.0
var _stroke := MeshInstance3D.new()
var _stroke_mat := ShaderMaterial.new()
var _age := 99.0                         # s since the stroke began
var _pulses := PackedFloat32Array()      # when it lights up again
var _strong := 0.0
var _wait := 4.0
var _thunder: Array = []                 # [s until it is heard, how far, direction]
var _claps: Array[AudioStreamPlayer3D] = []
var _clap := 0
var _loops := {}
var _wiper_at := -1.0
var _query := PhysicsRayQueryParameters3D.new()


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	_heights.resize(SIDE * SIDE)
	_heights.fill(NOTHING)
	_known.resize(SIDE * SIDE)
	_known.fill(Vector2i(1 << 29, 0))
	_roof = ImageTexture.create_from_image(_picture())
	RenderingServer.global_shader_parameter_set("rain_roof", _roof)
	var r := int(HALF / CELL)
	for y in range(-r, r):
		for x in range(-r, r):
			_order.append(Vector2i(x, y))
	_order.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return a.length_squared() < b.length_squared())
	_query.collision_mask = Car.GROUND
	_stroke_mat.shader = load("res://shaders/bolt.gdshader")
	_stroke.material_override = _stroke_mat
	_stroke.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_stroke.visible = false
	add_child(_stroke)
	for i in 4:
		var p := AudioStreamPlayer3D.new()
		p.bus = "Ambiente"
		p.unit_size = 60.0
		p.max_distance = 0.0
		p.panning_strength = 0.7
		p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED
		add_child(p)
		_claps.append(p)
	for k: Array in [["rain", "Ambiente"], ["rain_hard", "Ambiente"], ["rain_roof", "Cabina"], ["roll_wet", "Strada"]]:
		var p := AudioStreamPlayer.new()
		p.stream = Sound.stream(k[0], true)
		p.bus = k[1]
		add_child(p)
		_loops[k[0]] = p
	var w := AudioStreamPlayer.new()
	w.bus = "Cabina"
	add_child(w)
	_loops.wiper = w
	Graphics.changed.connect(func(k: String) -> void:
		if k in ["drops", "weather", "aa"]:
			_build())
	WorldOrigin.shifted.connect(func(d: Vector3) -> void:
		_stroke.position += d
		_eye += d)
	_build()


func _exit_tree() -> void:
	Tyre.wet = 0.0
	open_air = 1.0


# ---------------------------------------------------------------- drops
func _build() -> void:
	for d in _drops:
		d.queue_free()
	_drops.clear()
	if Daylight.RAIN[Graphics.get_option("weather")] <= 0.0:
		return
	for i in 2:
		var n := MeshInstance3D.new()
		n.mesh = streaks(STREAKS[Graphics.get_option("drops")][i], i)
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/rain_drops.gdshader")
		m.render_priority = CarShade.SMOKE_BEHIND
		m.set_shader_parameter("box", BOXES[i])
		m.set_shader_parameter("wide", WIDTHS[i])
		m.set_shader_parameter("strong", 2.5 if Graphics.get_option("aa") >= Daylight.TAA else 1.0)
		n.material_override = m
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.custom_aabb = AABB(Vector3.ONE * -1e5, Vector3.ONE * 2e5)
		add_child(n)
		_drops.append(n)


## `count` streaks; VERTEX is the place in the box, UV the corner, UV2.x a number of its own.
static func streaks(count: int, seed_: int) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7 + seed_
	var at := PackedVector3Array()
	var uv := PackedVector2Array()
	var own := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in count:
		var p := Vector3(rng.randf(), rng.randf(), rng.randf())
		var k := Vector2(float(i) / count, 0)
		for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]:
			at.append(p)
			uv.append(c)
			own.append(k)
		for c: int in [0, 1, 2, 0, 2, 3]:
			idx.append(i * 4 + c)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = at
	a[Mesh.ARRAY_TEX_UV] = uv
	a[Mesh.ARRAY_TEX_UV2] = own
	a[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	return m


func _process(dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var eye := cam.global_position
	# the view jumps when it changes: that is no speed
	var v := (eye - _eye) / maxf(dt, 0.001)
	_eye_v = _eye_v.lerp(v, 1.0 - exp(-dt * 20.0)) if v.length() < 400.0 else game.car.linear_velocity
	_eye = eye
	var high := eye.y
	var rain: float = Daylight.rain * (1.0 - smoothstep(CLOUDS - 300.0, CLOUDS, high))
	_clock = fposmod(_clock + dt, 64.0)
	var wet := Daylight.soaked > 0.0 or rain > 0.0
	if wet:
		_look_up(eye)
	var at := game.car.global_position
	open_air = move_toward(open_air, _open(at), dt * 4.0) if wet else 1.0
	Tyre.wet = Daylight.soaked * open_air if Driving.get_option("wet_grip") == 1 else 0.0
	_car_wet = move_toward(_car_wet, 1.0 if rain * open_air > 0.05 else 0.0, dt * (0.6 if rain * open_air > 0.05 else 0.02))
	if rain == 0.0 and Daylight.rain == 0.0:
		_car_wet = 0.0
	_sweep(rain * open_air)
	RenderingServer.global_shader_parameter_set("rain_fall", Vector4(rain, _clock, _car_wet, _wipe))
	RenderingServer.global_shader_parameter_set("rain_at", Vector4(eye.x, eye.z, HALF if wet else 0.0, eye.y))
	for i in _drops.size():
		var box := BOXES[i]
		_fallen[i] = (_fallen[i] + FALL * dt).posmodv(box)
		var m: ShaderMaterial = _drops[i].material_override
		_drops[i].visible = rain > 0.0
		m.set_shader_parameter("fallen", _fallen[i])
		m.set_shader_parameter("middle", eye - cam.global_basis.z * box.x * 0.32)
		m.set_shader_parameter("speed", FALL - _eye_v - speed_of_test)
		m.set_shader_parameter("amount", 0.15 + 0.85 * rain)
		m.set_shader_parameter("car_in", Projection(game.body.global_transform.affine_inverse()))
	_storm(dt, cam, rain)
	_sounds(rain, _open(eye))


## The wipers end a sweep before they stop or change their pace.
func _sweep(rain: float) -> void:
	var want: float = SWEEPS[0 if rain <= 0.02 else 1 if rain < 0.45 else 2 if rain < 0.85 else 3]
	var t := fposmod(_clock, _wipe) if _wipe > 0.0 else 99.0
	if want != _wipe and t > 0.9:
		if want == 0.0 or fposmod(_clock, want) > 0.9 or fposmod(_clock, want) < 0.05:
			_wipe = want


# ---------------------------------------------------------------- roofs
func _picture() -> Image:
	return Image.create_from_data(SIDE, SIDE, false, Image.FORMAT_RF, _heights.to_byte_array())


## Asks from above how high the highest solid thing stands over each square round the eye, the nearest first. Squares whose ground is not
## loaded yet are asked again later.
func _look_up(eye: Vector3) -> void:
	var mid := Vector2i(floori(eye.x / CELL), floori(eye.z / CELL))
	if mid != _last_mid:
		_last_mid = mid
		_next = 0
	var space := get_world_3d().direct_space_state
	var whole := WorldOrigin.tile * int(WorldOrigin.TILE_M / CELL)      # the map's own number of a square
	var asked := 0
	while _next < _order.size() and asked < ASK:
		var c := mid + _order[_next]
		_next += 1
		var i := (c.y & (SIDE - 1)) * SIDE + (c.x & (SIDE - 1))
		var id := c + Vector2i(whole.x, -whole.y)
		if _known[i] == id:
			continue
		asked += 1
		_query.from = Vector3((c.x + 0.5) * CELL, eye.y + 700.0, (c.y + 0.5) * CELL)
		_query.to = _query.from + Vector3.DOWN * 1000.0
		var hit := space.intersect_ray(_query)
		_heights[i] = hit.position.y if hit else NOTHING
		_known[i] = id if hit else Vector2i(1 << 29, 0)
	if asked > 0:
		_roof.update(_picture())
	if _next >= _order.size() and Engine.get_process_frames() % 30 == 0:
		_next = 0


func _open(p: Vector3) -> float:
	var i := (floori(p.z / CELL) & (SIDE - 1)) * SIDE + (floori(p.x / CELL) & (SIDE - 1))
	return 0.0 if _heights[i] > p.y + 2.5 else 1.0


# ---------------------------------------------------------------- lightning
func _storm(dt: float, cam: Camera3D, rain: float) -> void:
	_age += dt
	var storms := Graphics.get_option("weather") == Graphics.OPTIONS.weather[1].size() - 1 and rain > 0.5
	var still := Game.option("bolt") != ""
	if storms:
		_wait -= dt
		if _wait <= 0.0 or still and bolts == 0:
			_wait = randf_range(5.0, 16.0) if randf() < 0.75 else randf_range(1.2, 3.0)
			strike(cam, randf_range(900.0, 7000.0) if not still else 2600.0)
	var k := 0.0
	for p in _pulses:
		if _age >= p:
			k = maxf(k, exp(-(_age - p) * 11.0))
	if still and bolts > 0:
		k = 1.0
	k = k * _strong if storms and k > 0.02 else 0.0
	var much: float = [0.0, 0.3, 1.0][Graphics.get_option("flashes")]
	game.daylight.flash = k * much * _open(cam.global_position)
	RenderingServer.global_shader_parameter_set("lightning", Vector4(_to.x, _to.y, _to.z, k * much * 0.9))
	_stroke.visible = k > 0.0 and much > 0.0 and _shown
	_stroke_mat.set_shader_parameter("power", k * much)
	for i in range(_thunder.size() - 1, -1, -1):
		_thunder[i][0] -= dt
		if _thunder[i][0] <= 0.0:
			_clap_now(_thunder[i])
			_thunder.remove_at(i)


var _to := Vector3.UP                    # where the flash is
var _shown := false                      # a stroke to the ground, or only light in the clouds


## One flash `far` m away. Two of three come down to the ground, the others stay in the clouds. At most three lights in a second.
func strike(cam: Camera3D, far: float) -> void:
	bolts += 1
	var still := Game.option("bolt") != ""
	var a := randf_range(-PI, PI) if randf() < 0.4 and not still else cam.global_rotation.y + PI / 2.0 + (randf_range(-0.6, 0.6) if not still else 0.12)
	var foot := cam.global_position + Vector3(cos(a), 0, -sin(a)) * far
	_shown = randf() < 0.66 or still
	_strong = lerpf(1.0, 0.25, smoothstep(900.0, 7000.0, far))
	_age = 0.0
	_pulses = PackedFloat32Array([0.0])
	for i in randi_range(0, 2):
		_pulses.append(_pulses[-1] + randf_range(0.34, 0.5))
	var ground := game.world.height_at(foot)
	foot.y = ground if not is_nan(ground) else cam.global_position.y - 150.0
	var top := Vector3(foot.x, CLOUDS + 100.0, foot.z) + Vector3(randf_range(-500, 500), 0, randf_range(-500, 500))
	_to = cam.global_position.direction_to(Vector3(foot.x, CLOUDS, foot.z))
	if _shown:
		_stroke.position = foot
		_stroke.mesh = stroke(top - foot, cam.global_position - foot, randi())
	_thunder.append([far / SOUND_MS, far, Vector3(cos(a), 0.3, -sin(a))])


## A jagged line from `top` down to 0 with its branches, as bands that face `eye`.
static func stroke(top: Vector3, eye: Vector3, seed_: int) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var main := _jag(top, Vector3.ZERO, 7, 0.16, rng)
	_band(st, main, eye, 1.0, 0.9)
	for i in rng.randi_range(4, 7):
		var k := rng.randi_range(8, main.size() * 3 / 4)
		var side := Vector3(rng.randf_range(-1, 1), -rng.randf_range(0.5, 1.2), rng.randf_range(-1, 1))
		_band(st, _jag(main[k], main[k] + side * top.length() * rng.randf_range(0.10, 0.28), 5, 0.22, rng), eye, 0.55, 0.0)
	return st.commit()


static func _jag(a: Vector3, b: Vector3, times: int, wild: float, rng: RandomNumberGenerator) -> PackedVector3Array:
	var p := PackedVector3Array([a, b])
	for n in times:
		var q := PackedVector3Array()
		for i in p.size() - 1:
			var l := p[i].distance_to(p[i + 1]) * wild
			q.append(p[i])
			q.append((p[i] + p[i + 1]) / 2.0 + Vector3(rng.randf_range(-l, l), rng.randf_range(-l, l) * 0.5, rng.randf_range(-l, l)))
		q.append(p[-1])
		p = q
	return p


## `power` at the start, `last` of it at the end. As wide as some pixels at any distance.
static func _band(st: SurfaceTool, p: PackedVector3Array, eye: Vector3, power: float, last: float) -> void:
	var far := eye.length()
	for i in p.size() - 1:
		var along := (p[i + 1] - p[i]).normalized()
		var across := along.cross(eye - p[i]).normalized() * far * 0.0065
		for c: Array in [[i, -1.0], [i, 1.0], [i + 1, 1.0], [i, -1.0], [i + 1, 1.0], [i + 1, -1.0]]:
			st.set_uv(Vector2(c[1] * 0.5 + 0.5, 0.0))
			st.set_color(Color(1, 1, 1, power * lerpf(1.0, last, float(c[0]) / (p.size() - 1))))
			st.add_vertex(p[c[0]] + across * c[1])


# ---------------------------------------------------------------- sound
## Near thunder cracks, far thunder only rolls: thunder_near_0.. and thunder_far_0..
func _clap_now(t: Array) -> void:
	var far: float = t[1]
	var kind := "thunder_near" if far < 2200.0 else "thunder_far"
	var p := _claps[_clap]
	_clap = (_clap + 1) % _claps.size()
	p.stream = Sound.stream("%s_%d" % [kind, randi() % maxi(Sound.count(kind), 1)])
	p.position = get_viewport().get_camera_3d().global_position + t[2] * 40.0
	p.volume_db = linear_to_db(lerpf(1.3, 0.35, smoothstep(900.0, 7000.0, far)))
	p.pitch_scale = randf_range(0.88, 1.06)
	p.play()


func _sounds(rain: float, open_: float) -> void:
	_heard = lerpf(_heard, open_, 0.08)
	var inside := Sound.inside_now
	WorldSound.voice(_loops.rain, 0.75 * smoothstep(0.0, 0.5, rain) * (1.0 - 0.45 * smoothstep(0.5, 1.0, rain)) * _heard * (1.0 - 0.5 * inside))
	WorldSound.voice(_loops.rain_hard, 0.95 * smoothstep(0.45, 1.0, rain) * _heard * (1.0 - 0.5 * inside))
	WorldSound.voice(_loops.rain_roof, (0.25 + 0.75 * rain) * inside * _heard if rain > 0.0 else 0.0)
	var car := game.car
	var rolls := 0.0
	if Daylight.soaked > 0.3 and car.wings == null and not car.freeze:
		for w in car.wheels:
			rolls += 0.25 if w.contact and w.ground in TyreSmoke.SMOOTH else 0.0
	WorldSound.voice(_loops.roll_wet, 1.1 * rolls * Daylight.soaked * open_air * pow(clampf(absf(car.speed) / 32.0, 0.0, 1.15), 1.4))
	if _wipe > 0.0 and inside > 0.5:
		var t := fposmod(_clock, _wipe)
		if t < _wiper_at or _wiper_at < 0.0:
			_loops.wiper.stream = Sound.stream("wiper_%d" % (randi() % maxi(Sound.count("wiper"), 1)))
			_loops.wiper.volume_db = -8.0
			_loops.wiper.play()
		_wiper_at = t
	else:
		_wiper_at = -1.0


var _heard := 1.0
