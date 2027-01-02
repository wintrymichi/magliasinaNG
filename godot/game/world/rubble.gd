class_name Rubble
extends Node3D
## What comes off broken things: lumps of wall, bricks, whole trees and poles, dust. All of it has limits: at most LIVE bodies move
## at once and at most KEPT pieces lie about; the oldest far ones go first. A piece that has come to rest is no body any
## more, or a still one if it is big.

const LIVE := 110
const KEPT := 320
const SEEN_M := 220.0

class Piece:
	var body: RigidBody3D
	var tile := Vector2i.ZERO            # once at rest: where it hangs
	var small := true
	var age := 0.0
	var high := 0.0                      # where it began: far below that there is no ground
	var still := 0.0
	var clear := false                   # the car may touch it

var car: Car
var live: Array[Piece] = []
var kept: Array[Node3D] = []
var brick: ShaderMaterial
var plaster: ShaderMaterial
var floor_mat: ShaderMaterial
var heap: ShaderMaterial
var wood: ShaderMaterial
var _pads := {}                         # tile -> Node3D at its corner
var _origin := Vector2i.ZERO
var _lumps: Array[Dictionary] = []      # {mesh, shape, size}
var _bricks: Array[Dictionary] = []
var _tints := {}
var _dust: Array[GPUParticles3D] = []
var _flakes: Array[GPUParticles3D] = []
var _next := 0
var is_cut := Callable()                 ## (body, place) -> bool: this floor is solid there, but what is seen of it was blown away
var _look := 0                          # the piece asked next whether something still holds it


func _init(c: Car) -> void:
	car = c


func _ready() -> void:
	var o: Shader = load("res://shaders/world_opaque.gdshader")
	brick = _material(o, "brick", 0.9)
	plaster = _material(o, "plaster", 0.95)
	heap = _material(o, "rubble", 0.95)
	heap.set_shader_parameter("tint", Color(0.93, 0.80, 0.70))
	floor_mat = ShaderMaterial.new()
	floor_mat.shader = o
	floor_mat.set_shader_parameter("albedo_tex", load("res://world/rubble/floor.jpg"))
	floor_mat.set_shader_parameter("roughness_k", 0.55)
	wood = ShaderMaterial.new()
	wood.shader = o
	wood.set_shader_parameter("tint", Color(0.80, 0.64, 0.43))
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 14:
		_lumps.append(_lump(rng, lerpf(0.22, 0.62, pow(rng.randf(), 1.4))))
	for i in 5:
		_bricks.append(_brick(rng))
	_origin = WorldOrigin.tile
	WorldOrigin.shifted.connect(_on_shifted)
	for i in 4:
		_dust.append(_emitter(true, 26))
		_flakes.append(_emitter(false, 60))
	_warm()


## Everything is used once while the map loads: the first body and the first material of their kind took 20 to 160 ms, in the picture of
## the first blow.
func _warm() -> void:
	var at := Node3D.new()
	at.position = Vector3(0, -900, 0)
	add_child(at)
	for m: Material in [brick, tinted(Color(0.9, 0.85, 0.8)), heap, floor_mat, wood]:
		var mi := MeshInstance3D.new()
		mi.mesh = _lumps[0].mesh
		mi.material_override = m
		at.add_child(mi)
	for d: Dictionary in _lumps + _bricks:
		var b := body(d.mesh, d.shape, 1.0, Transform3D(Basis.IDENTITY, Vector3(at.get_child_count() * 2.0, 0, 0)), Vector3.ZERO)
		b.collision_layer = 0
		b.collision_mask = 0
		b.gravity_scale = 0.0
		at.add_child(b)
	get_tree().create_timer(1.0).timeout.connect(at.queue_free)


