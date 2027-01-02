extends Node
## Pictures of the motorbikes on a real road: standing, in a wheelie, in a bend, in a stoppie, and a fall.
##   Without a screen (--headless) it only says how the bike is at each picture.
##   godot --fixed-fps 60 --path . res://tests/bike_pictures.tscn -- --packages=<zones> --spawn=magliaso --out=<folder> [--bikes=gekko,saetta] [--only=stands,wheelie]

var g: Game
var cam := Camera3D.new()
var out := Game.option("out", "/tmp/pic")
var home := {}


func _process(_dt: float) -> void:
	if g and g.hud:
		g.hud.visible = false                # the game shows them again in every picture
		g.minimap.visible = false


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


## From a point in the bike's axes as it stands on the road: x right, y up, z back.
func _shot(name_: String, from: Vector3, to := Vector3(0, 0.75, 0), fov := 38.0) -> void:
	var c := g.car
	var m: BikeMover = (g.ride as BikeRide).mover
	var up := m.state == BikeMover.RIDES
	var good := not up if "fall" in name_ else up and (rad_to_deg(m.nose) > 12.0 if "wheelie" in name_ else rad_to_deg(absf(m.lean)) > 25.0 if "bend" in name_
			else rad_to_deg(m.nose) < -10.0 if "stoppie" in name_ else true)
	print("%s %s: nose %.0f, lean %.0f deg, %.0f km/h" % ["ok  " if good else "FAIL", name_, rad_to_deg(m.nose), rad_to_deg(m.lean), c.speed * 3.6])
	if DisplayServer.get_name() == "headless":
		return
	var flat := Basis(Vector3.UP, c.global_rotation.y if absf(c.global_basis.z.y) < 0.9 else 0.0)
	cam.fov = fov
	RenderingServer.render_loop_enabled = true           # only the pictures are drawn; needs --fixed-fps
	for i in 3:
		cam.global_position = c.global_position + flat * from
		cam.look_at(c.global_position + flat * to)
		cam.make_current()
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, name_])
	g.camera.make_current()
	RenderingServer.render_loop_enabled = false


func _start(kmh: float) -> void:
	# hands off first, and only one jump: a bike that is put back with full gas starts on its rear wheel
	var c := g.car
	for k: String in ["gas", "brake", "steer"]:
		c.set(k, 0.0)
	g.ride.mover.tilt = 0.0
	await g.jump_to(home)
	await _steps(90)
	c.linear_velocity = -c.global_basis.z.slide(Vector3.UP).normalized() * kmh / 3.6
	for w in c.wheels:
		w.spin = kmh / 3.6 / w.radius
	c.engine.gear = 1 if kmh < 40 else 2


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	add_child(cam)
	process_priority = 1000
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = false
	g.hud.visible = false
	var only := Game.option("only", "stands,wheelie,bend,stoppie,fall").split(",")
	for s in Garage.specs():
		if s.kind != "bike" or Game.option("bikes") != "" and not s.file in Game.option("bikes").split(","):
			continue
		await g.use_car(s, s.paint)
		await _steps(240)
		if home.is_empty():
			home = g._safe.duplicate()
		var r: BikeRide = g.ride
		var c := g.car
		if "stands" in only:
			await _shot(s.file + "_1_stands", Vector3(-2.6, 1.1, -2.9), Vector3(0, 0.65, 0))
		if "wheelie" in only:
			await _start(18 if s.file == "grillo" else 30)
			r.mover.tilt = 1.0
			c.gas = 1.0
			for i in 260:
				r.mover.tilt = 1.0
				await _steps(1)
				if i > 60 and r.mover.nose > 0.3 and r.mover.nose_rate < 0.3:
					break                             # as high as it goes
			await _shot(s.file + "_2_wheelie", Vector3(-4.6, 0.9, -1.2), Vector3(0, 0.95, 0))
		if "bend" in only:
			await _start(50)
			c.steer = 1.0
			c.gas = 0.35
			await _steps(110)
			await _shot(s.file + "_3_bend", Vector3(1.0, 0.7, -4.6), Vector3(0, 0.6, 0))
		if "stoppie" in only:
			await _start(60)
			c.steer = 0.0
			c.gas = 0.0
			for i in 110:
				r.mover.tilt = -1.0
				c.brake = 1.0
				await _steps(1)
			await _shot(s.file + "_4_stoppie", Vector3(-4.6, 0.9, -1.2), Vector3(0, 0.95, 0))
		if "fall" in only:
			await _start(55)
			r.mover.aid = false
			c.abs_aid = false
			c.brake = 0.0
			c.steer = 0.8
			await _steps(90)
			c.brake = 1.0
			await _steps(75)
			await _shot(s.file + "_5_fall", Vector3(-3.5, 1.8, -5.0), Vector3(0, 0.4, 0), 50.0)
		for k: String in ["gas", "brake", "steer"]:
			c.set(k, 0.0)
		r.mover.tilt = 0.0
		r.mover.aid = true
		print("done ", s.name, " state ", r.mover.state)
	print("pictures finished")
	get_tree().quit()
