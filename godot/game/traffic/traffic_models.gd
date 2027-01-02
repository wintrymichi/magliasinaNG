class_name TrafficModels
## The light vehicles (godot/cars/traffic/make_traffic.py writes models.bin): a mesh for each kind and level of detail.

const FILE := "res://traffic/models.bin"
const LEVELS := 3

static var meshes: Array = []              ## [kind][level]
static var signals: Array[ArrayMesh]       ## the poles of the traffic lights by their kind
static var halo: ArrayMesh                 ## the points of light of a car at night: four squares, UV2.x says which lamp
static var material: ShaderMaterial
static var burnt: ShaderMaterial        ## of the cars that went up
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
	material.set_shader_parameter("liveries", load("res://traffic/liveries.webp"))
	burnt = material.duplicate()
	burnt.set_shader_parameter("burnt", 1.0)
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
	_make_signals()
	_make_halo()


static func _mesh(parts: Array) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for a: Array in parts:
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		mesh.surface_set_material(mesh.get_surface_count() - 1, material if mesh.get_surface_count() == 1 else glass)
	return mesh


## A model with dents: [[place, direction times depth]]. For a worker thread, it takes some ms.
## flat: from and to along the car (m), what a tank has been over.
static func dented(kind: int, dents: Array, flat := NOT_FLAT) -> ArrayMesh:
	return _mesh(_arrays[kind].map(func(a: Array) -> Array: return _press(_dent(a, dents), flat)))


## What is left of a car that went up: bent all over, burnt out, without its windows. For a worker thread.
static func wrecked(kind: int, dents: Array, flat := NOT_FLAT) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _press(_dent(_arrays[kind][0], dents), flat))
	mesh.surface_set_material(0, burnt)
	return mesh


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


const NOT_FLAT := Vector2(INF, -INF)

## Presses what lies between flat.x and flat.y down to a crumpled sheet, with a slope at both ends. `a` is a copy already.
static func _press(a: Array, flat: Vector2) -> Array:
	if flat.x > flat.y:
		return a
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var part: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
	for i in v.size():
		var p := v[i]
		var k := smoothstep(flat.x - 0.75, flat.x - 0.05, p.z) * (1.0 - smoothstep(flat.y + 0.05, flat.y + 0.75, p.z))
		if k <= 0.0:
			continue
		var fold := CarCage.fold(p) - 0.5
		v[i] = Vector3(p.x * (1.0 + 0.07 * k) + 0.05 * k * fold, lerpf(p.y, 0.07 + p.y * 0.25 + 0.09 * fold * minf(p.y, 1.0), k), p.z + 0.07 * k * fold)
		n[i] = Vector3(n[i].x + 0.5 * k * fold, n[i].y * (1.0 + 2.0 * k) + 0.1, n[i].z - 0.5 * k * fold).normalized()
		if k > 0.5 and int(part[i].x + 0.5) in [3, 4, 5, 6]:
			part[i].x = 2.0
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_NORMAL] = n
	a[Mesh.ARRAY_TEX_UV] = part
	return a


static func _pushed(p: Vector3, at: Vector3, push: Vector3, wide: float) -> Vector3:
	var o := p - at
	o.y *= 0.6
	return p + push * exp(-o.length_squared() / (wide * wide)) * (0.85 + 0.30 * CarCage.fold(p))


## The poles of the traffic lights, by their kind (poles() in godot/export/traffic_net.py): a pole with a head at the roadside, masts
## with one and with two heads on an arm over the lanes, and a small head between the carriageways under the sign of the priority
## road. x to the right of who comes, the lamps look to +z, back at him. Swiss sizes: lamps of 200 mm, on an arm 300 mm.
static func _make_signals() -> void:
	signals = []
	for kind in 4:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		match kind:
			0:
				_tube(st, Vector3.ZERO, Vector3(0, 3.55, 0), 0.057, 0.057)
				_head(st, Vector3(0, 2.85, 0.20), 0.105)
			1, 2:
				_tube(st, Vector3.ZERO, Vector3(0, 0.9, 0), 0.115, 0.115)
				_tube(st, Vector3(0, 0.9, 0), Vector3(0, 6.0, 0), 0.095, 0.070)
				var far := -3.0 if kind == 1 else -6.0
				_tube(st, Vector3(0, 5.75, 0), Vector3(far - 0.35, 5.82, 0), 0.062, 0.045)
				_tube(st, Vector3(0, 5.15, 0), Vector3(-0.75, 5.76, 0), 0.028, 0.028)
				_head(st, Vector3(far, 5.50, 0.17), 0.150)
				if kind == 2:
					_head(st, Vector3(-2.7, 5.50, 0.17), 0.150)
				_head(st, Vector3(0, 2.75, 0.24), 0.105)
			3:
				_tube(st, Vector3.ZERO, Vector3(0, 3.95, 0), 0.045, 0.045)
				_head(st, Vector3(0, 2.55, 0.18), 0.105)
				for q: Array in [[0.36, 0.058, 12], [0.30, 0.062, 22]]:         # white, yellow on it
					_face(st, Vector3(0, 3.65, q[1]), q[0], 4, q[2], Vector3.BACK)
				_face(st, Vector3(0, 3.65, 0.052), 0.36, 4, 21, Vector3.FORWARD)
		signals.append(st.commit())
		signals[kind].surface_set_material(0, material)


