extends Node
## The exhaust's bangs and the tyres' marks, on a road without a map: counts and pictures. With --drive=1 (headless is enough) no pictures but a
## check: a car drives, lifts, shifts, brakes, spins its wheels; the marks must lie on the road, stay after an origin move and be as many as asked.
##   xvfb-run godot --fixed-fps 60 --path godot/game res://tests/exhaust_look.tscn -- --out=<folder> [--hour=12] [--car=1] [--only=pop,marks]
##   with --first=1: does the first bang build programs for the card?
##   godot --headless --fixed-fps 120 --path godot/game res://tests/exhaust_look.tscn -- --drive=1

var car := Car.new()
var body := CarBody.new()
var marks: SkidMarks
var exhaust: Exhaust
var cam := Camera3D.new()
var _bad := 0
var _pops := []


func _ready() -> void:
	get_window().size = Vector2i(1280, 720) if Game.option("first") == "" else Vector2i(240, 136)
	var day := Daylight.new()
	add_child(day)
	Sound.hour = float(Game.option("hour", "12"))
	day.set("hour", float(Game.option("hour", "12")))
	var ground := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	ground.add_child(cs)
	add_child(ground)
	_box(Vector3(0, -0.52, 0), Vector3(3000, 1, 3000), 0.10)
	for i in 80:
		_box(Vector3(0, -0.5, 200 - 9.0 * i), Vector3(8.0, 1, 9.0), 0.085)
		_box(Vector3(0, -0.498, 200 - 9.0 * i), Vector3(0.14, 1, 4.0), 0.5)
	car.spec = CarSpec.all()[int(Game.option("car", "1"))]
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	add_child(car)
	add_child(body)
	body.fit(car.spec)
	marks = SkidMarks.new(car)
	add_child(marks)
	exhaust = Exhaust.new(car, body, null)
	exhaust.daylight = day
	exhaust.popped.connect(func(s: float) -> void: _pops.append(s))
	add_child(exhaust)
	cam.fov = 62
	cam.far = 5000
	add_child(cam)
	cam.make_current()
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: car.shift(d))
	if Game.option("drive") == "1":
		_drive.call_deferred()
	elif Game.option("first") == "1":
		_first.call_deferred()
	else:
		_look.call_deferred()


func _box(at: Vector3, size: Vector3, grey: float) -> void:
	var b := MeshInstance3D.new()
	b.mesh = BoxMesh.new()
	b.mesh.size = size
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(grey, grey, grey * 1.04).linear_to_srgb()
	m.roughness = 0.85
	b.mesh.material = m
	b.position = at
	add_child(b)


func _process(_dt: float) -> void:
	body.global_transform = car.global_transform
	body.pose(car)


func _for(s: float) -> void:
	for i in int(s * Engine.physics_ticks_per_second):
		await get_tree().physics_frame


func _say(ok: bool, what: String) -> void:
	print("%s  %s" % ["ok  " if ok else "FAIL", what])
	_bad += 0 if ok else 1


func _go(kmh: float, z := 0.0) -> void:
	car.place(Vector3(1.8, 0.05, z), 0.0)
	await _for(0.3)
	car.linear_velocity = Vector3(0, 0, -kmh / 3.6)
	for w in car.wheels:
		w.spin = kmh / 3.6 / w.radius
	await get_tree().physics_frame


