class_name BlowSound
extends Node3D
## Crashes and things that break. A blow is several recordings at once, each with its own job (audio/make_blows.py cuts them):
##
##   the car     the body that gives way: a tap, a dent or a crash, by the change of speed; in the cabin its dull side
##   the weight  a low thump under hard blows
##   the other   what was hit: metal, wood, stone...
##   the break   when it gave way: a wall that comes down, a trunk that splinters, a rail that parts
##   the rest    what falls afterwards, a moment later: bricks, bits of metal, splinters of glass
##
## What belongs to the car travels with it. What breaks stays where it stood: one drives away from a wall that still comes down.
## Many things may break at once (an explosion), so there is a limit for each kind and for all together.

const MOST := 16                         ## sounds at once
const EACH := 3                          ## of one kind
const APART := 0.07                      ## s between two of one kind
const HEARD_M := 260.0
const BUS := &"Urti"
## what broke (Destruction.broke) -> [the break, its volume, what falls afterwards, its volume, s until then]
const BREAKS := {
	"wall": ["wall_break", 0.95, "rubble", 0.9, 0.55],
	"stone": ["wall_break", 0.85, "rubble", 1.0, 0.45],
	"inner": ["plaster_break", 0.9, "rubble", 0.45, 0.4],
	"wood": ["wood_break", 1.2, "", 0.0, 0.0],
	"metal": ["metal_break", 1.0, "metal_bits", 0.7, 0.5],
	"rail": ["rail_break", 1.2, "metal_bits", 0.8, 0.45],
	"leaves": ["hedge_break", 0.9, "", 0.0, 0.0],
	"plastic": ["plastic_break", 1.0, "", 0.0, 0.0],
	"glass": ["pane_break", 1.1, "glass_bits", 0.7, 0.5],
}

var car: Car
var stats := {"played": 0, "dropped": 0, "most": 0}
var _voices: Array[Dictionary] = []      # {player, kind, loud, since, on_car}
var _later: Array[Dictionary] = []       # what is still to come: {left, kind, at, loud, pitch, on_car, far}
var _rail := -100                       # physics frame of the last rail that was heard at once
var _last := {}                          # kind -> s since the last one
var _was := {}                           # kind -> number of the last file: never the same twice running
var _felt := 0.0                         # the last blows, fading: a car that lies against a rail is hit in every step
var _broke := 0.0                        # s in which the thing that was hit is heard breaking


func _init(c: Car) -> void:
	car = c


func _ready() -> void:
	for i in MOST:
		var p := AudioStreamPlayer3D.new()
		p.bus = BUS
		p.max_db = 6.0
		p.panning_strength = 0.7
		p.top_level = true
		p.attenuation_filter_db = -18.0
		add_child(p)
		_voices.append({"player": p, "kind": "", "loud": 0.0, "since": 0.0, "on_car": false, "at": Vector3.ZERO})
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	for q in _voices:
		if not q.on_car:
			q.player.position += delta
	for q in _later:
		if not q.on_car:
			q.at += delta


func _process(dt: float) -> void:
	for k: String in _last:
		_last[k] += dt
	for q in _voices:
		q.since += dt
		if q.on_car and q.player.playing:
			q.player.position = global_transform * (q.at as Vector3)
	for i in range(_later.size() - 1, -1, -1):
		_later[i].left -= dt
		if _later[i].left <= 0.0:
			var q := _later[i]
			_later.remove_at(i)
			_start(q.kind, q.at, q.loud, q.pitch, q.on_car)


func _physics_process(dt: float) -> void:
	_felt *= exp(-dt * 1.5)
	_broke -= dt


# ---------------------------------------------------------------- what happens
## The car's blow of this step: `h` its change of speed (m/s), `at` the place on the car. Once a step at the most.
func hit(at: Vector3, h: float, stuff: String) -> void:
	# lying against something, each step is a blow: only what is harder than what was just felt is a new one
	if h < 0.22 or h < _felt * 0.9 + 0.05:
		return
	_felt = maxf(_felt, h)
	var loud := clampf(pow(h / 7.0, 0.55), 0.0, 1.25)
	var into := Sound.inside_now
	var soft: bool = stuff in ["leaves", "thump"]
	var size := "car_tap" if h < 1.3 else "car_dent" if h < 4.5 else "car_crash"
	# a tap is as loud as a tap: within its kind the volume follows the force
	var own := lerpf(0.25, 0.8, smoothstep(0.2, 1.3, h)) if h < 1.3 else lerpf(0.6, 1.0, smoothstep(1.3, 4.5, h)) if h < 4.5 \
			else lerpf(0.9, 1.3, smoothstep(4.5, 14.0, h))
	if soft:
		own *= 0.45
	play(size, at, own * (1.0 - 0.25 * into), lerpf(1.06, 0.94, clampf(h / 14.0, 0.0, 1.0)), 0.0, true)
	if into > 0.5:
		play("cabin_hit", at, own * 0.65, 1.0, 0.0, true)
	if h > 2.5:
		play("car_weight", at, clampf(h / 9.0, 0.35, 1.2), 1.0, 0.0, true)
	if _broke <= 0.0:                        # else the break is heard, in Destruction's own signal
		play("hit_" + stuff, at, loud * (0.75 if size == "car_crash" else 0.95), lerpf(1.08, 0.92, clampf(h / 9.0, 0.0, 1.0)), 0.0, true)
	if h > 4.5:
		play("car_bits", at, clampf((h - 3.0) / 9.0, 0.2, 0.95), 1.0, randf_range(0.28, 0.5), true)


