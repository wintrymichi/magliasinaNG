class_name Explosions
extends Node3D
## Explosions, one call for everybody: blow(). Here are fire, smoke, flash, sound, the mark on the ground and the cars of the traffic
## (TrafficBodies.blow); what stands on the ground breaks in Destruction.explode(), with its own dust and rubble.

const MANY := 20                       ## explosions seen at a time; the oldest gives way
const LIT := 3                         ## of them light up what is round them
const VOICES := 10
const MARKS := 36
const FIRES := 7
const BURNS_S := 24.0
const SOUND := 340.0                   ## m/s: a far one is heard later

## What goes on burning: a car.
class Fire:
	var on: Node3D
	var up := 0.0
	var left := 0.0
	var flame: GPUParticles3D
	var smoke: GPUParticles3D

var billows: Billows
var _shells: Array[ShellBlast] = []
var game: Game
var stats := {"blown": 0, "cars": 0, "worst_ms": 0.0}
var _bursts: Array[JetBlast] = []
var _next := 0
var _voices: Array[AudioStreamPlayer3D] = []
var _voice := 0
var _heard: Array[Array] = []          # [s until it is heard, place, size]
var _quiet := 0.0
var _marks: Array[Decal] = []
var _mark := 0
var _fires: Array[Fire] = []
var _last_at := Vector3.INF
var _last := 0.0


func _init(g: Game) -> void:
	game = g
	name = "Explosions"


func _ready() -> void:
	WorldOrigin.shifted.connect(_on_shifted)
	billows = Billows.new(game.car)
	add_child(billows)
	game.destruction.billows = billows
	Graphics.changed.connect(func(k: String) -> void:
		if k == "smoke":
			for s in _shells:
				s.queue_free()
			_shells.clear())
	for i in VOICES:
		var p := AudioStreamPlayer3D.new()
		p.bus = "Strada"
		p.unit_size = 70.0
		p.max_db = 3.0
		p.attenuation_filter_cutoff_hz = 7000.0
		add_child(p)
		_voices.append(p)


## The row is made when the first weapon is taken up, not for somebody who only drives.
func arm() -> void:
	if not _bursts.is_empty():
		return
	for i in MANY:
		var b := JetBlast.new(0.2)
		add_child(b)
		_bursts.append(b)
	for i in MARKS:
		var d := Decal.new()
		d.texture_albedo = _soot()
		d.upper_fade = 0.1
		d.lower_fade = 0.1
		d.normal_fade = 0.3
		d.distance_fade_enabled = true
		d.distance_fade_begin = 700.0
		d.distance_fade_length = 300.0
		d.visible = false
		add_child(d)
		_marks.append(d)
	for i in FIRES:
		var f := Fire.new()
		f.flame = JetBlast._cloud(16, 1.0, 7.0)
		f.smoke = JetBlast._cloud(34, 6.0, 0.0)
		for e: GPUParticles3D in [f.flame, f.smoke]:
			e.one_shot = false
			e.explosiveness = 0.0
			e.emitting = false
			add_child(e)
		_kind(f.flame, 2.6, 4.0, 0.9, Color(0.10, 0.09, 0.08, 0.9), 0.7)
		_kind(f.smoke, 9.0, 1.2, 0.5, Color(0.045, 0.042, 0.04, 0.75), 0.9)
		_fires.append(f)
	add_child(DrawAhead.new(DrawAhead.explosion.bind(self)))


static func _kind(e: GPUParticles3D, size: float, rise: float, drag: float, c: Color, spread: float) -> void:
	var m: ShaderMaterial = e.process_material
	m.set_shader_parameter("kind", Vector4(size, rise, drag, 1.0))
	m.set_shader_parameter("colour", c)
	m.set_shader_parameter("spread", spread)
	m.set_shader_parameter("push", Vector3(0, 2.0, 0))


static var _soot_picture: ImageTexture

