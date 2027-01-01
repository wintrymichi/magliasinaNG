class_name TrafficModels
## The light vehicles (godot/cars/traffic/make_traffic.py writes models.bin): a mesh for each kind and level of detail.

const FILE := "res://traffic/models.bin"
const LEVELS := 3

static var meshes: Array = []              ## [kind][level]
static var signal_head: ArrayMesh          ## a traffic light on its pole
static var halo: ArrayMesh                 ## the points of light of a car at night: four squares, UV2.x says which lamp
static var material: ShaderMaterial
static var glass: ShaderMaterial           ## see-through, only near by
static var _arrays: Array = []             ## the surfaces of the finest level, for the dents


static func load_all() -> void:
	if meshes:
		return
	material = ShaderMaterial.new()
	material.shader = load("res://shaders/traffic.gdshader")
	var c := PackedColorArray()
	for p: Array in TrafficKinds.PAINTS:
		c.append(p[0])
	c.resize(16)
	material.set_shader_parameter("paints", c)
	material.set_shader_parameter("glyphs", load("res://traffic/plates.png"))
	glass = ShaderMaterial.new()
	glass.shader = load("res://shaders/traffic_glass.gdshader")
	glass.render_priority = CarShade.GLASS
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "TMD2":
		push_error("traffic: no models")
		return
	for k in f.get_32():
		var all := []
		for l in LEVELS:
			var parts := []
			for q in f.get_32():
				var v := f.get_32()
				var i := f.get_32()
				var a := []
				a.resize(Mesh.ARRAY_MAX)
				a[Mesh.ARRAY_VERTEX] = f.get_buffer(v * 12).to_vector3_array()
				a[Mesh.ARRAY_NORMAL] = f.get_buffer(v * 12).to_vector3_array()
				a[Mesh.ARRAY_TEX_UV] = f.get_buffer(v * 8).to_vector2_array()
				a[Mesh.ARRAY_TEX_UV2] = f.get_buffer(v * 8).to_vector2_array()
				a[Mesh.ARRAY_INDEX] = f.get_buffer(i * 4).to_int32_array()
				parts.append(a)
			all.append(_mesh(parts))
			if l < 2:
				CarShade.add_to(all[l], TrafficKinds.ALL[k].wide, TrafficKinds.ALL[k].long)
			if l == 0:
				_arrays.append(parts)
		meshes.append(all)
	_make_signal()
	_make_halo()


static func _mesh(parts: Array) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for a: Array in parts:
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		mesh.surface_set_material(mesh.get_surface_count() - 1, material if mesh.get_surface_count() == 1 else glass)
	return mesh


## A model with dents: [[place, direction times depth]]. For a worker thread, it takes some ms.
static func dented(kind: int, dents: Array) -> ArrayMesh:
	return _mesh(_arrays[kind].map(func(a: Array) -> Array: return _dent(a, dents)))


static func _dent(from: Array, dents: Array) -> Array:
	var a := from.duplicate()
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX].duplicate()
	var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL].duplicate()
	var part: PackedVector2Array = a[Mesh.ARRAY_TEX_UV].duplicate()
	var hub: PackedVector2Array = a[Mesh.ARRAY_TEX_UV2]
	for d: Array in dents:
		var at: Vector3 = d[0]
		var push: Vector3 = d[1]
		var wide := 0.45 + push.length() * 1.3
		for i in v.size():
			if hub[i].x > 0.0:
				continue                         # the wheels stay round
			var p := v[i]
			var o := p - at
			o.y *= 0.6
			var w := exp(-o.length_squared() / (wide * wide))
			if w < 0.03:
				continue
			# large flat fields with sharp lines between them; the normal from two places beside it
			var t := n[i].cross(Vector3.UP if absf(n[i].y) < 0.9 else Vector3.RIGHT).normalized()
			var u := n[i].cross(t)
			var here := _pushed(p, at, push, wide)
			var turned := (_pushed(p + t * 0.03, at, push, wide) - here).cross(_pushed(p + u * 0.03, at, push, wide) - here)
			if turned.length_squared() > 1e-12:
				n[i] = turned.normalized()
			v[i] = here
			if w > 0.55 and int(part[i].x + 0.5) in [3, 4, 5, 6]:
				part[i].x = 2.0                  # a broken lamp
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_NORMAL] = n
	a[Mesh.ARRAY_TEX_UV] = part
	return a


static func _pushed(p: Vector3, at: Vector3, push: Vector3, wide: float) -> Vector3:
	var o := p - at
	o.y *= 0.6
	return p + push * exp(-o.length_squared() / (wide * wide)) * (0.85 + 0.30 * CarCage.fold(p))


static func _make_signal() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var box := func(size: Vector3, at: Vector3, part: int) -> void:
		var b := BoxMesh.new()
		b.size = size
		var q := b.get_mesh_arrays()
		for i: int in q[Mesh.ARRAY_INDEX]:
			st.set_normal(q[Mesh.ARRAY_NORMAL][i])
			st.set_uv(Vector2(part, 0))
			st.set_uv2(Vector2.ZERO)
			st.add_vertex(q[Mesh.ARRAY_VERTEX][i] + at)
	box.call(Vector3(0.11, 3.4, 0.11), Vector3(0, 1.7, 0), 9)
	box.call(Vector3(0.34, 0.98, 0.20), Vector3(0, 2.95, 0.14), 2)
	for k in 3:
		# red on top; the lamps look back at who comes
		var mid := Vector3(0, 3.25 - 0.30 * k, 0.245)
		for i in 14:
			var a := TAU * i / 14.0
			var b := TAU * (i + 1) / 14.0
			for p: Vector3 in [Vector3.ZERO, Vector3(cos(b), sin(b), 0), Vector3(cos(a), sin(a), 0)]:
				st.set_normal(Vector3.BACK)
				st.set_uv(Vector2(14 + k, 0))
				st.set_uv2(Vector2.ZERO)
				st.add_vertex(mid + p * 0.105)
		box.call(Vector3(0.25, 0.02, 0.18), mid + Vector3(0, 0.125, 0.08), 2)
	signal_head = st.commit()
	signal_head.surface_set_material(0, material)


static func _make_halo() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in 4:
		for p: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
			st.set_uv(p)
			st.set_uv2(Vector2(k, 0))
			st.add_vertex(Vector3(p.x - 0.5, 0.5 - p.y, 0))
	halo = st.commit()
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/traffic_halo.gdshader")
	m.render_priority = CarShade.ON_GLASS
	halo.surface_set_material(0, m)
