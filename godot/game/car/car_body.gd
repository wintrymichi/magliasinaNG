class_name CarBody
extends Node3D
## The car as it is drawn: a generic hatchback made here from a few curves (our own work, CC0, no brand).
## The hull is a grid of stations along the car; the wheel arches are part of its lower edge.

const PAINT := Color(0.55, 0.045, 0.04)
const ARCH := 0.375
const AXLE := 1.30

var wheels: Array[Node3D] = []
var brake_lights: StandardMaterial3D
var _mats := {}


func _init() -> void:
	_mats.paint = _mat(PAINT, 0.14, 0.0)          # smooth: the clear coat's own reflection is not in the traced ones
	_mats.paint.metallic_specular = 0.75
	_mats.glass = _mat(Color(0.025, 0.03, 0.035), 0.06, 0.0)
	_mats.black = _mat(Color(0.03, 0.03, 0.032), 0.7, 0.0)
	_mats.trim = _mat(Color(0.055, 0.055, 0.058), 0.45, 0.0)
	_mats.tyre = _mat(Color(0.03, 0.03, 0.03), 0.92, 0.0)
	_mats.rim = _mat(Color(0.62, 0.63, 0.65), 0.3, 0.9)
	_mats.lamp = _mat(Color(0.88, 0.9, 0.92), 0.08, 0.2)
	_mats.lamp.emission_enabled = true
	_mats.lamp.emission = Color(0.9, 0.95, 1.0)
	_mats.lamp.emission_energy_multiplier = 0.35
	_mats.plate = _mat(Color(0.85, 0.85, 0.83), 0.5, 0.0)
	brake_lights = _mat(Color(0.42, 0.015, 0.015), 0.15, 0.0)
	brake_lights.emission_enabled = true
	brake_lights.emission = Color(1, 0.03, 0.02)
	brake_lights.emission_energy_multiplier = 0.15
	_hull()
	_cabin()
	_details()
	for i in 4:
		var w := _wheel()
		w.position = Vector3(0.77 * (-1 if i % 2 == 0 else 1), 0.32, -AXLE if i < 2 else AXLE)
		add_child(w)
		wheels.append(w)


static func _mat(c: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metal
	return m


func _add(st: SurfaceTool, mat: Material) -> MeshInstance3D:
	st.index()
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = mat
	add_child(mi)
	return mi


## A curve through [z, value] points, smooth.
static func _at(z: float, pts: Array) -> float:
	if z <= pts[0][0]:
		return pts[0][1]
	for i in range(1, pts.size()):
		if z <= pts[i][0]:
			var t: float = (z - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0])
			var a: float = pts[maxi(i - 2, 0)][1]
			var d: float = pts[mini(i + 1, pts.size() - 1)][1]
			return cubic_interpolate(pts[i - 1][1], pts[i][1], a, d, t) if pts[i].size() < 3 \
					else lerpf(pts[i - 1][1], pts[i][1], t)
	return pts[-1][1]


const HALF_W := [[-2.03, 0.52], [-1.99, 0.66], [-1.85, 0.79], [-1.5, 0.865], [-0.8, 0.885], [0.6, 0.89], [1.4, 0.88],
		[1.75, 0.83], [1.94, 0.74], [2.0, 0.62]]
const BELT := [[-2.03, 0.60], [-1.97, 0.68], [-1.8, 0.745], [-1.4, 0.83], [-0.9, 0.90], [0.0, 0.94], [1.0, 0.97],
		[1.6, 0.98], [1.9, 0.96], [2.0, 0.90]]
const CROWN := [[-2.03, 0.0], [-1.8, 0.05], [-1.2, 0.075], [-0.8, 0.07], [0.5, 0.04], [2.0, 0.02]]
const SILL := [[-2.03, 0.34], [-1.9, 0.22], [-1.5, 0.19], [1.5, 0.21], [1.85, 0.27], [2.0, 0.38]]


func _low(z: float) -> float:
	var y := _at(z, SILL)
	for a in [-AXLE, AXLE]:
		var d := absf(z - a)
		if d < ARCH:
			y = maxf(y, 0.32 + sqrt(ARCH * ARCH - d * d))
	return y


func _quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	for p: Vector3 in [a, b, c, a, c, d]:
		st.add_vertex(p)


## Strips of the sections (from the left sill over the top to the right one), front to back.
func _loft(st: SurfaceTool, sections: Array, from := 0, to := -1) -> void:
	for i in sections.size() - 1:
		var a: PackedVector3Array = sections[i]
		var b: PackedVector3Array = sections[i + 1]
		for k in range(from, (a.size() - 1) if to < 0 else to):
			_quad(st, a[k], a[k + 1], b[k + 1], b[k])


