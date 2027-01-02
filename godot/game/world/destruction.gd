class_name Destruction
extends Node3D
## What the car and explosions break. Houses: a hole where it hits, with a room behind it and rubble. Trees, poles and small
## things are in breaking.gd, guard rails in rails.gd, loose pieces in rubble.gd. What is part of a big mesh and no wall (fences,
## railings, balconies, shop fronts, roofs) is cut like a wall, and what comes out of the hole flies off as it looked.
##
## A wall must be out of the way before the car touches it, or the physics stops the car first: every step looks a little
## ahead. Whether it breaks is a matter of energy: half the mass times the square of the speed at which the car comes
## at it. What breaking takes is taken from the car, at the place of the blow, so an off-centre hit also turns it.
## Damage is kept for the drive: a tile that comes back gets its holes again.

signal broke(what: String, at: Vector3, lost: float)   ## lost: m/s the car lost; 0 when an explosion did it
signal exploded(at: Vector3, radius: float, force: float)

const J_M2 := {"wall": 13000.0, "stone": 21000.0, "inner": 3500.0, "metal": 2500.0, "wood": 2800.0, "glass": 700.0}   ## to break a square metre
const STRONG := ["glass", "metal", "wood", "stone", "wall"]       ## of several things at one place the last of these holds the car
const STOREY := 2.9
const ONLY_SIGHT := 1 << 20             ## a floor that no longer carries a tank, but still stops its camera
const HEAVY_KG := 9000.0
const HEAVY_SLOW := 0.6                 ## m/s
const HEAVY_COST := 0.12                ## share of a wall's energy
const BLASTS := 24                      ## explosions that may wait for their turn
const BLAST_S := 4.0                    ## so long one waits for the meshes round it
const SHOW_MS := 90                     ## a mesh gets its new holes at most so often
const NEAR_M := 45.0
const WATCH_S := 0.25
const LATER_US := 2000                 ## for the rest of a blow in one frame
const SLICE_US := 200                   ## for the search in one step
const FIELD_M := 32.0
const ANYWHERE := Vector2i(1 << 20, 0)
const ASKS_US := 400.0                 ## a physics step, on average, for walls that the car only runs along (see _may_ask)
const ASKS_MOST_US := 2000.0
const HELD_STEPS := 30                 ## so long a wall that held is not asked again at the same place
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
		_rest = false
var holes := {}                         # tile -> Array[MeshCut.Hole]
var posts: Array[Dictionary] = []       # signs that are gone: {hole, mesh}
var stats := {"walls": 0, "worst_ms": 0.0, "step_ms": 0.0}
var took := [0, 0, 0, 0]                # microseconds of the last step: looking round, preparing, things, walls
var _holders := {}                      # node of a tile -> Array[MeshCut.Holder]
var _field := {}                        # node of a tile -> {square of FIELD_M: its holders there, ANYWHERE: those without a box or very wide}
var collapse: Collapse
var billows: Billows                    # clouds that stay, game.explosions' own
var telling := false                    # a test wants to know what holds the tank
var _ploughed := [0, Vector3.INF, Vector3.ZERO]      # how many rooms there were, where, which way
var _attics: Array[Dictionary] = []     # {node, tile, at}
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
var _asks := ASKS_MOST_US                 # us left to ask walls that the car runs along
var _held: Array[Array] = []              # where walls held: [place, speed into it, physics step]
var _urgent := {}                       # holders that wait for a hole, however far they are
var _later: Array[Callable] = []        # the rest of a blow, a little every frame
var _slack := 0.0                       # s for which fewer steps a picture are allowed
var _steps := 8                         # how many it was before
var _aim := Vector3.INF                 # a second place whose meshes are kept ready: what the jet aims at
var _blasts: Array[Dictionary] = []     # explosions whose work is not done: {tile, at, radius, force, n, ...}
var _dirty := {}                        # holders with new holes that are not drawn yet
var _fits: Array[Array] = []            # [task, Callable]: rooms that a worker measures
var _soon: Array[Array] = []            # [s, Callable]: what waits for a mesh
var _until := 0                         # the end of this frame's part
static var _lock := Mutex.new()
static var _STUFF := {}                 # name of a material -> stuff_of
var _run := {}                          # what `broke` is told once a blow
var _edges: Array[Dictionary] = []      # {tile, node, list, box}: the broken sides of the walls; a later hole takes away what hung in it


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
	rubble.is_cut = _floor_cut
	add_child(rubble)
	rails = Rails.new(self)
	add_child(rails)
	breaking = Breaking.new(self)
	add_child(breaking)
	collapse = Collapse.new(self)
	add_child(collapse)


func _physics_process(dt: float) -> void:
	if _slack > 0.0:
		_slack -= dt
		if _slack <= 0.0:
			Engine.max_physics_steps_per_frame = _steps
	var drives := on and not car.freeze
	_asks = minf(_asks + ASKS_US, ASKS_MOST_US)
	if not drives and _aim == Vector3.INF and _blasts.is_empty() and _urgent.is_empty() and _tasks.is_empty():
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
	if drives:
		breaking.look(dt)
	_blast_step(dt)
	t.append(Time.get_ticks_usec())
	if drives and (car.linear_velocity.length_squared() > 9.0 or heavy() and (car.linear_velocity.length() > HEAVY_SLOW or absf(car.shove) > 0.1)):
		_walls(dt)
		if heavy():
			_plough()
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


func _process(dt: float) -> void:
	_until = Time.get_ticks_usec() + LATER_US
	for i in range(_soon.size() - 1, -1, -1):
		_soon[i][0] -= dt
		if _soon[i][0] <= 0.0:
			_later.append(_soon[i][1])
			_soon.remove_at(i)
	for i in range(_fits.size() - 1, -1, -1):
		if WorkerThreadPool.is_task_completed(_fits[i][0]):
			Pool.wait(_fits[i][0])
			_later.append(_fits[i][1])
			_fits.remove_at(i)
	while not _later.is_empty() and Time.get_ticks_usec() < _until:
		var t := Time.get_ticks_usec()
		var c: Callable = _later.pop_front()
		if c.is_valid():
			c.call()
		SlowFrames.note("later " + c.get_method(), t)
		_took("later " + c.get_method(), t)
	if Time.get_ticks_usec() < _until:
		_show_one()


## Draws one of the meshes with new holes: the whole mesh goes to the graphics card, so holes that come close together share it.
func _show_one() -> void:
	var now := Time.get_ticks_msec()
	for h: MeshCut.Holder in _dirty:
		if h.shown + SHOW_MS > now and h.shown > 0:
			continue
		_dirty.erase(h)
		if is_instance_valid(h.node) and not h.away():
			var t0 := Time.get_ticks_usec()
			h.show()
			h.shown = now
			SlowFrames.note("show, mesh", t0)
			_took("show, mesh of %d KB" % (h.surfaces.reduce(func(n: int, a: Array) -> int: return n + a[Mesh.ARRAY_VERTEX].size(), 0) * 40 / 1024), t0)
			return


## The slowest pieces of work, for the tests: what -> [times, ms in all, longest].
func _took(what: String, since: int) -> void:
	var ms := (Time.get_ticks_usec() - since) / 1000.0
	var all: Dictionary = stats.get_or_add("parts", {})
	var q: Array = all.get_or_add(what, [0, 0.0, 0.0])
	q[0] += 1
	q[1] += ms
	q[2] = maxf(q[2], ms)


## A tank. Its tracks go on pushing, so a wall costs it less than one blow would, and it breaks one at a walking pace too.
func heavy() -> bool:
	return car.mass > HEAVY_KG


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
	var t0 := Time.get_ticks_usec()
	for at in _places():
		_see_round(at)
	SlowFrames.note("new tiles seen", t0)
	t0 = Time.get_ticks_usec()
	signs.clear()
	var me := AABB(car.global_position, Vector3.ZERO).grow(6.0 + minf(car.linear_velocity.length() * WATCH_S * 2.0, 40.0))
	for h in _near(me, true):                # asking all of them took up to 35 ms on the PC
		if not h.coarse:
			signs.append(h)
	SlowFrames.note("signs near", t0)


## Where meshes are kept ready: round the car, where the jet aims, and where something has exploded.
func _places() -> Array[Vector3]:
	var out: Array[Vector3] = []
	if on and not car.freeze:
		out.append(car.global_position)
	if _aim != Vector3.INF:
		out.append(_aim)
	for b in _blasts:
		out.append(b.at + WorldOrigin.to_scene(b.tile))
	return out


func _see_round(at: Vector3) -> void:
	var here := WorldOrigin.tile_at(at)
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var t := here + Vector2i(dx, dy)
			for r: int in world.index.radii.get(t, []):
				_see(world.loaded.get("objects_%d_%d_%d" % [t.x, t.y, r]), t)
	var c := world._cell_at(at)
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var k := c + Vector2i(dx, dy)
			var n: Node3D = world.loaded.get("cell_%d_%d_0" % [k.x, k.y])
			_see(n, Vector2i(floori(k.x / 6.0), floori(k.y / 6.0)))


