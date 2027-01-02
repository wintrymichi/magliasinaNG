class_name FarView
extends RefCounted
## What is drawn beyond the real tiles: coarse ground, woods and houses out to the horizon (manifest key "far").
##
## Every kind is a quadtree: a cell of level k covers 2^k x 2^k tiles and is split while it is near. Where the real
## tiles are drawn, they take the cells' place; on the last ring of real tiles both are there and the shaders change over from one to
## the other. A cell that is no longer wanted stays until all that comes in its place
## is loaded, and what comes in its place stays hidden until then: never a hole, never two grounds at once.
##
## Working out the cells takes tens of milliseconds, so a worker thread does it when the car enters another tile, from
## copies; the main thread takes over the result (_apply) and does only what changed.

## A cell of level k is split while the car's tile is within SPLIT * 2^(k - 2) tiles of it (as in the BeamNG map).
const SPLIT := 14.0
## Tiles round the car within which the real thing is drawn.
var near := {"ground": 10, "trees": 4, "houses": 6}

var nodes := {}                  ## key -> Node3D, what is loaded
var queue: Array[Dictionary] = []        ## wanted and not asked for, first the most urgent
var real_of: Callable            ## (kind, tile) -> key of the world's node that draws it for real, "" if none

var zone_of: Callable            ## tile -> its zone, "" if none
var _zones := {}                 # kind -> {zone: true}, those that have level 0 of all their tiles
var _kinds := {}                 # kind -> {levels: [coarsest first], has: {level: {Vector2i: zone}}}
var _jobs := {}                  # key -> job, of the nodes
var _asked := {}                 # key -> true, on its way
var _want := {}                  # key -> job
var _old := {}                   # key of a cell that waits to go -> {key of what takes its place: still to load?}
var _behind := {}                # key hidden behind cells that wait to go -> how many
var _over := {}                  # key of a finer cell or a real node -> key of the level 2 cell it covers a tile of
var _held := {}                  # far key -> keys of real nodes that stay until this cell is there
var _both := {}                  # keys of cells that are drawn together with their real tile (shaders/fade.gdshaderinc)
var _shown := {}                 # key -> [visible, drawn together with the real one, that one], as last given to the renderer
var _bits := {}                  # key -> the tiles cut out of it, the same
var _tile := NOWHERE
var _task := -1
var _unsure := false
var _rubbish := []               # the last cells: letting go of 3,000 dictionaries takes 6 ms, so the worker does it
var _made := {}                  # what the worker made
const NOWHERE := Vector2i(1 << 30, 0)


func add_zone(zone: String, m: Dictionary) -> void:
	var far: Dictionary = m.get("far", {})
	for kind: String in far:
		if not far[kind] is Dictionary or not near.has(kind):
			continue
		var k: Dictionary = _kinds.get_or_add(kind, {"levels": [], "has": {}})
		for l: String in far[kind]:
			var level := int(l)
			if not k.has.has(level):
				k.has[level] = {}
				k.levels.append(level)
			if level == 0:
				_zones.get_or_add(kind, {})[zone] = true
			for c: String in far[kind][l]:
				if k.has[level].get(ZoneIndex.key(c), "") == "":
					k.has[level][ZoneIndex.key(c)] = zone
		if kind == "trees" and FarWood.singles and FarWood.lone and k.has.has(0):
			_lone(zone, m, k)
		k.levels.sort()
		k.levels.reverse()


## Tiles without a wood have trees too, in gardens and meadows: cells without a surface (FarWood.tile). Where the coarse cell over them is
## missing as well, one that draws nothing leads to them (zone "").
func _lone(zone: String, m: Dictionary, k: Dictionary) -> void:
	for t: String in m.get("tiles", {}):
		if not m.tiles[t].get("radii", {}).has(str(near.trees)):
			continue
		var c := ZoneIndex.key(t)
		k.has[0].get_or_add(c, zone)
		if not k.has.has(2):
			k.has[2] = {}
			k.levels.append(2)
		k.has[2].get_or_add(_above(c, 2), "")


