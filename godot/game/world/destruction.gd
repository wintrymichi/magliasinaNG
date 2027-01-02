class_name Destruction
extends Node3D
## What the car breaks. Houses: a hole where it hits, with a room behind it and rubble. Trees, poles and small things are in
## breaking.gd, guard rails in rails.gd, loose pieces in rubble.gd.
##
## A wall must be out of the way before the car touches it, or the physics stops the car first: every step looks a little
## ahead. Whether it breaks is a matter of energy: half the mass times the square of the speed at which the car comes
## at it. What breaking takes is taken from the car, at the place of the blow, so an off-centre hit also turns it.
## Damage is kept for the drive: a tile that comes back gets its holes again.

signal broke(what: String, at: Vector3, lost: float)   ## lost: m/s the car lost

const J_M2 := {"wall": 13000.0, "stone": 21000.0, "inner": 3500.0}   ## to break a square metre
const NEAR_M := 45.0
const WATCH_S := 0.25
const LATER_US := 2000                 ## for the rest of a blow in one frame
const SLICE_US := 200                   ## for the search in one step
const FIELD_M := 32.0
const ANYWHERE := Vector2i(1 << 20, 0)
const STEPS_AT_WALLS := 3              ## physics steps in one picture while walls break
const TASKS := 3                        ## meshes read at a time
const DOWN := Vector3(0, 40, 0)

var world: TicinoWorld
var car: Car
var solids: NearSolids
var rubble: Rubble
var rails: Rails
var breaking: Breaking
var sound: CarSound
var on := true:
	set(v):
		on = v
		car.collision_mask = car.collision_mask & ~Car.RAILS if v else car.collision_mask | Car.RAILS
var holes := {}                         # tile -> Array[MeshCut.Hole]
var posts: Array[Dictionary] = []       # signs that are gone: {hole, mesh}
var stats := {"walls": 0, "worst_ms": 0.0, "step_ms": 0.0}
var took := [0, 0, 0, 0]                # microseconds of the last step: looking round, preparing, things, walls
var _holders := {}                      # node of a tile -> Array[MeshCut.Holder]
var _field := {}                        # node of a tile -> {square of FIELD_M: its holders there, ANYWHERE: those without a box or very wide}
var _rooms: Array[Dictionary] = []      # {tile, at, side, n, half, holders}
var signs: Array[MeshCut.Holder] = []   # meshes of many small things round the car, for breaking.gd
var _wait := 0.0
var _rest := false                      # nothing near to prepare
var _to_see: Array[Array] = []          # tiles that came: [node, its children that are still to be looked at]
var _round := 0                         # rounds since the last rest
var _scan: Array = []                   # nodes of _holders that this round has still to look through
var _found: Array[Array] = []           # what it has found: [distance squared, holder]
var _next: Array[Array] = []            # the same of the last round, the nearest at the end
var _tasks := {}                        # MeshCut.Holder -> task that reads it
var _urgent := {}                       # holders that wait for a hole, however far they are
var _later: Array[Callable] = []        # the rest of a blow, a little every frame
var _slack := 0.0                       # s for which fewer steps a picture are allowed
var _steps := 8                         # how many it was before
var _until := 0                         # the end of this frame's part
var _run := {}                          # what `broke` is told once a blow


func _init(w: TicinoWorld, c: Car, s: NearSolids) -> void:
	world = w
	car = c
	solids = s
	car.struck.connect(_touched)
	broke.connect(func(what: String, at: Vector3, lost: float) -> void:
		if sound:
			sound.blows.broke(what, at, lost))


func _ready() -> void:
	world.levels.came.connect(_came)
	process_physics_priority = -5            # before the car's step, and before sounds and vibration look at its blows
	rubble = Rubble.new(car)
	add_child(rubble)
	rails = Rails.new(self)
	add_child(rails)
	breaking = Breaking.new(self)
	add_child(breaking)


func _physics_process(dt: float) -> void:
	if _slack > 0.0:
		_slack -= dt
		if _slack <= 0.0:
			Engine.max_physics_steps_per_frame = _steps
	if not on or car.freeze:
		return
	var t := [Time.get_ticks_usec()]
	_wait -= dt
	if _wait <= 0.0:
		_wait = WATCH_S
		_watch()
		if _rest:
			_rest = false
			_round = 0
	t.append(Time.get_ticks_usec())
	_see_more()
	_prepare()
	t.append(Time.get_ticks_usec())
	breaking.look(dt)
	t.append(Time.get_ticks_usec())
	if car.linear_velocity.length_squared() > 9.0:
		_walls(dt)
	t.append(Time.get_ticks_usec())
	for i in 4:
		took[i] = t[i + 1] - t[i]
		if took[i] > 300:
			SlowFrames.note(["round the car", "making ready", "things", "walls"][i], t[i] + Time.get_ticks_usec() - t[i + 1])
	var ms: float = (t[-1] - t[0]) / 1000.0
	stats.step_ms = lerpf(stats.step_ms, ms, 0.02)
	if ms > stats.worst_ms:
		stats.worst_ms = ms
		stats.worst = range(1, t.size()).map(func(i: int) -> float: return (t[i] - t[i - 1]) / 1000.0)      # looking round, preparing, things, walls


func _process(_dt: float) -> void:
	_until = Time.get_ticks_usec() + LATER_US
	while not _later.is_empty() and Time.get_ticks_usec() < _until:
		var t := Time.get_ticks_usec()
		var c: Callable = _later.pop_front()
		c.call()
		SlowFrames.note("later " + c.get_method(), t)


