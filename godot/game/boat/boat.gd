class_name Boat
extends Ride
## A motor boat that the player drives on the lakes: hands, view, start at a mooring, sounds. How it swims is BoatPhysics, the waves
## are LakeWaves. One of these for each file boat_*.gd of the garage.

const VIEWS := ["Inseguimento", "Prua", "Timone"]
const CAPSIZED_S := 4.0
const WADE := 1.5                        ## m, as deep as one can stand beside the boat

var kind: BoatKind
var physics: BoatPhysics
var lake: Lake
var body: BoatBody
var waves: LakeWaves
var spray: BoatSpray
var hud: BoatHud
var level := NAN                       ## of the lake here
var _look_in := 0.0
static var _home := {}                 # where the last car stood, on land; for all boats
var _over := 0.0
var _dry := 0.0
var _safe := {}
var _safe_in := 0.0
var _rush: AudioStreamPlayer3D
var _slap: AudioStreamPlayer3D
var _slap_in := 0.0
var _smooth := Vector3.INF             # the boat's place without its bobbing, for the camera
var _scene: PackedScene


func _init(g: Game, id: String) -> void:
	super(g)
	kind = BoatKind.named(id)
	spec = Boat.make_spec(id)
	lake = Lake.new(g.world)
	physics = BoatPhysics.new(kind, lake)
	name = "Boat_" + id
	WorldOrigin.shifted.connect(_shifted)


static func make_spec(id: String) -> CarSpec:
	var k := BoatKind.named(id)
	var p := BoatPhysics.new(k, null)
	var s := CarSpec.new()
	s.name = k.title
	s.kind = "boat"
	s.about = k.about
	s.sub = k.engine_line
	s.facts = "%d km/h, %d kg" % [roundi(k.top * 3.6 * 0.77 / 5.0) * 5, roundi(p.mass / 10.0) * 10]
	s.sim = k.sim
	s.idle = k.idle
	s.limit = k.limit
	s.paint = k.paint
	s.mass = p.mass
	s.com = p.com
	s.inertia = p.inertia
	var long: float = float(p.line.z[0]) - float(p.line.z[p.line.z.size() - 1])
	s.hull = [Vector3(p._at("sheer_x", 0.0) * 2.0, 1.0, long), Vector3(0, 0.3, 0)]
	s.chase = Vector2(long * 0.75 + 5.6, 1.2)
	s.circle = Vector2(long * 1.05 + 1.2, 0.7)
	s.order = {"classica": 40, "offshore": 41, "pesca": 42}.get(id, 49)
	s.races = false
	return s


func _shifted(d: Vector3) -> void:
	lake.shift(d)
	if waves:
		waves.shift(d)
	if _smooth != Vector3.INF:
		_smooth += d


func _ready() -> void:
	visible = false


func fetch() -> void:
	if body:
		return
	var files := [BoatBody.file(kind.id), "res://boat/models/wood_deck.png", "res://boat/models/wood_hull.png", "res://boat/models/wood_teak.png"]
	for f: String in files:
		ResourceLoader.load_threaded_request(f)
	while files.any(func(f: String) -> bool: return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
		await get_tree().process_frame
	if body:
		return
	set_meta("files", files.map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f)))
	_scene = get_meta("files")[0]
	body = BoatBody.new(kind.id, _scene)
	add_child(body)
	waves = LakeWaves.new()
	waves.set_hull(physics.line)
	add_child(waves)
	spray = BoatSpray.new()
	add_child(spray)
	hud = BoatHud.new(self)
	hud.visible = false
	add_child(hud)
	_rush = _player("stream", true)
	_slap = _player("hit_thump_0", false)


func _player(file: String, loop: bool) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.stream = Sound.stream(file, loop)
	p.bus = "Strada"
	p.unit_size = 9.0
	p.max_db = 3.0
	p.attenuation_filter_cutoff_hz = 20500.0
	body.add_child(p)
	return p


func board() -> void:
	if on:
		return
	super()
	if game._safe and not _in_lake(game._safe):       # who came on foot through the water, or from another boat, has an older one
		_home = game._safe.duplicate()
		_home.name = Settings.last_place if Settings.last_place else "magliaso_paese"
	game.car.fly(physics, spec, physics.boxes())
	# the same simulated engines as the cars', at the boat's place
	game.car.engine = CarEngine.new(spec)
	game.car_sound.away = false
	visible = true
	body.visible = true
	body.repaint(paint if paint != Color.WHITE else kind.paint)
	body.set_lamps(game.night_lights.on)
	physics.reset()
	_safe = {}


