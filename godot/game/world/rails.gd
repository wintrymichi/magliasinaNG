class_name Rails
extends Node3D
## Guard rails that give. The car does not touch them through the physics engine (their bodies are on Car.RAILS, which
## it does not see): here a rail is a beam that resists like a spring until it yields, stays bent where the car has
## been, and parts when it is pushed too far. At a flat angle or low speed it holds the car and leads it along.
##
## A real one of the usual class stops 1.5 t at 110 km/h and 20 degrees, about 82 kJ, giving way by about a metre.

const LONG := 3.0                      ## m of rail in one piece
const STATIONS := 7
const SPRING := 420000.0               ## N/m
const YIELD := 62000.0                 ## N, and more the farther it is pushed: the band is pulled tight
const TIGHT := 62000.0                 ## N/m
const MOST := 1.05                     ## m: here it parts
const RUB := 0.16

class Piece:
	var e: Dictionary                    # what it is of NearSolids
	var i := 0
	var mesh: Mesh
	var tile := Vector2i.ZERO
	var at := Transform3D.IDENTITY       # in the axes of the tile
	var bend := PackedFloat32Array()     # m along its own z at every station
	var drawn: MeshInstance3D
	var dirty := false
	var gone := false

var d: Destruction
var pieces := {}                       # key -> Piece, only bent ones
var held := 0.0                        ## N, now
var _arrays := {}                      # mesh -> its arrays
var _blow := Vector3.ZERO              # change of the car's speed that its damage does not know yet (m/s)
var _blow_a := Vector3.ZERO            # where it began and is now, in the car's axes
var _blow_b := Vector3.ZERO


func _init(owner_: Destruction) -> void:
	d = owner_


func forget() -> void:
	for p: Piece in pieces.values():
		if is_instance_valid(p.drawn):
			p.drawn.queue_free()
	pieces.clear()
	_blow = Vector3.ZERO


## Called for the rails near the car: [{entry, i, xf (scene)}].
func press(near: Array, dt: float) -> void:
	held = 0.0
	var car := d.car
	var xf := car.global_transform
	var com := xf * car.center_of_mass
	var worst: Array = []
	for r: Array in near:
		var t: Transform3D = r[2]
		var key := _key(r)
		var p: Piece = pieces.get(key)
		if p and p.gone:
			continue
		var inv := t.affine_inverse()
		var side := signf((inv * com).z)
		var h := car.half
		for c: Vector3 in [Vector3(-h.x, 0.6, -h.z), Vector3(h.x, 0.6, -h.z), Vector3(-h.x, 0.6, h.z), Vector3(h.x, 0.6, h.z), Vector3(0, 0.6, -h.z),
				Vector3(0, 0.6, h.z), Vector3(-h.x, 0.6, -h.z * 0.48), Vector3(h.x, 0.6, -h.z * 0.48), Vector3(-h.x, 0.6, h.z * 0.48), Vector3(h.x, 0.6, h.z * 0.48)]:
			var q := xf * c
			var l := inv * q
			if absf(l.x) > LONG / 2.0 or l.y > 1.25 or l.y < -0.2:
				continue
			var b := _at(p, l.x)
			var deep := (b + side * 0.09 - l.z) * side
			if deep <= 0.0 or deep > 1.4:
				continue
			worst.append([deep, r, key, l, side, q, t])
	if worst.is_empty():
		_tell()
		_redraw()
		return
	# one contact at each end of the car: the deepest
	worst.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	var first: Array = worst[0]
	var use := [first]
	for w: Array in worst:
		if (w[5] as Vector3).distance_to(first[5]) > 1.5:
			use.append(w)
			break
	for w: Array in use:
		var t: Transform3D = w[6]
		var n: Vector3 = (t.basis.z * w[4])
		n = Vector3(n.x, 0, n.z).normalized()
		var r: Vector3 = w[5] - com
		var v := car.linear_velocity + car.angular_velocity.cross(r)
		var into := -v.dot(n)
		var bent := absf(_at(pieces.get(w[2]), w[3].x))
		var give: float = w[1][0].rule.get("give", 1.0)
		var most := (YIELD + TIGHT * bent) * give
		var force: float = SPRING * give * w[0]
		if force > most:
			_push(near, w[5], n, w[0] - most / (SPRING * give), w[4])
			force = most
			if absf(_at(pieces.get(w[2]), w[3].x)) > MOST:
				_tell()
				_part(near, w[5], v)
				d.broke.emit("rail", w[5], 0.0)
				return
		# it gives back little: less force while the car moves away
		force *= clampf(0.65 + into * 0.35, 0.12, 1.15)
		var along := v - n * v.dot(n)
		along.y = 0.0
		var f := n * force - along.limit_length(1.0) * force * RUB
		# at the height of the centre of mass: the posts give way at the top, and a real rail does not tip a car over
		var where: Vector3 = w[5] - car.global_position
		where.y = com.y - car.global_position.y + 0.03
		car.apply_force(f, where)
		held += force
		if w == first:
			_blow_b = xf.affine_inverse() * w[5]
			if _blow == Vector3.ZERO:
				_blow_a = _blow_b
		_blow += f * dt / car.mass
		d.hit_heard(force / car.mass * dt * (6.0 if into > 1.5 else 1.0), w[5], "metal")
		car.scrape = maxf(car.scrape, along.length())
	_redraw()