static func _material(s: Shader, file: String, rough: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = s
	m.set_shader_parameter("albedo_tex", load("res://world/rubble/%s.jpg" % file))
	m.set_shader_parameter("normal_tex", load("res://world/rubble/%s_n.jpg" % file))
	m.set_shader_parameter("has_normal", true)
	m.set_shader_parameter("roughness_k", rough)
	return m


## The plaster in the colour of a house.
func tinted(c: Color, k_light := 1.15) -> ShaderMaterial:
	var k := c.to_html(false).substr(0, 1) + c.to_html(false).substr(2, 1) + c.to_html(false).substr(4, 1) + str(k_light)
	if not _tints.has(k):
		var m: ShaderMaterial = plaster.duplicate()
		m.set_shader_parameter("tint", Color(c.r * k_light, c.g * k_light, c.b * k_light))
		_tints[k] = m
	return _tints[k]


# ---------------------------------------------------------------- shapes
func _emitter(soft: bool, n: int) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.amount = n
	p.lifetime = 4.5 if soft else 2.2
	p.one_shot = true
	p.explosiveness = 0.94
	p.emitting = false
	p.local_coords = true
	p.visibility_aabb = AABB(Vector3(-14, -6, -14), Vector3(28, 16, 28))
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mv := ShaderMaterial.new()
	mv.shader = load("res://shaders/dust_move.gdshader")
	p.process_material = mv
	var q := QuadMesh.new()
	q.size = Vector2.ONE
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/dust.gdshader")
	m.render_priority = CarShade.SMOKE_BEFORE
	m.set_shader_parameter("soft", soft)
	q.material = m
	p.draw_pass_1 = q
	add_child(p)
	return p


## A lump of wall, broken off all round: plaster on one face, bricks and mortar on the other and at the sides, which are as uneven as
## a break is.
func _lump(rng: RandomNumberGenerator, size: float) -> Dictionary:
	var n := rng.randi_range(9, 14)
	var long := rng.randf_range(0.55, 1.0)
	var turn := rng.randf() * TAU
	var thick := minf(0.28, size * rng.randf_range(0.7, 1.2)) / 2.0
	# three outlines, from the plaster to the back: {corners}
	var rings: Array[PackedVector3Array] = [PackedVector3Array(), PackedVector3Array(), PackedVector3Array()]
	for i in n:
		var a := TAU * (i + rng.randf_range(-0.35, 0.35)) / n
		var w := Vector2(cos(a), sin(a) * long).rotated(turn) * size * rng.randf_range(0.62, 1.08)
		rings[0].append(Vector3(w.x, w.y, thick))
		var m := w * rng.randf_range(0.82, 1.16)
		rings[1].append(Vector3(m.x, m.y, thick * rng.randf_range(-0.45, 0.45)))
		var b := w * rng.randf_range(0.55, 1.02)
		rings[2].append(Vector3(b.x, b.y, -thick * rng.randf_range(0.55, 1.0)))
	var face := _tool()
	var side := _tool()
	var all := PackedVector3Array()
	for i in n:
		var j := (i + 1) % n
		_out(face, Vector3(0, 0, thick), rings[0][i], rings[0][j], 1.0)
		_out(side, Vector3(0, 0, -thick * 0.8), rings[2][i], rings[2][j], 1.4)
		for r in 2:
			_out(side, rings[r][i], rings[r][j], rings[r + 1][i], 1.4)
			_out(side, rings[r][j], rings[r + 1][j], rings[r + 1][i], 1.4)
		for r in rings:
			all.append(r[i] * 0.94)
	var m := _commit(face, null)
	m = _commit(side, m)
	m.surface_set_material(0, plaster)
	m.surface_set_material(1, brick)
	var s := ConvexPolygonShape3D.new()
	s.points = all
	return {"mesh": m, "shape": s, "size": size, "kg": PI * size * size * long * thick * 2.0 * 1500.0 * 0.6}


## A triangle that looks away from the middle of its lump.
static func _out(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, m: float) -> void:
	if (c - a).cross(b - a).dot(a + b + c) < 0.0:
		_tri(st, a, c, b, m)
	else:
		_tri(st, a, b, c, m)


func _brick(rng: RandomNumberGenerator) -> Dictionary:
	var h := Vector3(0.125 * rng.randf_range(0.5, 1.0), 0.035, 0.06)
	var st := _tool()
	var x := Vector3(h.x, 0, 0)
	var y := Vector3(0, h.y, 0)
	var z := Vector3(0, 0, h.z)
	for f: Array in [[x, y, z], [y, z, x], [z, x, y]]:
		for g: float in [1.0, -1.0]:
			var c: Vector3 = f[0] * g
			var u: Vector3 = f[1] * g
			var v: Vector3 = f[2]
			quad(st, c + u + v, c - u + v, c - u - v, c + u - v, 1.4)
	var m := _commit(st, null)
	m.surface_set_material(0, brick)
	var s := BoxShape3D.new()
	s.size = h * 2.0
	return {"mesh": m, "shape": s, "size": 0.12, "kg": 2.6}


static func _tool() -> SurfaceTool:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	return st


static func _commit(st: SurfaceTool, m: ArrayMesh) -> ArrayMesh:
	st.generate_tangents()
	return st.commit(m)


## Clockwise from outside; the texture is laid on by the main axis of the face, `m` metres a repeat.
static func _tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, m: float) -> void:
	var n := (c - a).cross(b - a).normalized()
	for p: Vector3 in [a, b, c]:
		var uv := Vector2(p.x, -p.y)
		if absf(n.y) > 0.7:
			uv = Vector2(p.x, p.z)
		elif absf(n.x) > absf(n.z):
			uv = Vector2(p.z, -p.y)
		st.set_normal(n)
		st.set_uv(uv / m)
		st.add_vertex(p)


