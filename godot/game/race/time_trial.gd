class_name TimeTrial
extends Node3D
## One race against the clock, from the lights to the finish: checkpoints, splits, the ghost, the times kept.
## The clock counts physics steps, so a pause or a wait for the map costs nothing, and the crossing of a line is worked out
## between two steps. The rules are BeamNG's missions': it runs from the green light, R puts the car back at the last
## checkpoint and costs 5 seconds.

enum {OFF, LOADING, LIGHTS, RUN, DONE}

const PENALTY := 5.0
const LIGHTS_S := 3.0
const BESIDE := 3.0                       ## m beyond a checkpoint's width where passing still counts
const LOST_M := 45.0                      ## that far from the road, one is on another one
const NEAR_START := 14.0

var game: Game
var book := RaceBook.new()
var panel := RacePanel.new()
var state := OFF
var race := {}
var line: RaceLine
var time := 0.0                           ## without the penalties
var penalty := 0.0
var next := 0                             ## the gate to pass now
var driven := 0.0                         ## metres along the road
var splits := PackedFloat32Array()        ## at each gate passed, with the penalties
var top_speed := 0.0
var ghost: RaceGhost
var best := {}                            ## the best run before this one
var _tape: RaceGhost.Tape
var _lights := 0.0
var _before := Vector3.INF                # of the car, a step ago
var _gates: Array[RaceGate] = []          # those standing at the road, the next one first
var _lost := 0.0
var _run := 0                             # counts the starts
var _near := {}                           # the race whose start the player stands at
var _near_in := 0.0
var _sign: RaceGate                       # its arch, while driving about
var _beep := AudioStreamPlayer.new()

signal finished(run: Dictionary)


func _init(g: Game) -> void:
	game = g
	process_physics_priority = -5             # after the game has moved the origin, before the car's step


func _ready() -> void:
	_beep.bus = "Menu"
	add_child(_beep)
	add_child(panel)
	panel.retry.connect(restart)
	panel.leave.connect(stop)
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: _before += d)


func active() -> bool:
	return state != OFF


## The car waits: for the green light, or because the race is over.
func holds() -> bool:
	return state in [LOADING, LIGHTS, DONE]


## The clock as the player sees it.
func total() -> float:
	return time + penalty


func start(r: Dictionary) -> void:
	stop()
	_run += 1
	var mine := _run
	race = r
	line = RaceLine.new(r)
	state = LOADING
	_drop_sign()
	var runs := book.best(r.id)
	best = runs[0] if runs else {}
	var place: Dictionary = r.start.duplicate()
	place.name = r.name
	place.race = true
	game.jump_to(place, true)
	await game.ready_to_drive
	if mine != _run or state != LOADING:
		return
	time = 0.0
	penalty = 0.0
	next = 0
	driven = 0.0
	top_speed = 0.0
	splits.clear()
	line.reset()
	_before = Vector3.INF
	_tape = RaceGhost.Tape.new()
	_tape.tile = r.start.tile
	_tape.car = game.car.spec.name
	var old := book.ghost(r.id) if book.show_ghost else null
	if old:
		ghost = RaceGhost.new(old)
		add_child(ghost)
	_put_gates()
	_lights = LIGHTS_S + 0.8                  # a breath before the first one
	state = LIGHTS
	panel.begin(self)


func restart() -> void:
	if race:
		start(race)


## Back to driving about.
func stop() -> void:
	_run += 1
	state = OFF
	if ghost:
		ghost.queue_free()
		ghost = null
	for g in _gates:
		g.queue_free()
	_gates.clear()
	panel.end()


## Back to the last checkpoint, for 5 seconds.
func recover() -> void:
	if state != RUN:
		return
	penalty += PENALTY
	var g: Dictionary = race.start if next == 0 else race.gates[next - 1]
	var place := g.duplicate()
	place.name = race.name
	place.race = true
	_before = Vector3.INF
	line.reset(maxf(g.get("s", 0.0), 0.0))
	panel.flash("Di nuovo in strada: +%d s" % PENALTY, UiTheme.ORANGE)
	game.jump_to(place)