static func _corner(st: SurfaceTool, at: Vector3, n: Vector3, part: int) -> void:
	st.set_normal(n)
	st.set_uv(Vector2(part, 0))
	st.set_uv2(Vector2(-9, 0) if at.x < -1.5 else Vector2.ZERO)      # moves with the length of the arm (traffic_move.gdshaderinc)
	st.add_vertex(at)


## A round plate, or a square that stands on its corner (4).
static func _face(st: SurfaceTool, at: Vector3, r: float, corners: int, part: int, n: Vector3) -> void:
	for i in corners:
		var a := TAU * i / corners
		var b := TAU * (i + 1) / corners
		for p: Vector3 in [Vector3.ZERO, Vector3(cos(b) * n.z, sin(b), 0), Vector3(cos(a) * n.z, sin(a), 0)]:
			_corner(st, at + p * r, n, part)


static func _tube(st: SurfaceTool, from: Vector3, to: Vector3, r0: float, r1: float) -> void:
	var y := (to - from).normalized()
	var x := y.cross(Vector3.BACK).normalized()
	var z := x.cross(y)
	for i in 12:
		var a := x * cos(TAU * i / 12.0) + z * sin(TAU * i / 12.0)
		var b := x * cos(TAU * (i + 1) / 12.0) + z * sin(TAU * (i + 1) / 12.0)
		for q: Array in [[from, r0, a], [to, r1, a], [to, r1, b], [from, r0, a], [to, r1, b], [from, r0, b], [to, 0.0, a], [to, r1, b], [to, r1, a]]:
			_corner(st, q[0] + q[2] * q[1], q[2], 21)


static func _box(st: SurfaceTool, size: Vector3, at: Vector3, part: int) -> void:
	var b := BoxMesh.new()
	b.size = size
	var q := b.get_mesh_arrays()
	for i: int in q[Mesh.ARRAY_INDEX]:
		_corner(st, q[Mesh.ARRAY_VERTEX][i] + at, q[Mesh.ARRAY_NORMAL][i], part)


## Three lamps, red on top, each under its hood, in a dark box before a dark board with a white rim. `r`: of a lamp.
static func _head(st: SurfaceTool, at: Vector3, r: float) -> void:
	var step := r * 2.9
	_box(st, Vector3(r * 3.1, step * 3.0 + 0.04, 0.16), at, 2)
	_box(st, Vector3(r * 5.2, step * 3.0 + r * 2.6, 0.014), at + Vector3(0, 0, 0.02), 12)
	_box(st, Vector3(r * 5.2 - 0.07, step * 3.0 + r * 2.6 - 0.07, 0.020), at + Vector3(0, 0, 0.02), 2)
	_box(st, Vector3(0.06, 0.12, at.z), at - Vector3(0, 0, at.z * 0.5), 21)
	for k in 3:
		var mid := at + Vector3(0, step * (1 - k), 0.083)
		_face(st, mid, r, 20, 14 + k, Vector3.BACK)
		for i in 14:
			# the hood goes round from 20 degrees below one side to the other, longest on top; seen from both sides
			var a := lerpf(-0.35, PI + 0.35, i / 14.0)
			var b := lerpf(-0.35, PI + 0.35, (i + 1) / 14.0)
			var p := Vector3(cos(a), sin(a), 0) * (r + 0.012)
			var q := Vector3(cos(b), sin(b), 0) * (r + 0.012)
			var pz := Vector3(0, 0, r * (0.7 + 0.9 * maxf(sin(a), 0.0)))
			var qz := Vector3(0, 0, r * (0.7 + 0.9 * maxf(sin(b), 0.0)))
			for v: Vector3 in [p, q, q + qz, p, q + qz, p + pz]:
				_corner(st, mid + v, p.normalized(), 2)
			for v: Vector3 in [p, q + qz, q, p, p + pz, q + qz]:
				_corner(st, mid + v, -p.normalized(), 2)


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
