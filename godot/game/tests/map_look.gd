extends Node
## Pictures of the map page and the minimap without the game: half a minute in the cloud.
##   xvfb-run godot --rendering-method gl_compatibility --resolution 1600x900 --path godot/game res://tests/map_look.tscn -- --out=<folder>
##       [--dirs=<folder with ticino.tmap>] "--list=<name>,<x>,<y>,<metres a pixel>[,<typed>[,go]];..."

const LIST := "ticino,7000,30000,110;regione,9000,9000,22;paesi,9500,5400,5;case,9557,5355,0.6;cerca,9557,5355,2.5,piazza vicari 1;scelta,9557,5355,2.5,piazza vicari 12,go"

const LAYERS := ["Grass", "GardenGrass", "ForestFloor", "ForestFloor2", "Asphalt", "Concrete", "Gravel", "Rock", "Mud", "Moss", "Bank", "GrassVerge",
	"GardenGrassVerge", "ForestFloorVerge", "ForestFloor2Verge", "ForestFloorLight", "ForestFloor2Light", "ForestRock", "BankWood", "ForestLitter",
	"ForestLitter2", "BankFall0", "BankFall1", "BankFall2", "BankFall3", "BankFall4", "BankFall5", "BankFall6", "BankFall7"]
## name, map metres, where the car looks, metres a pixel, night, altitude
const MINIS := [["mini_lugano", Vector2(13451.8, 5720.3), 0.46, 1.9, 0.0, 273.0], ["mini_lugano_notte", Vector2(13451.8, 5720.3), 0.46, 1.9, 1.0, 273.0],
	["mini_veloce", Vector2(13811.5, 6465.5), 0.99, 4.2, 0.0, 273.0], ["mini_jet", Vector2(13570, 6170), -1.2, 14.0, 0.0, 900.0],
	["mini_passo", Vector2(29677.5, 60180), -0.88, 2.2, 0.0, 2064.0]]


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
	for l: String in Game.option("list", LIST).split(";", false):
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
	# the terrain of a pack taken out into a folder: <column>_<row>.res
	var dir := Game.option("terrain")
	var kinds := MapGround.kinds_of(LAYERS.map(func(n: String) -> Dictionary: return {"name": n}))
	mini.ground.file_of = func(t: Vector2i) -> Array:
		var f := dir.path_join("%d_%d.res" % [t.x, t.y])
		return [f, kinds] if dir and FileAccess.file_exists(f) else []
	mini._net = TrafficNet.new()
	mini._net.load_file()
	for s: Array in MINIS:
		mini._mid = s[1]
		mini._turn = s[2]
		mini._m = s[3]
		mini._high = s[5]
		mini._look(s[1], s[5], Vector2.from_angle(PI / 2.0 - s[2]), false)
		mini._by_town = mini._found.get("name", "") == ""
		mini._name = mini._town if mini._by_town else mini._found.name
		mini._limit = mini._found.limit
		var t0 := Time.get_ticks_msec()
		var n := 0
		var most := 0
		while n < 3:                          # a tile at a time; none left: a frame or two without a new one
			var t1 := Time.get_ticks_usec()
			mini.look(s[4])
			most = maxi(most, Time.get_ticks_usec() - t1)
			n = 0 if mini.ground.busy() else n + 1
			await get_tree().process_frame
		print("%s: %d ms, %d near and %d far tiles, %s, %d km/h, the longest frame %.1f ms" % [s[0], Time.get_ticks_msec() - t0, mini.ground.near.size(), mini.ground.far.size(),
				mini._name, mini._limit, most / 1000.0])
		await _save(out.path_join(s[0] + ".png"), true)
	get_tree().quit()


func _save(file: String, corner := false) -> void:
	await RenderingServer.frame_post_draw
	var im := get_viewport().get_texture().get_image()
	if corner:
		im = im.get_region(Rect2i(0, im.get_height() * 7 / 10, im.get_width() * 9 / 40, im.get_height() * 3 / 10))
	im.save_png(file)
	print(file)