## Destruction.broke: something gave way at `at` (scene). `lost`: m/s that it took from the car, 0 when the car did not do it.
func broke(what: String, at: Vector3, lost: float) -> void:
	var b: Array = BREAKS.get(what, BREAKS.metal)
	var loud := 1.0 if lost <= 0.0 else clampf(0.55 + lost * 0.12, 0.55, 1.15)
	if lost > 0.0 or what == "rail":
		_broke = 0.12
	# an explosion breaks everything in one step: heard one after the other it is a street that falls apart, at once it is one bang
	# a rail that a car tears off also comes with lost = 0: the first one is heard at once, those of the same moment after it
	var first := what == "rail" and Engine.get_physics_frames() - _rail > 8
	if first:
		_rail = Engine.get_physics_frames()
	var wait := randf_range(0.05, 0.9) if lost <= 0.0 and not first else 0.0
	play(b[0], at, b[1] * loud, 1.0, wait)
	if b[2]:
		play(b[2], at, b[3] * loud, 1.0, wait + b[4] * randf_range(0.8, 1.3))


## Something big has come down, such as a tree: what it is made of, where, how hard (0...1.2).
func fell(what: String, at: Vector3, loud: float) -> void:
	play("tree_fall" if what == "wood" else "hit_" + what, at, loud * 1.3)


## A pane (a shop's, a house's) of about `m2` square metres.
func pane(at: Vector3, m2: float) -> void:
	broke("glass", at, clampf(m2 * 1.5, 0.5, 5.0))


# ---------------------------------------------------------------- voices
## Plays one of the files `kind`_0, _1... `at`: a place in the scene, or on the car when `on_car`.
func play(kind: String, at: Vector3, loud: float, pitch := 1.0, wait := 0.0, on_car := false) -> void:
	if loud < 0.02 or Sound.count(kind) == 0:
		return
	if not on_car:
		# sound takes its time: 100 m are a third of a second
		var cam := get_viewport().get_camera_3d()
		if cam:
			var far := cam.global_position.distance_to(at)
			if far > HEARD_M:
				return
			wait += far / 343.0 if far > 25.0 else 0.0
	if wait > 0.0:
		if _later.size() < 32:
			_later.append({"left": wait, "kind": kind, "at": at, "loud": loud, "pitch": pitch, "on_car": on_car})
		return
	_start(kind, at, loud, pitch, on_car)


func _start(kind: String, at: Vector3, loud: float, pitch: float, on_car: bool) -> void:
	if _last.get(kind, 9.0) < APART:
		stats.dropped += 1
		return
	var same := 0
	var best := {}
	var least := INF
	for q in _voices:
		if not q.player.playing:
			if least > -1.0:
				best = q
				least = -1.0
			continue
		same += 1 if q.kind == kind else 0
		# how much of it is still heard: these sounds die away in a second or two
		var left: float = q.loud * exp(-q.since * 1.5)
		if left < least:
			least = left
			best = q
	if same >= EACH or least > loud:
		stats.dropped += 1
		return
	var n := Sound.count(kind)
	var i := randi() % n
	if n > 1 and i == _was.get(kind, -1):
		i = (i + 1 + randi() % (n - 1)) % n
	_was[kind] = i
	_last[kind] = 0.0
	best.kind = kind
	best.loud = loud
	best.since = 0.0
	best.on_car = on_car
	best.at = at
	var p: AudioStreamPlayer3D = best.player
	p.bus = &"Cabina" if kind == "cabin_hit" else BUS        # heard from inside: not muffled by the doors
	p.stream = Sound.stream("%s_%d" % [kind, i])
	p.position = global_transform * at if on_car else at
	p.unit_size = 7.0 if on_car else 11.0        # a house that comes down is heard farther than a door
	p.volume_db = linear_to_db(minf(loud, 1.6))
	p.pitch_scale = pitch * randf_range(0.94, 1.06)
	p.play()
	stats.played += 1
	var now := 0
	for q in _voices:
		now += 1 if q.player.playing else 0
	stats.most = maxi(stats.most, now)
