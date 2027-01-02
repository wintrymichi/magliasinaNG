extends Node
## A road at night without a map: a row of street lamps on a bend, a wall, trees, a hill, the car's headlights. Seconds a picture,
## to judge lamps and fog. Same words as look.gd; tone=0 white, 1 cold, 2 orange, -1 no lamps.
## signal=0 a red traffic light, 2 green; wall=2 a wall 2 m before the headlights, high=1 the high beam.
##   xvfb-run godot --path godot/game res://tests/night.tscn -- --tag=night --list="mist=1;mist=2;mist=2/tone=2;mist=0/hour=12"

const TONES := [Color(1.0, 0.87, 0.70), Color(0.90, 0.95, 1.0), Color(1.0, 0.615, 0.344)]
var _world := TicinoWorld.new()
var _lights: NightLights
var _mm := MultiMesh.new()
var _wall := MeshInstance3D.new()


func _box(at: Vector3, size: Vector3, grey: float, turn := 0.0, rough := 0.9) -> void:
	var b := MeshInstance3D.new()
	b.mesh = BoxMesh.new()
	b.mesh.size = size
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(grey, grey, grey).linear_to_srgb()
	m.roughness = rough
	b.mesh.material = m
	b.position = at
	b.rotation.y = turn
	add_child(b)


## The middle of the road s metres ahead, and its direction.
func _road(s: float) -> Array:
	var turn := maxf(s - 60.0, 0.0) * 0.0035
	var r := 1.0 / 0.0035
	return [Vector3(r * (1.0 - cos(turn)), 0, -minf(s, 60.0) - r * sin(turn)), -turn]


func _lamps(tone: int) -> void:
	var tile: Node3D = _world.loaded["a"]
	var a := PackedFloat32Array()
	for i in 16 if tone >= 0 else 0:
		var at: Array = _road(12.0 + 34.0 * i)
		var p: Vector3 = at[0] + Vector3(-4.6, 10.3, 0).rotated(Vector3.UP, at[1]) - tile.position
		var c: Color = TONES[tone]
		a.append_array([p.x, p.y, p.z, c.r, c.g, c.b, 40.0])
	tile.set_meta("lights", a)
	if tile.has_node("Halos"):
		tile.get_node("Halos").free()


func _ready() -> void:
	var wh := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	var day := Daylight.new()
	add_child(day)
	_box(Vector3(0, -0.56, 0), Vector3(3000, 1, 3000), 0.06)
	for i in 70:
		var at: Array = _road(8.0 * i)
		_box(at[0] + Vector3(0, -0.5, 0), Vector3(8.0, 1, 8.9), 0.085, at[1], 0.5)
		for side in [-3.7, 3.7]:
			_box(at[0] + Vector3(side, -0.495, 0).rotated(Vector3.UP, at[1]), Vector3(0.14, 1, 8.6), 0.5, at[1], 0.5)
		if i % 2:
			_box(at[0] + Vector3(0, -0.495, 0).rotated(Vector3.UP, at[1]), Vector3(0.14, 1, 4.0), 0.5, at[1], 0.5)
		if i % 4 == 1:
			_box(at[0] + Vector3(-6.0, 5.2, 0).rotated(Vector3.UP, at[1]), Vector3(0.16, 10.4, 0.16), 0.3, at[1])
			_box(at[0] + Vector3(-12.0, 3.5, 3).rotated(Vector3.UP, at[1]), Vector3(5, 7, 5), 0.04, 0.5)
		_box(at[0] + Vector3(7.0, 0.8, 0).rotated(Vector3.UP, at[1]), Vector3(0.4, 1.7, 8.9), 0.25, at[1])
	_box(Vector3(300, 60, -1500), Vector3(2500, 420, 300), 0.03)
	var cam := Camera3D.new()
	cam.far = 30000
	cam.position = Vector3(1.8, 1.35, 0)
	cam.fov = 60
	add_child(cam)
	cam.make_current()
	var tile := Node3D.new()
	tile.position = Vector3(-192, 0, 192)
	add_child(tile)
	_world.loaded = {"a": tile}
	var car := Node3D.new()
	if Game.option("car") != "":                 # a real one, by its name in the garage, instead of a box
		var b := CarBody.new()
		b.fit(Garage.find(Game.option("car")))
		car = b
	car.position = Vector3(1.8, 0, 2.0)
	add_child(car)
	# a traffic light 30 m ahead, as TrafficGlow would show it
	var post: Array = _road(30.0)
	var lamp: Vector3 = post[0] + Vector3(4.3, 2.75, 0)
	_box(lamp + Vector3(0, -0.5, -0.3), Vector3(0.35, 4.5, 0.3), 0.02)
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.use_colors = true
	_mm.mesh = TrafficGlow.picture()
	_mm.instance_count = 1
	_mm.set_instance_transform(0, Transform3D(Basis(), lamp))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _mm
	add_child(mi)
	_wall.mesh = BoxMesh.new()
	_wall.mesh.size = Vector3(12, 5, 0.4)
	_wall.create_trimesh_collision()
	_wall.position = Vector3(0, -50, 0)
	add_child(_wall)
	_lights = NightLights.new()
	_lights.world = _world
	_lights.car = car
	if Game.option("car") == "":
		_box(Vector3(1.8, 0.75, 2.1), Vector3(1.75, 1.1, 4.0), 0.06)
	add_child(_lights)
	_lamps(0)
	day.lamps_changed.connect(_lights.set_on)
	day.hour = 23.5
	await get_tree().process_frame
	_lights.set_on(day.lamps_on)
	var n := 0
	var list := "mist=1"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	for item in list.split(";"):
		for part in item.split("/"):
			var kv := part.split("=")
			if kv[0] == "cam":
				var c := kv[1].split_floats(",")
				cam.position = Vector3(c[0], c[1], c[2])
				cam.rotation_degrees = Vector3(c[4], c[3], 0)
			elif kv[0] == "signal":           # 0 red, 2 green
				_mm.set_instance_color(0, TrafficGlow.COLOURS[int(kv[1])])
				_lights.shine = [[lamp + Vector3(0, 0, 1.2), TrafficGlow.COLOURS[int(kv[1])], TrafficGlow.SHINE, Vector3.BACK]]
			elif kv[0] == "wall":             # a wall so many metres before the headlights
				_wall.position = Vector3(0, 2.5, -float(kv[1]) - 0.3)
			elif kv[0] == "high":
				_lights.high = kv[1] == "1"
			elif kv[0] == "brake":            # the rear lamps' red with the brakes on or off: the box has no lamps of its own
				_lights._tail.light_energy = NightLights.TAIL_BRAKE if kv[1] == "1" else NightLights.TAIL_POWER
			elif kv[0] == "hour":
				day.hour = float(kv[1])
			elif kv[0] == "tone":
				_lamps(int(kv[1]))
			elif kv[0] in Graphics.OPTIONS:
				Graphics.set_option(kv[0], int(kv[1]), false)
			else:
				day.set_indexed(kv[0], str_to_var(kv[1]))
		for i in int(Game.option("frames", "12")):
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "night"), n])
		n += 1
	_lights.free()
	_world.free()
	get_tree().quit()
