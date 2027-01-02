extends Node
## Pictures of the loading screen at some progress, with the map of a place: --packages=<f> --spawn=<part of a name> --out=<folder>
## The world is not loaded.


func _ready() -> void:
	TicinoMap.one().start([])
	var w := TicinoWorld.new()
	w.index.load_from([Game.option("packages")])
	var s: Dictionary = w.index.spawns[0]
	for x in w.index.spawns:
		if Game.option("spawn", "magliaso_paese") in x.name:
			s = x
	var l := LoadingScreen.new()
	add_child(l)
	l.begin("", null)
	await get_tree().create_timer(3.0).timeout
	await _shot("sheet_0")
	var t := Time.get_ticks_msec()
	l.begin(Game.option("title", GameMenu.pretty(s.name)), w, "Mappa di prova", s)
	l._world = null
	l._bar.value = 0.63
	while not l._map._ground.visible:
		await get_tree().process_frame
	print("map after %d ms" % (Time.get_ticks_msec() - t))
	await get_tree().create_timer(0.8).timeout
	await _shot("sheet_1")
	w.free()
	get_tree().quit()


func _shot(file: String) -> void:
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	print(file, ": draws in a frame ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
	get_viewport().get_texture().get_image().save_png(Game.option("out", "/tmp/shots") + "/%s.png" % file)
