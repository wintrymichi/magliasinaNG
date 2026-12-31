extends "res://tests/damage_test.gd"
## Pictures of what crashes do to a car, by day under a sky. Needs a display.
##   godot --fixed-fps 120 --path godot/game res://tests/damage_look.tscn -- --out=<folder> [--car=0|1|2]

const EYES := {"front": Vector3(-3.7, 1.5, -5.0), "rear": Vector3(3.7, 1.7, 5.0), "side": Vector3(-6.6, 1.4, -0.3), "above": Vector3(-2.4, 3.4, -4.2), "chase": Vector3(0, 2.6, 6.2),
		"nose": Vector3(0, 1.3, -6.2)}


func _views(what: String) -> void:
	for v: String in EYES:
		await _shot("%s%s_%s" % [Game.option("car", "0"), what, v], EYES[v])


func _ready() -> void:
	seed(5)
	RenderingServer.render_loop_enabled = false
	var g := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	g.add_child(cs)
	add_child(g)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 30.0
	add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_SKY
	we.environment.sky = Sky.new()
	we.environment.sky.sky_material = ProceduralSkyMaterial.new()
	we.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	we.environment.ssao_enabled = true
	add_child(we)
	var fl := MeshInstance3D.new()
	fl.mesh = PlaneMesh.new()
	fl.mesh.size = Vector2(300, 300)
	fl.material_override = CarBody._mat(Color(0.3, 0.3, 0.31), 0.9, 0)
	add_child(fl)
	cam.fov = 40
	add_child(cam)
	cam.make_current()
	car.spec = CarSpec.all()[int(Game.option("car", "0"))]
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	add_child(car)
	add_child(body)
	body.fit(car.spec)
	damage = CarDamage.new(car, body)
	add_child(damage)
	await _go(Vector3.ZERO)
	await _views("a_whole")

	await _go(Vector3(0, 0, -14.0))
	_solid(_box(Vector3(12, 3, 1)), Vector3(0, 1.5, -11))
	await _steps(700)      # what came off has come to rest
	await _views("b_wall")

	await _go(Vector3(0, 0, -8.0))
	var post := CylinderShape3D.new()
	post.radius = 0.12
	post.height = 5.0
	_solid(post, Vector3(0.45, 2.5, -8))
	await _steps(200)
	await _views("c_pole")

	await _go(Vector3(-7.0, 0, 0))
	_solid(post, Vector3(-4.0, 2.5, 0.0))
	await _steps(260)
	await _views("d_side")

	# as in a real drive: a dozen knocks, none of them hard, all round
	await _go(Vector3.ZERO)
	for k in 14:
		var side := -1.0 if k % 2 else 1.0
		var at: Array = [[Vector3(-0.7, 0.5, -2.1), Vector3(0.1, 0.5, -2.15), Vector3(0, 0, 1)], [Vector3(0.88 * side, 0.5, -1.2), Vector3(0.9 * side, 0.5, 0.6), Vector3(-side, 0, 0)],
				[Vector3(-0.6, 0.6, 2.1), Vector3(0.6, 0.6, 2.1), Vector3(0, 0, -1)]][k % 3]
		for i in 6:
			damage._on_blow(at[0], at[1], at[2] * randf_range(1.9, 2.8) if i < 2 else at[2] * 0.8)
			await _steps(1)
		await _steps(70)
	await _views("e_knocks")
	print("done, broken: ", damage.broken.keys())
	get_tree().quit()
