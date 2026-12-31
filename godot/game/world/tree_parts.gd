class_name TreeParts
## A tree model taken apart, so that it can snap: the trunk in two or three logs with uneven, splintered ends that fit each other,
## the biggest boughs with their leaves, and the rest of the crown shared out among the logs. It works on any model with a wood
## and a leaf surface, on a worker thread; a model is taken apart once and kept.
##
## Everything stays in the axes of the model, foot at zero, so the pieces together look like the whole tree.

const BOUGHS := 5
const CELL := 0.6

static var _made := {}                 # path -> what make() gives; {} when the model cannot be split
static var _tasks := {}
static var _next: Array[Array] = []    # not begun yet: a few at a time, as each hands the renderer some twenty meshes
static var torn: Material              ## the wood in a break
static var _lock := Mutex.new()

var _v: Array[PackedVector3Array] = []
var _of: Array[PackedInt32Array] = []  # surface -> component of every triangle
var _leafy: Array[bool] = []
var _surfaces: Array
var _mats: Array[Material] = []
var _comps: Array[Dictionary] = []     # {s, tris, low, high, log, bough}
var _axis: Array[Vector3] = []         # the middle of the trunk every STEP m
var _thick: PackedFloat32Array = []
const STEP := 0.25
const LOW := [0.45, 0.95]              ## heights in the model at which a bumper may break it: made for both, as models come in sizes


## Main thread: asks for a model. `leafy`: which of its surfaces are leaves.
static func want(mesh: Mesh) -> void:
	var path := mesh.resource_path
	if _made.has(path) or _tasks.has(path):
		return
	var leafy: Array[bool] = []
	var mats: Array[Material] = []
	for s in mesh.get_surface_count():
		leafy.append(is_leafy(mesh, s))
		mats.append(mesh.surface_get_material(s))
	_tasks[path] = -1
	_next.append([path, leafy, mats])


## Main thread, every step.
static func begin() -> void:
	if _next.is_empty():
		return
	var running := 0
	for k: String in _tasks:
		if _tasks[k] >= 0 and not WorkerThreadPool.is_task_completed(_tasks[k]):
			running += 1
	if running < 2:
		var q: Array = _next.pop_front()
		_tasks[q[0]] = WorkerThreadPool.add_task(_work.bind(q[0], q[1], q[2]))


static func idle() -> bool:
	return _next.is_empty() and _tasks.values().all(func(t: int) -> bool: return WorkerThreadPool.is_task_completed(t))


static func is_leafy(mesh: Mesh, s: int) -> bool:
	var m := mesh.surface_get_material(s) as ShaderMaterial
	if m == null:
		return s > 0
	var n := m.resource_path.get_file().to_lower()
	return not ("bark" in n or "trunk" in n or "wood" in n or "stem" in n or "tree_wood" in m.shader.resource_path or "light" in n or "pole" in n \
			or "opaque" in m.shader.resource_path)


## Main thread: {} while it is not there yet or when the model has no trunk.
static func of(path: String) -> Dictionary:
	if _tasks.get(path, -1) >= 0 and WorkerThreadPool.is_task_completed(_tasks[path]):
		WorkerThreadPool.wait_for_task_completion(_tasks[path])
		_tasks.erase(path)
	_lock.lock()
	var out: Dictionary = _made.get(path, {})
	_lock.unlock()
	return out


## The middle of the trunk at a height, and how thick it is there.
static func axis(parts: Dictionary, y: float) -> Vector3:
	var f := clampf(y / STEP, 0.0, parts.axis.size() - 1.001)
	return parts.axis[int(f)].lerp(parts.axis[int(f) + 1], fmod(f, 1.0))


static func thick(parts: Dictionary, y: float) -> float:
	return parts.thick[clampi(roundi(y / STEP), 0, parts.thick.size() - 1)]