static func quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, m: float) -> void:
	_tri(st, a, b, c, m)
	_tri(st, a, c, d, m)


# ---------------------------------------------------------------- places
## The node at the corner of a tile: what hangs there keeps its place when the origin moves or the player jumps.
func pad(t: Vector2i) -> Node3D:
	if not _pads.has(t):
		var n := Node3D.new()
		n.position = WorldOrigin.to_scene(t)
		add_child(n)
		_pads[t] = n
	return _pads[t]


func _on_shifted(delta: Vector3) -> void:
	_place_pads()
	for p in live:
		var t := p.body.global_transform
		t.origin += delta
		p.high += delta.y
		p.body.global_transform = t
		PhysicsServer3D.body_set_state(p.body.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
	for e: GPUParticles3D in _dust + _flakes:
		e.position += delta


func _place_pads() -> void:
	_origin = WorldOrigin.tile
	for t: Vector2i in _pads:
		_pads[t].position = WorldOrigin.to_scene(t)


# ---------------------------------------------------------------- pieces
## Adds a moving thing. `small` ones are only drawn once they lie still.
func add(b: RigidBody3D, small: bool) -> Piece:
	while live.size() >= LIVE:
		_rest(live[0])
	b.collision_layer = Car.LOOSE
	# small ones fall through each other: in one heap their contacts were the dearest thing of a crash
	b.collision_mask = Car.GROUND | Car.FIXED | Car.RAILS | (0 if small else Car.LOOSE)
	var p := Piece.new()
	p.body = b
	p.small = small
	p.clear = small
	p.high = b.position.y
	if not small:
		b.add_collision_exception_with(car)
	add_child(b)
	live.append(p)
	return p


## Takes a moving thing out again; what hung on it may already hang elsewhere.
func drop(b: RigidBody3D) -> void:
	for p in live:
		if p.body == b:
			live.erase(p)
			break
	b.queue_free()


func body(mesh: Mesh, shape: Shape3D, kg: float, at: Transform3D, v: Vector3) -> RigidBody3D:
	var b := RigidBody3D.new()
	b.mass = kg
	b.transform = at
	b.linear_velocity = v
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.visibility_range_end = SEEN_M
	b.add_child(mi)
	if shape:
		var cs := CollisionShape3D.new()
		cs.shape = shape
		b.add_child(cs)
	return b


## Lumps and bricks of a wall, from places in the hole. `along` is the car's speed; `size` half the hole's width and height.
func wall(at: Vector3, side: Vector3, n: Vector3, size: Vector2, along: Vector3, colour: Color, lumps: int, bricks: int) -> void:
	var skin := tinted(colour, 1.35)          # the picture of the plaster is darker than the walls of the houses
	for i in lumps + bricks:
		var d: Dictionary = _lumps.pick_random() if i < lumps else _bricks.pick_random()
		var u := randf_range(-1.0, 1.0)
		var h := randf_range(-0.7, 1.0)
		var p := at + side * u * size.x + Vector3(0, h * size.y, 0) - n * randf_range(0.0, 0.25)
		# what the car meets goes with it, the rest falls down on both sides
		var goes := randf_range(0.3, 0.85) if randf() < 0.6 else randf_range(-0.08, 0.08)
		var v := along * goes * (1.0 - 0.6 * maxf(h, 0.0)) + side * u * randf_range(0.5, 2.5) \
				+ n * randf_range(-0.6, 1.8) + Vector3(0, randf_range(-0.5, 2.2), 0)
		var yaw := atan2(n.x, n.z)
		var b := body(d.mesh, d.shape, maxf(d.kg, 1.0), Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, randf() * TAU), p), v)
		b.angular_velocity = Vector3(randf_range(-4, 4), randf_range(-3, 3), randf_range(-4, 4))
		b.set_meta("stuff", "stone")
		b.set_meta("size", d.size)
		if i < lumps:
			(b.get_child(0) as MeshInstance3D).set_surface_override_material(0, skin)
		add(b, d.size < 0.42)


