class_name CarSound
extends Node3D
## All that is heard of the car. It hangs on the drawn car, so a move of the origin cannot be heard.

const TAIL := Vector3(0.45, 0.30, 2.0)
const BONNET := Vector3(0, 0.75, -1.4)
const ROLL := {"ASPHALT": "asphalt", "ASPHALT_OLD": "asphalt", "CONCRETE": "asphalt", "default": "asphalt", "METAL": "asphalt",
		"PLASTIC": "asphalt", "WOOD": "asphalt", "GLASS": "asphalt", "COBBLESTONE": "cobble", "GRAVEL": "gravel", "ROCK": "gravel"}
## What the car hits: the ground types of the walls and the "stuff" of NearSolids.
const STUFF := {"wood": "wood", "WOOD": "wood", "metal": "metal", "METAL": "metal", "plastic": "plastic", "PLASTIC": "plastic",
		"leaves": "leaves", "GRASS": "thump", "DIRT": "thump", "SOFT_COLLISION_GENERAL": "leaves", "GLASS": "glass"}
const SILENT := 0.0005

var car: Car
var ground_of := Callable()
var _engine: CarEngine = null
var _layers: Array[Dictionary] = []      # {rpm, exhaust_on, exhaust_off, bay_on, bay_off}
var _loops := {}                         # name -> player
var _shots: Array[AudioStreamPlayer3D] = []
var _next_shot := 0
var _rpm := 900.0
var _load := 0.0
var _gas := 0.0
var _start := 0.0                        # seconds since the starter began
var _started := false
var _pops := 0.0
var _loads := PackedFloat32Array([0, 0, 0, 0])
var _quiet := PackedFloat32Array([0, 0, 0, 0])
var _hit_wait := 0.0
var _scrape := 0.0
var _hand := false


func _init(c: Car) -> void:
	car = c


func _ready() -> void:
	for k in ["asphalt", "cobble", "gravel", "grass"]:
		_loop("roll_" + k, Vector3(0, 0.2, 0.2), "Strada")
	_loop("skid_asphalt", Vector3(0, 0.1, -1.3), "Strada", "skid_front")
	_loop("skid_asphalt", Vector3(0, 0.1, 1.3), "Strada", "skid_rear")
	_loop("skid_gravel", Vector3(0, 0.1, 0), "Strada")
	_loop("wind", Vector3(0, 1.2, -0.3), "Strada")
	_loop("scrape", Vector3(0, 0.5, 0), "Strada")
	_loop("turbo", BONNET, "Motore")
	_loop("whine", Vector3(0, 0.4, -0.9), "Motore")
	_loop("horn", BONNET, "Strada")
	for i in 12:
		_shots.append(_player(Vector3.ZERO, "Strada"))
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
	p.volume_db = linear_to_db(volume)
	p.pitch_scale = clampf(pitch, 0.05, 4.0)
	if not p.playing:
		p.play(randf() * 1.2)


## The loops of the engine the car has now.
func _fit() -> void:
	for l in _layers:
		for k: String in l:
			if l[k] is Node:
				l[k].queue_free()
	_layers.clear()
	_engine = car.engine
	_engine.shifted.connect(_on_shifted)
	for r: Dictionary in Sound.loops[car.spec.sound]:
		var l := {"rpm": r.rpm}
		for part: Array in [["exhaust", TAIL], ["bay", BONNET]]:
			for on in ["on", "off"]:
				var p := _player(part[1], "Motore")
				p.stream = Sound.stream("%s_%s_%s" % [r.file, part[0], on], true)
				l["%s_%s" % [part[0], on]] = p
		_layers.append(l)


## The engine is started when the player gets the car for the first time.
func start() -> void:
	if not _started:
		_started = true
		_start = 0.0
		shot("starter", BONNET, 0.5, 1.0, "Motore")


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


func _any(file: String) -> String:
	return "%s_%d" % [file, randi() % Sound.count(file)]


func _on_shifted(gear: int, down: bool) -> void:
	shot(_any("shift"), Vector3(0, 0.5, -0.4), 0.16, 0.9 if down else 1.0, "Motore")
	if not down and gear > 1 and _rpm > car.spec.limit * 0.7:
		_pops = maxf(_pops, 0.12)


func _process(dt: float) -> void:
	if car.engine != _engine:
		_fit()
	_start += dt
	_play_engine(dt)
	_play_tyres(dt)
	var v := car.linear_velocity.length()
	_voice(_loops.wind, 0.95 * pow(clampf(v / 55.0, 0.0, 1.3), 1.9), 0.65 + v / 75.0)