static func finish() -> void:
	for k: String in _tasks:
		if _tasks[k] >= 0:
			WorkerThreadPool.wait_for_task_completion(_tasks[k])
	_tasks.clear()
	_next.clear()


static func _work(path: String, leafy: Array[bool], mats: Array[Material]) -> void:
	var t := TreeParts.new()
	t._mats = mats
	var out := t._make(MeshFile.read(path), leafy, hash(path))
	_lock.lock()
	_made[path] = out
	_lock.unlock()


# ---------------------------------------------------------------- taking apart
## {logs: [{low, high, trunk: arrays, surface, rest: [[surface, arrays]], meshes..}], boughs: [...], axis, thick, tall}
func _make(surfaces: Array, leafy: Array[bool], number: int) -> Dictionary:
	if surfaces.is_empty() or surfaces.any(func(a: Array) -> bool: return a.is_empty()):
		return {}
	_surfaces = surfaces
	_leafy = leafy
	for s in surfaces.size():
		_v.append(surfaces[s][Mesh.ARRAY_VERTEX])
		_find(s)
	# what stands on the ground is trunk
	var trunk: Array[int] = []
	var main := -1
	for i in _comps.size():
		var c := _comps[i]
		if not _leafy[c.s] and c.low < 0.25 and c.high > 1.2:
			trunk.append(i)
			if main < 0 or c.high > _comps[main].high:
				main = i
	if main < 0:
		return {}
	_follow(trunk, main)
	var tall: float = _comps[main].high
	var wide := 0.0
	for v in _v:
		for p in v:
			wide = maxf(wide, maxf(absf(p.x), absf(p.z)) * 2.0)
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	var at: Array[float] = []
	if tall > 7.0:
		at = [tall * rng.randf_range(0.27, 0.37), tall * rng.randf_range(0.52, 0.64)]
	elif tall > 3.0:
		at = [tall * rng.randf_range(0.42, 0.55)]
	_share(trunk, at)
	var logs := []
	for k in at.size() + 1:
		var low: float = -INF if k == 0 else at[k - 1]
		var high: float = INF if k == at.size() else at[k]
		var log := {"low": maxf(low, 0.0), "high": minf(high, tall), "trunk": [], "rest": [], "caps": []}
		for i in trunk:
			var part := _band(_only(_comps[i].s, [i]), low, high, number + k - 1, number + k)
			if part[0][Mesh.ARRAY_INDEX].size() > 0:
				log.trunk.append([_comps[i].s, part[0]])
				log.caps.append_array(part.slice(1))
		for s in surfaces.size():
			var mine := []
			for i in _comps.size():
				if _comps[i].s == s and _comps[i].log == k and _comps[i].bough < 0 and not i in trunk:
					mine.append(i)
			if mine:
				log.rest.append([s, _only(s, mine)])
		log.mesh = _mesh(log.rest + (log.trunk if k > 0 else []))
		log.on = log.mesh[1]
		log.mesh = log.mesh[0]
		log.cap = _caps(log.caps, rng)
		logs.append(log)
	# the break at the bumper
	var feet := []
	for y: float in LOW:
		var foot := {"y": y}
		for side: float in [-1.0, 1.0]:
			var list := []
			var caps := []
			for q: Array in logs[0].trunk:
				var c := TreeParts.cut(q[1], y, number - 1, side)
				list.append([q[0], c[0]])
				if c[1].size() > 2:
					caps.append({"rim": c[1], "up": side < 0.0})
			var m := _mesh(list)
			foot["stump" if side < 0.0 else "log"] = {"mesh": m[0], "on": m[1], "cap": _caps(caps, rng)}
		feet.append(foot)
	for log: Dictionary in logs:
		log.erase("trunk")
		log.erase("rest")
		log.erase("caps")
	var boughs := []
	for i in _comps.size():
		if _comps[i].bough != i:
			continue
		var parts := []
		for s in surfaces.size():
			var mine := []
			for j in _comps.size():
				if _comps[j].s == s and _comps[j].bough == i:
					mine.append(j)
			if mine:
				parts.append([s, _only(s, mine)])
		var m := _mesh(parts)
		boughs.append({"mesh": m[0], "on": m[1], "log": _comps[i].log, "foot": _comps[i].foot, "tip": _comps[i].tip})
	return {"logs": logs, "feet": feet, "boughs": boughs, "axis": _axis, "thick": _thick, "tall": tall, "wide": wide, "seed": number}


