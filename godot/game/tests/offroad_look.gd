extends Node
## Pictures of a car driving over open ground, each time its springs are far apart: does the suspension move as it should?
##   godot --fixed-fps 60 --path godot/game res://tests/offroad_look.tscn -- --packages=<f> --spawn=agno --car=Fuoristrada --out=<folder> \
##       --turn=90 (degrees from the road) --gas=0.5 --seconds=14 --hour=16.5 --size=1920x1080 --shots=8

const SIDES := [[Vector3(-4.6, 1.5, -5.0), 40.0], [Vector3(5.4, 1.1, -3.4), 40.0], [Vector3(-5.0, 1.7, 4.8), 40.0]]


func _ready() -> void:
	var wh := Game.option("size", "1920x1080").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(float(Game.option("reach", "600")))
	var s := Garage.find(Game.option("car", "Fuoristrada"))
	await g.use_car(s, s.paint)
	g.jump_to(g._safe)
	await g.ready_to_drive
	g.daylight.hour = float(Game.option("hour", "16.5"))
	g.hud.offset.x = 9999
	var car := g.car
	car.place(car.global_position + Vector3.UP * 0.15, car.global_basis.get_euler().y + deg_to_rad(float(Game.option("turn", "90"))))
	for i in 120:
		await get_tree().physics_frame
	var cam := Camera3D.new()
	cam.far = 30000
	add_child(cam)
	cam.make_current()
	var shots := 0
	var wait := 0.0
	var most := 0.0
	var air := 0
	var clock := 0.0
	var end := float(Game.option("seconds", "14"))
	while clock < end and shots < int(Game.option("shots", "8")):
		car.gas = float(Game.option("gas", "0.5"))
		await get_tree().process_frame
		var dt := get_process_delta_time()
		clock += dt
		wait -= dt
		var l := car.wheels.map(func(w: Tyre) -> float: return w.length)
		var apart: float = l.max() - l.min()
		most = maxf(most, apart)
		air += int(car.wheels.any(func(w: Tyre) -> bool: return not w.contact))
		var at := g.body.global_transform
		var side: Array = SIDES[shots % SIDES.size()]
		cam.fov = side[1]
		var flat := Basis(Vector3.UP, at.basis.get_euler().y)
		cam.look_at_from_position(at.origin + flat * side[0], at.origin + Vector3(0, 0.85, 0))
		if apart > s.travel * 0.35 and wait <= 0.0 and clock > 1.0:
			wait = 0.9
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/offroad_%d.png" % [Game.option("out"), shots])
			print("shot %d: %.1f s, %.0f km/h, springs %.0f cm apart, upright %.2f, on %s" % [shots, clock, car.speed * 3.6, apart * 100, car.global_basis.y.y,
					car.wheels[0].ground])
			shots += 1
	print("most apart %.0f cm, pictures with a wheel in the air: %d, %d pictures, upright at the end %.2f" % [most * 100, air, shots, car.global_basis.y.y])
	get_tree().quit()
