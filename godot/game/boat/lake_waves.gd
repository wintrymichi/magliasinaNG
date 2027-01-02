class_name LakeWaves
extends MeshInstance3D
## Real waves round the boat: a net of water that goes with it, drawn with the lake's own shader, in place of the flat lake
## (shader global lake_patch). It is fine in the middle and coarse outside, where the waves have faded out into the flat sheet.

const HALF := 320.0                    ## m
const SNAP := 8.0                      ## it moves by whole meshes of its coarsest part, so the points stay where they are

static var _net: ArrayMesh

var wake := BoatWake.new()
var off := false                       ## tests: the flat lake, to compare
var _mat := ShaderMaterial.new()
var _look := 0.0


func _init() -> void:
	top_level = true
	if _net == null:
		_net = _make()
	mesh = _net
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	layers = LakeMirror.WATER_LAYER
	_mat.shader = load("res://shaders/water.gdshader")
	# as build_pack.gd gives them to a lake
	_mat.set_shader_parameter("tint", Color(0.07, 0.17, 0.17))
	_mat.set_shader_parameter("clear_m", 3.0)
	_mat.set_shader_parameter("patch_on", true)
	_mat.set_shader_parameter("wake", wake.picture)
	var w := PackedVector4Array()
	var o := Lake.omega()
	for i in Lake.WAVES.size():
		var v: Vector3 = Lake.WAVES[i]
		w.append(Vector4(v.x * Lake.ROUND, v.y * Lake.ROUND, v.z, o[i]))
	_mat.set_shader_parameter("waves", w)
	material_override = _mat
	visible = false


func _exit_tree() -> void:
	hide_all()
	wake.free_all()


static func _make() -> ArrayMesh:
	var line := PackedFloat32Array()
	var x := 0.0
	while x <= HALF:
		line.append(x)
		x += 0.25 if x < 9.0 else (0.5 if x < 24.0 else (1.0 if x < 64.0 else (2.0 if x < 128.0 else 8.0)))
	var all := PackedFloat32Array()
	for i in range(line.size() - 1, 0, -1):
		all.append(-line[i])
	all.append_array(line)
	var n := all.size()
	var v := PackedVector3Array()
	v.resize(n * n)
	var normal := PackedVector3Array()
	normal.resize(n * n)
	normal.fill(Vector3.UP)
	var tangent := PackedFloat32Array()
	tangent.resize(n * n * 4)
	var uv := PackedVector2Array()
	uv.resize(n * n)
	for j in n:
		for i in n:
			v[j * n + i] = Vector3(all[i], 0, all[j])
			tangent[(j * n + i) * 4] = 1.0
			tangent[(j * n + i) * 4 + 3] = 1.0
	var index := PackedInt32Array()
	index.resize((n - 1) * (n - 1) * 6)
	var k := 0
	for j in n - 1:
		for i in n - 1:
			var a := j * n + i
			for q: int in [a, a + 1, a + n, a + 1, a + n + 1, a + n]:
				index[k] = q
				k += 1
	var s := []
	s.resize(Mesh.ARRAY_MAX)
	s[Mesh.ARRAY_VERTEX] = v
	s[Mesh.ARRAY_NORMAL] = normal
	s[Mesh.ARRAY_TANGENT] = tangent
	s[Mesh.ARRAY_TEX_UV] = uv
	s[Mesh.ARRAY_INDEX] = index
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s)
	m.custom_aabb = AABB(Vector3(-HALF, -2, -HALF), Vector3(HALF * 2, 4, HALF * 2))
	return m


func hide_all() -> void:
	visible = false
	RenderingServer.global_shader_parameter_set("lake_patch", Vector4(0, 0, 0, 0))


func shift(d: Vector3) -> void:
	global_position += d
	wake.shift(d)


## The hull, so that no water is drawn inside the boat.
func set_hull(line: Dictionary) -> void:
	var a := PackedVector4Array()
	var b := PackedFloat32Array()
	for i in line.z.size():
		a.append(Vector4(line.chine_x[i], line.chine_y[i], line.sheer_x[i], line.sheer_y[i]))
		b.append(line.keel[i])
	_mat.set_shader_parameter("hull", a)
	_mat.set_shader_parameter("hull_keel", b)
	_mat.set_shader_parameter("hull_z", Vector2(line.z[0], line.z[line.z.size() - 1]))


## Once a picture: the boat `t` on the lake of this level.
func update(lake: Lake, p: BoatPhysics, t: Transform3D, v: Vector3, level: float, dt: float) -> void:
	if is_nan(level) or off:
		hide_all()
		return
	visible = true
	global_position = Vector3(snappedf(t.origin.x, SNAP), level, snappedf(t.origin.z, SNAP))
	RenderingServer.global_shader_parameter_set("lake_patch", Vector4(global_position.x, level, global_position.z, HALF))
	_mat.set_shader_parameter("boat_in", Projection(t.affine_inverse()))
	_mat.set_shader_parameter("wind", Lake.wind)
	# the lake ends at the edges of its rectangles; behind a dam the land lies lower
	var n := 0
	var a := PackedVector4Array()
	a.resize(16)
	for r: Array in lake.rects():
		if absf(float(r[1]) - level) < 0.3 and n < 16:
			var q: Rect2 = r[0]
			if absf(q.get_center().x - global_position.x) < HALF + q.size.x / 2 and absf(q.get_center().y - global_position.z) < HALF + q.size.y / 2:
				a[n] = Vector4(q.position.x, q.position.y, q.end.x, q.end.y)
				n += 1
	_mat.set_shader_parameter("lakes", a)
	_mat.set_shader_parameter("lake_count", n)
	wake.update(p, t, v, dt)
	_mat.set_shader_parameter("wake_on", wake.ready)
	_mat.set_shader_parameter("wake_at", Vector4(wake.corner.x * BoatWake.CELL_M, wake.corner.y * BoatWake.CELL_M, BoatWake.CELLS * BoatWake.CELL_M, 0))