static func _soot() -> ImageTexture:
	if _soot_picture:
		return _soot_picture
	var n := FastNoiseLite.new()
	n.seed = 5
	n.frequency = 0.035
	n.fractal_octaves = 4
	var im := Image.create(128, 128, true, Image.FORMAT_RGBA8)
	for y in 128:
		for x in 128:
			var q := Vector2(x - 63.5, y - 63.5) / 63.5
			var r := q.length() + 0.45 * n.get_noise_2d(x, y)
			var ray := 0.5 + 0.5 * n.get_noise_2dv(q.normalized() * 60.0 + Vector2(400, 0))
			im.set_pixel(x, y, Color(0.022, 0.02, 0.018, 0.93 * (1.0 - smoothstep(0.25, 0.62 + 0.3 * ray, r)) * (1.0 - smoothstep(0.85, 1.0, q.length()))))
	im.generate_mipmaps()
	_soot_picture = ImageTexture.create_from_image(im)
	return _soot_picture


func _on_shifted(d: Vector3) -> void:
	# the bursts move by themselves
	for m in _marks:
		m.position += d
	for f in _fires:
		f.flame.position += d
		f.smoke.position += d
	for p in _voices:
		p.position += d
	for h in _heard:
		h[1] += d
	_last_at += d


## An explosion at `at` (scene). radius (m): how far it reaches; force: 1 is one round of the jet's cannon; normal: of the surface it
## went off at, ZERO in the air; fuel: a car that goes up, `by`: which.
func blow(at: Vector3, radius := 4.5, force := 1.0, normal := Vector3.ZERO, fuel := false, by: TrafficBodies.Wreck = null) -> void:
	arm()
	var t0 := Time.get_ticks_usec()
	stats.blown += 1
	# two rounds at nearly the same place and moment are seen as one
	if fuel or _last <= 0.0 or _last_at.distance_squared_to(at) > 9.0:
		_last = 0.06
		_last_at = at
		_seen(at, radius, normal, fuel)
	if fuel or _quiet <= 0.0:
		_quiet = 0.07
		_heard.append([at.distance_to(game.camera.global_position) / SOUND, at, fuel])
	game.traffic.bodies.blow(at, radius, force, by)
	if Driving.get_option("breaking") == 1 and game.destruction.has_method("explode"):
		game.destruction.call("explode", at, radius, force, normal)
	stats.worst_ms = maxf(stats.worst_ms, (Time.get_ticks_usec() - t0) / 1000.0)


## A tank shell that hits at `at` (scene), flying along `way`, with `joules` (about 8e6). normal: of the surface, ZERO when not known.
func shell(at: Vector3, way: Vector3, joules: float, normal := Vector3.ZERO) -> void:
	arm_shells()
	var t0 := Time.get_ticks_usec()
	stats.blown += 1
	var k := clampf(pow(joules / 8.0e6, 1.0 / 3.0), 0.3, 2.5)
	way = way.normalized()
	var out := normal if normal != Vector3.ZERO else -way
	if out.dot(way) > 0.0:
		out = -out
	var b := _shells[0]
	for s in _shells:
		if s._age > b._age:
			b = s
	b.start(at + out * 0.5, out, 4.6 * k, _shells.filter(func(s: ShellBlast) -> bool: return s._light.visible).size() < 2)
	var ground := out.y > 0.7
	# dust of the wall first, then the dark smoke, which rises and drifts away
	billows.cloud(at + out * 0.8, 5.5 * k, Color(0.60, 0.55, 0.48, 0.72), 5.0 * k, 0.06, 0.8, out * 7.0, 16.0 * k if ground else 9.0 * k)
	billows.cloud(at + out * 1.0 + Vector3(0, 0.6, 0), 7.0 * k, Color(0.15, 0.14, 0.13, 0.85), 2.6 * k, 0.22, 1.0, out * 3.0 + Vector3(0, 2.5, 0))
	if ground:
		_soot_at(at, 6.0 * k)
	_heard.append([at.distance_to(game.camera.global_position) / SOUND, at, true])
	game.traffic.bodies.blow(at, 8.0 * k, 2.0, null)
	if Driving.get_option("breaking") == 1:
		game.destruction.explode(at, 6.0 * k, 0.8, normal)
		if not ground:                       # it goes off inside: the far wall of the room gets its part
			var d := WorldOrigin.tile_at(at)
			var p := at + way * 3.0 - WorldOrigin.to_scene(d)
			get_tree().create_timer(0.06).timeout.connect(func() -> void:
				game.destruction.explode(p + WorldOrigin.to_scene(d), 4.5 * k, 0.6))
	stats.worst_ms = maxf(stats.worst_ms, (Time.get_ticks_usec() - t0) / 1000.0)