# ---------------------------------------------------------------- main thread
## Call every frame. `loaded` are the world's nodes; with `wait` the cells round `here` are known when it returns.
## Returns true if the world should look again at what it keeps.
func update(here: Vector2i, loaded: Dictionary, wait := false) -> bool:
	if _kinds.is_empty():
		return false
	var again := false
	if _task >= 0 and (wait or WorkerThreadPool.is_task_completed(_task)):
		Pool.wait(_task)
		_task = -1
		_apply(loaded)
		again = _unsure
		_unsure = false
	if _task < 0 and here != _tile:
		_tile = here
		_task = WorkerThreadPool.add_task(_make.bind(here, _jobs.duplicate(), _rubbish))
		_rubbish = []
		if wait:
			again = update(here, loaded, true) or again
	return again


## Another radius for the real ground. The worker reads `near`: it finishes first.
func set_ground(tiles: int) -> void:
	if _task >= 0:
		Pool.wait(_task)
		_task = -1
	near = near.duplicate()
	near.ground = tiles
	_tile = NOWHERE


## While the worker thinks, nothing may be added: it knows what was there when it began.
func thinking() -> bool:
	return _task >= 0


func forget() -> void:
	if _task >= 0:
		Pool.wait(_task)
		_task = -1
	for k: String in nodes:
		nodes[k].free()
	for d: Dictionary in [nodes, _shown, _bits, _jobs, _asked, _want, _old, _behind, _held, _over, _both]:
		d.clear()
	queue.clear()
	_tile = NOWHERE


func next() -> Dictionary:
	var j: Dictionary = queue.pop_front()
	_asked[j.key] = true
	return j


## A node for `job` came: false if it is not wanted any more. Returns the keys of real nodes to let go in job.frees.
func add(job: Dictionary, node: Node3D, loaded: Dictionary) -> bool:
	_asked.erase(job.key)
	if not _want.has(job.key):
		return false
	nodes[job.key] = node
	_shown.erase(job.key)
	_bits.erase(job.key)
	_jobs[job.key] = job
	job.frees = _held.get(job.key, [])
	_held.erase(job.key)
	_came(job.key, loaded)
	_show(job.key, loaded)
	_cut(job.key, loaded)
	return true


## A real node came or went.
func real_changed(kind: String, tile: Vector2i, key: String, loaded: Dictionary) -> void:
	if loaded.has(key):
		_came(key, loaded)
	for k: String in _kinds:
		if (k == "ground") == (kind == "terrain"):
			_show(_key(k, 0, tile), loaded)
	_cut(key, loaded)


## True if this node of the real map must stay, because the far cell for its place is not loaded yet.
func holds(j: Dictionary) -> bool:
	if _kinds.is_empty() or j.kind != "terrain" and j.kind != "objects":
		return false
	if thinking():
		_unsure = true                      # not known yet: the world asks again when it is
		return true
	for k: String in _kinds:
		if real_of.call(k, j.at) != j.key:
			continue
		for level: int in _kinds[k].levels:
			var key := _key(k, level, _above(j.at, level))
			if _want.has(key) and not nodes.has(key):
				_held.get_or_add(key, []).append(j.key)
				return true
	return false


func _came(key: String, loaded: Dictionary) -> void:
	if thinking() or not _behind.has(key):         # _apply looks at everything again
		return
	for old: String in _old.keys():
		if _old[old].has(key):
			_old[old][key] = false
			_settle(old, loaded)


func _settle(old: String, loaded: Dictionary) -> void:
	var by: Dictionary = _old[old]
	if by.values().has(true):
		return
	_old.erase(old)
	nodes[old].hide()
	nodes[old].queue_free()
	nodes.erase(old)
	_jobs.erase(old)
	for key: String in by:
		_behind[key] -= 1
		_show(key, loaded)
		_cut(key, loaded)                   # now that it is seen, the cell of level 2 leaves it its place
	_cut(old, loaded)


