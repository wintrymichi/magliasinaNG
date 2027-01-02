extends Node
## Rain and lightning without a map: a road of boxes, a bridge over it, the car. Seconds a picture.
## Words of look.gd for the settings; cam=x,y,z,yaw,pitch,fov, eye=0 behind, 1 bonnet, 2 driver; kmh= how fast camera and car seem to go;
## hour=; run= so many seconds before the picture. --bolt=1: a flash that stays.
##   xvfb-run godot --path godot/game --fixed-fps 30 res://tests/rain.tscn -- --mute=1 --list="weather=5/eye=0;weather=6/eye=2/kmh=60"


func _box(at: Vector3, size: Vector3, grey: float) -> void:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = size
	b.add_child(cs)
	var m := MeshInstance3D.new()
	m.mesh = BoxMesh.new()
	m.mesh.size = size
	var s := ShaderMaterial.new()
	s.shader = load("res://shaders/world_opaque.gdshader")
	s.set_shader_parameter("tint", Color(grey, grey, grey).linear_to_srgb())
	s.set_shader_parameter("roughness_k", 0.85)
	m.mesh.material = s
	b.add_child(m)
	b.position = at
	add_child(b)


func _ready() -> void:
	var wh := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	var g := Game.new()                      # never in the tree: only its parts
	g.testing = true
	add_child(g.daylight)
	_box(Vector3(0, -0.5, 0), Vector3(900, 1, 900), 0.085)
	for i in 60:
		_box(Vector3(-3.6, -0.495, 200 - 10 * i), Vector3(0.15, 1, 9.9), 0.5)
		_box(Vector3(0, -0.495, 200 - 10 * i), Vector3(0.15, 1, 4), 0.5)
		if i % 3 == 0:
			_box(Vector3(9, 4, 200 - 10 * i), Vector3(6, 8, 14), [0.5, 0.2, 0.35][i / 3 % 3])
			_box(Vector3(-12, 6, 195 - 10 * i), Vector3(4, 12, 4), 0.04)
	_box(Vector3(0, 6.5, -45), Vector3(40, 1, 12), 0.25)          # a bridge
	add_child(g.car)
	add_child(g.body)
	var damage := CarDamage.new(g.car, g.body, null)
	add_child(damage)
	g.add_child(g.world)
	g.car.freeze = true
	g.car.set_physics_process(false)
	g.car.global_transform = Transform3D(Basis(), Vector3(-1.8, 0.0, 0))
	g.body.global_transform = g.car.global_transform
	for i in 4:
		g.body.wheels[i].position.y = 0.32
	add_child(CarShade.new(g.car))
	var w := Weather.new(g)
	g.weather = w
	add_child(w)
	var cam := Camera3D.new()
	cam.far = 30000
	add_child(cam)
	cam.make_current()
	var beam := SpotLight3D.new()            # one dipped beam
	beam.position = Vector3(-1.8, 1.0, -2.0)
	beam.rotation_degrees.x = -3
	beam.spot_range = 60
	beam.spot_angle = 30
	beam.light_energy = 14.0
	add_child(beam)
	var lamp := OmniLight3D.new()            # a street lamp
	lamp.position = Vector3(3.5, 6.0, -5)
	lamp.omni_range = 25
	lamp.light_energy = 6.0
	lamp.visible = false
	add_child(lamp)
	g.daylight.lamps_changed.connect(func(on: bool) -> void:
		beam.visible = on
		lamp.visible = on)
	beam.visible = false
	var list := "weather=5"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	var n := 0
	var kmh := 0.0
	for item in list.split(";"):
		var run := 1.5
		for part in item.split("/"):
			var k := part.get_slice("=", 0)
			var v := part.get_slice("=", 1)
			if k == "cam":
				var c := v.split_floats(",")
				cam.position = Vector3(c[0], c[1], c[2])
				cam.rotation_degrees = Vector3(c[4], c[3], 0)
				cam.fov = c[5]
			elif k == "eye":
				var eyes: Array = g.body.eyes()
				cam.position = g.car.position + (Vector3(0, 2.1, 6.0) if v == "0" else eyes[int(v) - 1])
				cam.rotation_degrees = Vector3(-7 if v == "0" else 0, 0, 0)
				cam.fov = 62 if v == "0" else 68
				Sound.inside_now = 1.0 if v == "2" else 0.0
			elif k == "kmh":
				kmh = float(v)
			elif k == "run":
				run = float(v)
			elif k == "hour":
				g.daylight.hour = float(v)
			else:
				Graphics.set_option(k, int(v), false)
				w.bolts = 0 if k == "flashes" else w.bolts
		g.car.position.x = -1.8
		w.speed_of_test = Vector3(0, 0, -kmh / 3.6)
		# undrawn while it only needs time
		RenderingServer.render_loop_enabled = false
		for i in int(run * 30.0):
			await get_tree().process_frame
		RenderingServer.render_loop_enabled = true
		for i in int(Game.option("frames", "6")):
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "rain"), n])
		print("%d %s: wipers every %.0f s, grip %.2f, open %.0f, flash %.2f" % [n, item, w._wipe, 1.0 - Tyre.wet, Weather.open_air, g.daylight.flash])
		n += 1
	get_tree().quit()
