extends Node
## Drives the car into things on a plane and looks at what breaks; needs no map. With --out= pictures (needs a display).
##   godot --headless --fixed-fps 120 --path godot/game res://tests/damage_test.tscn
##   xvfb-run godot --fixed-fps 120 --path godot/game res://tests/damage_test.tscn -- --out=<folder>
## --stub=1 hangs simple parts (bonnet, doors, lamps...) on a body that has none by those names.

var car := Car.new()
var body := CarBody.new()
var damage: CarDamage
var bad := 0
var cam := Camera3D.new()
var things := []


func _ok(what: String, ok: bool, value: Variant = "") -> void:
	print("%s %s  %s" % ["ok   " if ok else "FAIL ", what, value])
	bad += 0 if ok else 1


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


func _process(dt: float) -> void:
	body.global_transform = car.global_transform
	body.pose(car)
	if damage:
		damage.update(dt)


func _solid(shape: Shape3D, at: Vector3) -> StaticBody3D:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = shape
	b.add_child(cs)
	b.collision_layer = Car.FIXED
	b.position = at
	add_child(b)
	var mi := MeshInstance3D.new()
	mi.mesh = BoxMesh.new() if shape is BoxShape3D else CylinderMesh.new()
	if shape is BoxShape3D:
		mi.mesh.size = shape.size
	else:
		mi.mesh.top_radius = shape.radius
		mi.mesh.bottom_radius = shape.radius
		mi.mesh.height = shape.height
	mi.visible = shape is CylinderShape3D       # the wall would be in the way of the picture
	b.add_child(mi)
	things.append(b)
	return b


func _box(size: Vector3) -> BoxShape3D:
	var b := BoxShape3D.new()
	b.size = size
	return b


## Puts the car down whole and lets it go at `v` (m/s, in the car's axes).
func _go(v: Vector3) -> void:
	for b: Node in things:
		b.free()
	things.clear()
	car.gas = 0.0
	car.brake = 0.0
	car.place(Vector3(0, 0.05, 0), 0.0)
	await _steps(60)
	car.linear_velocity = v
	for w in car.wheels:
		w.spin = -v.z / w.radius


func _shot(file: String, from: Vector3) -> void:
	if Game.option("out") == "":
		return
	RenderingServer.render_loop_enabled = true
	var t := car.global_transform
	cam.look_at_from_position(t * from, t * Vector3(0, 0.6, 0))
	for i in 3:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out"), file])
	RenderingServer.render_loop_enabled = false      # only the pictures are drawn; needs --fixed-fps


func _panel(file: String, size: Vector3, hinge: Vector3, mid: Vector3, mat: Material, parent: Node3D = null) -> Node3D:
	var n := Node3D.new()
	n.name = file
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	b.subdivide_width = int(size.x / 0.08)
	b.subdivide_height = int(size.y / 0.08)
	b.subdivide_depth = int(size.z / 0.08)
	mi.mesh = b
	mi.material_override = mat
	mi.position = mid
	n.add_child(mi)
	n.position = hinge
	(parent if parent else body).add_child(n)
	return n


func _stub() -> void:
	var paint: Material = body._mats.paint
	_panel("bonnet", Vector3(1.25, 0.02, 0.85), Vector3(0, 0.98, -0.95), Vector3(0, -0.05, -0.45), paint)
	_panel("boot", Vector3(1.0, 0.5, 0.03), Vector3(0, 1.28, 1.85), Vector3(0, -0.25, 0.12), paint)
	_panel("bumper_front", Vector3(1.5, 0.22, 0.12), Vector3(0, 0.45, -2.05), Vector3.ZERO, body._mats.trim)
	for s: float in [-1.0, 1.0]:
		var k := "l" if s < 0 else "r"
		var d := _panel("door_f" + k, Vector3(0.03, 0.6, 0.95), Vector3(0.90 * s, 0.6, -0.75), Vector3(0, 0, 0.5), paint)
		_panel("window_f" + k, Vector3(0.01, 0.3, 0.7), Vector3(-0.08 * s, 0.5, 0.5), Vector3.ZERO, body._mats.glass, d)
		_panel("mirror_" + k, Vector3(0.18, 0.11, 0.09), Vector3(0.98 * s, 1.03, -0.62), Vector3.ZERO, paint)
		_panel("headlight_" + k, Vector3(0.28, 0.09, 0.05), Vector3(0.57 * s, 0.64, -2.02), Vector3.ZERO, body._mats.lamp)
		_panel("taillight_" + k, Vector3(0.25, 0.13, 0.05), Vector3(0.6 * s, 0.82, 2.01), Vector3.ZERO, body.brake_lights)


