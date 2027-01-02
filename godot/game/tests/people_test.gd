extends Node
## The people on the street: they appear beside the roads, answer horn, close cars and who comes on foot; nobody is lost after a hit. About a minute.
##   godot --headless --fixed-fps 60 --path . res://tests/people_test.tscn -- --packages=<zones> --spawn=magliaso_paese --people=1
## With xvfb-run and --out=<folder>: pictures (--shots=walk,talk ...).

var g: Game
var bad := 0
var out := Game.option("out")
var _start := {}                       # where the car stood at first


func _ok(what: String, good: bool) -> void:
	print("%s %s" % ["ok  " if good else "FAIL", what])
	bad += int(not good)


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


func _until(what: Callable, steps: int) -> bool:
	for i in steps:
		if what.call():
			return true
		await get_tree().physics_frame
	return what.call()


func _shot(n: String) -> void:
	if out:
		for i in 2:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, n])


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var p := g.people
	_lines()
	_start = g._safe.duplicate()
	var t0 := Time.get_ticks_msec()
	while p.stats.tried == 0 and Time.get_ticks_msec() - t0 < 40000:      # files are read on threads
		await get_tree().process_frame
	_ok("people appear", await _until(func() -> bool: return p.all.size() >= p.amount() * 0.5, 3600))
	print("     %d of %d, %d tries, near " % [p.all.size(), p.amount(), p.stats.tried], p.region, ": ", ", ".join(p.all.map(func(o: People.One) -> String: return "%s %.0f m%s" % [o.person.who, o.at.distance_to(g.car.global_position), " with" if o.with_ else (" walks" if o.walks else "")])))
	_ok("none on a lane, none in the air", p.all.all(func(o: People.One) -> bool: return p._off_road(o.at) > 1.6 and absf(o.at.y - o.ground) < 0.3))
	await _until(func() -> bool: return p.all.any(func(o: People.One) -> bool: return o.walks), 3600)      # the first ones may all stand
	var was := {}            # where each was first seen, and the farthest it got from there: they turn back, go, and others come
	var far := {}
	for k in 100:
		for o in p.all:
			if not was.has(o): was[o] = o.at
			far[o] = maxf(far.get(o, 0.0), was[o].distance_to(o.at))
		await _steps(30)
	var walkers := far.keys().filter(func(o: People.One) -> bool: return o.walks)
	print("     walkers: ", ", ".join(walkers.map(func(o: People.One) -> String: return "%.1f m" % far[o])))
	var moved := walkers.filter(func(o: People.One) -> bool: return far[o] > 2.0)
	_ok("some walk (%d)" % moved.size(), moved.size() > 0)
	_ok("who walks stays beside the road", p.all.all(func(o: People.One) -> bool: return p._off_road(o.at) > 1.6))
	print("     %.2f ms a picture for %d" % [p.stats.frame_ms, p.all.size()])
	await _car(p)
	await _foot(p)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


func _lines() -> void:
	var p := g.people
	_ok("everybody has lines for everything", Person.NAMES.all(func(n: String) -> bool: return ["near", "horn", "stop", "pass", "greet", "talk", "bump", "hit"].all(
			func(k: String) -> bool: return p._by[n].get(k, []).any(func(l: Dictionary) -> bool: return not l.has("place")))))
	_ok("every figure of a scene exists", p._scenes.all(func(s: Dictionary) -> bool: return s.lines.all(func(l: Dictionary) -> bool: return l.who in s.who and l.who in Person.NAMES)))


## One alone, `m` metres in front of the car.
func _alone(who: String, by: Vector3) -> People.One:
	var p := g.people
	for o in p.all.duplicate():
		p._remove(o)
	p.on = false
	var at := g.car.global_transform * by
	var hit := p._ground(at)
	var o := p.add(who, {"at": hit.position if hit else at}, false)
	return o


