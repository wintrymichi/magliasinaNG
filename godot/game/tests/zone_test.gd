extends Node
## Opens the zones of a folder one start place at a time: what does not load, tiles without ground, holes under the start.
##   godot --headless --fixed-fps 60 --path godot/game res://tests/zone_test.tscn -- --packages=<f> [--zone=ti_3_2] [--places=3]

var bad := 0


func _ready() -> void:
	var w := TicinoWorld.new()
	add_child(w)
	w.index.load_from([Game.option("packages")])
	for z: String in w.index.zones:
		if z == "far" or Game.option("zone", z) != z:
			continue
		var places: Array = w.index.spawns.filter(func(s: Dictionary) -> bool: return w.index.tiles.get(s.tile, "") == z)
		var tiles: Array = w.index.tiles.keys().filter(func(t: Vector2i) -> bool: return w.index.tiles[t] == z)
		tiles.sort()
		if places.is_empty() and not tiles.is_empty():
			places = [{"name": "the middle tile", "tile": tiles[tiles.size() / 2], "p": Vector3(192, 0, -192)}]
		var step := maxi(1, places.size() / int(Game.option("places", "3")))
		for i in range(0, places.size(), step):
			await _look(w, z, places[i])
	print("zones all passed" if bad == 0 else "%d FAILED" % bad)
	get_tree().quit(1 if bad else 0)


func _look(w: TicinoWorld, zone: String, s: Dictionary) -> void:
	w.clear()
	WorldOrigin.reset(s.tile)
	w.focus = s.p
	var t0 := Time.get_ticks_msec()
	await w.load_now(700.0)
	for i in 3:
		await get_tree().physics_frame
	var q := PhysicsRayQueryParameters3D.create(s.p + Vector3(0, 3000, 0), s.p - Vector3(0, 3000, 0), 1)
	var hit := w.get_world_3d().direct_space_state.intersect_ray(q)
	var near := PhysicsRayQueryParameters3D.create(s.p + Vector3(0, 3, 0), s.p - Vector3(0, 30, 0), 1)
	var under := w.get_world_3d().direct_space_state.intersect_ray(near)
	var none := 0
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var t: Vector2i = s.tile + Vector2i(dx, dy)
			if w.index.tiles.has(t) and not w.loaded.has(w._real("ground", t)):
				none += 1
	var off := absf(under.position.y - s.p.y) if under else INF
	var ok: bool = not hit.is_empty() and none == 0 and (off < 1.5 or s.name == "the middle tile") and w.loaded.size() > 9
	bad += 0 if ok else 1
	print("%s %s %s: %d ms, %d nodes, %d near tiles without ground, ground %.2f m off the start" % ["ok  " if ok else "FAIL",
			zone, s.name, Time.get_ticks_msec() - t0, w.loaded.size(), none, off])
