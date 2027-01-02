extends Node
## The detail distances change while the car stands (CardLimit): is every near tree in the lists at the level that the shader shows?
##   godot --headless --max-fps 60 --path godot/game res://tests/tree_step_test.tscn -- --packages=<f> --spawn=lugano_lungolago

var g: Game
var bad := 0


func _ready() -> void:
	_run.call_deferred()


## Near trees that the shader wants at a level whose list does not reach them, for lists made with the details `made`.
func _missing(made: Vector2, shown: float) -> Vector2i:
	var eye := get_viewport().get_camera_3d().global_position
	var s: Array = TreeLibrary.SPANS
	var out := Vector2i.ZERO
	for k: String in g.world.loaded:
		var n: Node3D = g.world.loaded[k]
		if not n.has_meta("trees"):
			continue
		for c: Array in n.get_meta("trees").values():
			var rows: PackedFloat32Array = c[0]
			for a in range(0, rows.size(), TreeLibrary.FLOATS):
				var d := (Vector3(rows[a + 3], rows[a + 7], rows[a + 11]) + n.position).distance_to(eye)
				for l in TreeLibrary.LEVELS:
					if d >= s[l] * shown and d < s[l + 1] * shown:
						out.y += 1
						if d < s[l] * made.x - TreeField.MARGIN or d > s[l + 1] * made.y + TreeField.MARGIN:
							out.x += 1
	return out


func _run() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	g.card_limit.set_process(false)
	var w := g.world
	for i in 120:
		await get_tree().process_frame
	while w._running > 0 or not w._queue.is_empty():      # a map that is still coming takes the change longer
		await get_tree().process_frame
	for i in 30:
		await get_tree().process_frame
	var was := InstanceChunk.detail
	for part: float in [0.8, 0.45, 1.0]:
		var before := InstanceChunk.detail_was
		w.shift_detail(was * part)
		var worst := 0
		var frames := 0
		while (w._shift_round > 0 or frames < 30) and frames < 3000:
			await get_tree().process_frame
			frames += 1
			if frames % 5 == 0:
				worst = maxi(worst, _missing(w.trees.made_for, InstanceChunk.detail_was).x)
		var n := _missing(w.trees.made_for, InstanceChunk.detail_was)
		var old := _missing(Vector2(before, before), InstanceChunk.detail_was)
		var ok := n.x == 0 and worst == 0 and w._shift_round == 0 and is_equal_approx(InstanceChunk.detail_was, was * part)
		bad += int(not ok)
		print("%s %.2f to %.2f: %d of %d near trees without a list, at worst %d on the way; with lists made before the step: %d; %d pictures" % ["ok  " if ok else "FAIL", before, was * part, n.x, n.y, worst, old.x, frames])
	print("all passed" if bad == 0 else "%d FAILED" % bad)
	get_tree().quit(bad)