func _car(p: People) -> void:
	# the horn
	var o := _alone("ermes", Vector3(1.9, 0.2, -6.0))
	p.on = true
	p._fresh = 0.0
	g.car.freeze = false
	await _steps(5)
	p.horn = true
	await _steps(3)
	p.horn = false
	_ok("the horn gets an answer: %s" % p.line.get("text", ""), p.speaking == o and p.line.when == "horn")
	_ok("with a subtitle, and the radio goes down", p.ui._box.visible and p._ducked)
	await _steps(20)
	await _shot("horn")
	_ok("the line ends", await _until(func() -> bool: return p.speaking != o, 900) and o.person.talking == false)
	# the car comes straight at him
	o = _alone("kevin", Vector3(0.3, 0.2, -16.0))
	p.on = true
	g.car.linear_velocity = -g.car.global_basis.z * 13.0
	var hit := false
	var least := 9.0
	for i in 110:
		await get_tree().physics_frame
		hit = hit or o.in_air
		least = minf(least, o.at.distance_to(g.car.global_position))
		if i == 62:
			await _shot("dodge")
	_ok("jumps out of the way (%.1f m)" % least, not hit and least > 0.9)
	_ok("and says what he thinks: %s" % p.line.get("text", ""), await _until(func() -> bool: return p.speaking == o and p.line.when == "near", 200))
	# too fast to get away
	g.jump_to(g._safe)
	await g.ready_to_drive
	await _steps(30)
	o = _alone("urs", Vector3(0.0, 0.2, -5.0))
	g.car.linear_velocity = -g.car.global_basis.z * 20.0
	_ok("run over, he flies", await _until(func() -> bool: return o.in_air, 60))
	await _steps(18)
	await _shot("hit")
	_ok("the car is not slowed down by it", g.car.linear_velocity.length() > 10.0)
	_ok("gets up again", await _until(func() -> bool: return not o.in_air and o.down < 0.0, 900) and absf(o.person.rotation.x) < 0.2)
	g.car.linear_velocity = Vector3.ZERO
	p._remove(o)


func _foot(p: People) -> void:
	g.jump_to(_start)
	await g.ready_to_drive
	await _steps(60)
	await g.step_out()
	await _steps(30)
	var me := g.car
	var by := Vector3(0.2, 0.2, -2.6)
	for a in 12:             # not into a pole or a wall: she would step aside
		var to := by.rotated(Vector3.UP, (a + 1) / 2 * (1 if a % 2 else -1) * TAU / 12.0)
		var hit := p._ground(me.global_transform * to)
		if hit and p._room(hit.position):
			by = to
			break
	var o := _alone("marisa", by)
	await _steps(40)
	await _shot("greet")
	_ok("there is somebody to talk to", p.nearest(me.global_position) == o)
	p._hush()
	_ok("she talks: ", p.talk() and p.speaking == o and p.line.when == "talk")
	print("     ", p.line.get("text", ""))
	await _steps(120)
	await _shot("talk")
	var first: String = p.line.id
	p.talk()
	_ok("the key again: another line", p.line.get("id", "") != first and p.speaking == o)
	p._hush()
	g.ride.legs.walk = (o.at - me.global_position).normalized() * 3.0
	await _steps(100)
	_ok("one cannot walk through her (%.2f m)" % o.at.distance_to(me.global_position), o.at.distance_to(me.global_position) > 0.4 or not o.in_air)
	g.ride.legs.walk = Vector3.ZERO
	# a stair: a box 0.3 m high
	p._remove(o)
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = Vector3(4, 0.6, 2)
	b.add_child(cs)
	g.add_child(b)
	var ahead := -me.global_basis.z
	for a in 16:             # where nothing stands in the way
		var to := ahead.rotated(Vector3.UP, a * TAU / 16.0)
		if [0.8, 1.4, 2.0, 2.6, 3.2].all(func(m: float) -> bool: return p._ahead(me.global_position + to * m, me.global_position.y) != Vector3.INF):
			ahead = to
			break
	b.global_position = me.global_position + ahead * 2.2
	b.rotation.y = atan2(ahead.x, ahead.z)
	var y0 := me.global_position.y
	g.ride.legs.walk = ahead * 1.6
	_ok("climbs a step", await _until(func() -> bool: return me.global_position.y > y0 + 0.24, 240))
	g.ride.legs.walk = Vector3.ZERO
	await _steps(20)
	g.ride.legs.jump = true
	var top := me.global_position.y
	_ok("jumps", await _until(func() -> bool: return me.global_position.y > top + 0.5, 60))
	_ok("and lands", await _until(func() -> bool: return g.ride.legs.grounded, 200))