# ---------------------------------------------------------------- the blow
## The car hits something at `at` (scene) that pushes it along `n`. If it comes hard enough to spend `energy` (J), it
## loses that and the share of a thing of `kg` it takes along; true. Otherwise nothing happens.
func strike(at: Vector3, n: Vector3, energy: float, kg: float, what: String) -> bool:
	var com := car.global_transform * car.center_of_mass
	var r := at - com
	var v := car.linear_velocity + car.angular_velocity.cross(r)
	var vn := -v.dot(n)
	if vn <= 0.0:
		return false
	var turn := car.get_inverse_inertia_tensor() * r.cross(n)
	var m := 1.0 / (1.0 / car.mass + n.dot(turn.cross(r)))
	if 0.5 * m * vn * vn < energy:
		stats.held = "%s: %.0f of %.0f kJ" % [what, 0.5 * m * vn * vn / 1000.0, energy / 1000.0]
		return false
	var left := sqrt(vn * vn - 2.0 * energy / m) * m / (m + kg)
	var j := m * (vn - left)
	car.linear_velocity += n * j / car.mass
	car.angular_velocity += turn * j
	car._last_v += n * j / car.mass          # it is not the blow of what the body touches in the same step
	car._last_w += turn * j
	hit_heard(j / car.mass, at, what)
	var wide := Vector3.UP.cross(n) * (0.7 if what in ["wall", "stone", "inner"] else 0.08)
	bend_car(at - wide, at + wide, n * j / car.mass)
	broke.emit(what, at, j / car.mass)
	return true


## A blow away from the car, such as a tree that lands.
func sound_at(what: String, at: Vector3, volume: float) -> void:
	if sound:
		sound.blows.fell(what, at, volume)


## The car's own damage (car_damage.gd): the ends of what it met and its change of speed there, all in the scene.
func bend_car(a: Vector3, b: Vector3, change: Vector3) -> void:
	var to := car.global_transform.affine_inverse()
	car.struck_all.emit(_on_car(to * a), _on_car(to * b), change * car.global_basis)


func _on_car(p: Vector3) -> Vector3:
	return p.clamp(Vector3(-0.86, 0.2, -2.0), Vector3(0.86, 1.4, 2.0))


## For the sounds and the vibration, which look at what the body touched.
func hit_heard(dv: float, at: Vector3, what: String) -> void:
	if dv > car.hit:
		car.hit = dv
		car.hit_at = at - car.global_position
		var kind: String = {"wall": "stone", "inner": "stone"}.get(what, what)
		if not _run.has(kind):
			var o := Node.new()
			o.set_meta("stuff", kind)
			add_child(o)
			_run[kind] = o
		car.hit_on = _run[kind]


# ---------------------------------------------------------------- the meshes near the car
func _watch() -> void:
	for n: Variant in _holders.keys():
		if not is_instance_valid(n) or n.is_queued_for_deletion():
			_holders.erase(n)
			_field.erase(n)
	var here := WorldOrigin.tile_at(car.global_position)
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var t := here + Vector2i(dx, dy)
			for r: int in world.index.radii.get(t, []):
				_see(world.loaded.get("objects_%d_%d_%d" % [t.x, t.y, r]), t)
	var c := world._cell_at(car.global_position)
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var k := c + Vector2i(dx, dy)
			var n: Node3D = world.loaded.get("cell_%d_%d_0" % [k.x, k.y])
			_see(n, Vector2i(floori(k.x / 6.0), floori(k.y / 6.0)))
	signs.clear()
	var me := AABB(car.global_position, Vector3.ZERO).grow(6.0 + car.linear_velocity.length() * WATCH_S * 2.0)
	for n: Variant in _holders:
		if n.has_meta("signs"):
			for h: MeshCut.Holder in _holders[n]:
				if h.split and is_instance_valid(h.node) and _box(h).intersects(me):
					signs.append(h)


func _see(n: Node3D, tile: Vector2i) -> void:
	if n == null or _holders.has(n):
		return
	var list: Array[MeshCut.Holder] = []
	_holders[n] = list
	n.set_meta("break_tile", tile)
	_to_see.append([n, n.get_children()])


## A tile has hundreds of children: a few a step.
func _see_more() -> void:
	var until := Time.get_ticks_usec() + SLICE_US
	while not _to_see.is_empty() and Time.get_ticks_usec() < until:
		var n: Variant = _to_see[0][0]
		var kids: Array = _to_see[0][1]
		if kids.is_empty() or not is_instance_valid(n):
			_to_see.pop_front()
			continue
		var c: Variant = kids.pop_back()
		if not is_instance_valid(c) or c.has_meta("held"):
			continue
		var h: MeshCut.Holder = null
		if c is MeshInstance3D:
			h = _holder(c)
		elif c is StaticBody3D and c.has_meta("ground"):
			h = MeshCut.Holder.new()
			h.node = c.get_child(0)
			h.solid = true
			if c.has_meta("box"):
				h.box = c.get_meta("box")
				h.boxed = true
		if h:
			_hold(n, c, h)


func _hold(n: Node3D, c: Node3D, h: MeshCut.Holder) -> void:
	c.set_meta("held", true)
	_holders[n].append(h)
	_enter(n, h)
	if h.split:
		n.set_meta("signs", true)
	_rest = false
	_again(h)                                # holes made before the tile was let go


## Something that can break, null for anything else.
func _holder(c: MeshInstance3D) -> MeshCut.Holder:
	if c.mesh is not ArrayMesh or not c.basis.is_equal_approx(Basis.IDENTITY):
		return null
	if c.visibility_range_begin > 0.0 or c.mesh.resource_path != "" and not c.mesh.resource_path.ends_with("_0.res"):
		return null                          # a coarser level, also when it stands in for the finest (Levels)
	var props: bool = c.is_in_group("g_props")
	if not (props or c.is_in_group("g_buildings") or c.is_in_group("g_walls") or c.is_in_group("g_house_looks")):
		return null
	var h := MeshCut.Holder.new()
	h.node = c
	h.split = props
	h.box = c.get_aabb()                     # kept: its mesh may go away (Levels) while the holder stays
	h.boxed = true
	return h


## The finest level of something came after its tile (Levels).
func _came(tile: Node3D, c: MeshInstance3D) -> void:
	if not _holders.has(tile):
		return
	if c.has_meta("held"):
		for old: MeshCut.Holder in _holders[tile]:
			if is_same(old.node, c):         # it was away and is back, without the holes it had
				_rest = false
				if old.drawn:
					old.show()
				return
	var h := _holder(c)
	if h:
		_hold(tile, c, h)


