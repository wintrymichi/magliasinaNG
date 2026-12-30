extends Node
## Rays down on every tile with holes of a package: the collision has a hole exactly where the map has one, and the
## map's height everywhere else.
##   godot --headless --path godot/game res://tests/holes_test.tscn -- --packages=<f>


func _ready() -> void:
	var index := ZoneIndex.new()
	index.load_from([Game.option("packages")])
	var tiles := 0
	var bad := 0
	var rays := 0
	var slow := 0.0
	for t: Vector2i in index.tiles:
		var d: TerrainTileData = load(index.path(index.tiles[t], "terrain/%d_%d.res" % [t.x, t.y]))
		if not d.has_holes or tiles >= int(Game.option("tiles", "6")):
			continue
		tiles += 1
		var body := StaticBody3D.new()
		TerrainMesh.add_colliders(body, d)
		var t0 := Time.get_ticks_usec()
		add_child(body)
		slow = maxf(slow, (Time.get_ticks_usec() - t0) / 1000.0)
		await get_tree().physics_frame
		await get_tree().physics_frame
		var space := get_viewport().world_3d.direct_space_state
		for j in 256:
			for i in 256:
				var near := false
				for y in range(-2, 3):
					for x in range(-2, 3):
						near = near or d.layer_at((i + x + 0.5) * 1.5, (j + y + 0.5) * 1.5) == 255
				if not near and (i + j) % 16:
					continue
				var x := (i + 0.3) * 1.5
				var n := (j + 0.3) * 1.5
				var y := d.height_at(x, n)
				var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x, y + 60, -n), Vector3(x, y - 60, -n)))
				rays += 1
				var hole := d.layer_at(x, n) == 255
				if hole != hit.is_empty() or not hole and absf(hit.position.y - y) > 1.0:
					bad += 1
					print("tile %s square %d %d: map %s, ray %s" % [t, i, j, "hole" if hole else "%.2f" % y,
							"nothing" if hit.is_empty() else "%.2f" % hit.position.y])
		body.free()
	print("%d tiles with holes, %d rays, %d wrong, slowest to add %.1f ms" % [tiles, rays, bad, slow])
	print("all passed" if tiles > 0 and bad == 0 else "FAILED")
	get_tree().quit()