## The bodywork gets the blow as a whole, once it is over.
func _tell() -> void:
	if _blow.length() > 1.0:
		var xf := d.car.global_transform
		d.bend_car(xf * _blow_a, xf * _blow_b, _blow)
	_blow = Vector3.ZERO


func _key(r: Array) -> String:
	return "%s|%d" % [r[0].key, r[1]]


static func _at(p: Piece, x: float) -> float:
	if p == null:
		return 0.0
	var s := clampf((x / LONG + 0.5) * (STATIONS - 1), 0.0, STATIONS - 1.001)
	return lerpf(p.bend[int(s)], p.bend[int(s) + 1], fmod(s, 1.0))


## Pushes the rails by `by` metres round a point; the bend is longer the deeper it is.
func _push(near: Array, q: Vector3, n: Vector3, by: float, _side: float) -> void:
	for r: Array in near:
		var t: Transform3D = r[2]
		if t.origin.distance_squared_to(q) > 64.0 or absf(t.basis.z.normalized().dot(n)) < 0.75:
			continue
		var key := _key(r)
		var p: Piece = pieces.get(key)
		var inv := t.affine_inverse()
		var here := inv * q
		var to := signf(-t.basis.z.dot(n))
		var deep := absf(_at(p, clampf(here.x, -1.5, 1.5))) + by
		var reach := 2.0 + 2.6 * deep
		if absf(here.x) > LONG / 2.0 + reach:
			continue
		if p == null:
			p = _new(r, key)
		if p.gone:
			continue
		var middle := deep if absf(here.x) <= LONG / 2.0 else _depth_at(near, q) + by
		for s in STATIONS:
			var x := (float(s) / (STATIONS - 1) - 0.5) * LONG
			var u := absf(x - here.x) / reach
			if u < 1.0:
				var want := middle * pow(cos(u * PI / 2.0), 2.0)
				if want > p.bend[s] * to:
					p.bend[s] = want * to
					p.dirty = true


## How far the rail is pushed where the point is, whichever piece that is.
func _depth_at(near: Array, q: Vector3) -> float:
	for r: Array in near:
		var l: Vector3 = (r[2] as Transform3D).affine_inverse() * q
		if absf(l.x) <= LONG / 2.0 and absf(l.z) < 2.0:
			return absf(_at(pieces.get(_key(r)), l.x))
	return 0.0


func _new(r: Array, key: String) -> Piece:
	var p := Piece.new()
	p.e = r[0]
	p.i = r[1]
	p.mesh = r[0].chunk.mesh
	p.tile = WorldOrigin.tile_at(r[2].origin)
	p.at = r[2]
	p.at.origin -= WorldOrigin.to_scene(p.tile)
	p.bend.resize(STATIONS)
	pieces[key] = p
	p.drawn = MeshInstance3D.new()
	p.drawn.transform = p.at
	p.drawn.visibility_range_end = 400.0
	d.rubble.pad(p.tile).add_child(p.drawn)
	p.dirty = true
	d.solids.hide_one(r[0], r[1], "bent")
	return p