## The box of a holder's mesh in the scene.
func _box(h: MeshCut.Holder) -> AABB:
	if not h.boxed:
		h.boxed = true
		h.box = box_of((h.node.shape as ConcavePolygonShape3D).get_faces()) if h.solid else h.node.get_aabb()
	return AABB(h.box.position + h.node.global_position, h.box.size)


static func box_of(f: PackedVector3Array) -> AABB:
	if f.is_empty():
		return AABB()
	var a := f[0]
	var b := a
	for v in f:
		a = a.min(v)
		b = b.max(v)
	return AABB(a, b - a)


## May this box (scene) touch the holder? For a body its cell of 64 m is asked first, its own box takes longer.
func _meets(h: MeshCut.Holder, b: AABB) -> bool:
	if not is_instance_valid(h.node):
		return false
	if h.solid and not h.boxed and h.node.has_meta("tile") == false:
		var p := h.node.global_position
		if not AABB(p + Vector3(-12, -5000, -76), Vector3(88, 10000, 88)).intersects(b):
			return false
	return _box(h).intersects(b)


## Gets the next mesh near the car ready, one at a time on a worker.
func _prepare() -> void:
	for h: MeshCut.Holder in _tasks.keys():
		if WorkerThreadPool.is_task_completed(_tasks[h]):
			Pool.wait(_tasks[h])
			_tasks.erase(h)
			_urgent.erase(h)
			if h.pieces.is_empty():
				_again(h)
			else:
				_apart(h)
				break                            # one a step: Jolt makes its shapes then
	if not _rest:
		_search()
	if _tasks.size() >= TASKS:
		return
	var h: MeshCut.Holder = null
	for q: MeshCut.Holder in _urgent.keys():
		if q.ready or not is_instance_valid(q.node):
			_urgent.erase(q)
		elif not _tasks.has(q) and not q.away():
			h = q
			break
	while h == null and not _next.is_empty():
		h = _next.pop_back()[1]
		if h.ready or not is_instance_valid(h.node) or _tasks.has(h) or h.away():
			h = null
	if h:
		h.read()
		_tasks[h] = WorkerThreadPool.add_task(h.index_apart if h.solid else h.index)


## The body of a cell gives way to one with a shape for each of its parts.
func _apart(h: MeshCut.Holder) -> void:
	var parts := h.pieces
	h.pieces = []
	if not is_instance_valid(h.node) or not h.node.is_inside_tree():
		return
	var old: StaticBody3D = h.node.get_parent()
	var tile: Node = old.get_parent()
	if not _holders.has(tile) or old.get_child_count() != 1:
		_again(h)
		return
	var t0 := Time.get_ticks_usec()
	var b := StaticBody3D.new()
	b.collision_layer = old.collision_layer
	b.collision_mask = old.collision_mask
	b.physics_material_override = old.physics_material_override
	b.transform = old.transform
	for k in old.get_meta_list():
		b.set_meta(k, old.get_meta(k))
	for g in old.get_groups():
		b.add_to_group(g)
	var backs: bool = (h.node.shape as ConcavePolygonShape3D).backface_collision
	for q in parts:
		var s := ConcavePolygonShape3D.new()
		s.backface_collision = backs
		s.set_faces(q.surfaces[0][Mesh.ARRAY_VERTEX])
		var cs := CollisionShape3D.new()
		cs.shape = s
		b.add_child(cs)
		q.node = cs
	var name_of := old.name
	tile.remove_child(old)
	old.queue_free()
	b.name = name_of
	tile.add_child(b)
	var list: Array[MeshCut.Holder] = _holders[tile]
	list.remove_at(list.find(h))
	list.append_array(parts)
	h.gone = true
	for q in parts:
		_enter(tile, q)
	SlowFrames.note("body in parts", t0)
	for q in parts:
		_again(q)


## Looks through the meshes for those near the car that are not ready, in rounds of a few steps each.
func _search() -> void:
	var until := Time.get_ticks_usec() + SLICE_US
	var p := car.global_position + car.linear_velocity * 1.0
	while Time.get_ticks_usec() < until:
		if _scan.is_empty():
			_found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
			_next = _found
			_found = []
			_scan = _holders.keys()
			_rest = _next.is_empty() and _round > 1 and _to_see.is_empty()      # all is there: again when the car has moved on
			_round += 1
			return
		var n: Variant = _scan.pop_back()
		if not is_instance_valid(n) or not _holders.has(n):
			continue
		for h: MeshCut.Holder in _holders[n]:
			if h.ready or not is_instance_valid(h.node) or _tasks.has(h) or h.away():
				continue
			var b := _box(h)
			var q := p.clamp(b.position, b.end)
			var d := Vector2(q.x - p.x, q.z - p.z).length_squared()
			if d < NEAR_M * NEAR_M:
				_found.append([d, h])


func _exit_tree() -> void:
	if _slack > 0.0:
		Engine.max_physics_steps_per_frame = _steps
	for h: MeshCut.Holder in _tasks:
		Pool.wait(_tasks[h])


## Cuts the holes that a mesh that came back does not have yet.
func _again(h: MeshCut.Holder) -> void:
	if not is_instance_valid(h.node) or not h.node.is_inside_tree():
		return
	if h.split:
		_signs_again(h)
		return
	var changed := false
	var tile: Vector2i = h.node.get_meta("tile") if h.node.has_meta("tile") else _tile_of(h)
	for y in range(-1, 2):
		for x in range(-1, 2):
			var t := tile + Vector2i(x, y)
			for hole: MeshCut.Hole in holes.get(t, []):
				var d := WorldOrigin.to_scene(t) - h.node.global_position
				var a := AABB(hole.box.position + WorldOrigin.to_scene(t), hole.box.size)
				if not _meets(h, a):
					continue
				if not h.ready:
					if not _now_ready(h):
						return
				changed = not h.cut(hole.moved(d)).is_empty() or changed
	if h.solid:
		for q in posts:
			var by := WorldOrigin.to_scene(q.hole.tile)
			if _meets(h, AABB(q.hole.box.position + by, q.hole.box.size)):
				if not h.ready:
					if not _now_ready(h):
						return
				changed = not h.cut(q.hole.moved(by - h.node.global_position)).is_empty() or changed
	if changed:
		h.show()


