extends Node3D
## Pictures of a motorbike with its rider on a grey plane, ridden by the real physics: standing, in a bend, a wheelie, a stoppie, a fall.
##   xvfb-run godot --path . res://tests/bike_look.tscn -- --bike=Gekko --out=/tmp/pic [--only=bend,wheelie]

var car := Car.new()
var mover: BikeMover
var body: BikeBody
var rider: BikeRider
var cam := Camera3D.new()
var out := "/tmp"


func _ready() -> void:
	out = Game.option("out", out)
	var spec: BikeSpec = null
	for s in BikeSpec.bikes():
		if Game.option("bike", "Gekko").to_lower() in s.name.to_lower():
			spec = s
	RenderingServer.render_loop_enabled = false
	_stage()
	add_child(car)
	mover = BikeMover.new(spec)
	mover.take(car)
	body = BikeBody.new(spec)
	add_child(body)
	rider = BikeRider.new()
	body.add_child(rider)
	mover.fell.connect(func(why: String, v: Vector3) -> void:
		print("fell: ", why)
		rider.let_go(v, car.angular_velocity * 0.6, self))
	add_child(cam)
	cam.make_current()
	var only := Game.option("only", "side,front,back,bend,wheelie,stoppie,fall,tuck").split(",")
	for n in only:
		rider.take_back(body)
		mover.aid = true
		car.abs_aid = true
		for k: String in ["gas", "brake", "steer", "handbrake"]:
			car.set(k, 0.0)
		mover.tilt = 0.0
		car.place(Vector3.ZERO, 0.0)
		await _for(0.3)
		await call("_" + n)
	get_tree().quit()


func _stage() -> void:
	var e := Environment.new()
	e.background_mode = Environment.BG_SKY
	e.sky = Sky.new()
	var m := ProceduralSkyMaterial.new()
	m.ground_bottom_color = Color(0.35, 0.35, 0.36)
	e.sky.sky_material = m
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.ssao_enabled = true
	var we := WorldEnvironment.new()
	we.environment = e
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.8, 0.9, 0)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 30.0
	add_child(sun)
	var ground := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	ground.add_child(cs)
	var mi := MeshInstance3D.new()
	mi.mesh = PlaneMesh.new()
	mi.mesh.size = Vector2(2000, 2000)
	var g := StandardMaterial3D.new()
	g.albedo_color = Color(0.22, 0.22, 0.23)
	g.roughness = 0.9
	mi.material_override = g
	ground.add_child(mi)
	add_child(ground)


func _for(s: float) -> void:
	for i in roundi(s * Engine.physics_ticks_per_second):
		await get_tree().physics_frame
		body.global_transform = car.global_transform
		if not rider.thrown():
			rider.pose(mover, body, 1.0 / Engine.physics_ticks_per_second)


func _shot(n: String, from: Vector3, look := Vector3(0, 0.75, 0), fov := 32.0) -> void:
	var hold := get_tree()
	body.global_transform = car.global_transform
	body.pose(mover)
	if rider.thrown():
		rider.show_thrown()
	else:
		rider.pose(mover, body, 0.0)
	var b := Basis(Vector3.UP, car.global_basis.get_euler().y)
	cam.global_position = car.global_position + b * from
	cam.look_at(car.global_position + b * look)
	cam.fov = fov
	hold.paused = true
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/look_%s.png" % [out, n])
	hold.paused = false
	RenderingServer.render_loop_enabled = false        # nothing is drawn between two pictures; needs --fixed-fps


func _to(kmh: float) -> void:
	car.gas = 1.0
	for i in 2400:
		await _for(1.0 / 120.0)
		if car.speed * 3.6 > kmh:
			break
	car.gas = 0.15


func _side() -> void:
	await _shot("side", Vector3(-6.5, 0.9, 0.0))


func _front() -> void:
	await _shot("front", Vector3(-3.2, 1.3, -4.4))


func _back() -> void:
	await _shot("back", Vector3(2.8, 1.7, 4.4))


func _bend() -> void:
	await _to(65)
	car.steer = 1.0
	car.gas = 0.35
	await _for(1.6)
	await _shot("bend", Vector3(1.6, 0.9, -5.5))
	await _shot("bend_back", Vector3(-0.6, 1.3, 5.6))


func _tuck() -> void:
	await _to(128)
	car.gas = 1.0
	await _for(1.0)
	await _shot("tuck", Vector3(-6.0, 1.0, -2.0))


func _wheelie() -> void:
	await _to(30)
	mover.tilt = 1.0
	car.gas = 1.0
	await _for(1.9)
	await _shot("wheelie", Vector3(-6.5, 1.1, -1.5), Vector3(0, 0.95, 0))


func _stoppie() -> void:
	await _to(65)
	car.gas = 0.0
	mover.tilt = -1.0
	car.brake = 1.0
	await _for(1.5)
	await _shot("stoppie", Vector3(-6.5, 1.1, -1.5), Vector3(0, 0.95, 0))


func _fall() -> void:
	await _to(60)
	mover.aid = false
	car.abs_aid = false
	car.steer = 1.0
	await _for(1.0)
	car.brake = 1.0
	for i in 400:
		await _for(1.0 / 120.0)
		if rider.thrown():
			break
	for k in 3:
		await _for([0.12, 0.35, 1.9][k])
		await _shot("fall_%d" % k, Vector3(3.0, 2.2, 6.0), Vector3(0, 0.3, -1.0), 50.0)
	print("rider %.2f m/s, %s from the bike" % [rider.speed(), rider.parts.chest.global_position - car.global_position])