func _drive() -> void:
	# an ordinary drive leaves nothing
	await _go(50)
	await _for(0.5)
	marks.clear()                            # the car was dropped on the road
	car.gas = 0.35
	for k in 240:
		await get_tree().physics_frame
		for w in car.wheels:
			if k % 40 == 0 and SkidMarks.rubs(w, 0.0) > 0.0:
				print("      slip %.2f, slide %.1f m/s, load %.0f" % [w.slip, w.slide.length(), w.load])
	_say(marks.pieces.is_empty(), "calm driving leaves no mark (%d pieces)" % marks.pieces.size())
	_say(_pops.is_empty(), "nor bangs")
	# full throttle through the gears, then the foot off
	car.assists = true
	car.gas = 1.0
	await _for(5.0)
	var shifts := _pops.size()
	print("      at %.0f km/h, heat %.2f, %d bangs under full throttle" % [car.speed * 3.6, exhaust.heat, shifts])
	car.gas = 0.0
	await _for(1.5)
	_say(_pops.size() > shifts, "lifting bangs (%d)" % (_pops.size() - shifts))
	# wheels locked with the handbrake, in a turn
	await _go(80)
	var was := marks.pieces.size()
	car.handbrake = 1.0
	car.steer = 0.6
	await _for(1.6)
	car.handbrake = 0.0
	car.steer = 0.0
	_say(marks.pieces.size() > was, "a handbrake slide leaves marks (%d pieces)" % marks.pieces.size())
	await _for(0.5)
	var low := 1e9
	var high := -1e9
	var rows := 0
	for p in marks.pieces:
		var a: Array = (p.node.mesh as ArrayMesh).surface_get_arrays(0)
		for v: Vector3 in a[Mesh.ARRAY_VERTEX]:
			var y: float = (p.node.position + v).y
			low = minf(low, y)
			high = maxf(high, y)
			rows += 1
	_say(rows > 20 and low > -0.01 and high < 0.03, "they lie on the road: %.3f to %.3f m, %d corners" % [low, high, rows])
	# the mark is where the wheel was, and stays there when the origin moves
	var n: MeshInstance3D = marks.pieces[0].node
	var before := WorldOrigin.local_at(n.position)
	var tile := WorldOrigin.tile_at(n.position)
	WorldOrigin.tile += Vector2i(3, -2)
	await get_tree().physics_frame
	_say(WorldOrigin.to_scene(tile, before).distance_to(n.position) < 0.001, "a jump of the origin takes them along")
	WorldOrigin.tile -= Vector2i(3, -2)
	await get_tree().physics_frame
	# a burnout
	car.place(Vector3(1.8, 0.05, -60), 0.0)
	await _for(0.3)
	was = marks.pieces.size()
	car.assists = false
	car.gas = 1.0
	await _for(1.5)
	_say(marks.pieces.size() > was or car.spec.front_drive > 0.3, "wheelspin at the start leaves marks (%d)" % (marks.pieces.size() - was))
	car.gas = 0.0
	# what it costs
	marks.clear()
	for i in 4:
		var w := car.wheels[i]
		w.contact = true
		w.normal = Vector3.UP
		w.load = 3300.0
	var t := Time.get_ticks_usec()
	for k in 2000:
		car.global_position = Vector3(0, 0.3, -k * 0.25)
		for i in 4:
			marks._rub(i, car.wheels[i], 0.8, 0.008)
		if k % 2 == 0:
			for s: SkidMarks.Strip in marks._strips:
				marks._draw(s)
	print("      %.3f ms a step for four marks" % ((Time.get_ticks_usec() - t) / 2000.0 / 1000.0))
	_say(marks.pieces.size() <= SkidMarks.MOST, "%d pieces for 500 m" % marks.pieces.size())
	get_tree().quit(1 if _bad else 0)


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out", "/tmp"), name])
	print("shot ", name)


func _view(from: Vector3, to: Vector3) -> void:
	cam.look_at_from_position(from, to)


## Does the first bang make the card build programs, in spite of DrawAhead? That would be a long picture while driving.
func _first() -> void:
	add_child(DrawAhead.new(Exhaust.samples))
	add_child(DrawAhead.new(SkidMarks.sample))
	await _go(0)
	_view(car.global_position + Vector3(0, 2.1, 6.4), car.global_position + Vector3(0, 0.9, 0))
	for i in DrawAhead.PICTURES + 10:
		await RenderingServer.frame_post_draw
	for what: String in ["nothing", "bang", "bang again"]:
		var was := _built()
		var t := Time.get_ticks_usec()
		if what != "nothing":
			exhaust.pop(1.0)
		var ms := (Time.get_ticks_usec() - t) / 1000.0
		for i in 6:
			await RenderingServer.frame_post_draw
		var now := _built()
		print("%-11s pop() %.2f ms, programs built (canvas, mesh, surface, draw, special): %s" % [what, ms, range(5).map(func(i: int) -> int: return now[i] - was[i])])
		await _for(0.2)
	get_tree().quit()


func _built() -> Array:
	return [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH,
			RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW,
			RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION].map(func(k: int) -> int: return RenderingServer.get_rendering_info(k))


func _look() -> void:
	var only := Game.option("only", "pop,marks").split(",")
	var tag := Game.option("tag", "x")
	get_viewport().disable_3d = true
	await _go(0)
	if "pop" in only:
		car.freeze = true
		for s: Array in [["near", Vector3(2.4, 0.9, 4.3), Vector3(0.3, 0.4, 2.1)], ["chase", Vector3(0, 2.1, 6.4), Vector3(0, 0.9, 0)]]:
			var at := car.global_position
			_view(at + s[1], at + s[2])
			exhaust.set_process(false)
			exhaust.pop(1.0)
			for k in 3:
				exhaust._process([0.03, 0.04, 0.22][k])
				get_viewport().disable_3d = false
				await get_tree().process_frame
				await _shot("%s_pop_%s_%d" % [tag, s[0], k])
			get_viewport().disable_3d = true
			exhaust._flames.clear()
			exhaust._puffs.clear()
		car.freeze = false
	if "marks" in only:
		car.assists = false
		car.gas = 1.0                       # away with spinning wheels
		await _for(2.2)
		await _go(75, -45)
		car.gas = 0.0
		car.handbrake = 1.0
		car.steer = 0.5
		await _for(1.2)
		car.handbrake = 0.0
		car.steer = 0.0
		car.brake = 1.0
		await _for(1.5)
		await _go(70, -5)
		car.gas = 0.0
		car.assists = true
		car.brake = 1.0
		await _for(2.5)
		car.freeze = true
		get_viewport().disable_3d = false
		for v: Array in [["far", Vector3(4, 4.5, 14), Vector3(1, 0, -12)], ["near", Vector3(3.2, 1.5, -2), Vector3(1.6, 0, -6.5)], ["slide", Vector3(4, 7, -46), Vector3(2, 0, -62)]]:
			_view(v[1], v[2])
			await get_tree().process_frame
			await _shot("%s_marks_%s" % [tag, v[0]])
		print("%d pieces" % marks.pieces.size())
	get_tree().quit()
