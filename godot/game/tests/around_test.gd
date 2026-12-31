extends Node
## What the ambience finds at the starting places and at points of the map, and what a frame of sound costs.
##   godot --headless --path godot/game res://tests/around_test.tscn -- --packages=<f>


func _ready() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	for s: Dictionary in g.world.index.spawns:
		await g.jump_to(s)
		for i in 5:
			await get_tree().create_timer(0.4).timeout
			g.car_sound._engine.rpm = 3000.0
		await _show(g, s.name)
	# along the shore and into the wood, by moving only the listener
	await g.jump_to(g.world.index.spawns[0])
	await get_tree().create_timer(2.0).timeout
	g.set_process(false)
	for d: Vector3 in [Vector3(150, 0, 0), Vector3(300, 0, -100), Vector3(-200, 0, 150)]:
		var p := g.car.global_position + d
		p.y = g.world_sound._ground(p) + 2.0
		for i in 240:
			g.world_sound.update(p, 0.0, 0.05)
		print("%s from the start, height %.0f: %s" % [d, p.y, _values(g)])
	var roof := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = Vector3(40, 1, 40)
	roof.add_child(cs)
	add_child(roof)
	roof.position = g.car.global_position + Vector3(0, 6, 0)
	await get_tree().physics_frame
	await get_tree().physics_frame
	for i in 120:
		g.world_sound.update(g.car.global_position + Vector3(0, 2, 0), 0.0, 0.05)
	print("under a roof: ", _values(g))
	roof.free()
	for i in 4:
		g.next_car()
		g.car_sound._process(0.01)
		print("car: ", g.car.spec.name, ", ", g.car.mass, " kg")
	var t0 := Time.get_ticks_usec()
	for i in 600:
		g.car_sound._process(1.0 / 60)
		g.car_sound._physics_process(1.0 / 120)
		g.car_sound._physics_process(1.0 / 120)
		g.world_sound.update(g.car.global_position, 0.0, 1.0 / 60)
	print("sound: %.3f ms a frame" % ((Time.get_ticks_usec() - t0) / 600000.0))
	get_tree().quit()


func _values(g: Game) -> String:
	var w := g.world_sound
	return "forest %.2f town %.2f water %.2f river %.0f tunnel %.2f" % [w.forest, w.town, w.water, w.wild, w.tunnel]


func _show(g: Game, what: String) -> void:
	print("%s: %s, height %.0f" % [what, _values(g), g.world_sound.height])
	await get_tree().process_frame