## What the jet aims at (scene), every step; Vector3.INF: nothing. The meshes and bodies there are made ready.
func watch(at: Vector3) -> void:
	if _aim == Vector3.INF or at == Vector3.INF or _aim.distance_squared_to(at) > 100.0:
		_rest = false
		_wait = minf(_wait, 0.02)
	_aim = at
	solids.aim = at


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
	# a coarser level, also when it stands in for the finest (Levels): only what is seen from afar needs holes in it
	var coarse := c.visibility_range_begin > 0.0 or c.has_meta("cells") or c.mesh.resource_path != "" and not c.mesh.resource_path.ends_with("_0.res")
	var props: bool = c.is_in_group("g_props") or c.is_in_group("g_roads") and ".roads.islands_" in c.mesh.resource_path
	if not (props or c.is_in_group("g_buildings") or c.is_in_group("g_walls") or c.is_in_group("g_house_looks")):
		return null
	var h := MeshCut.Holder.new()
	h.node = c
	h.split = props
	h.coarse = coarse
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
					_dirty[old] = true
				else:
					_again(old)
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
		var t0 := Time.get_ticks_usec()
		h.read()
		_took("read", t0)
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
	_took("body in parts", t0)
	for q in parts:
		_again(q)


## Looks through the meshes for those near the car that are not ready, in rounds of a few steps each.
func _search() -> void:
	var until := Time.get_ticks_usec() + SLICE_US
	var all := _places()
	if on and not car.freeze:
		all[0] += car.linear_velocity * 1.0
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
			if h.ready or h.coarse or not is_instance_valid(h.node) or _tasks.has(h) or h.away():
				continue
			var b := _box(h)
			var d := INF
			for p in all:
				var q := p.clamp(b.position, b.end)
				d = minf(d, Vector2(q.x - p.x, q.z - p.z).length_squared())
			if d < NEAR_M * NEAR_M:
				_found.append([d, h])


func _exit_tree() -> void:
	if _slack > 0.0:
		Engine.max_physics_steps_per_frame = _steps
	for h: MeshCut.Holder in _tasks:
		Pool.wait(_tasks[h])
	_end_tasks()


func _end_tasks() -> void:
	for f in _fits:
		Pool.wait(f[0])
	_fits.clear()
	for b in _blasts:
		if b.task >= 0:
			Pool.wait(b.task)
	_blasts.clear()


## Cuts the holes that a mesh that came back does not have yet.
func _again(h: MeshCut.Holder) -> void:
	if not is_instance_valid(h.node) or not h.node.is_inside_tree():
		return
	if h.split:
		_signs_again(h)
	var t0 := Time.get_ticks_usec()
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
				if h.solid and on:
					changed = not h.cut(hole.moved(d)).is_empty() or changed
				else:
					_later.append(_cut_one.bind(h, hole, {"edges": [], "glass": 0.0, "walls": []}))
	if h.solid:
		for q in posts:
			var by := WorldOrigin.to_scene(q.hole.tile)
			if _meets(h, AABB(q.hole.box.position + by, q.hole.box.size)):
				if not h.ready:
					if not _now_ready(h):
						return
				changed = not h.cut(q.hole.moved(by - h.node.global_position)).is_empty() or changed
	if changed:
		_changed(h)
	_took("holes again", t0)


## It has new holes: a body gets them at once, what is drawn in one of the next frames.
func _changed(h: MeshCut.Holder) -> void:
	if h.solid:
		h.show()
	else:
		_dirty[h] = true


## Signs that flew off before the tile was let go do not come back.
func _signs_again(h: MeshCut.Holder) -> void:
	if not h.ready:
		return
	var changed := false
	for q in posts:
		if q.mesh != h.path:
			continue
		var p: Vector3 = q.mid + WorldOrigin.to_scene(q.hole.tile) - h.node.global_position
		for part in h.parts:
			if not part.has("gone") and part.box.get_center().distance_to(p) < 0.1:
				h.take(part.tris, Vector3.ZERO)
				part.gone = true
				changed = true
	if changed:
		_changed(h)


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
	var s := car.half
	var least := HEAVY_SLOW if heavy() else 3.0
	for c: Vector3 in [Vector3(0, 0.55, -s.z), Vector3(-s.x, 0.55, -s.z), Vector3(s.x, 0.55, -s.z), Vector3(-s.x, 0.55, 0), Vector3(s.x, 0.55, 0),
			Vector3(0, 0.55, s.z), Vector3(-s.x, 0.55, s.z), Vector3(s.x, 0.55, s.z), Vector3(0, 1.2, -0.6)]:
		var p := xf * c
		var v := car.linear_velocity + car.angular_velocity.cross(p - com)
		var out := xf.basis * Vector3(c.x, 0, c.z)
		if v.dot(out) <= 0.0 or v.length_squared() < least * least:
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
		if -n.dot(v) < least:
			continue
		if _break_wall(h.position, n, v):
			return
	# something holds the tank between the rays, or stopped it before they saw it; its tracks still push
	if heavy() and absf(car.shove) > 0.1:
		var on := -xf.basis.z * signf(car.shove)
		var fast := maxf(car.linear_velocity.dot(on), 0.0)
		var q := PhysicsShapeQueryParameters3D.new()
		var b := BoxShape3D.new()
		b.size = Vector3(s.x * 2.0, 1.4, s.z * 2.0)
		q.shape = b
		q.transform = Transform3D(xf.basis, xf * Vector3(0, 1.1, 0) + on * (0.25 + fast * dt * 2.0))
		q.collision_mask = Car.GROUND
		q.exclude = [car.get_rid()]
		for i in 4:
			var h := space.get_rest_info(q)
			if h.is_empty():
				return
			q.exclude = q.exclude + [h.rid]
			if instance_from_id(h.collider_id).has_meta("terrain"):
				continue
			var n: Vector3 = (h.normal as Vector3).slide(Vector3.UP)
			n = n.normalized() if n.length() > 0.5 else -on
			if n.dot(on) > 0.0:
				n = -n
			if n.dot(on) > -0.3:
				continue                         # it rubs along the side
			if _break_wall(h.point, n, on * maxf(fast, 2.5)):
				return
			if telling:
				stats.held = _tell_held(h, n)


func _tell_held(h: Dictionary, n: Vector3) -> String:
	var near := []
	for q in _near(AABB(h.point, Vector3.ZERO).grow(0.6)):
		near.append("%s%s %s" % [q.path.get_file() if q.path else String(q.node.name), "" if q.ready else " NOT READY", q.kinds.slice(0, 3)])
	return "%s %s at %s, normal %s, along %s; what %s, beside %s; earth %s; near %s" % [instance_from_id(h.collider_id).get_path(), instance_from_id(h.collider_id).get_groups(), h.point, h.normal, n,
			_what(h.point, n), _what_beside(h.point, n), _earth(h.point - n * 0.9, _ground(h.point + n * 0.6)), near]


## What was made behind the walls, rooms and the inner walls of a part that fell, does not hold a tank: its outline is cut out of them before
## it is there, also where they run along its way.
func _plough() -> void:
	var xf := car.global_transform
	var v := car.linear_velocity.slide(Vector3.UP)
	if _rooms.is_empty():
		return
	if v.length() < HEAVY_SLOW:
		if absf(car.shove) < 0.1:
			return
		v = -xf.basis.z * signf(car.shove)
	var place := xf.origin - WorldOrigin.to_scene(Vector2i.ZERO)
	if _ploughed[0] == _rooms.size() and place.distance_to(_ploughed[1]) < 0.5 and xf.basis.z.dot(_ploughed[2]) > 0.998:
		return
	_ploughed = [_rooms.size(), place, xf.basis.z]
	var t0 := Time.get_ticks_usec()
	var half := Vector3(car.half.x + 0.3, 1.5, car.half.z + 0.5)
	var mid := xf.origin + Vector3(0, 0.35 + half.y, 0) + v.normalized() * 1.0
	var flat := Basis(Vector3.UP, atan2(xf.basis.z.x, xf.basis.z.z))
	var box := Transform3D(flat, mid) * AABB(-half, half * 2.0)
	var hole: MeshCut.Hole = null
	var some := false
	for r in _rooms:
		if r.has("fb") and is_instance_valid(r.fb) and r.fb.collision_layer != ONLY_SIGHT and r.fb.global_position.y > xf.origin.y + 0.7 \
				and r.fb.global_position.distance_squared_to(mid) < 80.0:
			r.fb.collision_layer = ONLY_SIGHT    # the floor of an upper storey
		for h: MeshCut.Holder in r.holders:
			if not h.ready or not is_instance_valid(h.node) or not _meets(h, box):
				continue
			if hole == null:
				hole = MeshCut.Hole.new()
				hole.tile = WorldOrigin.tile_at(mid)
				var zero := WorldOrigin.to_scene(hole.tile)
				var planes := []
				for a in 3:
					for s: float in [-1.0, 1.0]:
						planes.append(Plane(flat[a] * s, (flat[a] * s).dot(mid - zero) + half[a]))
				hole.prisms.append(planes)
				hole.way = planes
				hole.box = AABB(box.position - zero, box.size)
				hole.boxes.append(hole.box)
				hole.floor_y = xf.origin.y - zero.y + 0.3
			if h.solid:
				var bits := h.cut(hole.moved(WorldOrigin.to_scene(hole.tile) - h.node.global_position))
				if not bits.is_empty():
					h.show()
					some = true
			else:
				_later.append(_cut_one.bind(h, hole, {"edges": [], "glass": 0.0, "walls": []}))
	if some:
		var front := xf.origin + v.normalized() * (car.half.z + 0.6) + Vector3(0, 1.3, 0)
		var n := -v.normalized()
		rubble.wall(front, n.cross(Vector3.UP), n, Vector2(car.half.x, 1.0), v, Color(0.90, 0.87, 0.80), 2, 3)
		rubble.dust(front, v * 0.3, Vector3(1.8, 1.0, 1.0), Color(0.74, 0.70, 0.64, 0.42), 1.6)
		broke.emit("inner", front, 0.0)
		sound_at("stone", front, 1.5)
		collapse.weaken(Vector3(front.x, xf.origin.y, front.z), n, 1.0, 0.8, Color(0.90, 0.87, 0.80))
	_took("plough", t0)