func _show(key: String, loaded: Dictionary) -> void:
	if nodes.has(key):
		var n: GeometryInstance3D = nodes[key]
		var real: Node3D = loaded.get(_jobs[key].real)
		var both := real != null and _both.has(key)
		var seen: bool = _behind.get(key, 0) <= 0 and (real == null or both)
		var state := [seen, both, real.get_instance_id() if real else 0]
		if _shown.get(key) == state:         # _apply looks at all of them, telling the renderer took it 5 ms
			return
		_shown[key] = state
		n.visible = seen
		n.set_instance_shader_parameter("both", both)
		for c: GeometryInstance3D in n.get_children():      # the shadows of a tile's wood (FarWood)
			c.set_instance_shader_parameter("both", both)
		if real is MeshInstance3D and real.material_override:
			real.material_override.set_shader_parameter("both", n.visible)


## A cell of level 2 that finer cells or real tiles cover only in part does not draw there.
func _cut(key: String, loaded: Dictionary) -> void:
	key = _over.get(key, key)
	if not nodes.has(key):
		return
	# one that waits to go is still cut as it was when it was made
	var by: Dictionary = (_want[key] if _want.has(key) else _jobs[key]).get("by", {})
	var bits := 0
	for bit: int in by:
		for k: String in by[bit]:
			if loaded.has(k) or nodes.has(k) and nodes[k].visible:
				bits |= 1 << bit
	if _bits.get(key, -1) == bits:
		return
	_bits[key] = bits
	(nodes[key] as GeometryInstance3D).set_instance_shader_parameter("covered", bits)


func _apply(loaded: Dictionary) -> void:
	var before := _behind
	_rubbish = [_want]
	_want = _made.want
	_old = _made.old
	_behind = _made.behind
	_over = _made.over
	queue = _made.queue
	for i in range(queue.size() - 1, -1, -1):
		if _asked.has(queue[i].key):
			queue.remove_at(i)
	# a real tile that waited for a cell which is not wanted any more would stay for ever, over what is drawn there now
	for key: String in _held.keys():
		if not _want.has(key):
			_held.erase(key)
			_unsure = true
	var both := _both
	_both = _made.both
	for key: String in both:
		if not _both.has(key):
			_show(key, loaded)
	for key: String in _both:
		if not both.has(key):
			_show(key, loaded)
	for key: String in before:
		_show(key, loaded)
	for key: String in _behind:
		_show(key, loaded)
	for old: String in _old.keys():
		for key: String in _old[old]:
			_old[old][key] = not nodes.has(key) and not loaded.has(key)
		_settle(old, loaded)
	for key: String in _made.cut:
		if _want.has(key) and _jobs.has(key):
			_jobs[key].by = _want[key].by
		_cut(key, loaded)
	_made = {}


# ---------------------------------------------------------------- worker thread: only its arguments and what never changes
func _make(here: Vector2i, there: Dictionary, rubbish: Array) -> void:
	rubbish.clear()
	var out := {"want": {}, "real": {}, "old": {}, "behind": {}, "over": {}, "cut": {}, "both": {}, "queue": [] as Array[Dictionary]}
	for kind: String in _kinds:
		var k: Dictionary = _kinds[kind]
		for c: Vector2i in k.has[k.levels[0]]:
			_visit(out, here, kind, 0, c)
	for key: String in there:
		if not out.want.has(key):
			out.old[key] = {}
	if not out.old.is_empty():
		for key: String in out.want:
			var j: Dictionary = out.want[key]
			_plan(out, key, j.far, j.level, j.cell)
		for t: String in out.real:
			var p := t.split("_")
			_plan(out, out.real[t], p[0], 0, Vector2i(int(p[1]), int(p[2])))
		# and what a coarser cell takes the place of
		for key: String in out.old:
			var j: Dictionary = there[key]
			for level: int in _kinds[j.far].levels:
				if level <= j.level:
					break
				var up := _key(j.far, level, _above(j.cell, level - j.level))
				# (not one that is only cut where this cell stands: _cut)
				if out.want.has(up) and not (level == 2 and j.level == 0 and
						out.want[up].by.has((j.cell.y & 3) * 4 + (j.cell.x & 3))):
					_wait(out, key, up)
	for key: String in out.want:
		if not there.has(key):
			out.queue.append(out.want[key])
	out.queue.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.prio < b.prio)
	# cells of level 2 that stay must also be cut anew when they were cut before
	for key: String in there:
		if there[key].level != 2 or there[key].by.is_empty() and (not out.want.has(key) or out.want[key].by.is_empty()):
			continue
		out.cut[key] = true
		if not out.want.has(key):
			for bit: int in there[key].by:
				for o: String in there[key].by[bit]:
					out.over[o] = key
	_made = out


