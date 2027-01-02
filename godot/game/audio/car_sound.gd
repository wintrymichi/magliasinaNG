class_name CarSound
extends Node3D
## All that is heard of the car. It hangs on the drawn car, so a move of the origin cannot be heard.

const LOUD := 0.8
const AHEAD := 2400                      ## frames of engine sound made ahead: 50 ms
const BONNET := Vector3(0, 0.75, -1.4)
const ROLL := {"ASPHALT": "asphalt", "ASPHALT_OLD": "asphalt", "CONCRETE": "asphalt", "default": "asphalt", "METAL": "asphalt",
		"PLASTIC": "asphalt", "WOOD": "asphalt", "GLASS": "asphalt", "COBBLESTONE": "cobble", "GRAVEL": "gravel", "ROCK": "gravel"}
## What the car hits: the ground types of the walls and the "stuff" of NearSolids.
const STUFF := {"wood": "wood", "WOOD": "wood", "metal": "metal", "METAL": "metal", "plastic": "plastic", "PLASTIC": "plastic",
		"leaves": "leaves", "GRASS": "thump", "DIRT": "thump", "SOFT_COLLISION_GENERAL": "leaves", "GLASS": "glass"}
const SILENT := 0.0005

var car: Car
var away := false                        ## the player flies: the car is not there
var ground_of := Callable()
var _engine: CarEngine = null
var _motor: AudioStreamPlayer            # plays what the simulated engine makes
var _thread := Thread.new()
var _stop := false
var _lock := Mutex.new()
var _want := []                          # engine to make: name, idle, limit
var _clicks := 0
var _cut := false
var _idles := true
var _dead := false                       # the engine has stalled
var _loops := {}                         # name -> player
var _shots: Array[AudioStreamPlayer3D] = []
var _next_shot := 0
var _pops: Array[AudioStreamPlayer3D] = []      # the exhaust's own players: a salvo must not cut off a blow
var _next_pop := 0
var _rpm := 900.0
var _gas := 0.0
var _start := 0.0                        # seconds since the starter began
var _started := false
var _loads := PackedFloat32Array([0, 0, 0, 0])
var _quiet := PackedFloat32Array([0, 0, 0, 0])
var blows: BlowSound                     ## crashes and what breaks
var _scrape := 0.0
var _rubs := "stone"                     # what the car lies against
var _hand := false


func _init(c: Car) -> void:
	car = c
	blows = BlowSound.new(c)


func _ready() -> void:
	for k in ["asphalt", "cobble", "gravel", "grass"]:
		_loop("roll_" + k, Vector3(0, 0.2, 0.2), "Strada")
	_loop("roll_cabin", Vector3(0, 0.4, 0), "Cabina")
	_loop("skid_asphalt", Vector3(0, 0.1, -1.3), "Strada", "skid_front")
	_loop("skid_asphalt", Vector3(0, 0.1, 1.3), "Strada", "skid_rear")
	_loop("skid_gravel", Vector3(0, 0.1, 0), "Strada")
	_loop("wind", Vector3(0, 1.2, -0.3), "Strada")
	_loop("scrape", Vector3(0, 0.5, 0), "Strada")
	_loop("scrape_stone" if Sound._files.has("scrape_stone") else "scrape", Vector3(0, 0.5, 0), "Strada", "scrape_stone")
	_loop("horn", BONNET, "Strada")
	add_child(blows)
	for i in 12:
		_shots.append(_player(Vector3.ZERO, "Strada"))
	for i in 6:
		_pops.append(_player(Vector3.ZERO, "Motore"))
	_fit()


func _player(at: Vector3, bus: String) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.position = at
	p.bus = bus
	p.unit_size = 7.0
	p.max_db = 6.0
	p.attenuation_filter_cutoff_hz = 20500.0
	p.panning_strength = 0.6
	add_child(p)
	return p


func _loop(file: String, at: Vector3, bus: String, key := "") -> AudioStreamPlayer3D:
	var p := _player(at, bus)
	p.stream = Sound.stream(file, true)
	p.volume_db = -80.0
	_loops[key if key else file] = p
	return p


## Loops that nobody hears do not play: they cost nothing.
static func _voice(p: AudioStreamPlayer3D, volume: float, pitch := 1.0) -> void:
	if volume < SILENT:
		if p.playing:
			p.stop()
		return
	Sound.loud(p, linear_to_db(volume))
	p.pitch_scale = clampf(pitch, 0.05, 4.0)
	if not p.playing:
		p.play(randf() * 1.2)


## The engine that the car has now. Making one takes a moment, so its thread does it.
func _fit() -> void:
	if _engine and _engine.shifted.is_connected(_on_shifted):
		_engine.shifted.disconnect(_on_shifted)
	_engine = car.engine
	_engine.shifted.connect(_on_shifted)
	_lock.lock()
	_want = [car.spec.sim, car.spec.idle, car.spec.limit]
	_lock.unlock()
	if _motor == null:
		_motor = AudioStreamPlayer.new()
		_motor.bus = "Motore"
		var g := AudioStreamGenerator.new()
		g.mix_rate = 48000.0
		g.buffer_length = 0.10
		_motor.stream = g
		add_child(_motor)
		_motor.play()
		if ClassDB.class_exists("EngineSim"):
			_thread.start(_run_engine.bind(_motor.get_stream_playback()))
		else:
			push_error("bin/engine_sim is not there for this system: no engine sound")


