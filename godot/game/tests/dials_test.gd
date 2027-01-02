extends "res://tests/damage_test.gd"
## The dials and the mirrors from the driver's seat: the needles must show the car's speed and revs. Needs no map.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/dials_test.tscn
## With --out=<folder> pictures of every car at three speeds, by day and at night (needs a display).

func _needle() -> ShaderMaterial:
	for m: Array in damage._bent:
		if m[0].resource_name == "needle":
			return m[1]
	return null


func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var g := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	g.add_child(cs)
	add_child(g)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_COLOR
	we.environment.background_color = Color(0.55, 0.63, 0.72)
	we.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	we.environment.ambient_light_color = Color(0.6, 0.65, 0.7)
	add_child(we)
	cam.fov = 62
	body.add_child(cam)
	cam.make_current()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	add_child(car)
	add_child(body)
	for i in 3:
		car.spec = CarSpec.all()[i]
		body.fit(car.spec)
		if damage:
			damage.free()
		damage = CarDamage.new(car, body)
		add_child(damage)
		damage.bind()
		var top: float = CarBody.DIALS[body.file][2]
		for kmh: float in [0.0, 60.0, 120.0]:
			await _go(Vector3(0, 0, -kmh / 3.6))
			await _steps(70)
			await get_tree().process_frame
			var turn: Vector2 = _needle().get_shader_parameter("dial_turn")
			var shows := (rad_to_deg(turn.x) / 135.0 + CarBody.DIAL_REST.x + 1.0) / 2.0 * top
			var revs := (rad_to_deg(turn.y) / 135.0 + CarBody.DIAL_REST.y + 1.0) * 4000.0
			_ok("%s at %d km/h: the needle shows it" % [car.spec.name, kmh], absf(shows - absf(car.speed) * 3.6) < 3.0, "%.1f, the car %.1f" % [shows, car.speed * 3.6])
			_ok("and the revs", absf(revs - car.engine.rpm) < 250.0, "%.0f, the engine %.0f" % [revs, car.engine.rpm])
			if Game.option("out") != "":
				for night in 2:
					RenderingServer.global_shader_parameter_set("day_light", Color(1, 0.95, 0.88, 2.2) if night == 0 else Color(0.6, 0.75, 1.0, 0.03))
					RenderingServer.global_shader_parameter_set("lamps", float(night))
					sun.visible = night == 0
					we.environment.ambient_light_energy = 1.0 if night == 0 else 0.03
					we.environment.background_color = Color(0.55, 0.63, 0.72) if night == 0 else Color(0.01, 0.01, 0.02)
					RenderingServer.render_loop_enabled = true
					var eye: Vector3 = body.eyes()[1]
					cam.transform = Transform3D(Basis.looking_at(Vector3(0.10, -0.12, -1)), eye)
					for k in 3:
						await RenderingServer.frame_post_draw
					get_viewport().get_texture().get_image().save_png("%s/%s_%d_%s.png" % [Game.option("out"), body.file, kmh, ["day", "night"][night]])
					RenderingServer.render_loop_enabled = false
	print("dials: %s" % ("passed" if bad == 0 else "%d FAILED" % bad))
	get_tree().quit(bad)
