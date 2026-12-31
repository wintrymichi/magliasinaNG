extends SceneTree
## Lists every kind of thing (node, shader, vertex format) in the world round every fourth place of the installed zones, for DrawAhead.WORLD:
##   godot --headless --path godot/game --script res://tests/kinds.gd -- --packages=<folder> --quality=3 --traffic=1
var seen := {}
func scan(where: String) -> void:
	for n: GeometryInstance3D in root.find_children("*", "GeometryInstance3D", true, false):
		var m: Mesh = n.mesh if n is MeshInstance3D else n.multimesh.mesh if n is MultiMeshInstance3D and n.multimesh else null
		if m == null: continue
		for s in m.get_surface_count():
			var mat = n.material_override if n.material_override else (n.get_surface_override_material(s) if n is MeshInstance3D and n.get_surface_override_material(s) else m.surface_get_material(s))
			var sh: String = "none" if mat == null else mat.shader.resource_path.get_file() if mat is ShaderMaterial and mat.shader else mat.get_class()
			var key := "%s %s fmt %x sh %d" % ["Multi" if n is MultiMeshInstance3D else "Mesh", sh, m.surface_get_format(s) if m is ArrayMesh else 0, n.cast_shadow]
			if n is MultiMeshInstance3D: key += " col %d cust %d" % [int(n.multimesh.use_colors), int(n.multimesh.use_custom_data)]
			if not seen.has(key):
				seen[key] = 1
				print("COMBO ", key, "  <- ", where, " ", m.resource_path.get_file(), " ", n.get_parent().name)
func _initialize() -> void: go.call_deferred()
func go() -> void:
	var g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	root.add_child(g)
	await g.ready_to_drive
	for i in 400: await process_frame
	scan("start")
	var k := 0
	for s in g.world.index.spawns:
		k += 1
		if k % 4: continue
		await g.jump_to(s, true)
		for i in 300: await process_frame
		scan(str(s.get("name", "?")))
	print("COMBO done ", seen.size(), " places ", k)
	quit()