func _hull() -> void:
	var zs := PackedFloat32Array()
	for i in 101:
		zs.append(-2.03 + 4.03 * i / 100.0)
	for a in [-AXLE, AXLE]:
		for s in [-1, 1]:
			zs.append(a + s * (ARCH - 0.0005))
			zs.append(a + s * (ARCH + 0.0005))
	zs.sort()
	var sections := []
	for z in zs:
		var w := _at(z, HALF_W)
		var top := _at(z, BELT)
		var low := _low(z)
		var crown := _at(z, CROWN)
		var half := PackedVector3Array()
		# the side: tucked in at the sill, widest at the shoulder line, a crease above it
		for t: float in [0.0, 0.12, 0.3, 0.5, 0.68, 0.8, 0.88, 0.95]:
			var y := lerpf(low, top, t)
			var h := (y - 0.2) / maxf(top - 0.2, 0.1)
			var x := w - 0.075 * pow(maxf(0.55 - h, 0.0) / 0.55, 2.0) - 0.05 * pow(maxf(h - 0.72, 0.0) / 0.28, 2.0)
			if h > 0.70 and h < 0.80:
				x += 0.006
			half.append(Vector3(-x, y, z))
		# the shoulder and the top
		for t: float in [0.0, 0.05, 0.16, 0.4, 0.7]:
			half.append(Vector3(-(w - 0.065) * (1.0 - t), top + crown * sin(t * PI / 2) + 0.012 * minf(t * 20.0, 1.0), z))
		var full := half.duplicate()
		full.append(Vector3(0, top + crown + 0.012, z))
		for k in range(half.size() - 1, -1, -1):
			full.append(Vector3(-half[k].x, half[k].y, z))
		sections.append(full)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	_loft(st, sections)
	for e in [0, sections.size() - 1]:          # nose and tail
		var s: PackedVector3Array = sections[e]
		for k in s.size() / 2:
			var a := s[k]
			var b := s[k + 1]
			var c := s[s.size() - 2 - k]
			var d := s[s.size() - 1 - k]
			if e == 0:
				_quad(st, d, c, b, a)
			else:
				_quad(st, a, b, c, d)
	_add(st, _mats.paint)
	# what is behind the arches and under the car
	_box(Vector3(1.22, 0.42, 3.6), Vector3(0, 0.45, 0), _mats.black)
	var liner := SurfaceTool.new()
	liner.begin(Mesh.PRIMITIVE_TRIANGLES)
	liner.set_smooth_group(0)
	for z: float in [-AXLE, AXLE]:
		for s: float in [-1.0, 1.0]:
			for i in 24:
				var a := PI * i / 24.0
				var b := PI * (i + 1) / 24.0
				var pa := Vector3(0, 0.32 + ARCH * sin(a) * 1.005, z + ARCH * cos(a) * 1.005)
				var pb := Vector3(0, 0.32 + ARCH * sin(b) * 1.005, z + ARCH * cos(b) * 1.005)
				var out := 0.80 * s * Vector3.RIGHT
				var inn := 0.45 * s * Vector3.RIGHT
				_quad(liner, pa + out, pb + out, pb + inn, pa + inn)
	var dull := _mat(Color(0.012, 0.012, 0.013), 1.0, 0.0)
	dull.cull_mode = BaseMaterial3D.CULL_DISABLED
	dull.metallic_specular = 0.0
	_add(liner, dull)


# the cabin: [z at the belt, z at the roof] of its corners
const ROOF_Y := 1.44


func _cabin_section(t: float, v: float, side: float) -> Vector3:
	# t 0 (windscreen) ... 1 (tailgate), v 0 (belt) ... 1 (roof edge)
	var z0 := lerpf(-1.02, 1.90, t)
	var z1 := lerpf(-0.22, 1.42, t)
	var z := lerpf(z0, z1, v)
	var belt := _at(z0, BELT) + 0.005
	var roof := ROOF_Y - 0.10 * pow(t, 2.2) - 0.05 * pow(1.0 - t, 3.0) - 0.035
	var x := lerpf(0.80, 0.60, pow(v, 1.25))
	x -= 0.07 * pow(maxf(t - 0.75, 0.0) * 4.0, 2.0) + 0.05 * pow(maxf(0.2 - t, 0.0) * 5.0, 2.0)
	return Vector3(side * x, lerpf(belt, roof, v), z)