func dust(at: Vector3, push: Vector3, room: Vector3, colour: Color, size: float) -> void:
	_burst(_dust[_next % _dust.size()], at, push, room, colour, size, 1.4, 0.25, 1.7, 1.6)
	_next += 1


func flakes(at: Vector3, push: Vector3, room: Vector3, colour: Color, size: float, slow := false) -> void:
	_burst(_flakes[_next % _flakes.size()], at, push, room, colour, size, 0.0, 1.6 if slow else 9.0, 1.8 if slow else 0.5, 2.6)
	_next += 1


func _burst(p: GPUParticles3D, at: Vector3, push: Vector3, room: Vector3, c: Color, size: float, grow: float, fall: float, drag: float, spread: float) -> void:
	p.position = at
	var m: ShaderMaterial = p.process_material
	m.set_shader_parameter("push", push)
	m.set_shader_parameter("room", room)
	m.set_shader_parameter("colour", c)
	m.set_shader_parameter("size", size)
	m.set_shader_parameter("grow", grow)
	m.set_shader_parameter("fall", fall)
	m.set_shader_parameter("drag", drag)
	m.set_shader_parameter("spread", spread)
	p.restart()


## Something that never moved (a stump, a heap): it hangs on its tile from the start.
func lay(n: Node3D, tile: Vector2i) -> void:
	pad(tile).add_child(n)
	kept.append(n)
	_thin()


func _physics_process(dt: float) -> void:
	_held_up()
	if WorldOrigin.tile != _origin:
		# a jump: the origin was set without a move. What still flew stays behind where it was
		var was := _origin
		for p: Piece in live.duplicate():
			_rest(p, was)
		_place_pads()
	for i in range(live.size() - 1, -1, -1):
		var p := live[i]
		p.age += dt
		var v := p.body.linear_velocity.length_squared() + p.body.angular_velocity.length_squared() * 0.2
		p.still = p.still + dt if v < 0.05 or p.body.sleeping else 0.0
		if not p.clear and p.age > 0.5 and _apart(p.body):
			p.clear = true
			p.body.remove_collision_exception_with(car)
		if p.still > 0.7 and p.age > 1.5 or p.age > (8.0 if p.small else 25.0) or p.body.position.y < p.high - 150.0:
			_rest(p)