func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var g := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	g.add_child(cs)
	add_child(g)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_COLOR
	we.environment.background_color = Color(0.55, 0.63, 0.72)
	we.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	we.environment.ambient_light_color = Color(0.6, 0.65, 0.7)
	add_child(we)
	var fl := MeshInstance3D.new()
	fl.mesh = PlaneMesh.new()
	fl.mesh.size = Vector2(200, 200)
	fl.material_override = CarBody._mat(Color(0.3, 0.3, 0.31), 0.9, 0)
	add_child(fl)
	cam.fov = 34
	add_child(cam)
	cam.make_current()
	var which := Game.option("car", "0")       # a number or a name of the garage
	car.spec = CarSpec.all()[int(which)] if which.is_valid_int() else Garage.find(which)
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	add_child(car)
	add_child(body)
	if body.has_method("fit"):
		body.call("fit", car.spec)
	if Game.option("stub") == "1":
		_stub()
	damage = CarDamage.new(car, body)
	add_child(damage)
	var whole := 0
	for p: String in CarDamage.PARTS.keys() + CarDamage.LAMPS + CarDamage.PANES:
		whole += 1 if body.find_child(p, true, false) else 0
	print("parts of this body: %d of %d" % [damage._parts.size(), CarDamage.PARTS.size() + 10])
	var seen := []
	car.struck.connect(func(on: Object, j: Vector3, _at: Vector3) -> void: seen.append([on, j.length()]))

	await _go(Vector3(0, 0, -2.0))
	_solid(_box(Vector3(12, 3, 1)), Vector3(0, 1.5, -4))
	await _steps(180)
	_ok("7 km/h into a wall: hardly a mark", damage.cage.at(Vector3(0, 0.6, -2.0)).length() < 0.06, damage.cage.at(Vector3(0, 0.6, -2.0)))
	_ok("and it drives as before", not damage.hurt)

	seen.clear()
	await _go(Vector3(0, 0, -15.0))
	var wall := _solid(_box(Vector3(12, 3, 1)), Vector3(0, 1.5, -12))
	await _steps(150)
	var deep := damage.cage.at(Vector3(0, 0.6, -2.0)).z
	_ok("54 km/h into a wall: the nose is pushed in (m)", deep > 0.25 and deep < 0.62, deep)
	_ok("the cabin holds", damage.cage.at(Vector3(0, 0.9, 0.5)).length() < 0.12, damage.cage.at(Vector3(0, 0.9, 0.5)).length())
	_ok("the wall was told, about 1290 kg x 15 m/s", seen.any(func(s: Array) -> bool: return s[0] == wall and s[1] > 14000.0 and s[1] < 26000.0),
			seen.map(func(s: Array) -> int: return int(s[1])).max())
	_ok("engine and steering suffer", damage.hurt and car.engine.health < 0.9, car.engine.health)
	print("   broken: ", damage.broken.keys())
	await _shot("wall", Vector3(-4.6, 1.9, -5.6))
	car.engine.shift_to(-1)
	car.brake = 1.0
	await _steps(240)
	_ok("it can still drive away backwards (m/s)", car.speed < -1.5, car.speed)

	await _go(Vector3(0, 0, -13.0))
	_ok("a new start: as new", damage.broken.is_empty() and not damage.hurt and damage.cage.at(Vector3(0, 0.6, -2.0)) == Vector3.ZERO
			and body.find_children("*", "Node3D", true, false).size() > 0 and car.engine.health == 1.0)
	var post := CylinderShape3D.new()
	post.radius = 0.12
	post.height = 5.0
	_solid(post, Vector3(0.35, 2.5, -10))
	await _steps(140)
	var hit_side := damage.cage.at(Vector3(0.4, 0.6, -2.0)).z
	var other := damage.cage.at(Vector3(-0.75, 0.6, -2.0)).z
	_ok("a pole makes a notch: deep there, less beside it", hit_side > other * 1.5 and hit_side > 0.2, [hit_side, other])
	await _shot("pole", Vector3(3.8, 2.0, -5.8))
	await _shot("pole_rear", Vector3(1.6, 1.4, 4.6))

	await _go(Vector3(10.5, 0, 0))
	_solid(post, Vector3(4.0, 2.5, 0.1))
	await _steps(140)
	_ok("sideways into a pole", damage.cage.at(Vector3(0.88, 0.6, 0.1)).x < -0.1, damage.cage.at(Vector3(0.88, 0.6, 0.1)))
	await _shot("side", Vector3(6.0, 2.0, 2.0))

	await _go(Vector3(0, 0, -13.0))
	var weak := _solid(post, Vector3(0, 2.5, -10))
	var breaks := func(on: Object, _j: Vector3, _p: Vector3) -> void:
		if on == weak:
			car.give_back(0.8)
			weak.collision_layer = 0
	car.struck.connect(breaks)
	await _steps(100)
	car.struck.disconnect(breaks)
	_ok("a thing that breaks lets the car go on (m/s)", car.speed > 8.0, car.speed)
	_ok("and hurts it less", damage.cage.at(Vector3(0, 0.6, -2.0)).z < hit_side * 0.6, damage.cage.at(Vector3(0, 0.6, -2.0)).z)

	damage.set_mode(CarDamage.OFF)
	await _go(Vector3(0, 0, -15.0))
	_solid(_box(Vector3(12, 3, 1)), Vector3(0, 1.5, -12))
	await _steps(150)
	_ok("switched off: nothing breaks", damage.broken.is_empty() and damage.cage.at(Vector3(0, 0.6, -2.0)) == Vector3.ZERO)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
