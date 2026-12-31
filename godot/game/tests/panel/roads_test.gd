extends SceneTree
## The brush beside a road, without the editor: godot --headless --path godot/game --script res://tests/panel/roads_test.gd --
## <package> <zone dir> <tile> <x> <z> <house.glb>. Prints what moved on and off the roads.


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	await process_frame
	var root: Node3D = MngTile.build(a[0], a[1], a[2])
	get_root().add_child(root)
	var g: MngGround = root.get_node("Terreno")
	var t0 := Time.get_ticks_msec()
	var road := g.roads()
	print("ROADS: ", road.count(1), " of ", road.size(), " samples, ", Time.get_ticks_msec() - t0, " ms")
	var at := Vector3(float(a[3]), 0, float(a[4]))
	at.y = g.height_at(at.x, -at.z)
	var done := {}
	g.set_heights(g.brush(at, 8.0, 0.5, MngGround.Mode.RAISE, g.now.duplicate(), done))
	var moved := 0
	var wrong := 0
	for k in g.now.size():
		if absf(g.now[k] - g.was[k]) > 0.02:
			moved += 1
			wrong += road[k]
	print("ROADS: moved ", moved, ", of them under a road ", wrong, ", told ", done.get("road", false))
	var h := at + Vector3(26, 0, -8)
	h.y = g.height_at(h.x + 6, -h.z - 4.5)
	print("ROADS: ", MngTile.house_stands(root, MngTile.add_house(root, a[5], h)))
	quit(1 if wrong or moved == 0 else 0)