static func _dist(here: Vector2i, c: Vector2i, size: int) -> int:
	return maxi(maxi(c.x * size - here.x, here.x - c.x * size - size + 1),
			maxi(maxi(c.y * size - here.y, here.y - c.y * size - size + 1), 0))


func _visit(out: Dictionary, here: Vector2i, kind: String, n: int, c: Vector2i) -> void:
	var k: Dictionary = _kinds[kind]
	var level: int = k.levels[n]
	var size := 1 << level
	var d := _dist(here, c, size)
	var real := ""
	if level == 0:
		real = real_of.call(kind, c)
		if real != "" and d <= near[kind]:
			out.real["%s_%d_%d" % [kind, c.x, c.y]] = real
			if d < near[kind] - 1:
				return
		if real != "":
			out.both[_key(kind, 0, c)] = true
	elif n + 1 < k.levels.size() and d <= SPLIT * pow(2.0, level - 2):
		var f: int = 1 << (level - int(k.levels[n + 1]))
		var has: Dictionary = k.has[k.levels[n + 1]]
		var some := false
		for y in f:
			for x in f:
				var q := Vector2i(c.x * f + x, c.y * f + y)
				if has.has(q):
					some = true
					_visit(out, here, kind, n + 1, q)
		if some and level > 2:
			return
	var key := _key(kind, level, c)
	var by := {}
	if level == 2 and d <= SPLIT:
		var whole := true
		for y in 4:
			for x in 4:
				var t := Vector2i(c.x * 4 + x, c.y * 4 + y)
				var over: Array[String] = []
				var r: String = real_of.call(kind, t)
				if r != "":
					over.append(r)
				if k.has.has(0) and k.has[0].has(t):
					over.append(_key(kind, 0, t))
				if not over.is_empty():
					by[y * 4 + x] = over
				# a zone that has the finest level and not this tile has nothing there
				whole = whole and (k.has.has(0) and k.has[0].has(t) or
						_zones.get(kind, {}).has(zone_of.call(t)) or r != "" and _dist(here, t, 1) <= near[kind])
		if whole:
			return
		for bit: int in by:
			for o: String in by[bit]:
				out.over[o] = key
	var prio := 1500.0 + 40.0 * d - 100.0 * level
	# all the ground first, then the woods, both before the car is given to the player (TicinoWorld.load_now): otherwise the mountains
	# are missing, or bare, and what stands on them floats
	if kind == "ground":
		prio = minf(450.0 + 0.2 * d - level, 480.0)
	elif kind == "trees":
		prio = minf(481.0 + 0.1 * d, 499.0)
	out.want[key] = {"key": key, "kind": "far", "far": kind, "level": level, "cell": c, "at": c * size, "real": real, "by": by,
			"zone": k.has[level][c], "prio": prio}


static func _key(kind: String, level: int, c: Vector2i) -> String:
	return "far_%s_%d_%d_%d" % [kind, level, c.x, c.y]


func _plan(out: Dictionary, key: String, kind: String, level: int, c: Vector2i) -> void:
	for l: int in _kinds[kind].levels:
		if l < level:
			break
		var up := _key(kind, l, _above(c, l - level))
		if out.old.has(up):
			_wait(out, up, key)


static func _wait(out: Dictionary, old: String, key: String) -> void:
	out.old[old][key] = true
	out.behind[key] = out.behind.get(key, 0) + 1


static func _above(c: Vector2i, n: int) -> Vector2i:
	return Vector2i(c.x >> n, c.y >> n)