func _put_gates() -> void:
	for i in mini(3, race.gates.size()):
		_add_gate(i)
	_light_gates()


func _add_gate(i: int) -> void:
	var last: int = race.gates.size() - 1
	var kind := RaceGate.START if i == 0 else (RaceGate.FINISH if i == last else RaceGate.CHECK)
	var g := RaceGate.new(race.gates[i], kind, "PARTENZA" if i == 0 else ("ARRIVO" if i == last else str(i)))
	add_child(g)
	g.stand()
	_gates.append(g)


func _light_gates() -> void:
	for g in _gates:
		g.light(g.gate == race.gates[mini(next, race.gates.size() - 1)])


func _physics_process(dt: float) -> void:
	if game.menu.visible or game.is_moving() or game.free.on:
		return
	match state:
		OFF:
			_look_for_start(dt)
		LIGHTS:
			var n := ceili(_lights)
			_lights -= dt
			if ceili(_lights) != n and n <= int(LIGHTS_S) + 1:
				_tone(880.0 if _lights <= 0.0 else 440.0, 0.55 if _lights <= 0.0 else 0.16)
			panel.lights(_lights)
			if _lights <= 0.0:
				state = RUN
				_before = game.car.global_position
		RUN:
			if not game.car.freeze:
				_step(dt)


## `time` is the moment of the car's place at the start of this step.
func _step(dt: float) -> void:
	var car := game.car
	var p := car.global_position
	if total() * RaceGhost.Tape.HZ >= _tape.places.size() - 0.001:
		driven = line.follow(RaceLine.flat(p))
		# after a penalty the ghost stands still for those seconds
		while total() * RaceGhost.Tape.HZ >= _tape.places.size() - 0.001:
			_tape.add(p - WorldOrigin.to_scene(_tape.tile), car.global_basis.get_rotation_quaternion(), driven)
	top_speed = maxf(top_speed, absf(car.speed))
	if _before != Vector3.INF:
		var f := crossed(race.gates[next], _before, p)
		if f >= 0.0:
			_pass(time - dt + f * dt)
			if state == DONE:
				return
		elif next + 1 < race.gates.size() and next > 0 and crossed(race.gates[next + 1], _before, p) >= 0.0:
			panel.flash("Punto di controllo saltato: %s per tornare" % _key("reset"), UiTheme.ORANGE)
	_before = p
	_lost = _lost + dt if line.off > LOST_M else 0.0
	if _lost > 2.0:
		_lost = -4.0
		panel.flash("Questa non è la strada della gara: %s per tornare" % _key("reset"), UiTheme.ORANGE)
	time += dt


## Between two places of the car: the part of the way (0-1) at which it passed the gate the right way, or -1.
static func crossed(g: Dictionary, a: Vector3, b: Vector3) -> float:
	var o := WorldOrigin.to_scene(g.tile, g.p)
	var way := Vector3(-sin(g.yaw), 0, -cos(g.yaw))
	var da := (a - o).dot(way)
	var db := (b - o).dot(way)
	if da >= 0.0 or db < 0.0:
		return -1.0
	var f := da / (da - db)
	var at := a.lerp(b, f) - o
	return f if absf(at.y) < 7.0 and Vector2(at.x, at.z).length() <= g.r + BESIDE else -1.0


func _pass(at: float) -> void:
	splits.append(at + penalty)
	next += 1
	var last: bool = next == race.gates.size()
	if last:
		time = at
		_finish()
		return
	if next > 1:                              # the start line itself is no split
		_tone(660.0, 0.09)
		panel.split(next - 1, race.gates.size() - 2, splits[-1], _gap(next - 1))
	while _gates.size() > 1 and _gates[0].gate != race.gates[next - 1]:
		_gates.pop_front().queue_free()
	if next + 1 < race.gates.size() and _gates[-1].gate != race.gates[next + 1]:
		_add_gate(next + 1)
	_light_gates()