func _cabin() -> void:
	const N := 28
	var paint := SurfaceTool.new()
	var glass := SurfaceTool.new()
	var black := SurfaceTool.new()
	for s in [paint, glass, black]:
		s.begin(Mesh.PRIMITIVE_TRIANGLES)
		s.set_smooth_group(0)
	# the sides, in bands: glass between the pillars, paint round it
	var cols: Array[float] = [0.0, 0.055, 0.41, 0.435, 0.74, 0.87, 1.0]
	var rows: Array[float] = [0.0, 0.05, 0.5, 0.93, 1.0]
	for side: float in [-1.0, 1.0]:
		for c in cols.size() - 1:
			for r in rows.size() - 1:
				var st := paint
				if r in [1, 2]:
					st = black if c == 2 else (glass if c in [1, 3] else paint)
				for i in 6:
					var t0 := lerpf(cols[c], cols[c + 1], i / 6.0)
					var t1 := lerpf(cols[c], cols[c + 1], (i + 1) / 6.0)
					var q := [_cabin_section(t0, rows[r], side), _cabin_section(t0, rows[r + 1], side),
							_cabin_section(t1, rows[r + 1], side), _cabin_section(t1, rows[r], side)]
					if side > 0:
						q.reverse()
					_quad(st, q[0], q[1], q[2], q[3])
	# the roof
	var roof := []
	for i in N + 1:
		var t := i / float(N)
		var p := PackedVector3Array()
		for k in 13:
			var u := k / 12.0 * 2.0 - 1.0
			var a := _cabin_section(t, 1.0, 1.0)
			p.append(Vector3(a.x * u, a.y + 0.045 * (1.0 - pow(absf(u), 3.0)), a.z - 0.05 * (1.0 - u * u) * (1.0 - 2.0 * t)))
		roof.append(p)
	_loft(paint, roof)
	# windscreen and rear window: the same lattice from the belt to the roof's edge
	for end: float in [0.0, 1.0]:
		var rows2 := []
		for v: float in [0.0, 0.06, 0.25, 0.5, 0.75, 0.93, 1.0]:
			var p := PackedVector3Array()
			for k in 13:
				var u := k / 12.0 * 2.0 - 1.0
				var a := _cabin_section(end, v, 1.0)
				var bow := (1.0 - u * u) * (1.0 - 2.0 * end)
				p.append(Vector3(a.x * u, a.y + 0.045 * (1.0 - pow(absf(u), 3.0)) * v, a.z - (0.10 - 0.05 * v) * bow))
			rows2.append(p)
		if end == 1.0:
			rows2.reverse()
		for i in rows2.size() - 1:
			var frame: bool = i in [0, rows2.size() - 2]
			for k in 12:
				var st := (paint if end == 1.0 else black) if frame or k in [0, 11] else glass
				_quad(st, rows2[i][k], rows2[i][k + 1], rows2[i + 1][k + 1], rows2[i + 1][k])
	_add(paint, _mats.paint)
	_add(glass, _mats.glass)
	_add(black, _mats.trim)


