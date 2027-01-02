class_name Levels
extends RefCounted
## The detail levels of the big things of a tile (houses, roads, walls): the fine ones are on the graphics card only near the
## car. A tile's file holds all levels out to 6 tiles, and three quarters of the finest ones could not be seen from there: at
## Lugano 5 GB with Direct3D 12, where every buffer takes 64 KB.
##
## Nothing is missing meanwhile: while a finer level is away the next coarser one stands in for it, down to its distance.
## A level that is away has its mesh as a path in the meta "away". It gets there in two ways: `sort_out` lets go of what came
## with the tile, or the tile scene names it from the start (tools/build_pack.gd, BUILDER 14).

const IN_M := 120.0                      ## m before the distance from which a level is drawn: fetched
const AHEAD_S := 3.0                     ## and as far as the car gets in so many seconds
const OUT_M := 220.0                     ## behind it: let go
const A_FRAME := 160                     ## levels looked at in a frame
const READING := 16
const READING_STANDING := 24

signal came(tile: Node3D, node: MeshInstance3D)

var _reading := {}                       # path -> Array of [chain, place in it]
var _tiles: Array = []                   # nodes of tiles still to look at in this round
var _at := 0
var _near := 0                           # wanted and not there, near the car, seen in the round so far
const WAIT_M := 500.0
var missing_here := 0                    ## of these, nearer than WAIT_M: a loading screen waits for them only. Tiles farther away keep coming with new ones
var _here_now := 0
var missing := 0                         ## the same for the last whole round
var rounds := 0
var _counts := false                     # a whole round has been looked at since again()
static var no_far_roads := Game.option("far_roads") == "0"      # to measure what the coarser levels of the roads cost the card
static var off := Game.option("levels") == "all"      # tests: everything is there, as before


## On a worker, before the nodes are in the scene. `here`: the car, in the axes of the tile. The levels of one thing follow
## one another in the file.
static func sort_out(kids: Array[Node], here: Vector3) -> Array:
	var out := []
	var chain: Array = []
	var joined := {}                     # the meshes that hold the last level of many things: path's stem -> node
	for c in kids:
		if c.has_meta("cells"):
			joined[c.get_meta("joined")] = c
	for c in kids:
		if not c is MeshInstance3D or c.get_child_count() > 0:
			continue
		if no_far_roads and c.is_in_group("g_roads") and c.visibility_range_begin > 0.0:
			c.hide()
		var path: String = c.get_meta("away", c.mesh.resource_path if c.mesh else "")
		var cut := path.rfind("_")
		var i := path.substr(cut + 1).to_int()
		var row := "f" if path.substr(cut + 1, 1) == "f" else ""          # roads: _f0, _f1... beside _0, _1...
		var stem := path.left(cut + 1) + row
		if chain and chain[0].first + chain.size() == i and chain[0].stem == stem and chain[0].node.transform == c.transform:
			pass
		else:
			_close(out, chain, here)
			chain = []
			if path != "%s%d.res" % [stem, i] or not InstanceChunk.may_leave(path):
				continue
		if not c.has_meta("mid"):
			c.set_meta("mid", c.mesh.get_aabb().get_center())
		chain.append({"node": c, "path": path, "stem": stem, "first": i, "mid": c.transform * (c.get_meta("mid") as Vector3), "own": c.get_meta("span", Vector2(
				c.visibility_range_begin, c.visibility_range_end)), "there": c.mesh != null,
				"far": joined.get(c.get_meta("far", "")), "cell": c.get_meta("cell", 0)})
	_close(out, chain, here)
	return out


static func _close(out: Array, chain: Array, here: Vector3) -> void:
	if off or _that_leave(chain) == 0:
		return
	out.append(chain)
	for i in _that_leave(chain):
		var l: Dictionary = chain[i]
		if l.there and l.node.visibility_range_end > 0.0 and l.mid.distance_to(here) > l.node.visibility_range_end + OUT_M:
			_away(l)
	_cover(chain)


## How many of a chain may be away: all but the coarsest, and that one too if it has an end, beyond which nothing is drawn. At Lugano
## a third of the memory was in things that stood behind their end.
static func _that_leave(chain: Array) -> int:
	if chain.is_empty():
		return 0
	return chain.size() if is_instance_valid(chain[-1].node) and chain[-1].node.visibility_range_end > 0.0 else chain.size() - 1


static func _away(l: Dictionary) -> void:
	l.node.set_meta("away", l.path)
	l.node.mesh = null
	l.there = false