## Signs that flew off before the tile was let go do not come back.
func _signs_again(h: MeshCut.Holder) -> void:
	if not h.ready:
		return
	var changed := false
	for q in posts:
		if q.mesh != h.path:
			continue
		var p: Vector3 = q.hole.box.get_center() + WorldOrigin.to_scene(q.hole.tile) - h.node.global_position
		for part in h.parts:
			if not part.has("gone") and part.box.get_center().distance_to(p) < 0.1:
				h.take(part.tris, Vector3.ZERO)
				part.gone = true
				changed = true
	if changed:
		h.show()


func _tile_of(h: MeshCut.Holder) -> Vector2i:
	var n: Node = h.node
	while n and not n.has_meta("break_tile"):
		n = n.get_parent()
	return n.get_meta("break_tile") if n else WorldOrigin.tile


# ---------------------------------------------------------------- walls
## Looks ahead of the car's body for a wall, and breaks it when the blow is strong enough.
func _walls(dt: float) -> void:
	var space := get_world_3d().direct_space_state
	var xf := car.global_transform
	var com := xf * car.center_of_mass
	for c: Vector3 in [Vector3(0, 0.55, -1.97), Vector3(-0.8, 0.55, -1.95), Vector3(0.8, 0.55, -1.95), Vector3(-0.84, 0.55, 0), Vector3(0.84, 0.55, 0),
			Vector3(0, 0.55, 1.97), Vector3(-0.8, 0.55, 1.95), Vector3(0.8, 0.55, 1.95), Vector3(0, 1.2, -0.6)]:
		var p := xf * c
		var v := car.linear_velocity + car.angular_velocity.cross(p - com)
		var out := xf.basis * Vector3(c.x, 0, c.z)
		if v.dot(out) <= 0.0 or v.length_squared() < 9.0:
			continue
		var dir := v.normalized()
		var q := PhysicsRayQueryParameters3D.create(p - dir * 0.5, p + v * dt * 2.0 + dir * 0.12, Car.GROUND)
		q.exclude = [car.get_rid()]
		var h := space.intersect_ray(q)
		if h.is_empty() or absf(h.normal.y) > 0.4:
			continue
		var n: Vector3 = Vector3(h.normal.x, 0, h.normal.z).normalized()
		if n.dot(v) > 0.0:
			n = -n
		if -n.dot(v) < 3.0:
			continue
		if _break_wall(h.position, n, v):
			return


## The rays look for walls that stand across the way. The end of a wall that runs along it is met only when the car
## touches it: then the car gets its speed back and the wall breaks.
func _touched(body: Object, impulse: Vector3, at: Vector3) -> void:
	var push := Vector3(impulse.x, 0, impulse.z)
	if not on or not (body.has_meta("ground") or body.has_meta("room")) or push.length() < 3.0 * car.mass or push.length() < absf(impulse.y):
		return
	var was := [car.linear_velocity, car.angular_velocity, car._given]
	car.give_back(1.0)
	var v := car.linear_velocity
	var n := -Vector3(v.x, 0, v.z).normalized()
	if n == Vector3.ZERO or not _break_wall(at, n, v, true):
		car.linear_velocity = was[0]
		car.angular_velocity = was[1]
		car._given = was[2]


## The holders that a box (scene) may touch. There are thousands near the car: asking each took a millisecond in the step that breaks a wall.
func _near(box: AABB) -> Array[MeshCut.Holder]:
	var out: Array[MeshCut.Holder] = []
	for n: Variant in _holders:
		if not is_instance_valid(n) or not _field.has(n):
			continue
		var at: Vector3 = box.position - n.global_position
		var some: Array = _field[n].get(ANYWHERE, [])
		for x in range(floori(at.x / FIELD_M), floori((at.x + box.size.x) / FIELD_M) + 1):
			for z in range(floori(at.z / FIELD_M), floori((at.z + box.size.z) / FIELD_M) + 1):
				some = some + _field[n].get(Vector2i(x, z), [])
		for h: MeshCut.Holder in some:
			if not h.gone and _meets(h, box) and not h in out:
				out.append(h)
	return out


## Enters a holder in the squares of its tile.
func _enter(n: Node3D, h: MeshCut.Holder) -> void:
	var f: Dictionary = _field.get_or_add(n, {})
	if h.boxed and h.node.is_inside_tree() and n.is_inside_tree():
		var a := h.box.position + h.node.global_position - n.global_position
		var b := a + h.box.size
		var from := Vector2i(floori(a.x / FIELD_M), floori(a.z / FIELD_M))
		var to := Vector2i(floori(b.x / FIELD_M), floori(b.z / FIELD_M))
		if (to.x - from.x + 1) * (to.y - from.y + 1) <= 64:
			for x in range(from.x, to.x + 1):
				for z in range(from.y, to.y + 1):
					f.get_or_add(Vector2i(x, z), []).append(h)
			return
	f.get_or_add(ANYWHERE, []).append(h)


## What stands at a place: "wall" (house), "stone" (a wall along a road or garden), "inner", or "" for what does not break.
func _what(at: Vector3, n: Vector3) -> Dictionary:
	var box := AABB(at, Vector3.ZERO).grow(0.35)
	for r in _rooms:
		for h: MeshCut.Holder in r.holders:
			if not h.solid and _flat_on(h, box, n):
				return {"kind": "inner", "colour": Color(0.93, 0.91, 0.86)}
	for h in _near(box):
		if h.solid or h.split:
			continue
		if not h.ready:
			_urgent[h] = true                    # what the disk has not given yet holds
			continue
		var k := _flat_on(h, box, n)
		if k:
			var stone: bool = h.node.is_in_group("g_walls")
			return {"kind": "stone" if stone else "wall", "colour": _colour_of(h, k)}
	return {}