## The connected parts of a surface. Tubes have a seam, so corners at the same place count as one.
func _find(s: int) -> void:
	var v := _v[s]
	var ix: PackedInt32Array = _surfaces[s][Mesh.ARRAY_INDEX]
	var up := PackedInt32Array(range(v.size()))
	if not _leafy[s]:
		var seen := {}
		for i in v.size():
			var k := Vector3i((v[i] * 400.0).round())
			if seen.has(k):
				up[i] = seen[k]
			else:
				seen[k] = i
	for t in range(0, ix.size(), 3):
		var a := _top(up, ix[t])
		var b := _top(up, ix[t + 1])
		var c := _top(up, ix[t + 2])
		var m := mini(a, mini(b, c))
		up[a] = m
		up[b] = m
		up[c] = m
	var number := {}
	for t in range(0, ix.size(), 3):
		var r := _top(up, ix[t])
		if not number.has(r):
			number[r] = _comps.size()
			_comps.append({"s": s, "tris": PackedInt32Array(), "low": INF, "high": -INF, "log": -1, "bough": -1})
		var c: Dictionary = _comps[number[r]]
		c.tris.append(t)
		for k in 3:
			var y := v[ix[t + k]].y
			c.low = minf(c.low, y)
			c.high = maxf(c.high, y)


static func _top(up: PackedInt32Array, i: int) -> int:
	while up[i] != i:
		i = up[i]
	return i


## Middle and thickness of the trunk by its height.
func _follow(trunk: Array[int], main: int) -> void:
	var n := int(_comps[main].high / STEP) + 2
	var sum := []
	sum.resize(n)
	var ix: PackedInt32Array = _surfaces[_comps[main].s][Mesh.ARRAY_INDEX]
	var v := _v[_comps[main].s]
	# where every height goes through the edges of the tube
	var bins := {}
	for t in _comps[main].tris:
		for k in 3:
			var p := v[ix[t + k]]
			var q := v[ix[t + (k + 1) % 3]]
			if p.y > q.y:
				continue
			for b in range(maxi(ceili(p.y / STEP), 0), mini(floori(q.y / STEP), n - 1) + 1):
				bins.get_or_add(b, []).append(p.lerp(q, (b * STEP - p.y) / maxf(q.y - p.y, 1e-5)))
	_axis.resize(n)
	_thick.resize(n)
	var last := -1
	for b in n:
		if not bins.has(b):
			continue
		var c := _round(bins[b])
		_axis[b] = Vector3(c.x, b * STEP, c.y)
		_thick[b] = maxf(c.z, 0.01)
		for k in range(last + 1, b):
			var f := 1.0 if last < 0 else float(k - last) / (b - last)
			_axis[k] = (_axis[b] if last < 0 else _axis[last].lerp(_axis[b], f))
			_axis[k].y = k * STEP
			_thick[k] = _thick[b] if last < 0 else lerpf(_thick[last], _thick[b], f)
		last = b
	for k in range(last + 1, n):
		_axis[k] = Vector3(_axis[last].x, k * STEP, _axis[last].z)
		_thick[k] = _thick[last]


## Middle (x, z) and radius of the points of a cut.
static func _round(points: Array) -> Vector3:
	var box := AABB(points[0], Vector3.ZERO)
	for p: Vector3 in points:
		box = box.expand(p)
	var mid := box.get_center()
	var r := 0.0
	for p: Vector3 in points:
		r += Vector2(p.x - mid.x, p.z - mid.z).length() / points.size()
	return Vector3(mid.x, mid.z, r)


