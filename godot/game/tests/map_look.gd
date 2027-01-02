extends Node
## Pictures of the map page and the minimap without the game: half a minute in the cloud.
##   xvfb-run godot --rendering-method gl_compatibility --resolution 1600x900 --path godot/game res://tests/map_look.tscn -- --out=<folder>
##       [--dirs=<folder with ticino.tmap>] "--list=<name>,<x>,<y>,<metres a pixel>[,<typed>[,go]];..."

const LIST := "ticino,7000,30000,110;regione,9000,9000,22;paesi,9500,5400,5;case,9557,5355,0.6;cerca,9557,5355,2.5,piazza vicari 1;scelta,9557,5355,2.5,piazza vicari 12,go"


func _ready() -> void:
	var out := Game.option("out", "/tmp")
	var data := TicinoMap.one()
	data.start(PackedStringArray([Game.option("dirs", "user://zones")]))
	while not data.places.ready() or not data.roads.ready():
		await get_tree().process_frame
	var back := CanvasLayer.new()
	add_child(back)
	var page := MapPage.new()
	back.add_child(page)
	# every place counts as installed
	page.index = ZoneIndex.new()
	for y in range(-40, 220):
		for x in range(-90, 100):
			page.index.tiles[Vector2i(x, y)] = ""
	page.you = Vector2(9485, 5250)
	page.you_turn = 0.6
	page.open()
	for l: String in Game.option("list", LIST).split(";"):
		var v := l.split(",")
		page._forget()
		page._search.text = ""
		page._look_for("")
		page.mid = Vector2(float(v[1]), float(v[2]))
		page.m = float(v[3])
		page._want_mid = page.mid
		page._want_m = page.m
		if v.size() > 4:
			page._search.text = v[4]
			page._look_for(v[4])
		if v.size() > 5 and page._finds:
			page._choose(page._finds[0])
		page._view.queue_redraw()
		page._over.queue_redraw()
		page.queue_redraw()
		for i in 300:
			await get_tree().process_frame
			if i > 4 and not data.tiles.busy() and page.mid == page._want_mid:
				break
		await _save(out.path_join(v[0] + ".png"))
	page.close()
	page.visible = false
	var ground := ColorRect.new()
	ground.color = Color("6f7f5c")
	ground.set_anchors_preset(Control.PRESET_FULL_RECT)
	back.add_child(ground)
	var mini := MiniMap.new(null)
	mini.layer = 50
	add_child(mini)
	for s: Array in [["mini_paese", Vector2(9485, 5250), 0.6, 1.9, "Via Cantonale"], ["mini_senza_via", Vector2(9485, 5250), 0.6, 1.9, "", "Agno"], ["mini_vuoto", Vector2(9485, 5250), 0.6, 1.9, ""],
			["mini_lugano", Vector2(13570, 6170), -1.2, 2.4, "Riva Giocondo Albertolli"]]:
		mini._mid = s[1]
		mini._turn = s[2]
		mini._m = s[3]
		mini._by_town = s.size() > 5
		mini._name = s[5] if mini._by_town else s[4]
		for i in 200:
			mini._map.tiles.tick()
			mini._sheet.queue_redraw()
			mini._marks.queue_redraw()
			mini._paper.queue_redraw()
			await get_tree().process_frame
			if i > 4 and not data.tiles.busy():
				break
		await _save(out.path_join(s[0] + ".png"))
	get_tree().quit()


func _save(file: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(file)
	print(file)