## The rays look for walls that stand across the way. The end of a wall that runs along it is met only when the car
## touches it: then the car gets its speed back and the wall breaks.
func _touched(body: Object, impulse: Vector3, at: Vector3) -> void:
	var push := Vector3(impulse.x, 0, impulse.z)
	if not on or not (body.has_meta("ground") or body.has_meta("room")) or push.length() < (0.25 if heavy() else 3.0) * car.mass or push.length() < absf(impulse.y):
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
## `split`: only meshes of many small things. To ask a collision cell for its box can take 20 ms the first time.
func _near(box: AABB, split := false) -> Array[MeshCut.Holder]:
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
			if not h.gone and (h.split or not split) and _meets(h, box) and not h in out:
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
	var out := {}
	var best := -1
	for h in _near(box):
		if h.solid or h.coarse:
			continue
		if not h.ready:
			_urgent[h] = true                    # what the disk has not given yet holds
			continue
		for k: int in _all_flat_on(h, box, n):
			var kind := "stone" if h.node.is_in_group("g_walls") else stuff_of(h.kinds[k >> 24])
			if kind == "roof":
				kind = "wall"
			if STRONG.find(kind) > best:
				best = STRONG.find(kind)
				out = {"kind": kind, "colour": _colour_of(h, k + 1)}
	return out


## For a tank: what it touches has no wall to be seen just there, but one of a house or a garden is within a metre (collision is simpler than
## the picture). Bridges, tunnels and the land have none and go on holding.
func _what_beside(at: Vector3, n: Vector3) -> Dictionary:
	var box := AABB(at, Vector3.ZERO).grow(1.0)
	var out := {}
	var best := 1.2
	for h in _near(box):
		if h.solid or h.coarse or not h.ready or not (h.node.is_in_group("g_buildings") or h.node.is_in_group("g_walls")):
			continue
		var p := at - h.node.global_position
		for k: int in h.near(AABB(box.position - h.node.global_position, box.size)):
			var c := h.corners(k)
			var m := (c[2] - c[0]).cross(c[1] - c[0]).normalized()
			var off := absf(m.dot(p - c[0]))
			if absf(m.y) < 0.3 and absf(m.dot(n)) > 0.5 and off < best:
				best = off
				var kind := "stone" if h.node.is_in_group("g_walls") else stuff_of(h.kinds[k >> 24])
				out = {"kind": "wall" if kind in ["roof", "metal", "wood", "glass"] else kind, "colour": _colour_of(h, k + 1)}
	return out


## What a part of a big mesh is made of, from the name of its material. Any thread.
static func stuff_of(kind: String) -> String:
	_lock.lock()
	var out: String = _STUFF.get(kind, "")
	if out == "":
		out = _stuff_of(kind)
		_STUFF[kind] = out
	_lock.unlock()
	return out


static func _stuff_of(kind: String) -> String:
	var k := kind.to_lower()
	var out := "wall"
	for q: Array in [["glass", ["glass", "window_pane"]], ["roof", ["roof", "coppi", "skylight"]], ["stone", ["conc", "stone", "coping", "lastre", "parapet", "granit"]],
			["wood", ["wood", "logs", "plank", "plant"]], ["metal", ["rail", "fence", "chain", "metal", "zinc", "copper", "iron", "steel", "post", "pole", "hvac", "vent",
			"dish", "panel", "clad", "cart", "delineator", "cable", "fbox", "mp_ch_", "bands", "poster", "awning", "sign", "mp_island"]]]:
		if (q[1] as Array).any(func(w: String) -> bool: return w in k):
			out = q[0]
			break
	if "wall" in k and out != "glass" or "plaster" in k or k.begins_with("bld_") and out != "roof":
		out = "wall"
	return out


## A triangle of the mesh that stands upright along the wall here: its key + 1, or 0.
func _flat_on(h: MeshCut.Holder, box: AABB, n: Vector3) -> int:
	var all := _all_flat_on(h, box, n, true)
	return all[0] + 1 if all else 0


func _all_flat_on(h: MeshCut.Holder, box: AABB, n: Vector3, one := false) -> Array[int]:
	var out: Array[int] = []
	for k: int in h.near(AABB(box.position - h.node.global_position, box.size)):
		var c := h.corners(k)
		var m := (c[2] - c[0]).cross(c[1] - c[0]).normalized()
		if n == Vector3.ZERO and absf(m.y) < 0.2 and absf(m.dot(box.get_center() - h.node.global_position - c[0])) < 0.3 \
				or absf(m.dot(n)) > 0.9 and absf(m.dot(box.get_center() - h.node.global_position - c[0])) < 0.3:
			out.append(k)
			if one:
				break
	return out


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


## A wall that holds is asked again in every step and by every ray while the car runs along it, 1 to 2 ms each time. In a street that made the
## physics steps longer than the time they stand for, so that each picture asked for more of them: 8 pictures a second until the car stood.
## So that has a share of the time. A wall across the way is asked all the same, unless it has just held there (_held) against a blow as hard.
func _may_ask(at: Vector3, n: Vector3, v: Vector3) -> bool:
	if _asks > 0.0:
		return true
	if -v.dot(n) <= 0.7 * v.length():
		return false
	var step := Engine.get_physics_frames()
	return not _held.any(func(q: Array) -> bool:
			return step - q[2] < (6 if heavy() else HELD_STEPS) and q[0].distance_squared_to(at) < 1.0 and -v.dot(n) < q[1] * 1.1)


func _break_wall(at: Vector3, n: Vector3, v: Vector3, end_on := false) -> bool:
	if not _may_ask(at, n, v):
		return false
	var since := Time.get_ticks_usec()
	var yes := _try_wall(at, n, v, end_on)
	if not yes:
		_asks -= Time.get_ticks_usec() - since
		_held.append([at, -v.dot(n), Engine.get_physics_frames()])
		if _held.size() > 12:
			_held.pop_front()
	return yes


