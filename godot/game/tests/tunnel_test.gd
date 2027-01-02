extends Node
## Tunnels under a mountain: their road lies far below the lowest ground of its tile, and nobody has "fallen under the ground" there. Goes to
## --most=6 such places of the packages and drives --seconds=3 along the road, then checks that a real fall is still noticed.
##   godot --headless --fixed-fps 60 --path godot/game res://tests/tunnel_test.tscn -- --packages=<f> --spawn=<s> --car=2   (or --bike=Gekko)

var fails := 0


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var places := _places(g, int(Game.option("most", "6")))
	print("%d places" % places.size())
	for to: Dictionary in places:
		await g.jump_to(to)
		for i in 60:
			await get_tree().physics_frame
		var from := g.car.global_position
		var deep := g.world.lowest_at(from) - from.y
		var t0 := WorldOrigin.to_scene(Vector2i.ZERO)
		g.hud.message("-")
		for i in int(Game.option("seconds", "3")) * 60:
			g.car.linear_velocity = -g.car.global_basis.z * 15.0
			await get_tree().physics_frame
		var way := (g.car.global_position - WorldOrigin.to_scene(Vector2i.ZERO)).distance_to(from - t0)
		var still := g.world.lowest_at(g.car.global_position) - g.car.global_position.y
		print("tile %s %.0f m under the lowest ground, drove %.0f m, then %.0f m under it" % [to.tile, deep, way, still])
		_ok("drives there", way > 20.0 and way < 80.0)
		_ok("is not fallen", not g.world.fell_out(g.car.global_position, 40.0, [g.car.get_rid()]))
		# what fell through the tunnel's floor
		_ok("a real fall is noticed", g.world.fell_out(from - Vector3(0, 60, 0) if deep < 1e3 else from, 40.0, [g.car.get_rid()]))
	print("ok" if fails == 0 and places else "FAILED %d" % fails)
	get_tree().quit(1 if fails or places.is_empty() else 0)


func _places(g: Game, most: int) -> Array:
	var roads: MapRoads = TicinoMap.one().roads
	var kind: PackedByteArray = roads._a.kind
	var ax: PackedInt32Array = roads._a.ax
	var ay: PackedInt32Array = roads._a.ay
	var az: PackedInt32Array = roads._a.az
	var out := []
	var seen := {}
	for i in kind.size():
		if not kind[i] & MapRoads.TUNNEL:
			continue
		var at := Vector2(ax[i] * 0.01, -az[i] * 0.01)
		var t := Vector2i((at / WorldOrigin.TILE_M).floor())
		if seen.has(t) or not g.world.index.tiles.has(t):
			continue
		seen[t] = true
		var f := "res://zones/%s/terrain/%d_%d.res" % [g.world.index.tiles[t], t.x, t.y]
		var d := load(f) as TerrainTileData if ResourceLoader.exists(f) else null
		if d and ay[i] * 0.01 < d.low - 60.0:
			out.append(MapRoads.place(roads.nearest(at, 100.0, ay[i] * 0.01), "galleria"))
			if out.size() == most:
				break
	return out


func _ok(what: String, yes: bool) -> void:
	if not yes:
		fails += 1
		printerr("FAIL ", what)
