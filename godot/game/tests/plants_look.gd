extends Node3D
## Pictures of the hedges, the plants in pots and the cypresses, without a map: res://tests/plants_look.tscn -- --out=<folder> [--size=1920x1080]
## With --from and --pictures it then makes the flat pictures of the trees (tools/build_trees.gd) in the same start.

const VIEWS := {"hedges": [Vector3(0.5, 1.5, 7.0), Vector3(0.0, 0.9, 0.0), 62.0], "hedge_near": [Vector3(-5.6, 1.5, 3.2), Vector3(-7.4, 1.0, 0.0), 55.0],
	"pots": [Vector3(-3.0, 1.7, -14.6), Vector3(-3.0, 1.3, -20.0), 62.0], "tub": [Vector3(-5.6, 1.7, -17.2), Vector3(-6.5, 1.65, -20.0), 50.0],
	"cypress": [Vector3(24.0, 1.7, 14.0), Vector3(24.0, 4.8, -4.0), 55.0], "cypress_near": [Vector3(20.5, 1.7, 1.5), Vector3(19.0, 2.6, -4.0), 60.0]}


func _ready() -> void:
	_run.call_deferred()


func _put(path: String, xf: Array, kinds: Array, lod := Vector3.ZERO) -> void:
	var c := InstanceChunk.new()
	var src: ArrayMesh = ArrayMesh.new()
	src.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, BoxMesh.new().get_mesh_arrays())
	src.set_path_cache(path)
	c.mesh = src
	for t: Transform3D in xf:
		c.xf.append_array([t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x, t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y, t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z])
	c.kinds = PackedFloat32Array(kinds)
	c.lod = lod
	if not RoadPlants.dress(src):
		printerr("not ours: ", path)
	add_child(c)


func _run() -> void:
	var wh := Game.option("size", "1920x1080").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	TreeLibrary.setup()
	RoadPlants.setup()
	var day: Node = load("res://world/daylight.gd").new()
	add_child(day)
	day.hour = float(Game.option("hour", "15.5"))
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	ground.mesh.size = Vector2(600, 600)
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.30, 0.30, 0.29)
	ground.material_override = gm
	add_child(ground)
	var xf := []
	var kinds := []
	for k in 4:
		for i in 2:
			xf.append(Transform3D(Basis().scaled(Vector3.ONE * (0.55 if k == 3 else 1.0)), Vector3(-10.0 + k * 6.6 + i * (1.65 if k == 3 else 3.0), 0, 0)))
			kinds.append(k + [0.3, 0.6, 0.5, 0.4][k])
	_put("res://x/cypress_hedge_3m_0.res", xf, kinds)
	_put("res://x/cypress_hedge_3m_1.res", xf.map(func(t: Transform3D) -> Transform3D: return t.translated(Vector3(0, 0, -6))), kinds)
	var x := -6.5
	for n: String in ["prop_piazza_tree_pot_tub", "prop_piazza_tree_pot_camellia", "prop_piazza_tree_pot_oleander", "prop_piazza_planter"]:
		for l in 3:
			_put("res://x/%s_%d.res" % [n, l], [Transform3D(Basis(), Vector3(x, 0, -20 - 5 * l))], [])
		x += 2.4
	x = 19.0
	for v: int in TreeLibrary.by_species["cypress"]:
		for l in TreeLibrary.LEVELS:
			var m := MultiMesh.new()
			m.transform_format = MultiMesh.TRANSFORM_3D
			m.use_custom_data = true
			m.mesh = TreeLibrary.meshes[v][l]
			m.instance_count = 1
			m.set_instance_transform(0, Transform3D(Basis(), Vector3(x, 0, -4)))
			m.set_instance_custom_data(0, Color(0.37, TreeLibrary.SPANS[l], TreeLibrary.SPANS[l + 1], 0))
			var mi := MultiMeshInstance3D.new()
			mi.multimesh = m
			add_child(mi)
		x += 4.0
	var cam := Camera3D.new()
	add_child(cam)
	cam.make_current()
	for n: String in VIEWS:
		cam.fov = VIEWS[n][2]
		cam.look_at_from_position(VIEWS[n][0], VIEWS[n][1])
		for i in 40:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out"), n])
	if Game.option("from") != "" and Game.option("pictures") != "":
		add_child(load("res://tools/build_trees.tscn").instantiate())
	else:
		get_tree().quit()