func _try_wall(at: Vector3, n: Vector3, v: Vector3, end_on: bool) -> bool:
	var t0 := Time.get_ticks_usec()
	# what it hits with is not enough for the weakest wall there is, a pane of glass
	if 0.5 * car.mass * v.dot(n) * v.dot(n) < J_M2.glass:
		return false
	var what := _what(at, Vector3.ZERO if end_on else n)
	SlowFrames.note("wall, what", t0)
	_took("wall, what", t0)
	if what.is_empty() and heavy():
		what = _what_beside(at, n)
	if what.is_empty():
		return false
	var side := n.cross(Vector3.UP).normalized()
	var fast := -v.dot(n)
	# a car that comes at an angle needs a wider hole
	var wide := 2.5 + clampf(absf(v.dot(side)) / maxf(fast, 1.0), 0.0, 1.2) + clampf(fast / 40.0, 0.0, 0.7)
	var high := randf_range(1.95, 2.35) + clampf(fast / 60.0, 0.0, 0.5)
	if heavy():
		wide = maxf(wide, car.half.x * 2.0 + randf_range(0.9, 1.5))
		high = randf_range(2.9, 3.4)
	var ground := _ground(at + n * 0.6)
	if ground == -INF:
		ground = car.global_position.y
	# where the middle of the car goes through the wall, not where its corner touches
	var mid := car.global_position + v * ((car.global_position - at).dot(n) / fast)
	var c := Vector3(mid.x, ground, mid.z)
	var aside := maxf(1.3, car.half.x)
	c = at + side * clampf((c - at).dot(side), -aside, aside)
	c.y = ground
	var thin: bool = what.kind in ["metal", "wood", "glass"]
	if what.kind != "inner" and not thin and _earth(c - n * 0.9, ground):
		return false                         # a slope behind it holds it
	var energy: float = J_M2[what.kind] * wide * high * _left(c, side, wide, high)
	if end_on:
		energy = J_M2[what.kind] * 1.4 * high
	if heavy():
		energy *= HEAVY_COST
	t0 = Time.get_ticks_usec()
	if not strike(at, n, energy, 60.0, what.kind) and not (heavy() and absf(car.shove) > 0.1):
		return false
	SlowFrames.note("wall, strike", t0)
	_took("wall, strike", t0)
	# several walls in a row: a long picture asks for many steps in the next one, and each of them meets another wall. For half a
	# second the game may rather run a little slow
	if _slack <= 0.0:
		_steps = Engine.max_physics_steps_per_frame
	_slack = 0.5
	Engine.max_physics_steps_per_frame = mini(_steps, STEPS_AT_WALLS)
	t0 = Time.get_ticks_usec()
	var took := PackedInt32Array()
	var hole := _hole(c, side, n, wide, high, 1.4 if end_on else 0.75)
	if thin:
		_whole_pole(hole, at, high)
	took.append(Time.get_ticks_usec() - t0)
	SlowFrames.note("wall, hole", t0)
	_took("wall, hole", t0)
	var bare := _bare(v * 0.7 + Vector3(0, 1.2, 0), Vector3.INF)
	cut(hole, bare)
	if thin:
		rubble.dust(c + Vector3(0, 0.5, 0), v * 0.3, Vector3(1.2, 0.5, 1.2), Color(0.62, 0.59, 0.54, 0.25), 0.8)
		rubble.flakes(c + Vector3(0, 0.8, 0), v * 0.5 + Vector3(0, 1.5, 0), Vector3(0.9, 0.6, 0.9), _chips(what), 0.05)
		stats.walls += 1
		return true
	if what.kind != "stone":                 # a tank takes away what carries the house, a car a part of it
		collapse.weaken(c, n, 1.0 if heavy() else 0.27 if what.kind == "wall" else 0.0, clampf(car.half.z / maxf(fast, 1.0), 0.5, 1.4), what.colour)
	_later.append(_edge.bind(bare, hole.tile, what))
	if what.kind != "stone" and not _in_room(c - n * 1.0 + Vector3(0, 1.0, 0)):
		_later.append(_room.bind(hole.tile, c - WorldOrigin.to_scene(hole.tile), side, n, what, hole, bare))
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
	_took("wall, pieces", t1)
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


## What comes out of a hole is counted in this. `push`: how fast it flies, from an explosion at `from` (scene) away from it.
func _bare(push: Vector3, from: Vector3) -> Dictionary:
	return {"edges": [], "glass": 0.0, "walls": [], "push": push, "from": from, "flying": 0}


static func _chips(what: Dictionary) -> Color:
	match what.kind:
		"wood": return Color(0.66, 0.50, 0.33, 1.0)
		"glass": return Color(0.75, 0.87, 0.9, 0.8)
	return Color(0.45, 0.44, 0.42, 1.0)


## The foot of a pole is cut: its upper part goes too, and does not hang in the air.
func _whole_pole(hole: MeshCut.Hole, at: Vector3, high: float) -> void:
	var box := AABB(at - Vector3(0.6, 0, 0.6), Vector3(1.2, 14.0, 1.2))
	var spans: Array[Vector2] = []
	var wide := AABB(at, Vector3.ZERO).grow(0.1)
	for h in _near(box):
		if h.solid or h.coarse or not h.ready:
			continue
		var zero := h.node.global_position
		for k: int in h.near(AABB(box.position - zero, box.size)):
			var c := h.corners(k)
			var b := AABB(c[0] + zero, Vector3.ZERO).expand(c[1] + zero).expand(c[2] + zero)
			if b.size.x > 1.0 or b.size.z > 1.0 or stuff_of(h.kinds[k >> 24]) in ["wall", "roof"]:
				continue
			spans.append(Vector2(b.position.y, b.end.y))
			wide = wide.merge(AABB(Vector3(b.position.x, at.y, b.position.z), Vector3(b.size.x, 0, b.size.z)))
	spans.sort_custom(func(a: Vector2, b: Vector2) -> bool: return a.x < b.x)
	var top := at.y + 0.3
	for q in spans:
		if q.x > top + 0.3:
			break
		top = maxf(top, q.y)
	if top < at.y + high - 0.5:
		return
	var zero := WorldOrigin.to_scene(hole.tile)
	var b := AABB(wide.position - zero, wide.size).grow(0.05)
	b.position.y = at.y - zero.y
	b.size.y = top - at.y + 0.1
	hole.prisms.append(_sides(b))
	hole.boxes.append(b)
	hole.box = hole.box.merge(b)


static func _sides(b: AABB) -> Array:
	return [Plane(Vector3.RIGHT, b.end.x), Plane(Vector3.LEFT, -b.position.x), Plane(Vector3.UP, b.end.y), Plane(Vector3.DOWN, -b.position.y),
			Plane(Vector3.BACK, b.end.z), Plane(Vector3.FORWARD, -b.position.z)]


## Is there earth behind the wall, higher than a car can go in on?
func _earth(p: Vector3, ground: float) -> bool:
	var h := _ray(p + Vector3(0, 1.7, 0), p - Vector3(0, 0.2, 0))
	return not h.is_empty() and h.normal.y > 0.5 and h.position.y > ground + 0.75 and h.collider.has_meta("terrain")


## The share of a new hole that is still wall.
func _left(c: Vector3, side: Vector3, wide: float, high: float, up := Vector3.UP) -> float:
	var there := 0
	var near: Array[MeshCut.Hole] = []
	var t := WorldOrigin.tile_at(c)
	var zero := WorldOrigin.to_scene(t)
	for h: MeshCut.Hole in holes.get(t, []):
		if h.box.grow(3.0).has_point(c - zero + up * high * 0.5):
			near.append(h)
	if near.is_empty():
		return 1.0
	for i in 5:
		for j in 4:
			var p := c - zero + side * wide * (i - 2) * 0.22 + up * high * (j + 0.5) / 4.0
			if not near.any(func(h: MeshCut.Hole) -> bool: return h.has(p)):
				there += 1
	return there / 20.0


## The shape of the hole: two uneven convex pieces, straight at the ground.
## With `up` it lies in any plane, and `c` is its lowest place along `up`; `front`: m that it reaches out of the wall.
func _hole(c: Vector3, side: Vector3, n: Vector3, wide: float, high: float, deep := 0.75, up := Vector3.UP, front := 1.1) -> MeshCut.Hole:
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
		var planes: Array = [Plane(n, n.dot(o) + front), Plane(-n, -n.dot(o) + deep)]
		for i in pts.size() - 1:
			var a := pts[i]
			var b := pts[i + 1]
			var e := (b - a).normalized()
			if (b - a).length_squared() < 1e-6:
				continue
			var m := side * e.y - up * e.x          # the hull goes counter-clockwise: out is to the right
			var p := o + side * a.x + up * a.y
			planes.append(Plane(m, m.dot(p)))
		var mine := AABB(o + side * pts[0].x + up * pts[0].y, Vector3.ZERO)
		for q in pts:
			for d: float in [front, -deep]:
				mine = mine.expand(o + side * q.x + up * q.y + n * d)
		if k == 0:
			var r := Rect2(pts[0], Vector2.ZERO)
			for q in pts:
				r = r.expand(q)
			h.way = [planes[0], planes[1], Plane(side, side.dot(o) + r.end.x), Plane(-side, -side.dot(o) - r.position.x),
					Plane(up, up.dot(o) + r.end.y), Plane(-up, -up.dot(o) - r.position.y)]
		h.prisms.append(planes)
		h.boxes.append(mine)
		h.box = mine if k == 0 else h.box.merge(mine)
	return h


