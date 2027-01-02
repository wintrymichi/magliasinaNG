extends Node
## The game stays below the memory of the graphics card: the steps of CardLimit, and what they take off the card in Lugano.
##   godot --headless --path godot/game res://tests/card_limit_test.tscn -- --packages=<f> --spawn=lugano_lungolago --quality=3

var bad := 0


func _ok(what: String, yes: bool) -> void:
	print(("ok      " if yes else "FAILED  ") + what)
	bad += int(not yes)


func _ready() -> void:
	_ok("the card's size is read from Windows' answer", CardLimit.largest("HKEY_LOCAL_MACHINE\\..\\0000\r\n    HardwareInformation.qwMemorySize    REG_QWORD    0x2ff400000\r\n\r\nHKEY..\\0001\r\n    HardwareInformation.qwMemorySize    REG_QWORD    0x20000000\r\n") == 12276.0)
	_ok("nothing in it: not known", CardLimit.largest("ERROR: access denied") == 0.0)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(1e9)
	var t0 := Time.get_ticks_msec()
	while (not g.world.levels.settled() or g.world._jobs or g.world._queue) and Time.get_ticks_msec() - t0 < 40000:
		await get_tree().process_frame
	var l := g.card_limit
	var mb := [9000.0]
	l.set_process(false)
	l.card_mb = 12282.0
	l.used_mb = func() -> float: return mb[0]
	l.look(1.0)
	_ok("room enough: all as chosen", l.step == 0 and is_equal_approx(InstanceChunk.detail, 1.6))
	var before := _meshes(g)
	mb[0] = 11000.0
	var t := Time.get_ticks_usec()
	l.look(1.0)
	var ms := (Time.get_ticks_usec() - t) / 1000.0
	_ok("above the first mark: shorter distances (%.2f), in %.1f ms" % [InstanceChunk.detail, ms], l.step == 1 and is_equal_approx(InstanceChunk.detail, 1.28) and ms < 30.0)
	_ok("while it changes the shaders go by the old ones", is_equal_approx(InstanceChunk.detail_was, 1.6))
	t = Time.get_ticks_msec()
	while g.world._shift_round > 0 and Time.get_ticks_msec() - t < 5000:
		await get_tree().process_frame
	_ok("changed over after %d ms" % (Time.get_ticks_msec() - t), is_equal_approx(InstanceChunk.detail_was, 1.28))
	var wrong := 0
	for k: String in g.world.loaded:
		for c in g.world.loaded[k].get_children():
			if c is MeshInstance3D and c.has_meta("span") and c.get_meta("span").y > 0.0:
				wrong += int(c.visibility_range_end > c.get_meta("span").y * 1.28 * 1.11 + c.get_meta("half", 0.0))
	var cells := 0
	for k: String in g.world.loaded:
		for c in g.world.loaded[k].get_children():
			if c.has_meta("cells"):              # pieces by the shader's own "detail": the node itself is there from 0 m, and measured for each piece
				cells += 1
				wrong += int(c.visibility_range_begin > 0.0 or (c.get_instance_shader_parameter("whole") as Vector4).w != 1.0)
	print("joined meshes looked at: ", cells)
	_ok("nothing has kept the old distances (%d)" % wrong, wrong == 0)
	l.look(1.0)
	_ok("the same number: no further step", l.step == 1)
	mb[0] = 12000.0
	l.look(1.0)
	l.look(1.0)
	l.look(1.0)
	_ok("nearly full: the last step", l.step == 3)
	_ok("and far things wait", g.world.card_full)
	g.world._queue.assign([{"kind": "objects", "prio": 900.0}, {"kind": "terrain", "prio": 1200.0}])
	_ok("but not the ground", g.world._next() == 1)
	g.world._queue.assign([{"kind": "objects", "prio": 900.0}])
	_ok("nothing else may come", g.world._next() == -1)
	g.world._queue.clear()                   # made up, and the world asks anew
	g.world._last_focus = Vector3.INF
	for i in 900:
		await get_tree().process_frame
	var after := _meshes(g)
	_ok("fewer meshes on the card: %d, before %d" % [after, before], after < before * 0.7)
	Graphics.set_option("detail", 1)
	_ok("another choice of the player's keeps the step", is_equal_approx(InstanceChunk.detail, 0.45))
	mb[0] = 9000.0
	for i in 19:
		l.look(1.0)
	_ok("room again, not long enough", l.step == 3)
	for i in 95:
		l.look(1.0)
	_ok("room for long: back to what was chosen", l.step == 0 and is_equal_approx(InstanceChunk.detail, 1.0))
	_ok("and far things come again", not g.world.card_full)
	mb[0] = 11000.0
	l.look(1.0)
	mb[0] = 9000.0
	for i in 30:
		l.look(1.0)
	_ok("full again soon after: now it waits longer", l.step == 1)
	for i in 30:
		l.look(1.0)
	_ok("and then comes back", l.step == 0)
	mb[0] = 10735.0                          # 87 %: after the way back of the free camera
	l.step = 3
	for i in 75:
		l.look(1.0)
	_ok("87 %%, still: a step at a time up to below the marks (%d)" % l.step, l.step == 1)
	mb[0] = 11240.0                          # 91.5 %: the last one tried was too much
	l.look(1.0)
	_ok("too much: back", l.step == 2)
	mb[0] = 10735.0
	for i in 200:
		l.look(1.0)
	_ok("and not tried again", l.step == 2)
	l._may_try = true
	l._tried = false
	l._still = 0.0
	l.step = 3
	for i in 200:
		mb[0] = 10735.0 + 120.0 * (i / 10 % 2)
		l.look(1.0)
	_ok("87 %, the number moves: the details stay short", l.step == 3)
	l.anew()
	_ok("a jump: all that was chosen", l.step == 0)
	l.loads = func() -> bool: return true
	mb[0] = 11900.0
	l.look(1.0)
	_ok("full behind a loading screen: far things wait, the details go at once", l.step == 3 and g.world.card_full)
	l.step = 0
	mb[0] = 11100.0
	l.look(1.0)
	l.loads = func() -> bool: return false
	l.look(1.0)
	_ok("90 % after a jump: the details stay a while", l.step == 0 and not g.world.card_full)
	for i in 13:
		l.look(1.0)
	_ok("still so later: one step", l.step == 1)
	print("card_limit_test: ", "FAILED %d" % bad if bad else "all ok")
	get_tree().quit(mini(bad, 1))


func _meshes(g: Game) -> int:
	var n := 0
	for k: String in g.world.loaded:
		for c in g.world.loaded[k].get_children():
			n += int(c is MeshInstance3D and c.mesh != null)
	return n