## Made when a gun like that is taken up, so that the first shot costs nothing. It may be called again and again.
func arm_shells() -> void:
	arm()
	billows.arm()
	if _shells.is_empty():
		for i in 3:
			var s := ShellBlast.new()
			add_child(s)
			_shells.append(s)
		if not has_node("ShellAhead"):
			var a := DrawAhead.new(func() -> Array: return DrawAhead.shell(self) if _shells else [])
			a.name = "ShellAhead"
			add_child(a)


func _seen(at: Vector3, radius: float, normal: Vector3, fuel: bool) -> void:
	var b := _bursts[_next]
	_next = (_next + 1) % MANY
	var lit := _bursts.filter(func(q: JetBlast) -> bool: return q._light.visible).size()
	b.start(at + normal * 0.6, normal * 5.0, radius * (1.9 if fuel else 1.6), 1.0 if fuel else 0.25, lit < LIT)
	if normal.y > 0.7:
		_soot_at(at, radius * 1.5)


func _soot_at(at: Vector3, wide: float) -> void:
	var near := _marks.filter(func(m: Decal) -> bool: return m.visible and m.position.distance_squared_to(at) < 1.5)
	if near:
		return
	var d := _marks[_mark]
	_mark = (_mark + 1) % MARKS
	d.size = Vector3(wide, 1.6, wide)
	d.global_transform = Transform3D(Basis(Vector3.UP, randf() * TAU), at)
	d.visible = true


## Something burns from now on, `up` m over its own origin.
func burn(on: Node3D, up: float) -> void:
	arm()
	var f: Fire = _fires[0]
	for q in _fires:
		if q.left < f.left:
			f = q
	f.on = on
	f.up = up
	f.left = BURNS_S * randf_range(0.8, 1.2)
	for e: GPUParticles3D in [f.flame, f.smoke]:
		e.global_position = on.global_position
		_from_to(e, Vector3(0, up, 0), Vector3(0, up, 0))
		e.restart()
		e.emitting = true
		e.amount_ratio = 1.0


static func _from_to(e: GPUParticles3D, a: Vector3, b: Vector3) -> void:
	var m: ShaderMaterial = e.process_material
	m.set_shader_parameter("from", a)
	m.set_shader_parameter("to", b)


func _process(dt: float) -> void:
	_last -= dt
	_quiet -= dt
	for i in range(_heard.size() - 1, -1, -1):
		_heard[i][0] -= dt
		if _heard[i][0] <= 0.0:
			_say(_heard[i])
			_heard.remove_at(i)
	for f in _fires:
		if f.left <= 0.0:
			continue
		f.left -= dt
		if f.left <= 0.0 or not is_instance_valid(f.on):
			f.left = 0.0
			f.flame.emitting = false
			f.smoke.emitting = false
			continue
		var at := f.on.global_transform * Vector3(0, f.up, 0) - f.flame.global_position
		for e: GPUParticles3D in [f.flame, f.smoke]:
			_from_to(e, e.process_material.get_shader_parameter("to"), at)
			e.amount_ratio = clampf(f.left / (BURNS_S * 0.5), 0.15, 1.0)


func _say(h: Array) -> void:
	if game.menu.visible:
		return
	var p := _voices[_voice]
	_voice = (_voice + 1) % VOICES
	var what := "blast_car" if h[2] else "blast_round"
	p.stream = Sound.stream("%s_%d" % [what, randi() % maxi(Sound.count(what), 1)])
	p.global_position = h[1]
	p.volume_db = 4.0 if h[2] else -3.0
	p.pitch_scale = randf_range(0.88, 1.12)
	p.play()


## All gone: the player jumps elsewhere.
func clear() -> void:
	_heard.clear()
	for m in _marks:
		m.visible = false
	for f in _fires:
		f.left = 0.0
		f.flame.emitting = false
		f.smoke.emitting = false
