extends Node3D
## The rails of godot/rails in a row, drawn in seconds, without a zone: for work on the models.
##   xvfb-run godot --path godot/game res://tests/rails_look.tscn -- --out=<folder>

const VIEWS := {"drive": [Vector3(-3.4, 1.5, 9.0), Vector3(0.6, 0.4, -6)], "near": [Vector3(-1.6, 1.15, 1.6), Vector3(0.1, 0.5, -0.6)],
		"end": [Vector3(-2.0, 1.3, 13.0), Vector3(0, 0.5, 11.3)], "back": [Vector3(2.0, 1.4, 3.0), Vector3(0, 0.5, 0.0)],
		"bars": [Vector3(-7.5, 1.4, 4.5), Vector3(-9.6, 0.5, 0)], "pipes": [Vector3(-16.0, 1.4, 4.0), Vector3(-13.6, 0.5, 0)]}


func _ready() -> void:
	RoadRails.setup()
	# along z: local x is the scene's -z, the front (+z) looks to -x
	var b := Basis(Vector3(0, 0, -1), Vector3.UP, Vector3(-1, 0, 0))
	for i in range(-2, 12):
		_put("guardrail", b, Vector3(0, 0, 5.6 - i * 2.8 - 1.0))
	_put("guardrail_end_cw", b, Vector3(0, 0, 11.7))
	for i in 20:
		_put("railing_bars", b, Vector3(-9.6, 0, 10 - i * 2.0))
		_put("railing_pipes", b, Vector3(-13.6, 0, 10 - i * 2.0))
	_slab(Vector3(60, 0.1, 80), Vector3(-5, -0.05, -10), Color(0.10, 0.10, 0.105))
	_slab(Vector3(0.25, 0.14, 80), Vector3(-0.35, 0.07, -10), Color(0.45, 0.44, 0.42))
	_slab(Vector3(8, 0.2, 80), Vector3(4.2, -0.02, -10), Color(0.10, 0.16, 0.05))
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -60, 0)
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_SKY
	we.environment.sky = Sky.new()
	we.environment.sky.sky_material = ProceduralSkyMaterial.new()
	we.environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	we.environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	add_child(we)
	var cam := Camera3D.new()
	cam.fov = 55
	add_child(cam)
	get_window().size = Vector2i(1280, 720)
	get_viewport().msaa_3d = Viewport.MSAA_4X
	for v: String in VIEWS:
		cam.look_at_from_position(VIEWS[v][0], VIEWS[v][1])
		for i in 6:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/rails_%s.png" % [Game.option("out", "/tmp"), v])
	get_tree().quit()


func _put(model: String, b: Basis, at: Vector3) -> void:
	var i := MeshInstance3D.new()
	i.mesh = load("res://rails/mesh/%s_0.res" % model)
	i.transform = Transform3D(b, at)
	add_child(i)


func _slab(size: Vector3, at: Vector3, c: Color) -> void:
	var i := MeshInstance3D.new()
	i.mesh = BoxMesh.new()
	i.mesh.size = size
	i.position = at
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.9
	i.material_override = m
	add_child(i)