## A few pieces a step get their new shape.
func _redraw() -> void:
	var n := 0
	for p: Piece in pieces.values():
		if p.dirty and is_instance_valid(p.drawn):
			p.dirty = false
			p.drawn.mesh = _bent(p)
			n += 1
			if n >= 3:
				return


func _bent(p: Piece) -> ArrayMesh:
	if not _arrays.has(p.mesh):
		_arrays[p.mesh] = MeshFile.kept(p.mesh.resource_path)
	var out := ArrayMesh.new()
	for s in _arrays[p.mesh].size():
		var a: Array = _arrays[p.mesh][s].duplicate()
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var nr: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		for i in v.size():
			# the posts turn over at the ground, up to 65 degrees, and are dragged through the soil for the rest
			var z := _at(p, v[i].x)
			var over := signf(z) * minf(absf(z) / 0.6, 0.9)
			var up := sqrt(1.0 - over * over)
			var slope := (_at(p, v[i].x + 0.1) - _at(p, v[i].x - 0.1)) / 0.2
			var y := v[i].y
			v[i] = Vector3(v[i].x, y * up - v[i].z * over, v[i].z * up + y * over + z - 0.6 * over)
			var m := Vector3(nr[i].x, nr[i].y * up - nr[i].z * over, nr[i].z * up + nr[i].y * over)
			nr[i] = Vector3(m.x - slope * m.z, m.y, m.z + slope * m.x).normalized()
		a[Mesh.ARRAY_VERTEX] = v
		a[Mesh.ARRAY_NORMAL] = nr
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, MeshFile.flags(a))
		out.surface_set_material(s, p.mesh.surface_get_material(s))
	return out


## The rail parts: the pieces at the place fly off, their neighbours stay bent.
func _part(near: Array, q: Vector3, v: Vector3) -> void:
	for r: Array in near:
		var t: Transform3D = r[2]
		var l := t.affine_inverse() * q
		if absf(l.x) > LONG / 2.0 + 1.0 or absf(l.z) > 2.0:
			continue
		_off(r, v * randf_range(0.55, 0.85) + Vector3(0, 1.5, 0))
	d.rubble.dust(q, v * 0.2, Vector3(1.2, 0.3, 1.2), Color(0.55, 0.48, 0.38, 0.3), 0.8)
	d.hit_heard(2.5, q, "metal")


## An explosion: the piece bends away from it, and close by it flies off. `push`: m/s, `hard`: 1 at the middle, 0 at the border.
func blast(r: Array, push: Vector3, hard: float) -> void:
	if hard > 0.35 * r[0].rule.get("give", 1.0):
		if not pieces.has(_key(r)) or not pieces[_key(r)].gone:
			_off(r, push)
			d.broke.emit("rail", r[2].origin, 0.0)
		return
	var t: Transform3D = r[2]
	var key := _key(r)
	var p: Piece = pieces.get(key)
	if p == null:
		p = _new(r, key)
	if p.gone:
		return
	var to := signf(t.basis.z.dot(push))
	for s in STATIONS:
		p.bend[s] = clampf(p.bend[s] + to * hard * 1.8, -MOST, MOST)
	p.dirty = true
	_redraw()


## One piece flies off.
func _off(r: Array, v: Vector3) -> void:
	var t: Transform3D = r[2]
	var key := _key(r)
	var p: Piece = pieces.get(key)
	if p == null:
		p = _new(r, key)
	if p.gone:
		return
	p.gone = true
	var mesh := _bent(p)
	p.drawn.queue_free()
	d.solids.hide_one(r[0], r[1], "gone")
	var box := BoxShape3D.new()
	var b := mesh.get_aabb()
	box.size = Vector3(b.size.x, 0.34, 0.12)
	var middle := _at(p, 0.0)
	var rb := d.rubble.body(mesh, box, 48.0, t.orthonormalized(), v)
	rb.get_child(1).position = Vector3(0, 0.58, middle)
	rb.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	rb.center_of_mass = Vector3(0, 0.5, middle)
	rb.angular_velocity = Vector3(randf_range(-2, 2), randf_range(-2.5, 2.5), randf_range(-1, 1))
	rb.set_meta("stuff", "metal")
	d.rubble.add(rb, false)