## Which log every part goes with, and which boughs may come off by themselves.
func _share(trunk: Array[int], at: Array[float]) -> void:
	var grid := {}
	var later: Array[int] = []
	var sizes := []
	for i in _comps.size():
		var c := _comps[i]
		if _leafy[c.s] or i in trunk:
			if i in trunk:
				c.log = 0
			continue
		var ix: PackedInt32Array = _surfaces[c.s][Mesh.ARRAY_INDEX]
		var best := INF
		var foot := Vector3.ZERO
		var tip := Vector3.ZERO
		var most := -1.0
		for t in c.tris:
			var p := _v[c.s][ix[t]]
			var b := clampi(roundi(p.y / STEP), 0, _axis.size() - 1)
			var r := Vector2(p.x - _axis[b].x, p.z - _axis[b].z).length()
			if r - _thick[b] < best:
				best = r - _thick[b]
				foot = p
			if r > most:
				most = r
				tip = p
		c.foot = foot
		c.tip = tip
		if best < _thick[clampi(roundi(foot.y / STEP), 0, _thick.size() - 1)] * 0.6 + 0.12:
			c.log = _log_at(foot.y, at)
			_enter(grid, i)
			if foot.distance_to(tip) > 1.4 and foot.y > 1.0:
				sizes.append([foot.distance_to(tip) + randf() * 0.01, i])
		else:
			later.append(i)
	sizes.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	for q: Array in sizes.slice(0, BOUGHS):
		_comps[q[1]].bough = q[1]
	# twigs on boughs, from the inside out
	for turn in 5:
		var rest: Array[int] = []
		for i in later:
			var on := _near(grid, i, 0.35)
			if on < 0:
				rest.append(i)
				continue
			_comps[i].log = _comps[on].log
			_comps[i].bough = _comps[on].bough
		for i in later:
			if not i in rest:
				_enter(grid, i)
		if rest.size() == later.size():
			break
		later = rest
	for i in later:
		_comps[i].log = _log_at(_comps[i].foot.y, at)
	for i in _comps.size():
		var c := _comps[i]
		if not _leafy[c.s]:
			continue
		var on := _near(grid, i, 0.9)
		if on >= 0:
			c.log = _comps[on].log
			c.bough = _comps[on].bough
		else:
			c.log = _log_at(_anchor(c).y, at)


static func _log_at(y: float, at: Array[float]) -> int:
	var k := 0
	while k < at.size() and y > at[k]:
		k += 1
	return k


func _enter(grid: Dictionary, i: int) -> void:
	var c := _comps[i]
	var ix: PackedInt32Array = _surfaces[c.s][Mesh.ARRAY_INDEX]
	for t in c.tris:
		var p := _v[c.s][ix[t]]
		grid.get_or_add(Vector3i((p / CELL).floor()), []).append([p, i])


## Where a leafy branch is fixed: the model says it, or its corner nearest to the trunk.
func _anchor(c: Dictionary) -> Vector3:
	var a: Array = _surfaces[c.s]
	var i: int = a[Mesh.ARRAY_INDEX][c.tris[0]]
	if a[Mesh.ARRAY_CUSTOM0] != null:
		var f: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
		return Vector3(f[i * 4], f[i * 4 + 1], f[i * 4 + 2])
	var best := Vector3.ZERO
	var least := INF
	for t in c.tris:
		var p := _v[c.s][a[Mesh.ARRAY_INDEX][t]]
		var b := clampi(roundi(p.y / STEP), 0, _axis.size() - 1)
		var r := Vector2(p.x - _axis[b].x, p.z - _axis[b].z).length()
		if r < least:
			least = r
			best = p
	return best