## A level is drawn from where the finest one missing before it would begin. Where the last level is in a mesh of the whole tile
## (godot/export/join_far.py), the coarsest one there goes on to the end of the chain, and with none there the tile's mesh draws this piece near too.
static func _cover(chain: Array) -> void:
	var from := -1.0
	var coarsest: Dictionary = {}
	if is_instance_valid(chain[-1].far):
		for l: Dictionary in chain:
			if l.there and is_instance_valid(l.node):
				coarsest = l
		_stand_in(chain[-1].far, chain[-1].cell, coarsest.is_empty())
	for l: Dictionary in chain:
		if not l.there or not is_instance_valid(l.node):
			if from < 0.0:
				from = l.own.x
			continue
		var x: float = from if from >= 0.0 else l.own.x
		from = -1.0
		var n: MeshInstance3D = l.node
		var to: float = chain[-1].own.y if is_same(l, coarsest) else l.own.y
		if n.get_meta("span", l.own) != Vector2(x, to):
			n.set_meta("span", Vector2(x, to))
			InstanceChunk.apply(n)


static func _stand_in(n: MeshInstance3D, cell: int, yes: bool) -> void:
	var bits: Vector4i = n.get_meta("stand_in", Vector4i.ZERO)
	var bit := 1 << (cell & 31)                # the 32nd makes the number negative: the same bits
	var was := bits[cell >> 5]
	var now := was | bit if yes else was & ~bit
	if now & 0xffffffff != was & 0xffffffff:
		bits[cell >> 5] = now
		n.set_meta("stand_in", bits)
		n.set_instance_shader_parameter("stand_in", bits)


## Every frame. Gives back how many meshes it has put in.
func step(world: TicinoWorld, most: int) -> int:
	var given := _take(world, most)
	var t0 := Time.get_ticks_usec()
	var standing := world._stands() or world.budget_ms > TicinoWorld.ADD_BUDGET_MS
	var limit := READING_STANDING if standing else READING
	var ahead := IN_M + world.velocity.length() * (AHEAD_S if not world.flight else 1.2)
	var left := A_FRAME * (8 if standing else 1)
	while left > 0 and Time.get_ticks_usec() - t0 < (4000 if world.budget_ms > TicinoWorld.ADD_BUDGET_MS else 400):
		if _tiles.is_empty():
			if _counts:
				missing = _near
				missing_here = _here_now
			_counts = true
			_near = 0
			_here_now = 0
			rounds += 1
			for k: String in world.loaded:
				if world.loaded[k].has_meta("levels"):
					_tiles.append(world.loaded[k])
			# the nearest are looked at first: they are taken from the end
			var d := {}
			for n: Node3D in _tiles:
				d[n] = (n.position + Vector3(192, 0, -192)).distance_squared_to(world.focus)
			_tiles.sort_custom(func(a: Node3D, b: Node3D) -> bool: return d[a] > d[b])
			_at = 0
			if _tiles.is_empty():
				break
		var tile: Variant = _tiles[-1]
		if not is_instance_valid(tile) or tile.is_queued_for_deletion() or not tile.visible:
			_tiles.pop_back()
			_at = 0
			continue
		var chains: Array = tile.get_meta("levels")
		var here: Vector3 = world.focus - tile.position
		while _at < chains.size() and left > 0:
			var chain: Array = chains[_at]
			_at += 1
			for i in _that_leave(chain):
				left -= 1
				var l: Dictionary = chain[i]
				if not is_instance_valid(l.node) or l.node.visibility_range_end <= 0.0:
					continue
				var far: float = l.mid.distance_to(here) - l.node.visibility_range_end
				if l.there:
					# one with a hole in it has another mesh, that stays
					if far > OUT_M + ahead - IN_M and l.node.mesh and l.node.mesh.resource_path == l.path:
						_away(l)
						_cover(chain)
				elif far < ahead:
					if far < 0.0:
						_near += 1
						_here_now += int(l.mid.distance_squared_to(here) < WAIT_M * WAIT_M)
					if _reading.has(l.path):
						if not _reading[l.path].any(func(e: Array) -> bool: return is_same(e[1], l)):
							_reading[l.path].append([chain, l, tile])
					elif _reading.size() < limit:
						ResourceLoader.load_threaded_request(l.path)
						_reading[l.path] = [[chain, l, tile]]
		if _at >= chains.size():
			_tiles.pop_back()
			_at = 0
	return given


func _take(_world: TicinoWorld, most: int) -> int:
	var given := 0
	for path: String in _reading.keys():
		if given >= most:
			break
		if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			continue
		var mesh: Mesh = ResourceLoader.load_threaded_get(path)
		for e: Array in _reading[path]:
			var l: Dictionary = e[1]
			if not is_instance_valid(l.node) or not is_instance_valid(e[2]) or e[2].is_queued_for_deletion() or not e[2].visible or mesh == null:
				continue
			l.node.mesh = mesh
			l.node.remove_meta("away")
			l.there = true
			_cover(e[0])
			given += 1
			came.emit(e[2], l.node)
		_reading.erase(path)
	return given


## True when nothing that is seen from here is only there as a stand-in.
func settled() -> bool:
	return missing == 0 and _reading.is_empty()


## After a jump: what is looked at next is what is near the new place.
func again() -> void:
	_tiles.clear()
	_near = 0
	missing = 1 << 20
	_here_now = 0
	missing_here = missing
	_counts = false


func finish() -> void:
	for path: String in _reading:
		ResourceLoader.load_threaded_get(path)
	_reading.clear()
