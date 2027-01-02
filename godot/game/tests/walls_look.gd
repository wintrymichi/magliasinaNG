extends Node3D
## The walls along the roads on bare boxes, without a map: every kind of shaders/roadwall.gdshaderinc, and what old packs show by the place.
##   xvfb-run godot --path godot/game res://tests/walls_look.tscn -- --out=/tmp/walls.png

const NAMES := ["mp_wall_stone_blocks", "mp_wall_stone_rubble", "mp_wall_stone_dry", "mp_wall_stone_boulders",
		"mp_wall_concrete_boards", "mp_wall_concrete_panels", "mp_wall_concrete_ribs", "mp_wall_concrete_worn", "mp_wall_stone", "mp_wall_concrete"]


## A wall `long` m along x with the uv of the map: metres along it and height, by the tile of its material.
func _wall(name_: String, at: Vector3, long: float, high: float) -> void:
	var tile := 4.0 if name_.contains("concrete") else 3.0
	for top in [false, true]:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var q := [Vector3(0, high, 0), Vector3(long, high, 0), Vector3(long, high, -0.5), Vector3(0, high, -0.5)] if top else [Vector3(0, 0, 0), Vector3(long, 0, 0), Vector3(long, high, 0), Vector3(0, high, 0)]
		for i in [0, 2, 1, 0, 3, 2]:
			st.set_normal(Vector3.UP if top else Vector3.BACK)
			st.set_uv(Vector2(q[i].x + at.x, -(q[i].y + at.y)) / tile)
			st.add_vertex(q[i])
		st.generate_tangents()
		var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.position = at
		var m := ShaderMaterial.new(); m.shader = load("res://shaders/world_opaque.gdshader")
		var full: String = name_ + ("_top" if top and name_.count("_") == 2 else "")
		m.set_shader_parameter("surface", Surfaces.kind_of(full))
		Surfaces.renew(m, full)
		mi.material_override = m
		add_child(mi)


func _ready() -> void:
	Surfaces.setup()
	RenderingServer.global_shader_parameter_set("surface_on", 1.0)
	var out := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
	for i in NAMES.size():
		if i < 8: _wall(NAMES[i], Vector3(i % 4 * 13.0, 0, -(i / 4) * 9.0 + 0.0) + Vector3(0, i / 4 * 4.5, 0), 12.4, 3.6)
		else: _wall(NAMES[i], Vector3(-40, 9.5 + (i - 8) * 4.5, -18 - (i - 8) * 6), 260, 3.2)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-42, 38, 0); sun.light_energy = 2.6; sun.light_color = Color(1, 0.95, 0.86); add_child(sun)
	var env := WorldEnvironment.new(); env.environment = Environment.new(); add_child(env)
	env.environment.background_mode = Environment.BG_COLOR; env.environment.background_color = Color(0.55, 0.68, 0.85)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.environment.ambient_light_color = Color(0.62, 0.70, 0.85); env.environment.ambient_light_energy = 0.55
	env.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	var c := Camera3D.new(); add_child(c); c.fov = 50; c.position = Vector3(25.5, 8.5, 24); c.look_at(Vector3(25.5, 7.6, -8)); c.make_current()
	for k in 4: await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out if out != "" else "user://walls.png")
	get_tree().quit()