func _in_lake(place: Dictionary) -> bool:
	if place.has("lake"):
		return true
	var p := WorldOrigin.to_scene(place.tile, place.p)
	lake.look(p)
	return lake.depth_at(p) > 0.3


func leave() -> Dictionary:
	if not on:
		return {}
	super()
	visible = false
	waves.hide_all()
	spray.stop()
	hud.visible = false
	_rush.stop()
	game.car_sound.transform = Transform3D.IDENTITY
	game.camera.eyes = game.body.eyes()
	if _home.is_empty():
		_home = game._find_spawn("magliaso_paese")
	game._safe = _home.duplicate()          # the next boat or the jet must not take the lake for the car's place
	return _home


## The nearest mooring to where the player is, on a lake whose zone is there.
func home() -> Dictionary:
	var here: Dictionary = game._safe if game._safe else game._find_spawn("magliaso_paese")
	return Boat.mooring_near(here.tile, here.p, game.world.index.tiles)


func place_for(place: Dictionary) -> Dictionary:
	return place if place.has("lake") else Boat.mooring_near(place.tile, place.p, game.world.index.tiles)


## `tiles`: those that are installed.
static func mooring_near(tile: Vector2i, p: Vector3, tiles: Dictionary) -> Dictionary:
	var best := INF
	var out := {}
	for m: Array in Moorings.ALL:
		if not tiles.has(m[1]):
			continue
		var d := Vector3((m[1].x - tile.x) * 384.0 + m[2].x - p.x, (m[2].y - p.y) * 2.0, -(m[1].y - tile.y) * 384.0 + m[2].z - p.z).length()
		if d < best:
			best = d
			out = {"name": "sul lago, " + str(m[0]).replace("_", " ") if m[0] else "sul lago", "tile": m[1], "p": m[2], "yaw": m[3], "lake": true}
	return out


func put(at: Vector3, place: Dictionary) -> Array:
	lake.look(at)
	level = lake.level_at(at)
	if is_nan(level):                       # its rectangle is not there yet: the mooring knows the height
		level = float(place.p.y)
	at.y = level
	game.car.place(at, place.yaw)
	physics.reset()
	_over = 0.0
	_dry = 0.0
	_look_in = 0.0
	_smooth = Vector3.INF
	waves.wake.clear()
	spray.stop()
	_safe = {"name": place.get("name", ""), "tile": WorldOrigin.tile_at(at), "p": WorldOrigin.local_at(at), "yaw": place.yaw, "lake": true}
	return []


func must_wait() -> bool:
	return not game.world.ready_at(game.car.global_position) or is_nan(lake.level_at(game.car.global_position)) and _look_in <= 0.0 and _dry < 0.5


## Beside land or a jetty, and nearly still.
func may_leave() -> bool:
	if game.car.linear_velocity.length() > 2.0:
		return false
	var door := game.car.global_transform * Vector3(-spec.hull[0].x / 2.0 - 0.55, 0.1, 0.1)
	if lake.depth_at(door) < WADE:
		return true
	game.hud.message.call_deferred("Per scendere accosta alla riva con il lato sinistro.")
	return false


## Every physics step, before the body's own.
func tick(dt: float) -> void:
	Lake.clock = fposmod(Lake.clock + dt, 384.0)
	var p := game.car.global_position
	_look_in -= dt
	if _look_in <= 0.0:
		_look_in = 0.5
		lake.look(p)
	var l := lake.level_at(p)
	if not is_nan(l):
		level = l
	var e := game.car.engine
	e.rpm = physics.revs * kind.limit
	e.throttle = absf(physics.lever)
	e.cut = physics.revs > 1.0
	e.gear = -1 if physics.lever < -0.05 else 1
	game.car.speed = physics.speed
	# on its back, or high on the land: back to good water
	_over = _over + dt if game.car.global_basis.y.y < 0.1 else 0.0
	_dry = _dry + dt if physics.wet < 0.01 and game.car.linear_velocity.length() < 0.6 else 0.0
	if _over > CAPSIZED_S or p.y < level - 12.0:
		game.hud.message("Barca rovesciata: si riparte.")
		_over = 0.0
		back()
		return
	_safe_in -= dt
	if _safe_in <= 0.0:
		_safe_in = 1.0
		if physics.wet > 0.05 and game.car.global_basis.y.y > 0.8 and lake.depth_at(p) > 1.2:
			_safe = {"name": "", "tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": game.car.global_rotation.y, "lake": true}
			_safe.p.y = level
	if not game.world.index.tiles.has(WorldOrigin.tile_at(p)):
		game.hud.message("Qui finisce la mappa installata.")
		_safe.yaw += PI
		back()