## A triangle of the mesh that stands upright along the wall here: its key + 1, or 0.
func _flat_on(h: MeshCut.Holder, box: AABB, n: Vector3) -> int:
	for k: int in h.near(AABB(box.position - h.node.global_position, box.size)):
		var c := h.corners(k)
		var m := (c[2] - c[0]).cross(c[1] - c[0]).normalized()
		if n == Vector3.ZERO and absf(m.y) < 0.2 and absf(m.dot(box.get_center() - h.node.global_position - c[0])) < 0.3 \
				or absf(m.dot(n)) > 0.9 and absf(m.dot(box.get_center() - h.node.global_position - c[0])) < 0.3:
			return k + 1
	return 0


func _colour_of(h: MeshCut.Holder, k: int) -> Color:
	k -= 1
	var s := k >> 24
	var c := Color.WHITE
	if not _is_wall(h.kinds[s]):
		return Color(0.88, 0.84, 0.77)       # a door or a pipe stood there: what flies is still wall
	var a: Array = h.surfaces[s]
	if a[Mesh.ARRAY_COLOR] != null:
		c = a[Mesh.ARRAY_COLOR][a[Mesh.ARRAY_INDEX][(k & 0xffffff) * 3]]
	c *= h.tint(s)
	c.a = 1.0
	return c if c.get_luminance() > 0.3 else c.lerp(Color(0.88, 0.84, 0.77), 0.6)


static func _is_wall(kind: String) -> bool:
	return ("bld_" in kind or "wall" in kind or "plaster" in kind or "atlas" in kind) and not "roof" in kind


func _ray(a: Vector3, b: Vector3) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(a, b, Car.GROUND, [car.get_rid()])
	return get_world_3d().direct_space_state.intersect_ray(q)


func _ground(p: Vector3, up := 1.2) -> float:
	var h := _ray(p + Vector3(0, up, 0), p - Vector3(0, 6, 0))
	return h.position.y if h and h.normal.y > 0.5 else -INF


func _break_wall(at: Vector3, n: Vector3, v: Vector3, end_on := false) -> bool:
	var t0 := Time.get_ticks_usec()
	var what := _what(at, Vector3.ZERO if end_on else n)
	SlowFrames.note("wall, what", t0)
	if what.is_empty():
		return false
	var side := n.cross(Vector3.UP).normalized()
	var fast := -v.dot(n)
	# a car that comes at an angle needs a wider hole
	var wide := 2.5 + clampf(absf(v.dot(side)) / maxf(fast, 1.0), 0.0, 1.2) + clampf(fast / 40.0, 0.0, 0.7)
	var high := randf_range(1.95, 2.35) + clampf(fast / 60.0, 0.0, 0.5)
	var ground := _ground(at + n * 0.6)
	if ground == -INF:
		ground = car.global_position.y
	# where the middle of the car goes through the wall, not where its corner touches
	var mid := car.global_position + v * ((car.global_position - at).dot(n) / fast)
	var c := Vector3(mid.x, ground, mid.z)
	c = at + side * clampf((c - at).dot(side), -1.3, 1.3)
	c.y = ground
	if what.kind != "inner" and _earth(c - n * 0.9, ground):
		return false                         # a slope behind it holds it
	var energy: float = J_M2[what.kind] * wide * high * _left(c, side, wide, high)
	if end_on:
		energy = J_M2[what.kind] * 1.4 * high
	t0 = Time.get_ticks_usec()
	if not strike(at, n, energy, 60.0, what.kind):
		return false
	SlowFrames.note("wall, strike", t0)
	# several walls in a row: a long picture asks for many steps in the next one, and each of them meets another wall. For half a
	# second the game may rather run a little slow
	if _slack <= 0.0:
		_steps = Engine.max_physics_steps_per_frame
	_slack = 0.5
	Engine.max_physics_steps_per_frame = mini(_steps, STEPS_AT_WALLS)
	t0 = Time.get_ticks_usec()
	var took := PackedInt32Array()
	var hole := _hole(c, side, n, wide, high, 1.4 if end_on else 0.75)
	took.append(Time.get_ticks_usec() - t0)
	SlowFrames.note("wall, hole", t0)
	var bare := {"edges": [], "glass": 0.0}
	cut(hole, bare)
	_later.append(_edge.bind(bare, hole.tile, what))
	if what.kind != "stone" and not _in_room(c - n * 1.0 + Vector3(0, 1.0, 0)):
		_later.append(_room.bind(c, side, n, what, hole))
	_later.append(_heap.bind(c + n * 0.55, side, n, wide))
	took.append(Time.get_ticks_usec() - t0)
	var place := c + Vector3(0, high * 0.5, 0)
	var many := 0.5 if what.kind == "inner" else 1.0
	var t1 := Time.get_ticks_usec()
	for i in 3:                              # a third at once, the others in the next pictures, before the dust has gone
		var some := rubble.wall.bind(place, side, n, Vector2(wide, high) * 0.42, v, what.colour, int(3 * many + 0.5), int(4.4 * many + 0.5))
		if i == 0:
			some.call()
		else:
			_later.append(some)
	SlowFrames.note("wall, pieces", t1)
	rubble.dust(place + n * 0.2, v * 0.25 + n * 1.5, Vector3(1.4, 1.0, 1.4), Color(0.74, 0.70, 0.64, 0.42), 1.2)
	rubble.dust(place - n * 0.8, v * 0.45, Vector3(1.0, 0.8, 1.0), Color(0.42, 0.40, 0.37, 0.4), 1.1)
	rubble.flakes(place, v * 0.4 + n * 2.0, Vector3(1.0, 0.9, 1.0), Color(0.60, 0.42, 0.34, 1.0), 0.05)
	_later.append(func() -> void:
		if bare.glass > 0.2:
			if sound:
				sound.blows.pane(place, bare.glass)
			rubble.flakes(place, v * 0.3 + n * 2.0, Vector3(1.0, 0.7, 1.0), Color(0.75, 0.87, 0.9, 0.8), 0.06))
	took.append(Time.get_ticks_usec() - t0)
	stats.last = took                        # after the shape, the collision, all of it (microseconds)
	stats.walls += 1
	return true


## Is there earth behind the wall, higher than a car can go in on?
func _earth(p: Vector3, ground: float) -> bool:
	var h := _ray(p + Vector3(0, 1.7, 0), p - Vector3(0, 0.2, 0))
	return not h.is_empty() and h.normal.y > 0.5 and h.position.y > ground + 0.75 and h.collider.has_meta("terrain")


