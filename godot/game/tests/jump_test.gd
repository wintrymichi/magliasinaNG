extends Node
## Jumps between the spawns many times, to catch a loading that never ends. Needs a renderer (xvfb-run is enough). --jet=1: in the fighter.


func _ready() -> void:
	get_window().size = Vector2i(160, 90)
	get_viewport().disable_3d = true          # what is loaded still goes to the GPU, but nothing is drawn
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	g.daylight.env.background_mode = Environment.BG_COLOR      # the software renderer needs seconds for the sky
	await g.ready_to_drive
	if Game.option("jet") != "":              # with the fighter: the places are in the air
		await g.use_car(CarSpec.jet(), Color.WHITE)
	var worst := 0
	var n := int(Game.option("jumps", "20"))
	for i in n:
		var t0 := Time.get_ticks_msec()
		var s: Dictionary = g.world.index.spawns[i % g.world.index.spawns.size()]
		# half of them while the last place is still loading
		if i % 2:
			await g.jump_to(s)
		else:
			g.jump_to(s)
			for f in i % 5 + 1:
				await get_tree().process_frame
		worst = maxi(worst, Time.get_ticks_msec() - t0)
		print("jump %d %s %d ms" % [i, s.name, Time.get_ticks_msec() - t0])
	print("all %d jumps done, the longest %d ms" % [n, worst])
	get_tree().quit()


var _t := 0


func _process(_dt: float) -> void:
	get_viewport().disable_3d = true          # the loading screen gives it back: seconds a frame in the software renderer
	if Time.get_ticks_msec() - _t > 4000:
		_t = Time.get_ticks_msec()
		var w: TicinoWorld = get_child(0).world
		print("   %d s: queue %d, reading %d, running %d, jobs %s, moving %s" % [_t / 1000, w._queue.size(), w._reading.size(),
				w._running, w._jobs.keys(), get_child(0)._moving])