func _box(size: Vector3, at: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var b := BoxMesh.new()
	b.size = size
	var mi := MeshInstance3D.new()
	mi.mesh = b
	mi.position = at
	mi.rotation = rot
	mi.material_override = mat
	add_child(mi)
	return mi


func _details() -> void:
	_box(Vector3(1.02, 0.15, 0.10), Vector3(0, 0.40, -1.995), _mats.trim)          # lower grille
	_box(Vector3(0.86, 0.055, 0.06), Vector3(0, 0.60, -2.01), _mats.trim)
	_box(Vector3(0.50, 0.11, 0.02), Vector3(0, 0.485, -2.055), _mats.plate)
	_box(Vector3(0.50, 0.11, 0.02), Vector3(0, 0.62, 2.012), _mats.plate)
	_box(Vector3(1.06, 0.13, 0.06), Vector3(0, 0.44, 1.985), _mats.trim)
	_box(Vector3(1.04, 0.022, 0.16), Vector3(0, 1.318, 1.44), _mats.paint, Vector3(0.16, 0, 0))   # spoiler
	for s: float in [-1.0, 1.0]:
		_box(Vector3(0.27, 0.075, 0.16), Vector3(0.575 * s, 0.632, -1.895), _mats.lamp, Vector3(0.35, -0.50 * s, 0.10 * s))
		_box(Vector3(0.25, 0.13, 0.10), Vector3(0.595 * s, 0.815, 1.957), brake_lights, Vector3(-0.05, 0.42 * s, 0))
		_box(Vector3(0.17, 0.105, 0.08), Vector3(0.925 * s, 1.02, -0.60), _mats.paint)              # mirrors
		_box(Vector3(0.145, 0.082, 0.01), Vector3(0.925 * s, 1.02, -0.558), _mats.glass)
		_box(Vector3(0.10, 0.03, 0.05), Vector3(0.84 * s, 1.0, -0.62), _mats.trim)
		for z in [0.10, 0.98]:
			_box(Vector3(0.02, 0.028, 0.17), Vector3(0.887 * s, 0.80, z), _mats.trim)            # handles
		_box(Vector3(0.03, 0.06, 1.75), Vector3(0.855 * s, 0.225, 0), _mats.trim)                # sills


func _wheel() -> Node3D:
	# steer (this node) > spin (its child): both are set by the game
	var steer := Node3D.new()
	var spin := Node3D.new()
	steer.add_child(spin)
	var tyre := SurfaceTool.new()
	var rim := SurfaceTool.new()
	var dark := SurfaceTool.new()
	for s in [tyre, rim, dark]:
		s.begin(Mesh.PRIMITIVE_TRIANGLES)
	tyre.set_smooth_group(0)
	rim.set_smooth_group(0)
	var prof := [Vector2(-0.10, 0.205), Vector2(-0.105, 0.26), Vector2(-0.095, 0.305), Vector2(-0.075, 0.32), Vector2(0.075, 0.32),
			Vector2(0.095, 0.305), Vector2(0.105, 0.26), Vector2(0.10, 0.205)]
	_turn(tyre, prof, 40)
	_turn(rim, [Vector2(-0.10, 0.19), Vector2(-0.102, 0.212), Vector2(0.102, 0.212), Vector2(0.10, 0.19), Vector2(0.06, 0.18),
			Vector2(-0.06, 0.18), Vector2(-0.10, 0.19)], 40)
	_turn(dark, [Vector2(-0.03, 0.0), Vector2(-0.03, 0.18), Vector2(0.03, 0.18), Vector2(0.03, 0.0)], 24)
	for p: Array in [[tyre, _mats.tyre], [rim, _mats.rim], [dark, _mats.black]]:
		p[0].generate_normals()
		var mi := MeshInstance3D.new()
		mi.mesh = p[0].commit()
		mi.material_override = p[1]
		spin.add_child(mi)
	for side: float in [-1.0, 1.0]:
		for i in 5:
			var a := TAU * i / 5.0
			for off in [-0.13, 0.13]:
				var spoke := BoxMesh.new()
				spoke.size = Vector3(0.022, 0.165, 0.030)
				var mi := MeshInstance3D.new()
				mi.mesh = spoke
				mi.material_override = _mats.rim
				mi.transform = Transform3D(Basis(Vector3.RIGHT, a + off), Vector3(0.075 * side, 0, 0)) \
						* Transform3D(Basis.IDENTITY, Vector3(0, 0.108, 0))
				spin.add_child(mi)
		var cap := CylinderMesh.new()
		cap.top_radius = 0.045
		cap.bottom_radius = 0.045
		cap.height = 0.03
		cap.radial_segments = 20
		var c := MeshInstance3D.new()
		c.mesh = cap
		c.material_override = _mats.rim
		c.transform = Transform3D(Basis(Vector3.BACK, PI / 2), Vector3(0.078 * side, 0, 0))
		spin.add_child(c)
	return steer


## A profile [x, radius] turned round the axle.
static func _turn(st: SurfaceTool, prof: Array, n: int) -> void:
	for i in n:
		var a := TAU * i / n
		var b := TAU * (i + 1) / n
		for k in prof.size() - 1:
			var p: Vector2 = prof[k]
			var q: Vector2 = prof[k + 1]
			var v := [Vector3(p.x, p.y * cos(a), p.y * sin(a)), Vector3(q.x, q.y * cos(a), q.y * sin(a)),
					Vector3(q.x, q.y * cos(b), q.y * sin(b)), Vector3(p.x, p.y * cos(b), p.y * sin(b))]
			for m in [0, 1, 2, 0, 2, 3]:
				st.add_vertex(v[m])


func repaint(c: Color) -> void:
	_mats.paint.albedo_color = c


## Shows the wheels where the suspension has them, and the brake lights.
func pose(car: Car) -> void:
	for i in 4:
		var w := car.wheels[i]
		wheels[i].position = Vector3(w.hub.x, w.hub.y - w.length, w.hub.z)
		wheels[i].rotation.y = -w.steer
		wheels[i].get_child(0).rotation.x = -w.angle
	var on := car.brake > 0.05 and car.engine.gear >= 0
	brake_lights.emission_energy_multiplier = 3.0 if on else 0.15