## The engine is simulated here (godot/engine_sim), in its own thread: a slow picture must not break the sound.
func _run_engine(to: AudioStreamGeneratorPlayback) -> void:
	var sim: RefCounted = ClassDB.instantiate("EngineSim")
	# without a sound card (tests) Godot mixes 4096 frames at once
	var spare := 0 if AudioServer.get_driver_name() == "Dummy" else maxi(to.get_frames_available() - AHEAD, 0)
	var asked := false
	var off := false
	var fade := 0.0
	var still := PackedVector2Array()
	while not _stop:
		_lock.lock()
		var want := _want
		_want = []
		var clicks := _clicks
		_clicks = 0
		var go := _started
		_lock.unlock()
		if want:
			if not sim.setup(want[0], want[1], want[2]):
				push_error("engine_sim has no engine " + str(want[0]))
			if asked:                      # another car while driving: its engine runs already
				sim.run()
		if go and not asked:
			asked = true
			sim.start()
		# as much as AHEAD waits to be heard, not more: the ear must not lag behind the foot
		var n := to.get_frames_available() - spare
		if n < 256:
			OS.delay_msec(2)
			continue
		if not asked:
			still.resize(n)
			to.push_buffer(still)
			continue
		sim.set_place(2 if Sound.inside_now > 0.5 else 0)
		if _dead:
			# it dies in half a second; its last turns are louder than its idle, so they are faded
			if not off:
				off = true
				fade = 0.5
			var last := still
			if fade > 0.0:
				sim.hold(0.0, 0.0, true, 0.12)
				last = sim.render(mini(n, 512))
				for i in last.size():
					last[i] *= fade
					fade = maxf(fade - 0.00002, 0.0)
			else:
				last.resize(n)
				last.fill(Vector2.ZERO)
			to.push_buffer(last)
			continue
		if off:
			off = false
			sim.start()
		if _start < 0.4 or sim.is_starting() or _idles:
			sim.free_idle(_gas)
		else:
			sim.hold(_rpm, _gas, _cut, 0.03)
		if clicks > 0:
			sim.click(9.0)
		to.push_buffer(sim.render(mini(n, 512)))


func _exit_tree() -> void:
	_stop = true
	if _thread.is_started():
		_thread.wait_to_finish()


## The engine is started when the player gets the car for the first time.
func start() -> void:
	if not _started:
		_start = 0.0
		_lock.lock()
		_started = true
		_lock.unlock()


func shot(file: String, at: Vector3, volume: float, pitch := 1.0, bus := "Strada") -> void:
	if volume < 0.01:
		return
	var p := _shots[_next_shot]
	_next_shot = (_next_shot + 1) % _shots.size()
	p.stream = Sound.stream(file)
	p.bus = bus
	p.position = at
	p.volume_db = linear_to_db(minf(volume, 1.6))
	p.pitch_scale = pitch * randf_range(0.95, 1.05)
	p.play()


## A bang of the exhaust at a tail pipe (car/exhaust.gd): cut out of recordings of a real one. Inside the car it is duller and softer.
func pop(at: Vector3, strength: float) -> void:
	var p := _pops[_next_pop]
	_next_pop = (_next_pop + 1) % _pops.size()
	p.stream = Sound.stream(_any("bang" if strength > 0.62 else "pop"))
	p.position = at
	p.volume_db = linear_to_db((0.22 + 0.68 * strength) * lerpf(1.0, 0.55, Sound.inside_now))
	p.pitch_scale = lerpf(1.18, 0.92, clampf(strength, 0.0, 1.0)) * randf_range(0.90, 1.10) * lerpf(1.0, 0.85, Sound.inside_now)
	p.play()


func _any(file: String) -> String:
	return "%s_%d" % [file, randi() % Sound.count(file)]


func _on_shifted(_gear: int, _down: bool) -> void:
	_lock.lock()
	_clicks += 1
	_lock.unlock()


func _process(dt: float) -> void:
	if away:
		_dead = true
		for k: String in _loops:
			_voice(_loops[k], 0.0)
		return
	if car.engine != _engine:
		_fit()
	_start += dt
	_play_engine(dt)
	_play_tyres(dt)
	var v := car.linear_velocity.length()
	_voice(_loops.wind, 0.45 * pow(clampf(v / 55.0, 0.0, 1.3), 1.9), 0.65 + v / 75.0)