func back() -> void:
	game.jump_to(_safe if _safe else home())


func hands(_dt: float) -> void:
	physics.gas = Input.get_action_strength("boat_gas") - Input.get_action_strength("boat_back")
	var s := Input.get_action_strength("boat_right") - Input.get_action_strength("boat_left")
	physics.wheel = signf(s) * pow(absf(s), 1.3)
	game.car_sound.horn(Input.is_action_pressed("boat_horn"))


func takes(e: InputEvent) -> bool:
	if e.is_echo():
		return false
	if e.is_action_pressed("camera"):
		game.camera.next_mode()
		game.hud.message(VIEWS[game.camera.mode])
		return true
	for a: String in ["menu", "enter", "reset", "next_car", "look_back"]:
		if e.is_action(a):
			return false
	return true                             # the car's own keys do nothing here


## Every picture.
func show_at(t: Transform3D, dt: float) -> void:
	Lake.clock = game.daylight._clock
	var still := game.car.freeze or game.menu.visible
	var v := game.car.linear_velocity
	if still:                               # held in the menu it goes on swimming, only to look at
		t.origin.y += Lake.wave(t.origin.x, t.origin.z)
		v = Vector3.ZERO
	body.global_transform = t
	body.pose(physics, dt)
	game.car_sound.global_transform = t
	waves.update(lake, physics, t, v, level, dt)
	var playing := not game.menu.visible and not game._moving and not game.free.on
	if still:
		spray.stop()
	else:
		spray.update(physics, t, v, level, dt)
	_sounds(dt, playing)
	hud.visible = playing
	if not playing:
		_smooth = Vector3.INF
		return
	hud.update()
	var cam := game.camera
	cam.eyes = [Vector3(physics.line.bonnet), Vector3(physics.line.eye)]
	# the camera follows the boat's way, not every small wave
	if _smooth == Vector3.INF:
		_smooth = t.origin
	_smooth = Vector3(t.origin.x, lerpf(_smooth.y, t.origin.y, 1.0 - exp(-dt * 3.0)), t.origin.z)
	cam.follow(Transform3D(t.basis, _smooth) if cam.mode == 0 else t, v, dt, Input.is_action_pressed("look_back"), get_world_3d().direct_space_state, game.car.get_rid())
	if cam.mode == 0 and not is_nan(level):
		cam.global_position.y = maxf(cam.global_position.y, level + 0.7)


func _sounds(dt: float, playing: bool) -> void:
	_slap_in -= dt
	if not playing:
		_rush.stop()
		return
	var fast := clampf(absf(physics.speed) / 22.0, 0.0, 1.2) * minf(physics.wet * 5.0, 1.0)
	if fast > 0.02:
		_rush.volume_db = linear_to_db(0.85 * pow(fast, 0.8))
		_rush.pitch_scale = 0.75 + 0.55 * fast
		if not _rush.playing:
			_rush.play(randf() * 2.0)
	else:
		_rush.stop()
	if physics.slam > 2.2 and _slap_in <= 0.0:
		_slap_in = 0.22
		_slap.stream = Sound.stream("hit_thump_%d" % (randi() % 4))
		_slap.volume_db = linear_to_db(clampf((physics.slam - 1.6) * 0.20, 0.05, 1.0))
		_slap.pitch_scale = randf_range(0.65, 0.85)
		_slap.play()


func standing(c: Color) -> Node3D:
	var b := BoatBody.new(kind.id, _scene)
	b.repaint(c)
	return b


func blur_box() -> Dictionary:
	var s := spec.hull[0]
	return {"car": body.global_transform * Transform3D(Basis(), Vector3(0, 0.5, float(physics.line.z[0]) - s.z / 2.0)), "half": Vector3(s.x / 2.0, 1.2, s.z / 2.0 + 0.3)}
