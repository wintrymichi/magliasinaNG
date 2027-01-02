extends "res://tests/destruction_test.gd"
## Explosions (Destruction.explode) at a house or a thing; with --out=<folder> also takes pictures (needs a window).
##   godot --headless --fixed-fps 60 --path godot/game res://tests/explosion_test.tscn -- --packages=<f> --spawn=magliaso_paese \
##       --what=house [--high=0.8] [--radius=5] [--force=1] [--shots=1] [--every=6] [--off=1] [--away=0] [--again=1]
## --what as in destruction_test. --high: m over the ground; --roof=1: on the roof over that place. --shots: as many, one every --every
## pictures, over --spread m of the wall. --off=1: with destruction.on false, as in the jet. --away: the car stands so many metres off.


func _run(s: Dictionary, what: String) -> void:
	var d := g.destruction
	var dir: Vector3 = s.dir
	var side := dir.cross(Vector3.UP)
	var ground: float = s.from.y
	var away := float(Game.option("away", "0"))
	g.car.place(s.from - dir * away + Vector3(0, 0.03, 0), atan2(-dir.x, -dir.z))
	g.car.freeze = away > 0.0
	if Game.option("off") != "":
		d.on = false
	var at := Vector3(s.at.x, ground + float(Game.option("high", "0.8")), s.at.z)
	var n := -dir
	d.watch(at)
	for i in 600:
		await get_tree().physics_frame
		d.watch(at)
		if i > 90 and d._tasks.is_empty() and d._next.is_empty() and d._to_see.is_empty() and TreeParts.idle():
			break
	if Game.option("roof") != "":
		at += dir * 2.5
		var top := _ray(at + Vector3(0, 40, 0), at)
		if top.is_empty():
			printerr("FAIL no roof")
			fails += 1
			return
		at = top.position
		n = top.normal
	elif what == "house":
		var wall := _ray(at - dir * 3.0, at + dir * 3.0)
		if wall:
			at = wall.position
			n = wall.normal
	print("at %s, normal %s, %.1f m over the ground, car %.0f m away, on %s" % [at, n, at.y - ground, g.car.global_position.distance_to(at), d.on])
	var eye: Vector3 = at - dir * float(Game.option("back", "9")) + side * float(Game.option("aside", "6"))
	eye.y = ground + float(Game.option("up", "3"))
	_look(eye, at)
	for i in 6:
		await get_tree().process_frame
	await _shot("0_before")
	var seen := {}
	var told := [0]
	d.broke.connect(func(w: String, p: Vector3, lost: float) -> void:
		seen[w] = seen.get(w, 0) + 1
		if lost != 0.0:
			seen["lost " + w] = [lost, p])          # no printing here: a line to a busy disk took 0.2 s of the step
	d.exploded.connect(func(_a: Vector3, _r: float, _f: float) -> void: told[0] += 1)
	var was := _through(at, n)
	var shots := int(Game.option("shots", "1"))
	var every := int(Game.option("every", "6"))
	var spread := float(Game.option("spread", "6"))
	d.stats.worst_ms = 0.0
	d.stats.parts = {}
	var car_was := g.car.global_position
	for i in shots * every + 150:
		if i % every == 0 and i / every < shots:
			d.explode(at + side * randf_range(-1, 1) * (spread / 2.0 if shots > 1 else 0.0) + Vector3(0, randf_range(0, 1) * (spread / 3.0 if shots > 1 else 0.0), 0),
					float(Game.option("radius", "5")), float(Game.option("force", "1")), n)
		d.watch(at)
		await get_tree().process_frame
		if out != "" and i in [4, 12, 30]:
			await _shot("1_%02d" % i)
	for i in 90:
		await get_tree().process_frame
	await _shot("9_after")
	_look(at + n * 4.5 + side * 1.5 + Vector3(0, 0.6, 0), at - n * 3.0)
	for i in 4:
		await get_tree().process_frame
	await _shot("9_near")
	var now := _through(at, n)
	print("broke %s, told %d; free behind the place %.1f -> %.1f m; holes %d, rooms %d, moving %d, lying %d, waiting %d/%d/%d; car moved %.1f m" % [seen, told[0], was, now,
			d.stats.get("blasts", 0), d._rooms.size(), d.rubble.live.size(), d.rubble.kept.size(), d._blasts.size(), d._later.size(), d._dirty.size(), car_was.distance_to(g.car.global_position)])
	print("worst physics step %.1f ms %s" % [d.stats.worst_ms, d.stats.get("worst")])
	var parts: Dictionary = d.stats.get("parts", {})
	for k: String in parts:
		if parts[k][2] > 1.0:
			print("   %-32s %4d times, %6.1f ms in all, longest %5.1f" % [k, parts[k][0], parts[k][1], parts[k][2]])
	if seen.is_empty() or told[0] != shots or what == "house" and Game.option("roof") == "" and now < was + 0.3:
		fails += 1
		printerr("FAIL it did not break")
	if Game.option("again") != "":
		await _again(s, eye, at)


## m from before the place to what stops a ray through it.
func _through(at: Vector3, n: Vector3) -> float:
	var q := _ray(at + n * 1.0, at - n * 20.0)
	return (at + n).distance_to(q.position) if q else 21.0
