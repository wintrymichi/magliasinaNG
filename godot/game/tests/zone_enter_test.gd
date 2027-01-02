extends Node
## The long pictures when a zone comes into view for the first time: the map alone, its point going east out of ti_0_0 towards ti_1_0.
##   godot --headless --max-fps 60 --path godot/game res://tests/zone_enter_test.tscn -- --packages=<f> [--tile=18,15] [--metres=2000] [--speed=50]
## Prints every step of the map over 12 ms, and when each zone's look is made. Fails when a zone never gets it, or when a step takes over --most=40 ms.


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var w := TicinoWorld.new()
	add_child(w)
	w.index.load_from([Game.option("packages")])
	var t := Game.option("tile", "18,15").split(",")
	WorldOrigin.reset(Vector2i(int(t[0]), int(t[1])))
	w.focus = Vector3(192, 300, -192)
	await w.load_now()
	var looks: Array = w._shaders.keys()
	print("start: ", looks)
	var speed := float(Game.option("speed", "50"))
	var far := float(Game.option("metres", "2000"))
	var limit := float(Game.option("most", "40"))
	w.velocity = Vector3(speed, 0, 0)
	var gone := 0.0
	var counts := [0, 0, 0]
	var worst := 0.0
	while gone < far:
		await get_tree().process_frame
		var s := speed / 60.0
		gone += s
		w.focus += Vector3(s, 0, 0)
		var ms := 0.0
		for us: int in w.took:
			ms += us / 1000.0
		worst = maxf(worst, ms)
		for i in 3:
			counts[i] += 1 if ms > [12.0, 25.0, 60.0][i] else 0
		if ms > 12.0:
			print("%5.0f m  %.0f ms  %s" % [gone, ms, w.took])
		for z: String in w._shaders:
			if not z in looks:
				looks.append(z)
				print("%5.0f m  look of %s" % [gone, z])
	var wanted := {}
	for j: Dictionary in w._jobs.values():
		wanted[j.zone] = true
	var ok := worst <= limit and looks.size() > 1
	print("%s: %d steps over 12 ms, %d over 25, %d over 60; longest %.0f ms; zones %s, still on their way %s" % ["ok" if ok else "FAIL", counts[0], counts[1], counts[2], worst, looks, wanted.keys()])
	get_tree().quit(0 if ok else 1)