## True when the car and the thing no longer overlap.
func _apart(b: RigidBody3D) -> bool:
	var space := get_world_3d().direct_space_state
	for c in b.get_children():
		if c is CollisionShape3D:
			var q := PhysicsShapeQueryParameters3D.new()
			q.shape = c.shape
			q.transform = c.global_transform
			q.collision_mask = 0xffffffff
			q.exclude = [b.get_rid()]
			for h in space.intersect_shape(q, 12):
				if h.collider == car:
					return false
	return true


func _rest(p: Piece, origin := WorldOrigin.tile) -> void:
	live.erase(p)
	var b := p.body
	var t := b.global_transform
	var at := origin + Vector2i(floori(t.origin.x / WorldOrigin.TILE_M), floori(-t.origin.z / WorldOrigin.TILE_M))
	t.origin -= Vector3((at.x - origin.x) * WorldOrigin.TILE_M, 0, -(at.y - origin.y) * WorldOrigin.TILE_M)
	var n: Node3D
	if p.small:
		n = b.get_child(0)
		b.remove_child(n)
	else:
		# big things stay in the way, but do not move by themselves any more
		n = StaticBody3D.new()
		n.collision_layer = Car.LOOSE
		n.collision_mask = 0
		n.set_meta("stuff", b.get_meta("stuff", "stone"))
		for c in b.get_children():
			b.remove_child(c)
			n.add_child(c)
	b.queue_free()
	if b.has_meta("size"):
		n.set_meta("lies", b.get_meta("size") / 2.0)
	n.transform = t
	lay(n, at)


## One piece a step: what came to rest jammed in the opening, or on a wall or a floor that has gone since, hung in the air. It falls
## to what is below.
func _held_up() -> void:
	if kept.is_empty():
		return
	_look = (_look + 1) % kept.size()
	var n := kept[_look]
	if not is_instance_valid(n) or not n.is_inside_tree() or not n.has_meta("lies") or n.global_position.distance_squared_to(car.global_position) > 3600.0:
		return
	var r: float = n.get_meta("lies")
	var down := INF
	var holds := 0
	for m in under(n):
		if m < r + 0.3:
			holds += 1
		else:
			down = minf(down, m)
	if holds > 1 or down == INF:             # one corner on an edge is not enough
		return
	var fall := down - r * 0.6
	n.create_tween().tween_property(n, "position:y", n.position.y - fall, sqrt(fall / 4.9)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


## m from its middle down to what is there and seen, at five places of a piece at rest; INF: nothing within 30 m.
func under(n: Node3D) -> Array[float]:
	var r: float = n.get_meta("lies") * 0.6
	var space := get_world_3d().direct_space_state
	var at := n.global_position
	var out: Array[float] = []
	for o: Vector3 in [Vector3.ZERO, Vector3(r, 0, 0), Vector3(-r, 0, 0), Vector3(0, 0, r), Vector3(0, 0, -r)]:
		var q := PhysicsRayQueryParameters3D.create(at + o, at + o + Vector3.DOWN * 30.0, Car.GROUND | Car.FIXED | Car.LOOSE)
		if n is StaticBody3D:
			q.exclude = [n.get_rid()]
		out.append(INF)
		for k in 4:
			var hit := space.intersect_ray(q)
			if hit.is_empty():
				break
			if not (is_cut.is_valid() and is_cut.call(hit.collider, hit.position)):
				out[-1] = at.y - hit.position.y
				break
			q.exclude = q.exclude + [hit.rid]
	return out


## The oldest that nobody sees go first.
func _thin() -> void:
	while kept.size() > KEPT:
		var out := 0
		for i in mini(80, kept.size()):
			if kept[i].is_inside_tree() and kept[i].global_position.distance_squared_to(car.global_position) > 70.0 * 70.0:
				out = i
				break
		kept[out].queue_free()
		kept.remove_at(out)


func forget() -> void:
	for p in live:
		p.body.queue_free()
	live.clear()
	kept.clear()
	for t: Vector2i in _pads:
		_pads[t].queue_free()
	_pads.clear()
