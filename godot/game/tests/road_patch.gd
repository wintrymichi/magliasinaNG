extends Node3D
## A piece of road with a line, a gutter and a kerb, drawn in seconds: for work on shaders/detail.gdshaderinc without a zone. Saves one
## picture a view into <out>.
##   xvfb-run godot --path godot/game res://tests/road_patch.tscn -- --out=<folder> [--pictures=<folder with the pictures of a package>]

const VIEWS := {"drive": [Vector3(0, 2.6, 6.0), Vector3(0, 0.6, -6.0)], "near": [Vector3(1.2, 1.5, 2.0), Vector3(2.6, 0, -1.2)],
		"far": [Vector3(0, 6.0, 14.0), Vector3(0, 0, -25.0)], "top": [Vector3(0, 9, -11.9), Vector3(0, 0, -12)], "setts": [Vector3(0, 2.6, -27), Vector3(0, 0, -40)], "cobbles": [Vector3(0, 2.6, -57), Vector3(0, 0, -70)], "setts_up": [Vector3(0, 9, -42.9), Vector3(0, 0, -43)], "leaves": [Vector3(3.1, 1.1, -5), Vector3(3.75, 0, -6.4)], "chase": [Vector3(0.5, 2.6, -14), Vector3(0.5, 0.4, -26)]}

var pictures := ""


func _picture(f: String) -> Texture2D:
	if not FileAccess.file_exists(pictures + "/" + f): return null
	var im := Image.load_from_file(pictures + "/" + f)
	im.generate_mipmaps()
	return ImageTexture.create_from_image(im)


func _piece(size: Vector2, at: Vector3, shader: String, name_: String, albedo: String, normal := "", orm := "", metres := 4.0) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
		st.set_normal(Vector3.UP)
		st.set_color(Color.WHITE)
		st.set_uv(Vector2(c.x - 5.0 if at.x < 0 else 1.0 - c.x, c.y * 100) if metres == 0.0 else Vector2(c.x * size.x, c.y * size.y) / metres)
		st.add_vertex(at + Vector3((c.x - 0.5) * size.x, 0, (c.y - 0.5) * size.y))
	st.generate_tangents()
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % shader)
	m.set_shader_parameter("surface", Surfaces.kind_of(name_))
	m.set_shader_parameter("made", Surfaces.AGES.get(name_, 0))
	var t: Vector3 = Surfaces.TONES.get(name_, Vector3.ONE)
	m.set_shader_parameter("tint", Color(t.x, t.y, t.z).linear_to_srgb())
	m.set_shader_parameter("albedo_tex", _picture(albedo))
	if normal:
		m.set_shader_parameter("normal_tex", _picture(normal))
		m.set_shader_parameter("has_normal", true)
	if orm:
		m.set_shader_parameter("orm_tex", _picture(orm))
		m.set_shader_parameter("has_orm", true)
	var i := MeshInstance3D.new()
	i.mesh = st.commit()
	i.material_override = m
	add_child(i)


func _ready() -> void:
	var out := "/tmp"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--pictures="): pictures = a.substr(11)
	Surfaces.setup()
	RenderingServer.global_shader_parameter_set("surface_on", 1.0)
	_piece(Vector2(8, 120), Vector3(0, 0, -30), "world_opaque", "mp_road_asphalt", "asphalt_albedo.png", "asphalt_normal.png", "asphalt_orm.png")
	_piece(Vector2(0.15, 30), Vector3(-1.6, 0.005, -12), "world_opaque", "mp_road_paint", "white.png")
	_piece(Vector2(0.55, 120), Vector3(3.725, 0.004, -30), "world_blend", "mp_wear_gutter", "white.png", "", "", 0.0)
	_piece(Vector2(0.55, 120), Vector3(-3.725, 0.004, -30), "world_blend", "mp_wear_edge", "white.png", "", "", 0.0)
	_piece(Vector2(0.16, 120), Vector3(4.08, 0.01, -30), "world_opaque", "mp_kerb_stone", "t_kerb_stone_b_5f113155.png")
	_piece(Vector2(3, 120), Vector3(5.66, 0.01, -30), "world_opaque", "mp_walk_slab", "t_slab_b_b9f101b3.png", "t_slab_nm_02976635.png", "t_slab_r_0b6cec84.png", 6.0)
	_piece(Vector2(8, 30), Vector3(0, 0.02, -43), "world_opaque", "mp_road_sett", "sett_albedo.png", "sett_normal.png", "sett_orm.png", 2.0)
	_piece(Vector2(8, 30), Vector3(0, 0.02, -73), "world_opaque", "mp_road_cobble", "cobble_albedo.png", "cobble_normal.png", "cobble_orm.png", 2.0)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 35, 0)
	sun.light_energy = 2.0
	sun.shadow_enabled = true
	add_child(sun)
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.45, 0.6, 0.85)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.8, 0.86, 0.95)
	e.ambient_light_energy = 0.35
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.tonemap_exposure = 1.5
	var w := WorldEnvironment.new()
	w.environment = e
	add_child(w)
	var c := Camera3D.new()
	c.fov = 60
	add_child(c)
	c.make_current()
	get_window().size = Vector2i(1280, 720)
	for v: String in VIEWS:
		c.look_at_from_position(VIEWS[v][0], VIEWS[v][1], Vector3.FORWARD if v == "top" else Vector3.UP)
		for k in 4: await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out + "/patch_%s.png" % v)
	get_tree().quit()