func _near(grid: Dictionary, i: int, reach: float) -> int:
	var c := _comps[i]
	var tries: Array[Vector3] = []
	if _leafy[c.s]:
		tries = [_anchor(c)]
	else:
		var ix: PackedInt32Array = _surfaces[c.s][Mesh.ARRAY_INDEX]
		for t in range(0, c.tris.size(), 2):
			tries.append(_v[c.s][ix[c.tris[t]]])
	var best := reach * reach
	var out := -1
	for p in tries:
		var k := Vector3i((p / CELL).floor())
		for x in range(-1, 2):
			for y in range(-1, 2):
				for z in range(-1, 2):
					for q: Array in grid.get(k + Vector3i(x, y, z), []):
						var d := p.distance_squared_to(q[0])
						if d < best:
							best = d
							out = q[1]
	return out


# ---------------------------------------------------------------- arrays
const WIDE := {Mesh.ARRAY_VERTEX: 1, Mesh.ARRAY_NORMAL: 1, Mesh.ARRAY_TANGENT: 4, Mesh.ARRAY_COLOR: 1, Mesh.ARRAY_TEX_UV: 1, Mesh.ARRAY_TEX_UV2: 1,
		Mesh.ARRAY_CUSTOM0: 4}

## The arrays of some components of a surface.
func _only(s: int, comps: Array) -> Array:
	var a: Array = _surfaces[s]
	var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var to := {}
	var order := PackedInt32Array()
	var out_ix := PackedInt32Array()
	for i: int in comps:
		for t: int in _comps[i].tris:
			for k in 3:
				var j := ix[t + k]
				if not to.has(j):
					to[j] = order.size()
					order.append(j)
				out_ix.append(to[j])
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	for key: int in WIDE:
		if a[key] == null:
			continue
		var from: Variant = a[key]
		var w: int = WIDE[key]
		var b: Variant = from.slice(0, 0)
		b.resize(order.size() * w)
		for n in order.size():
			for k in w:
				b[n * w + k] = from[order[n] * w + k]
		out[key] = b
	out[Mesh.ARRAY_INDEX] = out_ix
	return out


## How far a break lies above its height, by the direction from the middle of the trunk: long splinters on one side.
static func jag(dir: float, number: int) -> float:
	var a := float(number % 997) * 0.37
	return sin(dir + a) * 0.9 + sin(dir * 3.0 + a * 2.3) * 0.55 + sin(dir * 7.0 + a * 5.1) * 0.5 + sin(dir * 13.0 + a * 3.7) * 0.35


## What of a trunk lies between two breaks: [arrays, cap...]; cap: {rim: [points], up, number, thick}.
func _band(a: Array, low: float, high: float, n_low: int, n_high: int) -> Array:
	var out := [a]
	if low > -INF:
		var c := cut(a, low, n_low, 1.0)
		a = c[0]
		if c[1].size() > 2:
			out.append({"rim": c[1], "up": false})
	if high < INF:
		var c := cut(a, high, n_high, -1.0)
		a = c[0]
		if c[1].size() > 2:
			out.append({"rim": c[1], "up": true})
	out[0] = a
	return out