## Against the best run at gate `i`, NAN without one.
func _gap(i: int) -> float:
	var s: Array = best.get("splits", [])
	return splits[i] - s[i] if i < s.size() else NAN


## Against the best run where the car is now, NAN without one.
func gap_now() -> float:
	return total() - ghost.tape.time_at(driven) if ghost and driven > 20.0 else NAN


func _finish() -> void:
	state = DONE
	var t := total()
	# whole thousandths: what is kept is what was shown
	t = roundf(t * 1000.0) / 1000.0
	_tape.add(game.car.global_position - WorldOrigin.to_scene(_tape.tile), game.car.global_basis.get_rotation_quaternion(), line.length)
	_tape.time = t
	var run := {"t": t, "splits": Array(splits).map(func(v: float) -> float: return snappedf(v, 0.001)), "car": game.car.spec.name,
			"penalty": penalty, "top": roundi(top_speed * 3.6), "day": Time.get_date_string_from_system()}
	var rank := book.add(race.id, run)
	if rank == 0:
		book.save_ghost(race.id, _tape)
	_tone(990.0, 0.5)
	if ghost:
		ghost.visible = false
	panel.result(self, run, rank)
	finished.emit(run)


func _process(dt: float) -> void:
	if state == OFF:
		return
	if ghost and state in [LIGHTS, RUN]:
		# the player's car is drawn between the last two steps, and so is the ghost
		var t := time - (1.0 - Engine.get_physics_interpolation_fraction()) / Engine.physics_ticks_per_second
		ghost.show_at(maxf(t + penalty, 0.0) if state == RUN else 0.0, game.body.global_position)
	panel.update(self, dt)


# ---------------------------------------------------------------- driving about: the starts one comes by
func _look_for_start(dt: float) -> void:
	if game.ride or not game.car.spec.races:
		_drop_sign()
		return
	_near_in -= dt
	if _near_in > 0.0:
		return
	_near_in = 0.5
	var here := game.car.global_position
	var found := {}
	var dist := 350.0
	for r: Dictionary in book.races:
		if absi(r.start.tile.x - WorldOrigin.tile.x) > 3 or absi(r.start.tile.y - WorldOrigin.tile.y) > 3:
			continue
		var d := here.distance_to(WorldOrigin.to_scene(r.start.tile, r.start.p))
		if d < dist and book.playable(r, game.world.index):
			dist = d
			found = r
	if found.is_empty():
		_drop_sign()
		return
	if _near != found:
		_drop_sign()
		_near = found
		_sign = RaceGate.new(found.gates[0], RaceGate.START, "PARTENZA")
		add_child(_sign)
		_sign.stand()
	if dist < NEAR_START and absf(game.car.speed) < 8.0:
		game.hud.message("%s: %s per partire" % [found.name, _key("race")])


func _drop_sign() -> void:
	_near = {}
	if _sign:
		_sign.queue_free()
		_sign = null


## The key of the race: starts the one the player stands at, or this one again.
func ask() -> void:
	if state != OFF:
		restart()
	elif _near and game.car.global_position.distance_to(WorldOrigin.to_scene(_near.start.tile, _near.start.p)) < NEAR_START * 2.0:
		start(_near)


static func _key(action: String) -> String:
	var c := Controls.codes(action)
	return GameMenu.key_name(c[0]) if c else Controls.ACTIONS[action][0]


## The beep of a start light.
func _tone(hz: float, seconds: float) -> void:
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = 22050
	var n := int(seconds * w.mix_rate)
	var data := PackedByteArray()
	data.resize(n * 2)
	for i in n:
		var soft := minf(1.0, minf(i, n - i) / 200.0)
		data.encode_s16(i * 2, int(sin(TAU * hz * i / w.mix_rate) * 9000.0 * soft))
	w.data = data
	_beep.stream = w
	_beep.play()