## The share of a new hole that is still wall.
func _left(c: Vector3, side: Vector3, wide: float, high: float) -> float:
	var there := 0
	var near: Array[MeshCut.Hole] = []
	var t := WorldOrigin.tile_at(c)
	var zero := WorldOrigin.to_scene(t)
	for h: MeshCut.Hole in holes.get(t, []):
		if h.box.grow(3.0).has_point(c - zero):
			near.append(h)
	if near.is_empty():
		return 1.0
	for i in 5:
		for j in 4:
			var p := c - zero + side * wide * (i - 2) * 0.22 + Vector3(0, high * (j + 0.5) / 4.0, 0)
			if not near.any(func(h: MeshCut.Hole) -> bool: return h.has(p)):
				there += 1
	return there / 20.0


## The shape of the hole: two uneven convex pieces, straight at the ground.
func _hole(c: Vector3, side: Vector3, n: Vector3, wide: float, high: float, deep := 0.75) -> MeshCut.Hole:
	var h := MeshCut.Hole.new()
	h.tile = WorldOrigin.tile_at(c)
	var zero := WorldOrigin.to_scene(h.tile)
	var o := c - zero
	h.floor_y = o.y
	for k in 6:
		var pts := PackedVector2Array()
		var off := Vector2(0, 0) if k == 0 else Vector2(randf_range(-0.47, 0.47) * wide, high * randf_range(0.12, 0.95))
		var w := wide * 0.5 if k == 0 else wide * randf_range(0.08, 0.24)
		for i in 11:
			var a := TAU * (i + randf_range(-0.35, 0.35)) / 11.0
			var r := Vector2(cos(a), sin(a))
			r = r / pow(pow(absf(r.x), 3.2) + pow(absf(r.y), 3.2), 1.0 / 3.2) * randf_range(0.86, 1.08)
			pts.append(off + (Vector2(r.x * w, high * 0.5 + r.y * high * 0.5) if k == 0 else r * w))
		if k == 0:
			pts.append(Vector2(-w * 0.98, -0.1))
			pts.append(Vector2(w * 0.98, -0.1))
		pts = Geometry2D.convex_hull(pts)
		var planes: Array = [Plane(n, n.dot(o) + 1.1), Plane(-n, -n.dot(o) + deep)]
		for i in pts.size() - 1:
			var a := pts[i]
			var b := pts[i + 1]
			var e := (b - a).normalized()
			if (b - a).length_squared() < 1e-6:
				continue
			var m := side * e.y - Vector3.UP * e.x          # the hull goes counter-clockwise: out is to the right
			var p := o + side * a.x + Vector3.UP * a.y
			planes.append(Plane(m, m.dot(p)))
		var mine := AABB(o + side * pts[0].x + Vector3.UP * pts[0].y, Vector3.ZERO)
		for q in pts:
			for d: float in [1.1, -deep]:
				mine = mine.expand(o + side * q.x + Vector3.UP * q.y + n * d)
		if k == 0:
			var r := Rect2(pts[0], Vector2.ZERO)
			for q in pts:
				r = r.expand(q)
			h.way = [planes[0], planes[1], Plane(side, side.dot(o) + r.end.x), Plane(-side, -side.dot(o) - r.position.x),
					Plane(Vector3.UP, o.y + r.end.y), Plane(Vector3.DOWN, -o.y - r.position.y)]
		h.prisms.append(planes)
		h.boxes.append(mine)
		h.box = mine if k == 0 else h.box.merge(mine)
	return h


## Cuts a hole into everything that is there and keeps it for later. {edges, glass}
## The collision goes at once, before the car is there; what is seen follows over the next frames, behind the dust.
func cut(hole: MeshCut.Hole, out: Dictionary) -> void:
	holes.get_or_add(hole.tile, []).append(hole)
	var zero := WorldOrigin.to_scene(hole.tile)
	var box := AABB(hole.box.position + zero, hole.box.size)
	var all := _near(box)
	for r in _rooms:
		for h: MeshCut.Holder in r.holders:
			if _meets(h, box):
				all.append(h)
	for h in all:
		if h.split:
			continue
		if h.solid:
			_cut_one(h, hole, out)
		else:
			_later.append(_cut_one.bind(h, hole, out))


func _cut_one(h: MeshCut.Holder, hole: MeshCut.Hole, out: Dictionary) -> void:
	if not is_instance_valid(h.node):
		return
	if not h.ready:
		stats.late = stats.get("late", 0) + 1
		if not _now_ready(h):
			return                               # it gets the hole when it has been read
	var d := WorldOrigin.to_scene(hole.tile) - h.node.global_position
	var t0 := Time.get_ticks_usec()
	var bits: Array[Dictionary] = []
	if h.solid:
		bits = h.cut(hole.moved(d))
		SlowFrames.note("cut, body", t0)
		if not bits.is_empty():
			t0 = Time.get_ticks_usec()
			h.show()
			SlowFrames.note("show, body", t0)
		return
	var here := hole.moved(d)
	_cut_some(h, here, d, h.near(here.box).keys(), bits, out)


## A mesh is cut until the frame's part is over; the rest comes first in the next frame.
func _cut_some(h: MeshCut.Holder, here: MeshCut.Hole, d: Vector3, keys: Array, bits: Array[Dictionary], out: Dictionary) -> void:
	if not is_instance_valid(h.node):
		return
	var t0 := Time.get_ticks_usec()
	while not keys.is_empty():
		h.cut_triangle(keys.pop_back(), here, bits)
		if Time.get_ticks_usec() > _until:
			break
	SlowFrames.note("cut, mesh", t0)
	if not keys.is_empty():
		_later.push_front(_cut_some.bind(h, here, d, keys, bits, out))
		return
	if bits.is_empty():
		return
	t0 = Time.get_ticks_usec()
	h.show()
	SlowFrames.note("show, mesh", t0)
	for b in bits:
		if "openings" in b.kind:
			out.glass += _area(b.poly)
		elif absf(b.normal.y) < 0.4 and _is_wall(b.kind):
			for e: Array in b.edges:
				out.edges.append([e[0] - d, e[1] - d, e[2], b.normal])      # in the axes of the tile