func _play_engine(dt: float) -> void:
	var e := _engine
	var s := car.spec
	_rpm = lerpf(_rpm, e.rpm, 1.0 - exp(-dt * 40.0))
	_load = lerpf(_load, e.load, 1.0 - exp(-dt * 30.0))
	var turn := clampf(_rpm / s.limit, 0.0, 1.1)
	var master := smoothstep(0.62, 0.9, _start) if _started else 0.0
	var on := smoothstep(-0.05, 0.55, _load)
	# how loud the two halves are: the exhaust grows with the revs and the load, the bonnet much less
	var ex := (0.20 + 0.62 * pow(turn, 1.1)) * lerpf(0.42, 1.0, on) * master
	var bay := (0.17 + 0.34 * turn) * lerpf(0.65, 1.0, on) * master
	var n := _layers.size()
	var i := 0
	while i < n - 2 and _rpm > _layers[i + 1].rpm:
		i += 1
	var t := clampf(log(_rpm / _layers[i].rpm) / log(_layers[i + 1].rpm / _layers[i].rpm), 0.0, 1.0)
	for k in n:
		var l := _layers[k]
		var g := cos(t * PI / 2) if k == i else (sin(t * PI / 2) if k == i + 1 else 0.0)
		var pitch: float = _rpm / l.rpm
		_voice(l.exhaust_on, g * ex * sqrt(on), pitch)
		_voice(l.exhaust_off, g * ex * sqrt(1.0 - on), pitch)
		_voice(l.bay_on, g * bay * sqrt(on), pitch)
		_voice(l.bay_off, g * bay * sqrt(1.0 - on), pitch)

	var gas := e.throttle
	if s.turbo > 0.0:
		var fast := e.boost * (0.4 + 0.6 * turn)
		_voice(_loops.turbo, 0.075 * s.turbo * 2.0 * pow(fast, 1.6) * master, 0.45 + 0.75 * fast)
		if _gas > 0.5 and gas < 0.25 and e.boost > 0.45:
			shot("blowoff_flutter" if s.turbo > 0.5 else "blowoff_soft", BONNET, 0.45 * e.boost * s.turbo * 1.6, 1.0, "Motore")
	else:
		_voice(_loops.turbo, 0.0)
	# fuel that burns in the pipe when the foot leaves the gas at high revs
	if _gas > 0.6 and gas < 0.2 and turn > 0.6:
		_pops = {"i5": 0.9, "i6": 0.45}.get(s.sound, 0.0)
	_gas = move_toward(gas, _gas, dt * 6.0) if gas < _gas else gas
	if _pops > 0.0:
		_pops -= dt
		if randf() < dt * 13.0:
			shot(_any("pop"), TAIL, randf_range(0.25, 0.7), 1.0, "Motore")
	var gears := absf(car.speed) * (2.3 if e.gear < 0 else 1.0)
	_voice(_loops.whine, clampf(gears / 40.0, 0.0, 1.0) * (0.10 if e.gear < 0 else 0.022 + 0.02 * absf(_load)), 0.12 + gears / 26.0)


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
	_voice(_loops.roll_asphalt, roll.asphalt * 0.62 * loud, 0.55 + v / 45.0)
	_voice(_loops.roll_cobble, roll.cobble * 0.9 * clampf(v / 14.0, 0.0, 1.2), 0.25 + v / 12.0)
	_voice(_loops.roll_gravel, roll.gravel * 0.95 * clampf(v / 14.0, 0.0, 1.2), 0.6 + v / 40.0)
	_voice(_loops.roll_grass, roll.grass * 0.75 * clampf(v / 16.0, 0.0, 1.2), 0.6 + v / 40.0)
	var pitch := 0.82 + clampf(slide / 45.0, 0.0, 0.35)
	_voice(_loops.skid_front, minf(skid[0], 1.0) * 0.55, pitch * 1.04)
	_voice(_loops.skid_rear, minf(skid[1], 1.0) * 0.55, pitch * 0.96)
	_voice(_loops.skid_gravel, minf(skid[2], 1.0) * 0.8, 0.7 + clampf(slide / 25.0, 0.0, 0.6))


## Blows are caught at the pace of the physics, between two pictures there may be several.
func _physics_process(dt: float) -> void:
	for i in 4:
		var w := car.wheels[i]
		var jump := (w.load - _loads[i]) / 3300.0
		_loads[i] = lerpf(_loads[i], w.load, minf(dt * 14.0, 1.0))
		_quiet[i] -= dt
		if jump > 1.0 and _quiet[i] <= 0.0 and absf(car.speed) + absf(car.linear_velocity.y) > 1.0:
			_quiet[i] = 0.14
			shot(_any("hit_thump"), w.hub - Vector3(0, 0.3, 0), clampf((jump - 0.7) * 0.32, 0.05, 0.9))
	_hit_wait -= dt
	var h := car.hit
	if h > 0.22 and (_hit_wait <= 0.0 or h > 3.0 and _hit_wait < 0.1):
		_hit_wait = 0.16
		var at := car.hit_at * global_basis
		var loud := clampf(pow(h / 7.0, 0.6), 0.0, 1.3)
		var stuff := _stuff()
		if stuff != "leaves":
			shot(_any("hit_metal"), at, loud * (0.45 if stuff == "thump" else 0.95), lerpf(1.25, 0.85, clampf(h / 9.0, 0.0, 1.0)))
		if stuff != "metal":
			shot(_any("hit_" + stuff), at, loud, lerpf(1.1, 0.9, clampf(h / 9.0, 0.0, 1.0)))
		if h > 5.0:
			shot(_any("hit_glass"), at, 0.5 * loud)
	_scrape = lerpf(_scrape, clampf(car.scrape / 9.0, 0.0, 1.0) if car.hit > 0.0 else 0.0, minf(dt * 14.0, 1.0))
	_voice(_loops.scrape, 0.5 * _scrape, 0.75 + 0.5 * _scrape)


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
