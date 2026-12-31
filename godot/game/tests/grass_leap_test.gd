extends Node
## The tall grass goes away or comes back in the picture in which the car leaps, again and again: a build crashed so on the PC.
## In a released program a script that uses a freed node crashes, here it says SCRIPT ERROR; with a display the renderer is in it too.
##   [xvfb-run] godot [--headless] --path godot/game res://tests/grass_leap_test.tscn -- --packages=<f> --spawn=... [--times=60] [--metres=680]


func _ready() -> void:
	seed(int(Game.option("seed", "1")))
	get_window().size = Vector2i(320, 180)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var home := g.car.global_position + WorldOrigin.to_scene(WorldOrigin.tile) + Vector3(WorldOrigin.tile.x * 384.0, 0, -WorldOrigin.tile.y * 384.0)
	var metres := float(Game.option("metres", "680"))
	Graphics.set_option("grass", 4, false)
	for n in int(Game.option("times", "60")):
		get_viewport().disable_3d = Game.option("draw") == ""      # --draw=0: many more leaps, the renderer still gets every change
		var way := Vector3(-1, 0, 0) if n % 2 else Vector3(-0.7, 0, 0.7)
		var frames := randi_range(20, 90)
		var stay := randi_range(300, 600)      # long enough for the fine levels of home to leave the card
		var here := home
		for i in frames + stay:              # carried away
			await get_tree().process_frame
			here = home + way * metres * minf(i / float(frames), 1.0)
			var p := here - Vector3(WorldOrigin.tile.x * 384.0, 0, -WorldOrigin.tile.y * 384.0)
			g.car.global_position = p + Vector3(0, 30, 0)
			g.car.linear_velocity = way * 25.0
		match n % 3:
			0: Graphics.set_option("tall", 0 if Graphics.get_option("tall") else 2, false)
			1: Graphics.set_option("grass", 0 if Graphics.get_option("grass") else 4, false)
			2: Graphics.set_option("tall", 2 if Graphics.get_option("tall") != 2 else 0, false)
		var t := WorldOrigin.tile
		# not to the very same place: what stood round that is ready, the next houses are only known
		var at := home - Vector3(t.x * 384.0, 0, -t.y * 384.0) + Vector3(randf_range(-110, 110), 0, randf_range(-110, 110))
		if n % 4 == 3:
			g.jump_to({"name": "back", "tile": WorldOrigin.tile_at(at), "p": WorldOrigin.local_at(at), "yaw": 0.0}, true)
			await g.ready_to_drive
		else:
			g.car.global_position = at
			g.car.linear_velocity = Vector3.ZERO
		print("leap %d" % n)
	get_tree().quit()
