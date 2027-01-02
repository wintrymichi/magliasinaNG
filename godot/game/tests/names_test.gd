extends Node
## What the game adds to a tile must not get the name of a thing the package already has there. The engine numbers nodes without a name ("@MultiMeshInstance3D@4711")
## and does not look whether the number is free; the packages were saved with such names, and a tile lost one of the two (build 46a, five in Lugano).
##   godot --headless --path godot/game res://tests/names_test.tscn -- --packages=<f> [--zone=ti_1_0] [--tiles=12]

func _ready() -> void:
	_run.call_deferred()


func _number(n: Node) -> int:
	return str(n.name).get_slice("@", 2).to_int() if str(n.name).begins_with("@MultiMeshInstance3D@") else -1


## The engine's counter, one further.
func _count() -> int:
	var n := Node.new()
	add_child(n)
	var at := str(n.name).get_slice("@", 2).to_int()
	n.free()
	return at


func _run() -> void:
	TreeLibrary.setup()
	var w := TicinoWorld.new()
	add_child(w)
	w.set_process(false)
	w.index.load_from([Game.option("packages")])
	var zone := Game.option("zone", "ti_1_0")
	var left := int(Game.option("tiles", "12"))
	var lost := 0
	var made := 0
	# only the radius where the game adds things on a worker: first the tiles with the lowest numbers, for the engine's counter only goes up
	var todo := []
	for t: Vector2i in w.index.tiles:
		if w.index.tiles[t] == zone and TicinoWorld.TREES_R in w.index.radii.get(t, []):
			var look: Node = load(w.index.path(zone, "tiles/%d_%d_r%d.scn" % [t.x, t.y, TicinoWorld.TREES_R])).instantiate()
			var taken := look.get_children().map(_number).filter(func(n: int) -> bool: return n > 0)
			look.free()
			taken.sort()
			if taken:
				todo.append([taken[0], t, taken])
	todo.sort()
	for e: Array in todo:
		var t: Vector2i = e[1]
		var at := _count()
		var later: Array = e[2].filter(func(n: int) -> bool: return n > at + 1)
		if left == 0 or later.is_empty():
			continue
		while at < later[0] - 1:
			at = _count()
		var j := {"kind": "objects", "at": t, "r": TicinoWorld.TREES_R, "zone": zone, "here": Vector3.ZERO, "woods": w.trees.woods_of(zone), "key": "x",
				"res": [load(w.index.path(zone, "tiles/%d_%d_r%d.scn" % [t.x, t.y, TicinoWorld.TREES_R])), load(w.index.path(zone, "terrain/%d_%d.res" % [t.x, t.y]))]}
		w._work(j)
		made += j.kids.size()
		for c: Node in j.kids:
			lost += int(c.get_parent() != null)
			c.free()
		j.node.free()
		left -= 1
	w._ready_list.clear()
	print("%s: %d of %d things kept their old parent" % ["ok" if lost == 0 and made > 0 else "FAIL", lost, made])
	get_tree().quit(int(lost > 0 or made == 0))