## Cuts a tube at a break: keeps what is above (`side` 1) or below (-1). [arrays, rim]
static func cut(a: Array, y: float, number: int, side: float) -> Array:
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	# the middle there, and how thick it is
	var ring := []
	for t in range(0, ix.size(), 3):
		for k in 3:
			var p := v[ix[t + k]]
			var q := v[ix[t + (k + 1) % 3]]
			if p.y < y and q.y >= y:
				ring.append(p.lerp(q, (y - p.y) / (q.y - p.y)))
	if ring.is_empty():
		return [a if v.is_empty() or (v[0].y - y) * side > 0.0 else _empty(a), PackedVector3Array()]
	var c := _round(ring)
	var mid := Vector2(c.x, c.y)
	var rough := clampf(c.z * 0.85, 0.03, 0.30)
	var reach := rough * 2.4
	var tris: Array[Array] = []
	var add: Array[Array] = []
	var keep := PackedInt32Array()
	for t in range(0, ix.size(), 3):
		var lo := minf(v[ix[t]].y, minf(v[ix[t + 1]].y, v[ix[t + 2]].y))
		var hi := maxf(v[ix[t]].y, maxf(v[ix[t + 1]].y, v[ix[t + 2]].y))
		if lo > y + reach:
			if side > 0.0:
				keep.append_array([ix[t], ix[t + 1], ix[t + 2]])
		elif hi < y - reach:
			if side < 0.0:
				keep.append_array([ix[t], ix[t + 1], ix[t + 2]])
		else:
			var poly := [_corner(a, ix[t]), _corner(a, ix[t + 1]), _corner(a, ix[t + 2])]
			_fan(add, _half(poly, y + reach, 1.0) if side > 0.0 else _half(poly, y - reach, -1.0))
			_fan(tris, _half(_half(poly, y - reach, 1.0), y + reach, -1.0))
	# finer there, so that the edge can be uneven
	for turn in 2:
		var more: Array[Array] = []
		for t in tris:
			var ab := MeshCut._between(t[0], t[1], 0.5)
			var bc := MeshCut._between(t[1], t[2], 0.5)
			var ca := MeshCut._between(t[2], t[0], 0.5)
			more.append_array([[t[0], ab, ca], [ab, t[1], bc], [ca, bc, t[2]], [ab, bc, ca]])
		tris = more
	var rim := PackedVector3Array()
	var out := a.duplicate()
	out[Mesh.ARRAY_INDEX] = keep
	var over := func(p: Array) -> float:
		return (p[0].y - y - rough * 0.8 * jag(atan2(p[0].z - mid.y, p[0].x - mid.x), number)) * side
	for t in tris:
		var h := [over.call(t[0]), over.call(t[1]), over.call(t[2])]
		var poly := []
		for k in 3:
			var j := (k + 1) % 3
			if h[k] >= 0.0:
				poly.append(t[k])
			if (h[k] >= 0.0) != (h[j] >= 0.0):
				var m := MeshCut._between(t[k], t[j], h[k] / (h[k] - h[j]))
				poly.append(m)
				rim.append(m[0])
		for k in range(1, poly.size() - 1):
			add.append([poly[0], poly[k], poly[k + 1]])
	_append(out, add)
	return [out, rim]


## The part of a flat shape above (`side` 1) or below a height.
static func _half(poly: Array, y: float, side: float) -> Array:
	var out := []
	for k in poly.size():
		var p: Array = poly[k]
		var q: Array = poly[(k + 1) % poly.size()]
		var a: float = (p[0].y - y) * side
		var b: float = (q[0].y - y) * side
		if a >= 0.0:
			out.append(p)
		if (a >= 0.0) != (b >= 0.0):
			out.append(MeshCut._between(p, q, a / (a - b)))
	return out


static func _fan(to: Array[Array], poly: Array) -> void:
	for k in range(1, poly.size() - 1):
		to.append([poly[0], poly[k], poly[k + 1]])


static func _empty(a: Array) -> Array:
	var b := a.duplicate()
	b[Mesh.ARRAY_INDEX] = PackedInt32Array()
	return b


const KEYS := [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_COLOR, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_CUSTOM0]

static func _corner(a: Array, i: int) -> Array:
	var out := []
	for k: int in KEYS:
		if a[k] == null:
			out.append(null)
		elif WIDE[k] == 4:
			out.append(Vector4(a[k][i * 4], a[k][i * 4 + 1], a[k][i * 4 + 2], a[k][i * 4 + 3]))
		else:
			out.append(a[k][i])
	return out


