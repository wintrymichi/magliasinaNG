extends Node
## Pictures of a race: the page in the menu, the lights, the road at some places, the result. The car drives by itself.
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/race_look.tscn -- --packages=<f> --race=101 --times=<folder with a run> \
##       --out=/tmp/shots --at=880,2900 --size=1280x720 [--menu=1] [--hour=18] [--speed=22] [--finish=1]

var g: Game


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_run.call_deferred()


func _shot(name: String, draw_3d := true) -> void:
	# the world stands still while the software renderer draws, which takes seconds a frame
	get_tree().paused = true
	g.daylight.env.background_mode = Environment.BG_SKY
	get_viewport().disable_3d = not draw_3d
	for f in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out", "/tmp/shots"), name])
	printerr("picture ", name)
	get_viewport().disable_3d = true
	get_tree().paused = false


func _run() -> void:
	var wh := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	DirAccess.make_dir_recursive_absolute(Game.option("out", "/tmp/shots"))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	g.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(g)
	await g.ready_to_drive
	g.daylight.env.background_mode = Environment.BG_COLOR
	g.daylight.hour = float(Game.option("hour", "15"))
	get_viewport().disable_3d = true
	await g.world.load_now(1500.0)
	var t := g.trial
	if Game.option("menu") != "":
		t.stop()
		g.menu.open()
		g.menu._show_page("races")
		for f in 5:
			await get_tree().process_frame
		await _shot("menu", Game.option("menu") == "3d")
		# as a player starts it
		g.menu.races._buttons[t.race.id].pressed.emit()
		g.menu.races._go.pressed.emit()
		printerr("started from the menu: ", t.race.name, ", menu closed: ", not g.menu.visible)
	else:
		t.restart()                               # the lights ran while the map was loading
	await g.ready_to_drive
	get_viewport().disable_3d = true
	while t.state != TimeTrial.LIGHTS:
		await get_tree().physics_frame
	while t._lights > 1.5:
		await get_tree().physics_frame
	await _shot("lights")
	while t.state != TimeTrial.RUN:
		await get_tree().physics_frame
	var way := RaceDriver.new(t.line, float(Game.option("speed", "22")), float(Game.option("grip", "5")))
	var at := Array(Game.option("at", "880").split_floats(","))
	while t.state == TimeTrial.RUN and (at or Game.option("finish") != ""):
		way.drive(g.car)
		await get_tree().physics_frame
		if at and t.driven >= at[0]:
			await g.world.load_now(1500.0)
			await _shot("at_%05d" % at.pop_front())
	if t.state == TimeTrial.DONE:
		for i in 200:
			await get_tree().physics_frame
		await _shot("result")
	get_tree().quit()
