extends Node
## Grass and undergrowth: the mask of a cell (road, wall, bridge, tunnel), and in a real place that nothing grows on the roads, that
## there is grass, and that the younger trees stand in the woods. Runs without a window.
##   godot --headless --path godot/game res://tests/grass_test.tscn -- --packages=<folder> [--spawn=magliaso_paese]

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _quad(x0: float, n0: float, x1: float, n1: float, y: float) -> PackedVector3Array:
	return [Vector3(x0, y, -n0), Vector3(x1, y, -n0), Vector3(x1, y, -n1), Vector3(x0, y, -n0), Vector3(x1, y, -n1), Vector3(x0, y, -n1)]


func _mask(tris: PackedVector3Array, d: TerrainTileData) -> PackedByteArray:
	var bits := PackedByteArray()
	bits.resize(GrassField.MASK * GrassField.MASK)
	GrassField.cover(bits, tris, d, Vector2.ZERO)
	return bits


func _ready() -> void:
	var d := TerrainTileData.new()
	d.heights.resize(257 * 257)
	d.heights.fill(100.0)
	d.low = 100.0
	d.high = 100.0
	var at := func(b: PackedByteArray, x: float, n: float) -> bool: return b[int(n * 2) * GrassField.MASK + int(x * 2)] > 0
	var road := _mask(_quad(10, 0, 16, 64, 100.05), d)
	_ok("nothing on a road, grass beside it", at.call(road, 13.0, 30.0) and at.call(road, 10.1, 5.0) and not at.call(road, 8.9, 30.0) and not at.call(road, 17.1, 30.0))
	var wall := _mask([Vector3(20, 99, -10), Vector3(20, 103, -10), Vector3(20, 103, -30)], d)
	_ok("nothing in a wall", range(12, 28).all(func(n: int) -> bool: return at.call(wall, 20.0, n)))
	_ok("grass under a bridge", not at.call(_mask(_quad(10, 0, 16, 64, 106.0), d), 13.0, 30.0))
	_ok("grass over a tunnel", not at.call(_mask(_quad(10, 0, 16, 64, 90.0), d), 13.0, 30.0))

	_ok("a house has walls, a kerb has none", GrassField.walls_of([Vector3(20, 99, -10), Vector3(20, 103, -10), Vector3(20, 103, -30)]).size() >= 3
			and GrassField.walls_of([Vector3(20, 99, -10), Vector3(20, 99.4, -10), Vector3(20, 99.4, -30)]).is_empty())

	# a long piece of road whose middle is in the next cell
	var long := _quad(-20, 30, 50, 36, 100.05)
	_ok("what reaches over a cell's edge is kept for the next cell", GrassField.over_edge(long).size() == 6 and GrassField.over_edge(_quad(10, 10, 20, 20, 100.05)).is_empty())
	var shifted := Transform3D(Basis.IDENTITY, Vector3(64, 0, 0)) * GrassField.over_edge(long)
	_ok("nothing on its end there", at.call(_mask(shifted, d), 50.0, 33.0) and not at.call(_mask(shifted, d), 40.0, 33.0))

	get_viewport().disable_3d = true
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(300.0)
	var f := g.world.grass
	_ok("the models are there", f.reach() > 0.0 and TreeLibrary.by_species.has("bramble"))
	for i in 600:
		await get_tree().process_frame
		if f._task < 0 and not f._more and not f._nodes.is_empty():
			break
	var eye := g.get_viewport().get_camera_3d().global_position
	while f._task >= 0:
		await get_tree().process_frame
	_ok("there is grass round the place", not f._nodes.is_empty())
	var on := 0
	var all := 0
	var worst := 0.0
	for c: Vector2i in f._cells:
		var t := GrassField._tile_of(c)
		var n: Node3D = g.world.loaded.get("plants_%d_%d_0" % [t.x, t.y])
		if n == null or not g.world.index.cells.has(c):
			continue
		var zone: String = g.world.index.cells[c]
		var ground: TerrainTileData = n.get_meta("terrain")
		var corner := Vector2(c - t * 6) * 64.0
		var t0 := Time.get_ticks_usec()
		var bits := PackedByteArray()
		bits.resize(GrassField.MASK * GrassField.MASK)
		var by := ColCell.read(FileAccess.get_file_as_bytes(g.world.index.path(zone, "col/c_%d_%d.bin" % [c.x, c.y])))
		for k: int in by:
			GrassField.cover(bits, by[k], ground, corner)
		worst = maxf(worst, (Time.get_ticks_usec() - t0) / 1000.0)
		var types: Array = g.world.index.zones[zone].ground_types
		for k: int in by:
			if types[k] != "ASPHALT":
				continue
			for i in range(0, by[k].size(), 3):
				var p: Vector3 = (by[k][i] + by[k][i + 1] + by[k][i + 2]) / 3.0
				if p.x < 0.0 or p.z > 0.0 or p.x >= 64.0 or p.z <= -64.0 or absf(p.y - ground.height_at(corner.x + p.x, corner.y - p.z)) > 0.6:
					continue
				all += 1
				on += int(bits[int(-p.z * 2.0) * GrassField.MASK + int(p.x * 2.0)] == 0)
	_ok("nothing grows on %d pieces of asphalt (%d do)" % [all, on], all > 0 and on == 0)
	print("a mask takes at most %.1f ms of a worker; %d nodes, camera at %s" % [worst, f._nodes.size(), eye])
	for c: int in [0, 1, 4]:
		Graphics.set_option("grass", c, false)
		for i in 400:
			await get_tree().process_frame
			if f._task < 0 and not f._more and not f._changed and i > 5:
				break
		_ok("choice %d can be set" % c, f._nodes.is_empty() == (c == 0))
	print("%d wrong" % bad)
	get_tree().quit(1 if bad else 0)