## What the car's own engine does, for the thread. The simulation has a level control like a recorder's, so
## its volume stays as it is; only distance makes it quieter.
func _play_engine(_dt: float) -> void:
	var e := _engine
	_rpm = e.rpm
	_gas = e.throttle
	_cut = e.cut
	_dead = e.stalled
	if e.shifting > 0.0:                   # up: the spark is cut; down: a dab of gas
		_cut = e.load < 0.2
		_gas = 0.0 if _cut else 0.45
	_idles = _gas < 0.03 and e.rpm < car.spec.idle * 1.12 and absf(car.speed) < 0.6
	var cam := get_viewport().get_camera_3d()
	var far := cam.global_position.distance_to(global_position) if cam else 0.0
	Sound.loud(_motor, linear_to_db(LOUD * minf(1.0, 9.0 / maxf(far, 0.1))))


func _play_tyres(_dt: float) -> void:
	var v := absf(car.speed)
	var roll := {"asphalt": 0.0, "cobble": 0.0, "gravel": 0.0, "grass": 0.0}
	var skid := [0.0, 0.0, 0.0]          # front, rear, loose ground
	var slide := 0.0
	for i in 4:
		var w := car.wheels[i]
		if not w.contact:
			continue
		var kind: String = ROLL.get(w.ground, "grass")
		var press := clampf(w.load / 3300.0, 0.0, 1.8)
		roll[kind] += 0.25 * sqrt(press) * (1.25 if w.ground in ["ASPHALT_OLD", "ROCK"] else 1.0)
		var s := w.slide.length()
		var a := smoothstep(0.85, 2.0, w.slip) * smoothstep(0.6, 5.0, s) * press * 0.5
		slide = maxf(slide, s)
		if kind == "asphalt" or kind == "cobble":
			skid[0 if i < 2 else 1] += a
		else:
			skid[2] += a
	var loud := pow(clampf(v / 38.0, 0.0, 1.4), 1.15)
	_voice(_loops.roll_asphalt, roll.asphalt * 0.24 * loud, 0.55 + v / 45.0)
	# what the cabin hums with is only heard from inside
	_voice(_loops.roll_cabin, clampf(roll.asphalt + roll.cobble + roll.gravel + roll.grass, 0.0, 1.3) * 1.5 * loud * Sound.inside_now, 0.7 + v / 60.0)
	_voice(_loops.roll_cobble, roll.cobble * 0.9 * clampf(v / 14.0, 0.0, 1.2), 0.25 + v / 12.0)
	_voice(_loops.roll_gravel, roll.gravel * 0.95 * clampf(v / 14.0, 0.0, 1.2), 0.6 + v / 40.0)
	_voice(_loops.roll_grass, roll.grass * 0.75 * clampf(v / 16.0, 0.0, 1.2), 0.6 + v / 40.0)
	var pitch := 0.82 + clampf(slide / 45.0, 0.0, 0.35)
	_voice(_loops.skid_front, minf(skid[0], 1.0) * 0.55, pitch * 1.04)
	_voice(_loops.skid_rear, minf(skid[1], 1.0) * 0.55, pitch * 0.96)
	_voice(_loops.skid_gravel, minf(skid[2], 1.0) * 0.8, 0.7 + clampf(slide / 25.0, 0.0, 0.6))


## Blows are caught at the pace of the physics, between two pictures there may be several.
func _physics_process(dt: float) -> void:
	if away:
		return
	for i in 4:
		var w := car.wheels[i]
		var jump := (w.load - _loads[i]) / 3300.0
		_loads[i] = lerpf(_loads[i], w.load, minf(dt * 14.0, 1.0))
		_quiet[i] -= dt
		if jump > 1.0 and _quiet[i] <= 0.0 and absf(car.speed) + absf(car.linear_velocity.y) > 1.0:
			_quiet[i] = 0.14
			shot(_any("hit_thump"), w.hub - Vector3(0, 0.3, 0), clampf((jump - 0.7) * 0.32, 0.05, 0.9))
	var stuff := _stuff() if car.hit > 0.0 else _rubs
	blows.hit(car.hit_at * global_basis, car.hit, stuff)
	_rubs = stuff
	_scrape = lerpf(_scrape, clampf(car.scrape / 9.0, 0.0, 1.0) if car.hit > 0.0 else 0.0, minf(dt * 14.0, 1.0))
	var hard := stuff in ["metal", "stone", "glass"]
	_voice(_loops.scrape, (0.55 if stuff == "metal" else 0.25) * _scrape if hard else 0.0, 0.8 + 0.4 * _scrape)
	_voice(_loops.scrape_stone, 0.6 * _scrape if stuff == "stone" else 0.0, 0.8 + 0.4 * _scrape)


func _stuff() -> String:
	var b := car.hit_on
	if b == null or not is_instance_valid(b):
		return "stone"
	var k := str(b.get_meta("stuff")) if b.has_meta("stuff") else \
			str(ground_of.call(b, car.global_position + car.hit_at) if ground_of.is_valid() else "default")
	return STUFF.get(k, "stone")


func horn(on: bool) -> void:
	_voice(_loops.horn, 0.75 if on else 0.0)


func handbrake(on: bool) -> void:
	if on and not _hand:
		shot("ratchet", Vector3(0, 0.6, 0.1), 0.22)
	_hand = on