## Cuts a hole into everything that is there and keeps it for later. {edges, glass}
## The collision goes at once, before the car is there; what is seen follows over the next frames, behind the dust.
## `far`: an explosion, whose holes are seen from afar too. Then the body waits as well.
func cut(hole: MeshCut.Hole, out: Dictionary, far := false) -> void:
	holes.get_or_add(hole.tile, []).append(hole)
	_later.append(_trim_edges.bind(hole))
	var zero := WorldOrigin.to_scene(hole.tile)
	var box := AABB(hole.box.position + zero, hole.box.size)
	var all := _near(box)
	for r in _rooms:
		for h: MeshCut.Holder in r.holders:
			if _meets(h, box):
				all.append(h)
	for h in all:
		if h.coarse and not h.ready and not far:
			continue
		if h.solid and not far:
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
		_took("cut, body", t0)
		if not bits.is_empty():
			t0 = Time.get_ticks_usec()
			h.show()
			SlowFrames.note("show, body", t0)
			_took("show, body of %d" % [(h.surfaces[0][Mesh.ARRAY_VERTEX].size() / 3000) * 1000], t0)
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
	_dirty[h] = true
	if h.coarse:
		return
	if out.has("fall"):
		collapse.pieces(h, bits, d, out.fall)
		return
	_fly(h, bits, d, out)
	for b in bits:
		if "openings" in b.kind:
			out.glass += _area(b.poly)
		elif absf(b.normal.y) < 0.4 and _is_wall(b.kind):
			for e: Array in b.edges:
				out.edges.append([e[0] - d, e[1] - d, e[2], b.normal])      # in the axes of the tile
			if h.node.is_in_group("g_buildings"):
				for p: Vector3 in b.poly:
					out.walls.append([p - d, b.normal, _area(b.poly) / b.poly.size()])


## What was cut out and is no wall flies off as it looked: railings, balconies, panels, pieces of roof.
func _fly(h: MeshCut.Holder, bits: Array[Dictionary], d: Vector3, out: Dictionary) -> void:
	if not out.has("push") or h.node.get_parent() == null or h.node.has_meta("tile"):
		return
	var cam := get_viewport().get_camera_3d()
	var by := {}
	for b in bits:
		if "openings" in b.kind or stuff_of(b.kind) == "wall" or h.node.is_in_group("g_walls"):
			continue
		var m: Vector3 = b.poly[0]
		for p: Vector3 in b.poly:
			m = m.max(p)
		by.get_or_add(Vector2i(floori(m.x / 2.2), floori(m.z / 2.2)), []).append(b)
	var groups := by.values()
	groups.sort_custom(func(a: Array, b: Array) -> bool: return a.size() > b.size())
	for g: Array in groups:
		if out.flying >= 8:
			return
		var box := AABB(g[0].poly[0], Vector3.ZERO)
		var size := 0.0
		for b: Dictionary in g:
			size += _area(b.poly)
			for p: Vector3 in b.poly:
				box = box.expand(p)
		if size < 0.04 or cam and cam.global_position.distance_to(box.get_center() + h.node.global_position) > Rubble.SEEN_M:
			continue
		out.flying += 1
		_later.append(_fly_one.bind(h, g, box, out, size))


func _fly_one(h: MeshCut.Holder, bits: Array, box: AABB, out: Dictionary, size: float) -> void:
	if not is_instance_valid(h.node):
		return
	var mid := box.get_center()
	var at := mid + h.node.global_position
	var mesh := h.made(bits, mid)
	if mesh.get_surface_count() == 0:
		return
	var shape := BoxShape3D.new()
	shape.size = (box.size * 0.8).max(Vector3.ONE * 0.08)
	var v: Vector3 = out.push
	if out.from != Vector3.INF:
		var way: Vector3 = at - (out.from + WorldOrigin.to_scene(out.tile))
		v = (way.normalized() + Vector3(0, 0.4, 0)) * v.length() * randf_range(0.5, 1.1)
	else:
		v *= randf_range(0.7, 1.1)
	var stuff := stuff_of(bits[0].kind)
	var rb := rubble.body(mesh, shape, clampf(size * 9.0, 3.0, 150.0), Transform3D(Basis.IDENTITY, at), v)
	rb.angular_velocity = Vector3(randf_range(-3, 3), randf_range(-3, 3), randf_range(-3, 3))
	rb.set_meta("stuff", "stone" if stuff == "roof" else stuff)
	rb.set_meta("size", box.size[box.size.min_axis_index()])
	rubble.add(rb, maxf(box.size.x, maxf(box.size.y, box.size.z)) < 1.2)


## A mesh is needed at once that no worker has prepared yet.
## The frame never waits for the disk: false when it has to be read first. The triangles of a body are in memory.
func _now_ready(h: MeshCut.Holder) -> bool:
	var me := car.global_position
	if not h.solid or not on or car.freeze or me.distance_squared_to(me.clamp(_box(h).position, _box(h).end)) > 900.0:
		_urgent[h] = true
		return false
	var t0 := Time.get_ticks_usec()
	if _tasks.has(h):
		Pool.wait(_tasks[h])
		_tasks.erase(h)
	else:
		h.read()
		h.index()
	SlowFrames.note("body not ready", t0)
	_took("body not ready", t0)
	return true


## Takes the collision triangles inside a box (scene) away: of a sign that has flown off.
## `mid`: the middle of the thing (scene), when the box is only a part of it.
func cut_box(box: AABB, like: String, mid := Vector3.INF) -> void:
	var hole := MeshCut.Hole.new()
	hole.tile = WorldOrigin.tile_at(box.get_center())
	var zero := WorldOrigin.to_scene(hole.tile)
	var b := AABB(box.position - zero, box.size)
	hole.box = b
	hole.floor_y = b.position.y - 1.0
	hole.prisms.append(_sides(b))
	hole.boxes.append(b)
	posts.append({"hole": hole, "mesh": like, "mid": (mid if mid != Vector3.INF else box.get_center()) - zero})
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
	var mi := MeshInstance3D.new()
	mi.mesh = _edge_mesh(edges)
	mi.material_override = rubble.heap if what.kind == "stone" else rubble.brick
	mi.visibility_range_end = 900.0
	rubble.pad(tile).add_child(mi)
	var box := AABB(edges[0][0], Vector3.ZERO)
	for e: Array in edges:
		box = box.expand(e[0]).expand(e[1])
	_edges.append({"tile": tile, "node": mi, "list": edges, "box": box})


## Without this the bricks at the edge of the first hole hung in the air of the second.
func _trim_edges(hole: MeshCut.Hole) -> void:
	for i in range(_edges.size() - 1, -1, -1):
		var was := _edges[i]
		if not is_instance_valid(was.node):
			_edges.remove_at(i)
			continue
		var by := WorldOrigin.to_scene(was.tile) - WorldOrigin.to_scene(hole.tile)
		if not AABB(was.box.position + by, was.box.size).grow(0.05).intersects(hole.box):
			continue
		var left: Array = was.list.filter(func(e: Array) -> bool:
			return not hole.has((e[0] + e[1]) / 2.0 + by - e[3] * 0.05, -0.02))
		if left.size() == was.list.size():
			continue
		if left.is_empty():
			was.node.queue_free()
			_edges.remove_at(i)
		else:
			was.list = left
			was.node.mesh = _edge_mesh(left)


static func _edge_mesh(edges: Array) -> ArrayMesh:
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
	return Rubble._commit(st, null)


## Is this floor a balcony? A heap on it would hang in the air when the balcony goes.
func _hangs(p: Vector3) -> bool:
	var under := _ray(p - Vector3(0, 0.6, 0), p - Vector3(0, 12, 0))
	return not under.is_empty() and under.normal.y > 0.5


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


# ---------------------------------------------------------------- explosions
## Breaks what stands within `radius` (m) of a place of the scene: a wall gets a hole up to about half as wide. `force` 1: a
## round of the jet's cannon. `normal`: of the surface it has hit, ZERO in the air. Cars of the traffic, fire, smoke and sound are not
## made here (world/explosions.gd). It may be called ten times a second: the work is spread over the next pictures.
func explode(at: Vector3, radius: float, force := 1.0, normal := Vector3.ZERO) -> void:
	exploded.emit(at, radius, force)
	_push_car(at, radius, force)
	var tile := WorldOrigin.tile_at(at)
	var p := at - WorldOrigin.to_scene(tile)
	for b in _blasts:                        # one more at a place whose turn has not come yet
		if not b.begun and b.tile == tile and b.at.distance_to(p) < minf(radius, b.radius) * 0.3:
			b.force = minf(b.force + force * 0.5, maxf(b.force, force) * 3.0)
			b.radius = maxf(b.radius, radius)
			return
	if _blasts.size() >= BLASTS:
		for i in _blasts.size():
			if not _blasts[i].begun:
				_blasts.remove_at(i)
				break
	_blasts.append({"tile": tile, "at": p, "radius": radius, "force": force, "n": normal.normalized(), "left": BLAST_S, "begun": false, "things": false, "task": -1, "walls": []})
	_rest = false
	_wait = 0.0


## Only a car is pushed: the jet and the other vehicles see to themselves (Ride).
func _push_car(at: Vector3, radius: float, force: float) -> void:
	if not on or car.freeze or car.wings:
		return
	var mid := car.global_transform * car.center_of_mass
	var hard := 1.0 - maxf(mid.distance_to(at) - 1.0, 0.0) / radius
	if hard <= 0.0:
		return
	var way := mid - at
	way.y = maxf(way.y, 0.0)
	var dv := ((way.normalized() if way.length() > 0.1 else Vector3.UP) + Vector3(0, 0.35, 0)) * 9.0 * hard * sqrt(force) * 1300.0 / car.mass
	car.linear_velocity += dv
	car._last_v += dv
	var turn := Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * hard * sqrt(force)
	car.angular_velocity += turn
	car._last_w += turn
	var side := Vector3.UP.cross(way).normalized() * 0.6
	bend_car(at - side, at + side, dv)


