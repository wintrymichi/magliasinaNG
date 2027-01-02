class_name SkidMarks
extends Node3D
## The rubber that sliding tyres leave on the road: wheelspin, drifts, hard braking. It only looks at the wheels, as TyreSmoke does.
##
## A mark is a strip of rows across the way of the contact patch. Rows come in pieces (one mesh each) that are finished when full; a
## piece keeps its tile and its place in it, so a mark lies where it was made when the origin has moved or the player comes back.
## Marks stay until the game ends; only after MOST pieces the oldest go.

const ORDER := 13                        ## after the paint and the wear of the roads (0 to 13, CarShade), before the dark under the car
const ROWS := 48                         ## rows a piece
const MOST := 900                        ## pieces kept: about 9 km of marks
const STEP := 0.22                       ## m between two rows
const SEEN := 260.0                      ## m from which a piece is drawn
const HIGH := 0.006                      ## m over the ground
const LONG := 0.13                       ## m, the contact patch along the wheel
const WIDE := {"Sportiva": 0.225, "Rally 4x4": 0.205}
const STARTS := 1.1                      ## m/s of the rubber over the road
const FULL := 7.0
const LEAST := 0.05
const GAP := 0.15                        ## s


## A mark that is being made by one wheel.
class Strip:
	var tile := Vector2i.ZERO
	var at := Vector3.ZERO               # the piece's zero, in its tile
	var node: MeshInstance3D
	var left := PackedVector3Array()     # finished rows, from the piece's zero
	var right := PackedVector3Array()
	var up := PackedVector3Array()
	var dark := PackedFloat32Array()
	var way := PackedFloat32Array()
	var last := Vector3.ZERO             # the patch at the last finished row
	var along := 0.0                     # m since the mark began
	var stood := 0.0                     # how much it burnt in on the spot since the last row
	var idle := 0.0                      # s without rubbing
	var side := Vector3.ZERO             # half the width, where the last row is


var car: Car
var pieces: Array[Dictionary] = []       ## {node, tile, at}
var _strips: Array = [null, null, null, null]
var _tile := Vector2i.ZERO
var _mat: ShaderMaterial


func _init(c: Car) -> void:
	car = c
	process_physics_priority = 10        # after the car's step


func _ready() -> void:
	_tile = WorldOrigin.tile
	_mat = material()


static func material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/skid_mark.gdshader")
	m.render_priority = ORDER
	return m


func clear() -> void:
	_strips = [null, null, null, null]
	for p in pieces:
		p.node.queue_free()
	pieces.clear()


## How dark the rubber is that a wheel leaves now, 0 to 1.
static func rubs(w: Tyre, wet: float) -> float:
	if not w.contact or not w.ground in TyreSmoke.SMOOTH or w.slip < 0.9:
		return 0.0
	# a wet road carries the rubber off: hardly a mark
	return clampf(smoothstep(STARTS, FULL, w.slide.length()) * clampf(w.load / Tyre.NOMINAL_LOAD, 0.0, 1.5), 0.0, 1.0) * (1.0 - 0.85 * wet)


## The origin may have moved, by a step or by a jump that told nobody.
func _follow_origin() -> void:
	if _tile == WorldOrigin.tile:
		return
	_tile = WorldOrigin.tile
	for p in pieces:
		p.node.position = WorldOrigin.to_scene(p.tile, p.at)


func _process(_dt: float) -> void:
	_follow_origin()
	for s: Strip in _strips:
		if s:
			_draw(s)


func _physics_process(dt: float) -> void:
	_follow_origin()
	var wet := maxf(Graphics.get_option("road") / 2.0, Daylight.soaked * Weather.open_air)
	var drives := not car.freeze and (car.wings == null or car.wings.rolls)
	for i in 4:
		var w := car.wheels[i]
		var a := rubs(w, wet) if drives else 0.0
		var s: Strip = _strips[i]
		if a >= LEAST and s:
			s.idle = 0.0
		elif a < LEAST:
			# a wheel that grips for a moment (the ABS, a bump) makes a gap in the mark, not a new piece
			if s:
				s.idle += dt
			if s == null or s.idle > GAP or not w.contact or not drives:
				_end(i)
				continue
		_rub(i, w, a, dt)


