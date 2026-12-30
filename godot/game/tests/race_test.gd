extends Node
## Drives a hill climb by itself, from the lights to the finish: every checkpoint, the clock, the times kept, the ghost.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/race_test.tscn -- --packages=<f> --race=101 --times=<empty folder>
##       [--speed=22] [--grip=5] [--runs=2]   a second run goes against the ghost of the first; [--recover=1] is put back once, [--pause=1] opens the menu once
##       [--from=14]   only the road from that checkpoint on
##       [--until=60]   stops after so many seconds of race     [--shots=<folder>] pictures (with xvfb-run)
## `--times` must be given: the player's own times are not for tests.

var g: Game
var bad := 0


func _say(ok: bool, what: String) -> void:
	bad += 0 if ok else 1
	printerr(("ok   " if ok else "FAIL ") + what)


func _ready() -> void:
	if Game.option("times") == "":
		printerr("give --times=<folder>")
		get_tree().quit(1)
		return
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var r := g.trial.race
	_say(not r.is_empty(), "race %s" % r.get("name", "?"))
	var first := 0.0
	for n in int(Game.option("runs", "1")):
		if n > 0:
			g.trial.restart()
			await g.ready_to_drive
		var run := await _drive(r, n)
		if run.is_empty():
			break
		if n == 0:
			first = run.t
			var kept := RaceBook.new()
			var tape := kept.ghost(r.id)
			_say(kept.best(r.id).size() == 1 and is_equal_approx(kept.best(r.id)[0].t, run.t), "the time is kept: %s" % RaceBook.clock(run.t, 3))
			_say(tape != null and absf(tape.places.size() / 10.0 - run.t) < 0.3, "the ghost has %d places" % (tape.places.size() if tape else 0))
		else:
			_say(RaceBook.new().best(r.id).size() == mini(n + 1, 5), "run %d is kept too: %+.2f s" % [n + 1, run.t - first])
	printerr("race passed" if bad == 0 else "%d FAILED" % bad)
	get_tree().quit(1 if bad else 0)


func _drive(r: Dictionary, n: int) -> Dictionary:
	var t := g.trial
	var car := g.car
	var out := [{}]
	t.finished.connect(func(x: Dictionary) -> void: out[0] = x, CONNECT_ONE_SHOT)
	var p0 := car.global_position
	var steps := 0
	var ticks := 0
	while t.state != TimeTrial.RUN:
		await get_tree().physics_frame
		steps += 1
		if steps > 3000:
			_say(false, "the light never turned green")
			return {}
	_say(car.global_position.distance_to(p0) < 0.3, "waits %.1f s at the lights, moved %.2f m" % [steps / 120.0, car.global_position.distance_to(p0)])
	if Game.option("from") != "":
		t.next = int(Game.option("from")) + 1
		t.splits.resize(t.next)
		t.recover()
		await g.ready_to_drive
		await _until_quiet()
		ticks = 30
	var way := RaceDriver.new(t.line, float(Game.option("speed", "22")), float(Game.option("grip", "5")))
	var until := float(Game.option("until", "99999"))
	var stuck := 0.0
	var worst_off := 0.0
	var far := 0.0
	var pushed := false
	var paused := false
	var ghost_moved := 0.0
	var last := Vector3.INF
	var told := -999
	while t.state == TimeTrial.RUN and t.time < until:
		way.drive(car)
		await get_tree().physics_frame
		ticks += 1
		if t.ghost and last != Vector3.INF:
			ghost_moved = maxf(ghost_moved, t.ghost.global_position.distance_to(g.car.global_position))
		last = car.global_position
		if t.line.off > 5.0 and worst_off <= 5.0 or car.hit > 3.0 and ticks - told > 120:
			told = ticks
			printerr("     %s at %.0f m: %.1f m from the line, %d km/h, wanted %d, hit %.1f %s, slip %.2f, on %s" % [RaceBook.clock(t.total()), t.driven, t.line.off,
					car.speed * 3.6, way.wanted * 3.6, car.hit, car.hit_on, car.wheels[0].slip, car.wheels[0].ground])
		worst_off = maxf(worst_off, t.line.off)
		if Game.option("pause") != "" and not paused and t.next == 2:
			paused = true
			var was := [t.time, car.speed, car.global_position]
			g.menu.open()
			for i in 240:
				await get_tree().physics_frame
			g.menu.close()
			for i in 3:
				await get_tree().physics_frame
			_say(t.time - was[0] < 0.05 and absf(car.speed - was[1]) < 1.0 and car.global_position.distance_to(was[2]) < 2.0,
					"a pause of 2 s: clock +%.3f s, speed %.1f -> %.1f m/s, moved %.2f m" % [t.time - was[0], was[1], car.speed, car.global_position.distance_to(was[2])])
			ticks += 3
		if Game.option("recover") != "" and not pushed and t.next == 3:
			pushed = true
			var before := t.total()
			t.recover()
			await g.ready_to_drive
			_say(is_equal_approx(t.penalty, 5.0) and t.total() - before < 5.3, "put back at checkpoint 2 for 5 s, clock %.2f -> %.2f" % [before, t.total()])
			await _until_quiet()
			ticks += 30
		stuck = stuck + 1.0 / 120.0 if t.driven < far + 1.0 else 0.0
		far = maxf(far, t.driven) if stuck == 0.0 else far
		if stuck > 45.0:
			printerr("     steer %.2f gas %.2f brake %.2f hand %.2f gear %d rpm %.0f speed %.2f freeze %s at %s line %s" % [car.steer, car.gas, car.brake, car.handbrake, car.engine.gear, car.engine.rpm, car.speed, car.freeze, RaceLine.flat(car.global_position), t.line.points.slice(0, 4)])
			_say(false, "stuck at %.0f m of %.0f, %s, %.1f m from the road, gate %d, tile %s at %s, on %s" % [t.driven, t.line.length, RaceBook.clock(t.total()),
					t.line.off, t.next, WorldOrigin.tile_at(car.global_position), WorldOrigin.local_at(car.global_position), car.wheels[0].ground])
			return {}
		if ticks % 7200 == 0:
			printerr("     %s: %.0f m, gate %d of %d, %d km/h" % [RaceBook.clock(t.total(), 0), t.driven, t.next, r.gates.size(), car.speed * 3.6])
	if t.state != TimeTrial.DONE:
		_say(true, "stopped as asked at %.0f m, gate %d" % [t.driven, t.next])
		return {}
	var run: Dictionary = out[0]
	_say(run.splits.size() == r.gates.size(), "%s: finish after %s, %d of %d gates, at most %.1f m from the line, medal '%s', top %d km/h, %d times stuck" % [r.id,
			RaceBook.clock(run.t, 3), run.splits.size(), r.gates.size(), worst_off, RaceBook.medal(r, run.t), run.top, way.backs])
	_say(absf(ticks / 120.0 - (run.t - run.penalty)) < 0.1, "the clock and the steps agree: %.3f and %.3f s" % [run.t - run.penalty, ticks / 120.0])
	if n > 0:
		_say(t.ghost != null, "the ghost drove along, up to %.1f m away" % ghost_moved)
	for i in 600:
		await get_tree().physics_frame
	_say(absf(car.speed) < 0.5, "the car stops after the finish: %.1f km/h" % (car.speed * 3.6))
	return run


func _until_quiet() -> void:
	for i in 30:
		await get_tree().physics_frame