## The first explosion that can go on does one part of its work.
func _blast_step(dt: float) -> void:
	if _blasts.is_empty():
		return
	for i in range(_blasts.size() - 1, -1, -1):
		_blasts[i].left -= dt
	for b in _blasts:
		var at: Vector3 = b.at + WorldOrigin.to_scene(b.tile)
		if not b.things:
			b.begun = true
			if breaking.blast(at, b.radius, b.force, _later) or b.left <= 0.0:
				b.things = true
				return
		elif b.task < 0:
			if _gather(b, at) or b.left <= 0.0:
				return
		else:
			if WorkerThreadPool.is_task_completed(b.task):
				Pool.wait(b.task)
				_blasts.erase(b)
				for w: Dictionary in b.walls:
					_later.append(_blast_wall.bind(b, w))
				return


## Hands the triangles round an explosion to a worker. False while meshes there are still read from the disk.
func _gather(b: Dictionary, at: Vector3) -> bool:
	var t0 := Time.get_ticks_usec()
	var reach: float = 0.5 * b.radius * sqrt(b.force)
	var box := AABB(at, Vector3.ZERO).grow(reach)
	var all := _near(box)
	var wait := not _to_see.is_empty()
	for h in all:
		if not h.ready and not h.away():
			_urgent[h] = true
			wait = wait or not h.coarse
	if wait and b.left > 0.0:
		return false
	for h in all:
		var zero := h.node.global_position
		if h.split and h.ready and not h.coarse:
			for part in h.parts_near(AABB(box.position - zero, box.size)):
				if (part.box.get_center() + zero).distance_to(at) < b.radius * 0.7:
					_later.append(_blast_sign.bind(h, part, b))
	b.task = WorkerThreadPool.add_task(_planes.bind(_snapshot(box, all), at, reach, b))
	SlowFrames.note("blast, gather", t0)
	_took("blast, gather", t0)
	return true


## Worker: the walls and roofs within `reach`, the nearest first, as {n, at, d, kind, key, h} in b.walls.
static func _planes(list: Array, at: Vector3, reach: float, b: Dictionary) -> void:
	var by := {}
	for q: Array in list:
		var seen := {}
		for k: int in q[2]:
			if seen.has(k) or q[6].has(k):
				continue
			seen[k] = true
			var s: Array = q[3][k >> 24]
			var v: PackedVector3Array = s[0]
			var ix: PackedInt32Array = s[1]
			var t := (k & 0xffffff) * 3
			var p0: Vector3 = v[ix[t]] + q[1]
			var p1: Vector3 = v[ix[t + 1]] + q[1]
			var p2: Vector3 = v[ix[t + 2]] + q[1]
			var m := (p2 - p0).cross(p1 - p0)
			var size := m.length() / 2.0
			if size < 0.01:
				continue
			m /= size * 2.0
			var off := (at - p0).dot(m)
			if absf(off) > reach:
				continue
			var near := at - m * off
			if not _inside(near, p0, p1, p2, m):
				var best := INF
				for e: Array in [[p0, p1], [p1, p2], [p2, p0]]:
					var c := Geometry3D.get_closest_point_to_segment(at, e[0], e[1])
					if c.distance_to(at) < best:
						best = c.distance_to(at)
						near = c
			var d := near.distance_to(at)
			if d > reach:
				continue
			var kind: String = "stone" if q[5] else stuff_of(q[4][k >> 24])
			# the side a railing or a pole is seen from does not matter
			var key := Vector4i(roundi(m.x * 4.0), roundi(m.y * 4.0), roundi(m.z * 4.0), roundi(m.dot(p0 - at) / 0.8))
			var g: Dictionary = by.get_or_add(key, {"n": Vector3.ZERO, "area": 0.0, "d": INF, "at": near, "kind": kind, "key": k, "h": q[0]})
			g.n += m * size
			g.area += minf(size, reach * reach)
			if d < g.d:
				g.merge({"d": d, "at": near, "kind": kind, "key": k, "h": q[0]}, true)
	var all := by.values().filter(func(g: Dictionary) -> bool: return g.area > 0.25)
	for g: Dictionary in all:
		g.n = (g.n as Vector3).normalized()
	# faces that look at the explosion first, and walls before their trim
	var rank := func(g: Dictionary) -> float: return g.d + (0.7 if g.n.dot(at - g.at) < -0.05 else 0.0) + (0.3 if not g.kind in ["wall", "roof", "stone"] else 0.0)
	all.sort_custom(func(x: Dictionary, y: Dictionary) -> bool: return rank.call(x) < rank.call(y))
	var out := []
	for g: Dictionary in all:
		if out.size() == 3:
			break
		if not out.any(func(o: Dictionary) -> bool: return absf(o.n.dot(g.n)) > 0.8 and absf((o.at - g.at).dot(o.n)) < 1.8):
			out.append(g)
	b.walls = out


static func _inside(p: Vector3, a: Vector3, b: Vector3, c: Vector3, m: Vector3) -> bool:
	var s := (b - a).cross(p - a).dot(m)
	var t := (c - b).cross(p - b).dot(m)
	var u := (a - c).cross(p - c).dot(m)
	return s <= 0.0 and t <= 0.0 and u <= 0.0 or s >= 0.0 and t >= 0.0 and u >= 0.0


func _blast_sign(h: MeshCut.Holder, part: Dictionary, b: Dictionary) -> void:
	if part.has("gone") or not is_instance_valid(h.node):
		return
	var mid: Vector3 = part.box.get_center() + h.node.global_position
	var way: Vector3 = (mid - b.at - WorldOrigin.to_scene(b.tile)).slide(Vector3.UP).normalized()
	breaking._sign_off(h, part, (way * 11.0 + Vector3(0, 4, 0)) * sqrt(b.force))
	broke.emit("metal", mid, 0.0)


## A hole in one of the surfaces near an explosion.
func _blast_wall(b: Dictionary, w: Dictionary) -> void:
	var h: MeshCut.Holder = w.h
	if not is_instance_valid(h.node):
		return
	var t0 := Time.get_ticks_usec()
	var zero := WorldOrigin.to_scene(b.tile)
	var at: Vector3 = b.at + zero
	var n: Vector3 = w.n
	var o: Vector3 = w.at
	var r: float = sqrt(maxf(pow(0.5 * b.radius * sqrt(b.force), 2.0) - w.d * w.d, 0.0)) * randf_range(0.88, 1.0)
	if r < 0.45:
		return
	var kind: String = w.kind
	var roof := absf(n.y) > 0.35
	if absf(n.y) < 0.35:
		n = n.slide(Vector3.UP).normalized()
	if kind in ["metal", "wood", "glass"] and n.dot(at - o) < 0.0:
		n = -n                                   # seen from both sides
	var side := n.cross(Vector3.UP).normalized() if absf(n.y) < 0.95 else Vector3.RIGHT
	var up := side.cross(n).normalized()
	if up.y < 0.0:
		up = -up
	var what := {"kind": kind, "colour": _colour_of(h, w.key + 1) if kind in ["wall", "stone"] else Color(0.62, 0.42, 0.34)}
	var ground := -INF
	if not roof:
		var g := _ray(o + n * 0.6 + Vector3(0, 0.3, 0), o + n * 0.6 - Vector3(0, 30, 0))
		if g and g.normal.y > 0.5:
			ground = g.position.y
	var low := o - up * r
	var high := r * 2.0
	if ground != -INF and low.y < ground + 0.3:
		high = maxf(o.y + r - ground, 1.2)
		low.y = ground
	if _left(low, side, r * 2.0, high, up) < 0.12:
		return                                   # a hole is there already
	# what hangs before the wall, a balcony or an awning, goes too
	var hole := _hole(low, side, n, r * 2.0, high, 0.75, up, clampf(r, 0.8, 1.7))
	hole.spares = kind in ["metal", "wood", "glass"] and h.node.is_in_group("g_buildings")
	hole.floor_y = (ground if ground != -INF else low.y - 2.0) - zero.y
	if hole.tile != b.tile:
		zero = WorldOrigin.to_scene(hole.tile)
		if ground != -INF:
			hole.floor_y = ground - zero.y
	if kind in ["metal", "wood"] and not roof:
		_whole_pole(hole, Vector3(o.x, maxf(low.y, ground), o.z), high)
	var bare := _bare(Vector3(8.0 * sqrt(b.force), 0, 0), b.at)
	bare.tile = b.tile
	cut(hole, bare, true)
	stats.blasts = stats.get("blasts", 0) + 1
	broke.emit("wall" if kind == "roof" else kind, o, 0.0)
	var thin := kind in ["metal", "wood", "glass"]
	if not thin and not roof:
		_later.append(_edge.bind(bare, hole.tile, what))
	if kind == "wall" and not roof:
		if ground != -INF and low.y < ground + 1.0 and h.node.is_in_group("g_buildings"):
			collapse.weaken(Vector3(o.x, ground, o.z), n, 0.62 * pow(r / 2.5, 2.0), randf_range(0.5, 1.1), what.colour)
		if ground == -INF:
			_later.append(_room.bind(hole.tile, Vector3(o.x, o.y - 1.25, o.z) - zero, side, n, what, hole, bare, 1))
		else:
			for k in range(maxi(floori((low.y - ground + 0.6) / STOREY), 0), maxi(floori((low.y + high - ground - 0.6) / STOREY), 0) + 1):
				var c := Vector3(o.x, ground + k * STOREY, o.z)
				if not _in_room(c - n * 1.0 + Vector3(0, 1.0, 0)):
					_later.append(_room.bind(hole.tile, c - zero, side, n, what, hole, bare, k))
	elif kind == "roof" or roof and kind == "wall":
		_later.append(_attic.bind(hole.tile, o - zero, n if n.y > 0.0 else -n, r, what))
	var place := low + up * high * 0.5
	var out := n if n.dot(at - o) >= -0.3 else -n
	var cam := get_viewport().get_camera_3d()
	var far := cam.global_position.distance_to(o) if cam else 0.0
	if not thin:
		if far < Rubble.SEEN_M:
			for i in 2:
				_later.append(rubble.wall.bind(place, side, n, Vector2(r, high * 0.5) * 0.8, out * 4.5 + Vector3(0, 1.5, 0), what.colour, 3, 4))
			if ground != -INF and low.y < ground + 2.5 and not _hangs(Vector3(o.x, ground, o.z) + n * 0.7):
				_later.append(_heap.bind(Vector3(o.x, ground, o.z) + n * 0.7, side, n, r * 2.0))
		rubble.dust(place + n * 0.3, out * 3.0, Vector3(r, r, r) * 0.6, Color(0.74, 0.70, 0.64, 0.45), 1.5 if far < 200.0 else 2.6)
		rubble.flakes(place, out * 5.0 + Vector3(0, 2, 0), Vector3(r, r, r) * 0.5, Color(0.60, 0.42, 0.34, 1.0), 0.06)
	else:
		rubble.flakes(place, out * 3.0 + Vector3(0, 2, 0), Vector3(r, r, r) * 0.5, _chips(what), 0.05)
	SlowFrames.note("blast, wall", t0)


