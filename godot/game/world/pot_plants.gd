class_name PotPlants
## The shrub in the packages' planters is a smooth green ball. It is taken out of the mesh, and leaves from the game's own shrubs
## (res://trees) are put in its place, with earth under them. The mesh itself is changed, so everything that goes by its name
## (solids, breaking, sounds) still finds it.

const MODEL := "res://trees/mesh/laurel_a_2.res"
const LEAVES := "res://trees/textures/leaf_chestnut.webp"
const EARTH := Color(0.20, 0.15, 0.11)
const LOOK := Color(0.62, 0.78, 0.66)            ## as TreeLibrary's laurel

static var _lock := Mutex.new()
static var _leaves: Array = []                   # arrays of the leaves of MODEL
static var _mat: ShaderMaterial


static func is_one(path: String) -> bool:
	var n := path.get_file()
	return "planter" in n or "tree_pot" in n


## On a worker thread, before the mesh is shown.
static func dress(mesh: Mesh) -> void:
	var m := mesh as ArrayMesh
	if m == null or not is_one(m.resource_path):
		return
	_lock.lock()
	if not m.has_meta("dressed"):
		m.set_meta("dressed", true)
		_dress(m)
	_lock.unlock()


static func _dress(m: ArrayMesh) -> void:
	if m.get_surface_count() != 1:
		return
	var a := m.surface_get_arrays(0)
	var colours: Variant = a[Mesh.ARRAY_COLOR]
	if colours == null or a[Mesh.ARRAY_INDEX] == null:
		return
	var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var ball := AABB()
	var pot := AABB()
	var any := false
	var stone := false
	for i in points.size():
		var c: Color = colours[i]
		if c.g > c.r * 1.2 and c.g > c.b * 1.2:
			ball = ball.expand(points[i]) if any else AABB(points[i], Vector3.ZERO)
			any = true
		else:
			pot = pot.expand(points[i]) if stone else AABB(points[i], Vector3.ZERO)
			stone = true
	if not any or not stone:
		return
	var mat := m.surface_get_material(0)
	var left := PackedInt32Array()
	var old: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for i in range(0, old.size(), 3):
		var c: Color = colours[old[i]]
		if not (c.g > c.r * 1.2 and c.g > c.b * 1.2):
			left.append_array([old[i], old[i + 1], old[i + 2]])
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in left:
		st.set_color(colours[i])
		st.set_normal(a[Mesh.ARRAY_NORMAL][i])
		st.set_uv(a[Mesh.ARRAY_TEX_UV][i])
		st.add_vertex(points[i])
	_earth(st, pot, points.size() > 80)
	st.index()
	st.generate_tangents()
	var pot_arrays := st.commit_to_arrays()
	if a[Mesh.ARRAY_CUSTOM0] is PackedByteArray:              # the row of its material
		var row := PackedInt32Array()
		row.resize(pot_arrays[Mesh.ARRAY_VERTEX].size())
		row.fill((a[Mesh.ARRAY_CUSTOM0] as PackedByteArray).decode_s32(0))
		pot_arrays[Mesh.ARRAY_CUSTOM0] = row.to_byte_array()
	var tall := maxf(ball.end.y - pot.end.y, pot.size.z * 0.55)
	var leaves := _leaves_in(AABB(Vector3(pot.position.x, pot.end.y - 0.02, pot.position.z), Vector3(pot.size.x, tall, pot.size.z)))
	m.clear_surfaces()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, pot_arrays, [], {}, MeshFile.flags(pot_arrays))
	m.surface_set_material(0, mat)
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, leaves)
	m.surface_set_material(1, _mat)


## Earth inside the rim, round in a round pot.
static func _earth(st: SurfaceTool, pot: AABB, round_one: bool) -> void:
	var c := pot.get_center()
	var r := Vector2(pot.size.x, pot.size.z) * 0.5 - Vector2.ONE * minf(0.07, pot.size.x * 0.08)
	var y := pot.end.y + 0.006
	var n := 12 if round_one else 4
	for k in n:
		var p := [Vector3(c.x, y, c.z)]
		for e in [k, k + 1]:
			var d := Vector2.from_angle(e * TAU / n + PI / 4.0) * (1.0 if round_one else sqrt(2.0)) * r
			p.append(Vector3(c.x + d.x, y, c.z + d.y))
		for v: Vector3 in p:
			st.set_color(EARTH)
			st.set_normal(Vector3.UP)
			st.set_uv(Vector2(v.x, v.z))
			st.add_vertex(v)


## Shrubs side by side that fill the box, each turned another way; the leaves have two sides.
static func _leaves_in(box: AABB) -> Array:
	if _leaves.is_empty():
		_leaves = (load(MODEL) as Mesh).surface_get_arrays(1)
		_mat = ShaderMaterial.new()
		_mat.shader = load("res://shaders/world_scissor.gdshader")
		_mat.set_shader_parameter("albedo_tex", load(LEAVES))
		_mat.set_shader_parameter("vertex_colour", true)
		_mat.set_shader_parameter("roughness_k", 0.7)
		_mat.set_shader_parameter("cutoff", 0.45)
	var from: PackedVector3Array = _leaves[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = _leaves[Mesh.ARRAY_NORMAL]
	var uv: PackedVector2Array = _leaves[Mesh.ARRAY_TEX_UV]
	var shade: PackedColorArray = _leaves[Mesh.ARRAY_COLOR]
	var index: PackedInt32Array = _leaves[Mesh.ARRAY_INDEX]
	var many := clampi(ceili(box.size.x / box.size.z - 0.1), 1, 3)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in many:
		var turn := Basis(Vector3.UP, 0.4 + k * 2.2)
		var all := AABB(turn * from[0], Vector3.ZERO)
		for p in from:
			all = all.expand(turn * p)
		var wide := box.size.x / many
		var part := AABB(box.position + Vector3(k * wide - wide * 0.12, 0, 0), Vector3(wide * 1.24, box.size.y * [1.0, 0.86, 0.95][k], box.size.z))
		part = part.intersection(box)
		for i in from.size():
			var s := lerpf(0.6, 1.25, shade[i].r)
			st.set_color(Color(LOOK.r * s, LOOK.g * s, LOOK.b * s))
			st.set_normal(turn * normals[i])
			st.set_uv(uv[i])
			st.add_vertex(part.position + (turn * from[i] - all.position) / all.size * part.size)
		for i in range(0, index.size(), 3):
			for e in [0, 1, 2, 0, 2, 1]:
				st.add_index(k * from.size() + index[i + e])
	st.generate_tangents()
	return st.commit_to_arrays()