func _rub(i: int, w: Tyre, a: float, dt: float) -> void:
	var p := car.global_position + w.point + w.normal * HIGH
	var ahead := (-car.global_basis.z).rotated(car.global_basis.y.normalized(), -w.steer).slide(w.normal).normalized()
	var s: Strip = _strips[i]
	if s and _at(s, s.last).distance_to(p) > 3.0:      # a jump of the car
		_end(i)
		s = null
	if s == null:
		s = _begin(p - ahead * LONG * 0.5, w.normal, _half(ahead, ahead, w.normal), 0.0, 0.0)
		_strips[i] = s
	var from := _at(s, s.last)
	var go := (p - from).slide(w.normal)
	var far := go.length()
	var v := car.linear_velocity.slide(w.normal)
	var way := v.normalized() if v.length() > 1.5 else ahead
	if far > 0.05 and v.length() > 1.5:
		way = go / far
	s.side = _half(ahead, way, w.normal)
	# a wheel that spins on the spot burns its patch into the road
	s.stood = minf(s.stood + a * dt * 0.7 * (1.0 - smoothstep(1.0, 5.0, v.length())), 0.4)
	var tip := p if v.length() > 1.5 else p + ahead * LONG * 0.5
	var dark := minf(a * 0.88 + s.stood, 1.0)
	_live(s, tip, w.normal, dark, s.along + far)
	if far < STEP:
		return
	s.last = p - _zero(s)
	s.along += far
	s.stood *= 0.5
	if s.left.size() >= ROWS:
		_draw(s)
		_strips[i] = _begin(tip, w.normal, s.side, dark, s.along)
		_strips[i].last = p - _zero(_strips[i])
		return
	_live(s, tip, w.normal, dark, s.along)               # the next live row


func _half(ahead: Vector3, way: Vector3, up: Vector3) -> Vector3:
	var wide: float = WIDE.get(car.spec.name, car.spec.tread)
	var c := absf(ahead.dot(way))
	return way.cross(up).normalized() * 0.5 * (wide * c + LONG * 1.2 * sqrt(maxf(1.0 - c * c, 0.0)))


func _zero(s: Strip) -> Vector3:
	return WorldOrigin.to_scene(s.tile, s.at)


func _at(s: Strip, p: Vector3) -> Vector3:
	return _zero(s) + p


## A new piece; its first row is there, and the live one after it.
func _begin(p: Vector3, up: Vector3, half: Vector3, dark: float, along: float) -> Strip:
	var s := Strip.new()
	s.tile = WorldOrigin.tile_at(p)
	s.at = WorldOrigin.local_at(p)
	s.along = along
	s.side = half
	s.node = MeshInstance3D.new()
	s.node.mesh = ArrayMesh.new()
	s.node.material_override = _mat
	s.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	s.node.visibility_range_end = SEEN
	s.node.position = WorldOrigin.to_scene(s.tile, s.at)
	add_child(s.node)
	pieces.append({"node": s.node, "tile": s.tile, "at": s.at})
	if pieces.size() > MOST:
		pieces.pop_front().node.queue_free()
	_row(s, p, up, dark, along)
	_row(s, p, up, dark, along)
	return s


func _row(s: Strip, p: Vector3, up: Vector3, dark: float, along: float) -> void:
	var l := p - _zero(s)
	s.left.append(l - s.side)
	s.right.append(l + s.side)
	s.up.append(up)
	s.dark.append(dark)
	s.way.append(along)


## Moves the last row, which goes with the wheel; when it has been finished (`along` is reached) a new one begins there.
func _live(s: Strip, p: Vector3, up: Vector3, dark: float, along: float) -> void:
	var n := s.left.size() - 1
	if along <= s.way[n] and s.along == along and n > 0 and s.way[n] > s.way[n - 1]:
		_row(s, p, up, dark, along)
		return
	var l := p - _zero(s)
	s.left[n] = l - s.side
	s.right[n] = l + s.side
	s.up[n] = up
	s.dark[n] = dark
	s.way[n] = along


func _end(i: int) -> void:
	var s: Strip = _strips[i]
	if s == null:
		return
	_strips[i] = null
	s.dark[s.dark.size() - 1] *= 0.15                    # it runs out
	_draw(s)


func _draw(s: Strip) -> void:
	var n := s.left.size()
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colours := PackedColorArray()
	var uv := PackedVector2Array()
	var index := PackedInt32Array()
	points.resize(n * 2)
	normals.resize(n * 2)
	colours.resize(n * 2)
	uv.resize(n * 2)
	for k in n:
		points[k * 2] = s.left[k]
		points[k * 2 + 1] = s.right[k]
		normals[k * 2] = s.up[k]
		normals[k * 2 + 1] = s.up[k]
		var c := Color(1, 1, 1, s.dark[k])
		colours[k * 2] = c
		colours[k * 2 + 1] = c
		uv[k * 2] = Vector2(0.0, s.way[k])
		uv[k * 2 + 1] = Vector2(1.0, s.way[k])
		if k > 0:
			var a := k * 2
			index.append_array([a - 2, a - 1, a, a - 1, a + 1, a])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colours
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = index
	var m: ArrayMesh = s.node.mesh
	m.clear_surfaces()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)


## For DrawAhead: a strip of the same format.
static func sample() -> Array:
	var made := SkidMarks.new(null)
	var s := Strip.new()
	s.node = MeshInstance3D.new()
	s.node.mesh = ArrayMesh.new()
	s.node.material_override = material()
	s.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	s.left = PackedVector3Array([Vector3.ZERO, Vector3.BACK])
	s.right = PackedVector3Array([Vector3.RIGHT, Vector3(1, 0, 1)])
	s.up = PackedVector3Array([Vector3.UP, Vector3.UP])
	s.dark = PackedFloat32Array([1, 1])
	s.way = PackedFloat32Array([0, 1])
	made._draw(s)
	made.free()
	return [s.node]
