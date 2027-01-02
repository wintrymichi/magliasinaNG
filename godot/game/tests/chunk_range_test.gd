extends Node
## Repeated things are on the card where they are drawn and only there (ChunkRange): at the start, after a drive of 800 m, and back.
##   godot --headless --path godot/game res://tests/chunk_range_test.tscn -- --packages=<f> --spawn=lugano_lungolago --quality=3

var bad := 0
var g: Game


func _ok(what: String, yes: bool) -> void:
	print(("ok      " if yes else "FAILED  ") + what)
	bad += int(not yes)


func _look(where: String) -> void:
	var missing := 0
	var idle := 0
	var all := 0
	for k: String in g.world.loaded:
		for c in g.world.loaded[k].get_children():
			if c is InstanceChunk and not c.silent and c.visibility_range_end > 0.0:
				all += 1
				var far: float = c.global_position.distance_to(g.world.focus) - c.visibility_range_end
				missing += int(far < 0.0 and c.multimesh == null)
				idle += int(far > 400.0 and c.multimesh != null and not c.has_meta("hidden"))      # the car has knocked something over
	_ok("%s: of %d with an end, %d missing where they are drawn, %d kept far away" % [where, all, missing, idle], all > 100 and missing == 0 and idle == 0)


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(1e9)
	_look("at the start")
	WorldOrigin.pinned = true
	g.car.freeze = true
	g.set_physics_process(false)
	var from := g.car.global_position
	var d := -g.car.global_basis.z
	var worst := 0
	var far := 0.0
	for leg: float in [1.0, -1.0]:
		for i in 480:                          # 50 m/s
			g.car.global_position = from + d * (800.0 * (i / 480.0 if leg > 0.0 else 1.0 - i / 480.0))
			g._now = g.car.global_transform
			g._before = g._now
			g.car.linear_velocity = d * 50.0 * leg
			far = maxf(far, g.world.focus.distance_to(from))
			await get_tree().create_timer(1.0 / 30.0).timeout
			if i % 60 == 30:
				for k: String in g.world.loaded:
					for c in g.world.loaded[k].get_children():
						worst += int(c is InstanceChunk and c.waits and c.visibility_range_end > 0.0 and c.global_position.distance_to(g.world.focus) < c.visibility_range_end)
		for i in 60:
			await get_tree().process_frame
		_look("after %s" % ("the drive" if leg > 0.0 else "the way back"))
	_ok("the world has gone along (%.0f m)" % far, far > 700.0)
	_ok("nothing missing on the way (%d)" % worst, worst == 0)
	print("chunk_range_test: ", "FAILED %d" % bad if bad else "all ok")
	get_tree().quit(mini(bad, 1))