## A mesh is needed at once that no worker has prepared yet.
## The frame never waits for the disk: false when it has to be read first. The triangles of a body are in memory.
func _now_ready(h: MeshCut.Holder) -> bool:
	if not h.solid:
		_urgent[h] = true
		return false
	if _tasks.has(h):
		Pool.wait(_tasks[h])
		_tasks.erase(h)
	else:
		h.read()
		h.index()
	return true


## Takes the collision triangles inside a box (scene) away: of a sign that has flown off.
func cut_box(box: AABB, like: String) -> void:
	var hole := MeshCut.Hole.new()
	hole.tile = WorldOrigin.tile_at(box.get_center())
	var zero := WorldOrigin.to_scene(hole.tile)
	var b := AABB(box.position - zero, box.size)
	hole.box = b
	hole.floor_y = b.position.y - 1.0
	hole.prisms.append([Plane(Vector3.RIGHT, b.end.x), Plane(Vector3.LEFT, -b.position.x), Plane(Vector3.UP, b.end.y),
			Plane(Vector3.DOWN, -b.position.y), Plane(Vector3.BACK, b.end.z), Plane(Vector3.FORWARD, -b.position.z)])
	hole.boxes.append(b)
	posts.append({"hole": hole, "mesh": like})
	for h in _near(box):
		if h.solid:
			if not h.ready:
				_now_ready(h)
			if not h.cut(hole.moved(zero - h.node.global_position)).is_empty():
				h.show()


static func _area(p: PackedVector3Array) -> float:
	var s := Vector3.ZERO
	for i in range(1, p.size() - 1):
		s += (p[i] - p[0]).cross(p[i + 1] - p[0])
	return s.length() / 2.0


## The thickness of the wall round the hole.
func _edge(bare: Dictionary, tile: Vector2i, what: Dictionary) -> void:
	var edges: Array = bare.edges
	if edges.is_empty() or what.kind == "inner":
		return
	var st := Rubble._tool()
	for e: Array in edges:
		var back: Vector3 = -e[3] * 0.32
		var a: Vector3 = e[0]
		var b: Vector3 = e[1]
		var f: Vector3 = -e[2]                             # it is looked at from inside the hole
		if (a + back - a).cross(b - a).dot(f) > 0.0:
			Rubble.quad(st, a, b, b + back, a + back, 1.4)
		else:
			Rubble.quad(st, b, a, a + back, b + back, 1.4)
	var mi := MeshInstance3D.new()
	mi.mesh = Rubble._commit(st, null)
	mi.material_override = rubble.heap if what.kind == "stone" else rubble.brick
	mi.visibility_range_end = 300.0
	rubble.pad(tile).add_child(mi)


## Rubble on the ground at the foot of the hole.
func _heap(c: Vector3, side: Vector3, n: Vector3, wide: float) -> void:
	const RINGS := 6
	const ROUND := 18
	var tile := WorldOrigin.tile_at(c)
	var zero := WorldOrigin.to_scene(tile)
	var rows: Array[PackedVector3Array] = []
	for r in RINGS + 1:
		var row := PackedVector3Array()
		for i in ROUND:
			var a := TAU * i / ROUND
			var f := float(r) / RINGS
			var p := c + (side * cos(a) * wide * 0.62 + n * sin(a) * 1.15) * f * (randf_range(0.7, 1.15) if r == RINGS else randf_range(0.93, 1.07))
			var g := _ground(p)
			if g == -INF or absf(g - c.y) > 0.8:
				g = c.y - 0.1
			p.y = g + (0.01 + 0.13 * (1.0 - f) * randf_range(0.2, 1.7) if r < RINGS else -0.05)
			row.append(p - zero)
		rows.append(row)
	var st := Rubble._tool()
	for r in RINGS:
		for i in ROUND:
			var j := (i + 1) % ROUND
			var q := [rows[r][i], rows[r][j], rows[r + 1][j], rows[r + 1][i]]
			if (q[2] - q[0]).cross(q[1] - q[0]).y < 0.0:
				q.reverse()
			Rubble.quad(st, q[0], q[1], q[2], q[3], 1.6)
	var mi := MeshInstance3D.new()
	mi.mesh = Rubble._commit(st, null)
	mi.material_override = rubble.heap
	mi.visibility_range_end = 160.0
	rubble.lay(mi, tile)


# ---------------------------------------------------------------- rooms
func _in_room(p: Vector3) -> bool:
	for r in _rooms:
		var d: Vector3 = p - WorldOrigin.to_scene(r.tile) - r.at
		if absf(d.dot(r.side)) < r.half.x and absf(d.dot(r.n)) < r.half.z and absf(d.y) < r.half.y:
			return true
	return false


## The triangles of the houses in a box of the scene, three corners each.
func _house_faces(box: AABB) -> PackedVector3Array:
	var out := PackedVector3Array()
	for h in _near(box):
		if h.solid or h.split or not h.ready or not h.node.is_in_group("g_buildings"):
			continue
		var zero := h.node.global_position
		for k: int in h.near(AABB(box.position - zero, box.size)):
			for p in h.corners(k):
				out.append(p + zero)
	return out


## How far it is from `a` towards `b` to one of the faces, from either side; INF when nothing is there. The physics does
## not see its triangles from behind.
static func _to_house(faces: PackedVector3Array, a: Vector3, b: Vector3) -> float:
	var dir := (b - a).normalized()
	var best := INF
	for i in range(0, faces.size(), 3):
		var hit: Variant = Geometry3D.ray_intersects_triangle(a, dir, faces[i], faces[i + 1], faces[i + 2])
		if hit != null:
			best = minf(best, (hit as Vector3).distance_to(a))
	return best if best <= a.distance_to(b) else INF