static func _append(a: Array, tris: Array[Array]) -> void:
	var first: int = a[Mesh.ARRAY_VERTEX].size()
	for j in KEYS.size():
		var k: int = KEYS[j]
		if a[k] == null:
			continue
		var b: Variant = a[k]
		for t in tris:
			for p: Array in t:
				if WIDE[k] == 4:
					b.append_array(PackedFloat32Array([p[j].x, p[j].y, p[j].z, p[j].w]))
				else:
					b.append(p[j])
		a[k] = b
	var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	ix.append_array(PackedInt32Array(range(first, first + tris.size() * 3)))
	a[Mesh.ARRAY_INDEX] = ix


## [mesh, the surface of the model each of its surfaces comes from]
func _mesh(parts: Array) -> Array:
	var m := ArrayMesh.new()
	var on := []
	for q: Array in parts:
		if q[1][Mesh.ARRAY_INDEX].is_empty():
			continue
		var flags := 0
		if q[1][Mesh.ARRAY_CUSTOM0] != null:
			flags = Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, q[1], [], {}, flags)
		if _mats:
			m.surface_set_material(m.get_surface_count() - 1, _mats[q[0]])
		on.append(q[0])
	return [m, on]


## The torn wood in the breaks: a rough surface inside the rim and splinters that stand out.
static func _caps(caps: Array, rng: RandomNumberGenerator) -> ArrayMesh:
	var st := Rubble._tool()
	var any := false
	for c: Dictionary in caps:
		var rim: PackedVector3Array = c.rim
		var mid := Vector3.ZERO
		for p in rim:
			mid += p / rim.size()
		var r := 0.0
		for p in rim:
			r += Vector2(p.x - mid.x, p.z - mid.z).length() / rim.size()
		var way := 1.0 if c.up else -1.0
		var list := Array(rim)
		list.sort_custom(func(a: Vector3, b: Vector3) -> bool: return atan2(a.z - mid.z, a.x - mid.x) < atan2(b.z - mid.z, b.x - mid.x))
		var ring: Array[Vector3] = []
		for p: Vector3 in list:
			if ring.is_empty() or p.distance_to(ring[-1]) > r * 0.12:
				ring.append(p)
		if ring.size() < 4:
			continue
		any = true
		var inner: Array[Vector3] = []
		for p in ring:
			inner.append(mid + (p - mid) * Vector3(0.55, 0.5, 0.55) + Vector3(0, rng.randf_range(-0.5, 0.8) * r * way, 0))
		var top := mid + Vector3(0, rng.randf_range(-0.4, 0.3) * r * way, 0)
		for i in ring.size():
			var j := (i + 1) % ring.size()
			for t: Array in [[ring[i], ring[j], inner[j]], [ring[i], inner[j], inner[i]], [inner[i], inner[j], top]]:
				if (t[2] - t[0]).cross(t[1] - t[0]).y * way < 0.0:
					t.reverse()
				Rubble._tri(st, t[0], t[1], t[2], 0.5)
		for k in rng.randi_range(6, 10):
			var a := rng.randf() * TAU
			var o := mid + Vector3(cos(a), 0, sin(a)) * r * rng.randf_range(0.1, 0.85)
			var long := r * rng.randf_range(0.9, 2.6)
			var tip := o + Vector3(rng.randf_range(-0.25, 0.25) * long, long * way, rng.randf_range(-0.25, 0.25) * long)
			var w := r * rng.randf_range(0.08, 0.2)
			var turn := rng.randf() * TAU
			var feet: Array[Vector3] = []
			for q in 3:
				feet.append(o + Vector3(cos(turn + q * TAU / 3.0) * w * (2.0 if q == 0 else 1.0), -0.3 * r * way, sin(turn + q * TAU / 3.0) * w))
			for q in 3:
				var t := [feet[q], feet[(q + 1) % 3], tip]
				if (t[2] - t[0]).cross(t[1] - t[0]).dot((t[0] + t[1]) / 2.0 - o) < 0.0:
					t.reverse()
				Rubble._tri(st, t[0], t[1], t[2], 0.5)
	if not any:
		return null
	if torn:
		st.set_material(torn)
	return Rubble._commit(st, null)