# ---------------------------------------------------------------- rooms
func _in_room(p: Vector3) -> bool:
	for r in _rooms:
		var d: Vector3 = p - WorldOrigin.to_scene(r.tile) - r.at
		if absf(d.dot(r.side)) < r.half.x and absf(d.dot(r.n)) < r.half.z and absf(d.y) < r.half.y:
			return true
	return false


## The meshes in a box of the scene as they are now, for a worker: a cut in the meantime makes its own copy. [[holder, zero, keys of
## triangles, [corners, indices] of each surface, names of the materials, is it a wall by the road, keys to leave out]]
func _snapshot(box: AABB, all: Array[MeshCut.Holder]) -> Array:
	var list := []
	for h in all:
		if h.solid or h.coarse or not h.ready:
			continue
		var zero := h.node.global_position
		var keys := []
		var l := box.position - zero
		for x in range(floori(l.x / MeshCut.CELL), floori((l.x + box.size.x) / MeshCut.CELL) + 1):
			for z in range(floori(l.z / MeshCut.CELL), floori((l.z + box.size.z) / MeshCut.CELL) + 1):
				keys.append_array(h.grid.get(Vector2i(x, z), []))
		if keys:
			list.append([h, zero, keys, h.surfaces.map(func(a: Array) -> Array: return [a[Mesh.ARRAY_VERTEX], a[Mesh.ARRAY_INDEX]]),
					h.kinds, h.node.is_in_group("g_walls"), h.small])
	return list


## The houses of a box, for _faces_of().
func _houses(box: AABB) -> Array:
	return _snapshot(box, _near(box).filter(func(h: MeshCut.Holder) -> bool: return not h.split and h.node.is_in_group("g_buildings")))


## Worker: the triangles of a snapshot in the box, three corners each.
static func _faces_of(list: Array, box: AABB) -> PackedVector3Array:
	var out := PackedVector3Array()
	var e := box.end
	for q: Array in list:
		var seen := {}
		for k: int in q[2]:
			if seen.has(k):
				continue
			seen[k] = true
			var v: PackedVector3Array = q[3][k >> 24][0]
			var ix: PackedInt32Array = q[3][k >> 24][1]
			var t := (k & 0xffffff) * 3
			var a: Vector3 = v[ix[t]] + q[1]
			var b: Vector3 = v[ix[t + 1]] + q[1]
			var c: Vector3 = v[ix[t + 2]] + q[1]
			var low := a.min(b).min(c)
			var high := a.max(b).max(c)
			if a == b or low.x > e.x or low.y > e.y or low.z > e.z or high.x < box.position.x or high.y < box.position.y or high.z < box.position.z:
				continue
			out.append(a)
			out.append(b)
			out.append(c)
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


## The houses are hollow shells: behind a hole a room is made that fits between the walls that are there. `c` (in the axes of
## the tile) is on the floor in the wall. Where no piece of a house wall came out of the hole there is no room: the place may be
## under the eaves, beside the house.
func _room(tile: Vector2i, c: Vector3, side: Vector3, n: Vector3, what: Dictionary, hole: MeshCut.Hole, bare: Dictionary, storey := 0, tries := 0) -> void:
	var zero := WorldOrigin.to_scene(tile)
	c += zero
	var area := 0.0
	var from_s := INF
	var to_s := -INF
	for w: Array in bare.walls:
		var at: Vector3 = w[0] + zero - c
		if (w[1] as Vector3).dot(n) > 0.9 and at.y > -0.3 and at.y < 2.6:
			area += w[2]
			from_s = minf(from_s, at.dot(side))
			to_s = maxf(to_s, at.dot(side))
	var around_it := AABB(c, Vector3.ZERO).expand(c - n * 6.5).grow(4.4)
	around_it.size.y += DOWN.y
	for h in _near(around_it):
		if not h.solid and not h.coarse and not h.ready and not h.away() and h.node.is_in_group("g_buildings"):
			_urgent[h] = true
			if tries < 25:                       # a wall that is not known yet would be missing round the room
				_soon.append([0.12, _room.bind(tile, c - zero, side, n, what, hole, bare, storey, tries + 1)])
			return
	if area < 0.7 or to_s - from_s < 0.7:
		return
	c += side * clampf(0.0, from_s + 0.35, to_s - 0.35)
	var p := c - n * 0.75 + Vector3(0, 1.2, 0)
	var box := AABB(p, Vector3.ZERO).expand(p - n * 6.0 + side * 4.2).expand(p - n * 6.0 - side * 4.2).expand(p + side * 4.2 + n * 2.0).expand(p - side * 4.2 + n * 2.0) \
			.expand(p + DOWN).grow(0.05)
	var houses := _houses(box)
	# the ground must not come up through the floor: its height over the whole place, by metres along `side` and into the house
	var earth := {}
	if storey == 0:
		for i in range(-4, 5):
			for j in 7:
				var q := p - n * j + side * i
				var t := _ray(q + Vector3(0, 0.6, 0), q - Vector3(0, 3, 0))
				if t and t.normal.y > 0.5:
					earth[Vector2i(i, j)] = t.position.y
	var cut_to := [0.0, 0.0]
	for w: Array in bare.walls:
		if (w[1] as Vector3).dot(n) > 0.9:
			var x := (w[0] + zero - p as Vector3).dot(side)
			cut_to = [maxf(cut_to[0], x), maxf(cut_to[1], -x)]
	# all of it relative to the tile: the origin may move until it is built
	var found := {}
	var task := WorkerThreadPool.add_task(func() -> void:
		var r := _fit_room(_faces_of(houses, box), c, p, side, n, earth, cut_to)
		if r:
			found.size = r[0]
			found.floor_y = r[1] - zero.y)
	_fits.append([task, func() -> void:
		if found:
			_later.push_front(_build_room.bind(tile, c - zero, p - zero, side, n, found.size, found.floor_y, what, hole, storey))])