## The houses are hollow shells: behind a hole a room is made that fits between the walls that are there.
func _room(c: Vector3, side: Vector3, n: Vector3, what: Dictionary, hole: MeshCut.Hole) -> void:
	var p := c - n * 0.75 + Vector3(0, 1.2, 0)
	var faces := _house_faces(AABB(p, Vector3.ZERO).expand(p - n * 6.0 + side * 4.2).expand(p - n * 6.0 - side * 4.2).expand(p + side * 4.2).expand(p - side * 4.2) \
			.expand(p + DOWN).grow(0.05))
	var roof := _to_house(faces, p, p + DOWN)
	if roof == INF:
		return                               # nothing above: this wall stands alone
	var deep := minf(_to_house(faces, p, p - n * 6.0) - 0.2, 5.5)
	if deep < 0.6:
		return
	var from := p - n * minf(0.3, deep * 0.4)
	var right := minf(_to_house(faces, from, from + side * 4.2) - 0.2, randf_range(2.6, 4.0))
	var left := minf(_to_house(faces, from, from - side * 4.2) - 0.2, randf_range(2.6, 4.0))
	# the corners must not come out of a house that is not square, and the ground must not come up through the floor
	var floor_y := c.y + 0.03
	for tries in 5:
		var worst := 1.0
		for s: float in [right, -left]:
			var q := p - n * deep + side * s
			worst = minf(worst, _to_house(faces, p, q) / p.distance_to(q))
		var high := -INF
		for i in 3:
			for j in 3:
				var q := p - n * deep * (i + 0.2) / 2.2 + side * lerpf(-left, right, j / 2.0)
				var t := _ray(q + Vector3(0, 0.6, 0), q - Vector3(0, 3, 0))
				if t and t.normal.y > 0.5:
					high = maxf(high, t.position.y)
		if worst > 0.97 and high < c.y + 0.45:
			floor_y = maxf(floor_y, high + 0.03)
			break
		deep *= 0.75
		right *= clampf(worst, 0.6, 1.0)
		left *= clampf(worst, 0.6, 1.0)
	if deep < 0.6 or right < 0.5 or left < 0.5:
		return
	var tall := minf(2.55, p.y + roof - floor_y - 0.12)
	if tall < 1.5:
		return
	# all of it relative to the tile: the origin may move until it is built
	var tile := WorldOrigin.tile_at(c)
	var zero := WorldOrigin.to_scene(tile)
	_later.push_front(_build_room.bind(tile, c - zero, p - zero, side, n, Vector4(left, right, deep, tall), floor_y - zero.y, what, hole))


func _build_room(tile: Vector2i, c: Vector3, p: Vector3, side: Vector3, n: Vector3, size: Vector4, floor_y: float, what: Dictionary, hole: MeshCut.Hole) -> void:
	var left := size.x
	var right := size.y
	var deep := size.z
	var tall := size.w
	var front := c - n * 0.32
	var back := p - n * deep
	front.y = floor_y
	back.y = floor_y
	var up := Vector3(0, tall, 0)
	var fl := front - side * left
	var fr := front + side * right
	var bl := back - side * left
	var br := back + side * right
	var walls := Rubble._tool()
	var solid := PackedVector3Array()
	var mid := (fl + br) / 2.0 + up / 2.0
	for w: Array in [[fl, bl], [bl, br], [br, fr], [fr, fl]]:
		_facing(walls, w[0], w[1], w[1] + up, w[0] + up, mid, 1.6)
		solid.append_array([w[0], w[1], w[1] + up, w[0], w[1] + up, w[0] + up])
	_facing(walls, fl + up, fr + up, br + up, bl + up, mid, 1.6)
	var ground := Rubble._tool()
	_facing(ground, fl, fr, br, bl, mid, 1.7)
	var arrays: Array[Array] = []
	var m := ArrayMesh.new()
	for st: SurfaceTool in [walls, ground]:
		st.generate_tangents()
		arrays.append(st.commit_to_arrays())
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays[-1])
	m.surface_set_material(0, rubble.tinted(Color(0.93, 0.91, 0.86).lerp(what.colour, 0.2)))
	m.surface_set_material(1, rubble.floor_mat)
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.visibility_range_end = 300.0
	var b := StaticBody3D.new()
	b.set_meta("stuff", "stone")
	b.set_meta("room", true)
	var cs := CollisionShape3D.new()
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(solid)
	cs.shape = shape
	b.add_child(cs)
	# the floor carries the wheels
	var fb := StaticBody3D.new()
	fb.set_meta("stuff", "stone")
	fb.set_meta("room", true)
	var fs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(left + right, 0.3, front.distance_to(back))
	fs.shape = box
	fb.add_child(fs)
	fb.transform = Transform3D(Basis(side, Vector3.UP, side.cross(Vector3.UP)), (fl + br) / 2.0 - Vector3(0, 0.15, 0))
	var pad := rubble.pad(tile)
	for x: Node in [mi, b, fb]:
		pad.add_child(x)
	var room := {"tile": tile, "at": mid, "side": side, "n": n, "half": Vector3((left + right) / 2, tall / 2, front.distance_to(back) / 2), "holders": []}
	for node: Node3D in [mi, cs]:
		var ho := MeshCut.Holder.new()
		ho.node = node
		ho.solid = node == cs
		node.set_meta("tile", tile)
		ho.read()
		if not ho.solid:
			ho.surfaces = arrays
		ho.index()
		room.holders.append(ho)
		# the hole it was made for goes through its front wall too
		if not ho.cut(hole.moved(WorldOrigin.to_scene(hole.tile) - WorldOrigin.to_scene(tile))).is_empty():
			ho.show()
	_rooms.append(room)


## A quad that is seen from `eye`.
static func _facing(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, eye: Vector3, m: float) -> void:
	if (c - a).cross(b - a).dot(eye - a) > 0.0:
		Rubble.quad(st, a, b, c, d, m)
	else:
		Rubble.quad(st, d, c, b, a, m)


## Everything whole again: the tiles near the car must be loaded anew after this.
func forget() -> void:
	_later.clear()
	holes.clear()
	posts.clear()
	_rooms.clear()
	_holders.clear()
	_field.clear()
	_urgent.clear()
	rubble.forget()
	rails.forget()
	breaking.forget()
