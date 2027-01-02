extends Node3D
## Pictures of the tank on a grey plane, driven by the real physics: standing, close, turning, with the gun to the side.
##   xvfb-run godot --fixed-fps 60 --path godot/game res://tests/tank_look.tscn -- --out=<folder> [--only=front,back,side,close,tracks,turn,step,shot]

const SHOTS := {"front": [Vector3(-7.5, 2.6, -9.5), 38.0], "back": [Vector3(7.0, 3.2, 10.0), 38.0], "side": [Vector3(-13.0, 1.6, 0.0), 36.0], "close": [Vector3(-3.6, 2.9, -2.9), 50.0],
	"tracks": [Vector3(-4.6, 0.9, -4.6), 40.0], "turn": [Vector3(7.0, 5.0, -9.0), 40.0], "step": [Vector3(-12.0, 1.8, -2.0), 40.0], "shot": [Vector3(-15.0, 2.6, -9.0), 48.0]}

var car := Car.new()
var mover: TankMover
var body: TankBody
var cam := Camera3D.new()


func _ready() -> void:
	var out := Game.option("out", "/tmp")
	_stage()
	add_child(car)
	var spec := Garage.find("Carro armato")
	car.spec = spec
	mover = TankMover.new(spec)
	mover.take(car)
	body = TankBody.new()
	add_child(body)
	body.repaint(spec.paint)
	body.set_lamps(false)
	add_child(cam)
	cam.make_current()
	for n in Game.option("only", ",".join(SHOTS.keys())).split(","):
		# undrawn while it drives; needs --fixed-fps
		RenderingServer.render_loop_enabled = false
		mover.gas = 0.0
		mover.steer = 0.0
		car.place(Vector3.ZERO, 0.0)
		await _for(1.0)
		body.aim(0.0, 0.0)
		match n:
			"turn":
				body.aim(-0.9, 0.12)
				mover.steer = 1.0
				await _for(1.5)
			"step":
				car.place(Vector3(0, 0, 29.0), 0.0)
				mover.gas = 0.6
				await _for(3.1)
			"back":
				body.aim(0.35, 0.05)
		var x := car.global_transform
		cam.global_position = x * (SHOTS[n][0] as Vector3)
		cam.fov = SHOTS[n][1]
		cam.look_at(x * Vector3(0, 1.1, -0.6 if n != "close" else 0.3))
		RenderingServer.render_loop_enabled = true
		if n == "shot":
			await _shot(out)
			continue
		for i in 5:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_jpg("%s/look_%s.jpg" % [out, n], 0.93)
		print("saved ", n)
	get_tree().quit()


## The shot without the game round it: fire, smoke and dust as TankGun makes them.
func _shot(out: String) -> void:
	if Daylight.soft_noise == null:          # as Daylight makes it
		var n := FastNoiseLite.new()
		n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		n.frequency = 0.06
		n.fractal_octaves = 4
		Daylight.soft_noise = Daylight._volume(n, 32)
	var smoke := TankSmoke.new()
	add_child(smoke)
	cam.look_at(Vector3(0, 1.8, -5.5))
	for i in 3:
		await get_tree().process_frame
	var m := body.muzzle()
	smoke.start(m, Vector3.ZERO, 0.0)
	mover.kick(-m.basis.z, m.origin, TankGun.KICK)
	for i in 100:
		var slid := maxf(TankGun.SLIDES - i / 60.0 * 0.55, 0.0)
		body.global_transform = car.global_transform
		body.roll(mover.run, mover.lift)
		body.aim(0.0, 0.0, slid)
		await get_tree().process_frame
		if i in [2, 6, 14, 30, 60, 99]:
			await RenderingServer.frame_post_draw
			get_window().get_texture().get_image().save_jpg("%s/look_shot_%02d.jpg" % [out, i], 0.93)


func _for(s: float) -> void:
	for i in roundi(s * Engine.physics_ticks_per_second):
		await get_tree().physics_frame
	body.global_transform = car.global_transform
	body.roll(mover.run, mover.lift)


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
	sun.rotation = Vector3(-0.8, -2.3, 0)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 40.0
	add_child(sun)
	_solid(WorldBoundaryShape3D.new(), PlaneMesh.new(), Vector3.ZERO)
	var b := BoxShape3D.new()
	b.size = Vector3(8, 0.7, 8)
	_solid(b, BoxMesh.new(), Vector3(0, 0.35, 14.0))


func _solid(shape: Shape3D, mesh: PrimitiveMesh, at: Vector3) -> void:
	var s := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = shape
	s.add_child(cs)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mesh.size = shape.size if shape is BoxShape3D else Vector2(2000, 2000)
	var g := StandardMaterial3D.new()
	g.albedo_color = Color(0.22, 0.22, 0.23)
	g.roughness = 0.9
	mi.material_override = g
	s.add_child(mi)
	s.position = at
	add_child(s)