## Worker: [(left, right, deep, tall), height of the floor] of the room that fits behind a hole, [] when none does.
static func _fit_room(faces: PackedVector3Array, c: Vector3, p: Vector3, side: Vector3, n: Vector3, earth: Dictionary, cut_to: Array) -> Array:
	var roof := _roof_over(faces, p)
	if roof == INF:
		return []                            # nothing above: this wall stands alone
	var deep := minf(_to_house(faces, p, p - n * 6.0) - 0.2, 5.5)
	if deep < 0.6:
		return []
	var from := p - n * minf(0.3, deep * 0.4)
	var right := minf(_to_house(faces, from, from + side * 4.2) - 0.2, randf_range(2.6, 4.0))
	var left := minf(_to_house(faces, from, from - side * 4.2) - 0.2, randf_range(2.6, 4.0))
	# it is no wider than the wall before it
	right = _along(faces, p, side, n, right, cut_to[0])
	left = _along(faces, p, -side, n, left, cut_to[1])
	# the corners must not come out of a house that is not square
	var floor_y := c.y + 0.03
	for i_try in 6:
		var worst := 1.0
		for s: float in [right, -left]:
			for back: float in [0.5, 1.0]:
				var q := p - n * deep * back + side * s
				worst = minf(worst, _to_house(faces, p, q) / p.distance_to(q))
				if _roof_over(faces, q) == INF:
					worst = minf(worst, 0.7)
		var high := -INF
		for k: Vector2i in earth:
			if k.x <= right and k.x >= -left and k.y <= deep:
				high = maxf(high, earth[k])
		if worst > 0.97 and high < c.y + 0.45:
			floor_y = maxf(floor_y, high + 0.03)
			var tall := minf(2.55, p.y + roof - floor_y - 0.12)
			return [] if deep < 0.6 or right < 0.4 or left < 0.4 or right + left < 1.2 or tall < 1.5 else [Vector4(left, right, deep, tall), floor_y]
		deep *= 0.75
		right *= clampf(worst, 0.6, 1.0)
		left *= clampf(worst, 0.6, 1.0)
	return []


## m to the roof over a place inside a house, INF when there is none or when it is seen from its outer side: then the place is outside.
static func _roof_over(faces: PackedVector3Array, p: Vector3) -> float:
	var best := INF
	var leaves := false
	for i in range(0, faces.size(), 3):
		var hit: Variant = Geometry3D.ray_intersects_triangle(p, Vector3.UP, faces[i], faces[i + 1], faces[i + 2])
		if hit != null and hit.y - p.y < best:
			best = hit.y - p.y
			leaves = (faces[i + 2] - faces[i]).cross(faces[i + 1] - faces[i]).y > 0.0
	return best if leaves else INF


## How far along `way` the wall of the house is still there, at most `most`. What the hole took out of it (`s` m) counts as there.
static func _along(faces: PackedVector3Array, p: Vector3, way: Vector3, n: Vector3, most: float, s: float) -> float:
	s = minf(s, most)
	while s < most:
		var next := minf(s + 0.45, most)
		if _to_house(faces, p + way * (next - 0.05), p + way * (next - 0.05) + n * 1.9) == INF:
			break
		s = next
	return s


## A hole in a roof: the space under it gets the inner side of the roof and a floor that ends at the walls.
func _attic(tile: Vector2i, c: Vector3, n: Vector3, r: float, what: Dictionary, tries := 0) -> void:
	var zero := WorldOrigin.to_scene(tile)
	var p := c + zero - n * 0.4 - Vector3(0, 1.0, 0)
	var box := AABB(p, Vector3.ZERO).grow(r + 4.0)
	for h in _near(box):
		if not h.solid and not h.coarse and not h.ready and not h.away() and h.node.is_in_group("g_buildings"):
			_urgent[h] = true
			if tries < 25:
				_soon.append([0.12, _attic.bind(tile, c, n, r, what, tries + 1)])
			return
	var houses := _houses(box)
	var found := {}
	var task := WorkerThreadPool.add_task(func() -> void: _fit_attic(_faces_of(houses, box), p, zero, r, found))
	_fits.append([task, func() -> void:
		if not found:
			return
		var mi := MeshInstance3D.new()
		var m := ArrayMesh.new()
		for a: Array in found.arrays:
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		m.surface_set_material(0, rubble.wood)
		m.surface_set_material(1, rubble.floor_mat)
		mi.mesh = m
		mi.visibility_range_end = 900.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		rubble.pad(tile).add_child(mi)
		_attics.append({"node": mi, "tile": tile, "at": p - zero})])


## Worker.
static func _fit_attic(faces: PackedVector3Array, p: Vector3, zero: Vector3, r: float, found: Dictionary) -> void:
	const ROUND := 16
	var floor_y := p.y - 0.7
	var rim := PackedVector3Array()
	var low := Vector3(p.x, floor_y + 0.1, p.z)
	var open := 0
	for i in ROUND:
		var way := Vector3(cos(TAU * i / ROUND), 0, sin(TAU * i / ROUND))
		var far := minf(_to_house(faces, low, low + way * (r + 3.5)), r + 3.5)
		# no wall and no roof over it: that is the street, under a balcony or a cornice
		if far > r + 0.5:
			var s := r + 0.4
			while s < far and _roof_over(faces, low + way * s) != INF:
				s += 0.5
			if s < far:
				open += 1
				far = maxf(s - 0.5, 0.1) if s > r + 0.5 else 0.1
		rim.append(Vector3(p.x, floor_y, p.z) + way * maxf(far - 0.08, 0.05))
	if open > 3:
		return
	var inside := Rubble._tool()
	var some := false
	for i in range(0, faces.size(), 3):
		var m := (faces[i + 2] - faces[i]).cross(faces[i + 1] - faces[i])
		if m.length() < 0.002 or (faces[i] - p).dot(m) < 0.0:
			continue                             # it looks inwards already
		var back := -m.normalized() * 0.12
		# only what the attic has round it: every sill, pipe and awning got a wooden copy too, which stood out of the house
		var mid := (faces[i] + faces[i + 1] + faces[i + 2]) / 3.0 + back
		if mid.y < floor_y - 0.2 or _to_house(faces, p, mid) < p.distance_to(mid) - 0.02 and _to_house(faces, low, mid) < low.distance_to(mid) - 0.02:
			continue
		if _roof_over(faces, mid - m.normalized() * 0.15) == INF:
			continue                             # a screen on a balcony, a parapet: behind it is no attic
		back -= zero
		Rubble._tri(inside, faces[i] + back, faces[i + 2] + back, faces[i + 1] + back, 1.7)
		some = true
	if not some:
		return
	var ground := Rubble._tool()
	for i in ROUND:
		Rubble._tri(ground, Vector3(p.x, floor_y, p.z) - zero, rim[i] - zero, rim[(i + 1) % ROUND] - zero, 1.7)
	inside.generate_tangents()
	ground.generate_tangents()
	found.arrays = [inside.commit_to_arrays(), ground.commit_to_arrays()]


func _build_room(tile: Vector2i, c: Vector3, p: Vector3, side: Vector3, n: Vector3, size: Vector4, floor_y: float, what: Dictionary, hole: MeshCut.Hole, storey := 0) -> void:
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
	if storey > 0:                               # the edge of the floor, seen from the storey below
		var thick := Vector3(0, tall - STOREY - 0.05, 0)
		_facing(walls, fl, fr, fr + thick, fl + thick, mid + n * 20.0, 1.6)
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
	mi.visibility_range_end = 900.0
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
	var room := {"fb": fb, "tile": tile, "at": mid, "side": side, "n": n, "half": Vector3((left + right) / 2, tall / 2, front.distance_to(back) / 2), "holders": []}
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
	fb.set_meta("seen", room.holders[0])
	_rooms.append(room)


## The floor of a room carries the wheels also where a later hole has taken what is seen of it. Rubble must not lie there.
func _floor_cut(body: Object, at: Vector3) -> bool:
	if not body.has_meta("seen"):
		return false
	var h: MeshCut.Holder = body.get_meta("seen")
	if not is_instance_valid(h.node):
		return false
	var p := at - h.node.global_position
	var flat := Vector2(p.x, p.z)
	for k: int in h.near(AABB(p, Vector3.ZERO).grow(0.2)):
		var c := h.corners(k)
		if absf(c[0].y - p.y) < 0.1 and absf(c[1].y - p.y) < 0.1 and absf(c[2].y - p.y) < 0.1 \
				and Geometry2D.point_is_inside_triangle(flat, Vector2(c[0].x, c[0].z), Vector2(c[1].x, c[1].z), Vector2(c[2].x, c[2].z)):
			return false
	return true


## A quad that is seen from `eye`.
static func _facing(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, eye: Vector3, m: float) -> void:
	if (c - a).cross(b - a).dot(eye - a) > 0.0:
		Rubble.quad(st, a, b, c, d, m)
	else:
		Rubble.quad(st, d, c, b, a, m)


## Everything whole again: the tiles near the car must be loaded anew after this.
func forget() -> void:
	_later.clear()
	_soon.clear()
	_end_tasks()
	_dirty.clear()
	holes.clear()
	posts.clear()
	_rooms.clear()
	_attics.clear()
	collapse.forget()
	_edges.clear()
	_holders.clear()
	_field.clear()
	_urgent.clear()
	rubble.forget()
	rails.forget()
	breaking.forget()
