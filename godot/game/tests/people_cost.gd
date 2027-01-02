extends Node
## What the people cost on the processor, without a graphics card. Every two seconds somebody is taken away, so that others must come, as on a drive.
##   godot --headless --fixed-fps 60 --path . res://tests/people_cost.tscn -- --packages=<f> --spawn=lugano --people=1

const PICTURES := 900


func _ready() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var p := g.people
	for i in 900:                     # the loading, and the first ones come
		await get_tree().process_frame
	p.stats.log = []
	p.stats.fills = []
	var heads := 0
	for i in PICTURES:
		if i % 120 == 0 and p.all:
			p._remove(p.all.pick_random())
		await get_tree().process_frame
		heads += p.all.size()
	print("people: %.1f in the mean, %d tries, %d put up" % [heads / float(PICTURES), p.stats.tried, p.stats.spawned])
	_tell("all", p.stats.log)
	_tell("of it finding places and making figures", p.stats.fills)
	# the whole picture on the processor with them and without, in turns: the engine's work for them as well
	var with := []
	var bare := []
	for k in 8:
		for o in p.all:
			o.person.visible = k % 2 == 0
		p.set_process(k % 2 == 0)
		for i in 20:
			await get_tree().process_frame
		for i in 150:
			var t := Time.get_ticks_usec()
			await get_tree().process_frame
			(with if k % 2 == 0 else bare).append((Time.get_ticks_usec() - t) / 1000.0)
	print("%d people, medians of the whole picture:" % p.all.size())
	_tell("with them", with)
	_tell("without", bare)
	_parts(p)
	get_tree().quit()


## Each part alone, a mean of many.
func _parts(p: People) -> void:
	while p.all.size() < 6:
		p.add(Person.NAMES[p.all.size()], {"at": p.game.car.global_position + Vector3(p.all.size() * 2, 0, 9)}, false)
	var time := func(what: String, n: int, f: Callable) -> void:
		var t := Time.get_ticks_usec()
		for i in n:
			f.call()
		print("%s: %.0f us" % [what, (Time.get_ticks_usec() - t) / float(n)])
	var o: People.One = p.all[0]
	time.call("one figure's pose", 1000, func() -> void: o.person.update(0.016))
	time.call("  of it the face", 1000, func() -> void: o.person._face(0.016))
	time.call("  of it the cloth", 1000, func() -> void: o.person._steer_cloth(0.016))
	time.call("  of it the arms", 1000, func() -> void: o.person._arms(0.016, 1.0, 1.0, 0.0, 0.0))
	time.call("one figure's thinking", 1000, func() -> void: p._live(o, 0.016, false, p.game.car.global_position, 20.0))
	time.call("a figure made", 30, func() -> void: p._remove(p.add("ermes", {"at": o.at}, false)))
	time.call("one figure's pose, farther off", 1000, func() -> void: o.person.update(0.016, false))


func _tell(what: String, l: Array) -> void:
	var sum := 0.0
	for v: float in l:
		sum += v
	l.sort()
	print("%s: mean %.3f ms, median %.3f, slowest 1 %% %.3f, slowest %.3f" % [what, sum / l.size(), l[l.size() / 2], l[int(l.size() * 0.99)], l[-1]])
