extends "res://tests/destruction_test.gd"
## Five blasts on the front of a house: no rubble may lie on a floor whose picture was blown away.
##   godot --headless --path godot/game --fixed-fps 120 res://tests/hanging_test.tscn -- --packages=<f> --spawn=magliaso_paese


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(700)
	seed(3)
	var s: Dictionary = await _find("house", 0)
	var d := g.destruction
	g.car.global_position = s.at - s.dir * 20.0 + Vector3.UP
	g.car.freeze = false
	d.on = true
	await _steps(240)
	for i in 5:
		d.explode(s.at + (s.dir as Vector3).cross(Vector3.UP) * (i - 2) * 2.5 + Vector3(0, 2.0 + (i % 3) * 1.6, 0) - s.dir * 0.1, 4.5, 1.0, -s.dir)
		await _steps(50)
	await _steps(840)
	var hang := 0
	var high := 0
	for n in d.rubble.kept:
		if not n.has_meta("lies") or n.global_position.y < s.at.y + 0.8:
			continue
		high += 1
		var far := d.rubble.under(n).filter(func(m: float) -> bool: return m > n.get_meta("lies") + 0.5)
		if far.size() > 3:
			hang += 1
			print("hangs %.2f m, half as thick: %.2f" % [far.min(), n.get_meta("lies")])
	print("%d rooms, %d pieces, %d of them above the ground floor" % [d._rooms.size(), d.rubble.kept.size(), high])
	var well: bool = d._rooms.size() > 2 and high > 5 and hang == 0
	print("%s hang in the air: %d" % ["ok  " if well else "FAILED", hang])
	get_tree().quit(int(not well))


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame
