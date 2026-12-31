extends Node
## The graphics settings: levels, single choices, "Personalizzata", the menu's rows; and a picture of the page.

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _row(from: Node, key: String) -> OptionButton:
	for b: OptionButton in from.find_children("*", "OptionButton", true, false):
		if b.item_count == Graphics.OPTIONS[key][1].size() and b.get_item_text(0) == Graphics.OPTIONS[key][1][0] \
				and b.get_item_text(b.item_count - 1) == Graphics.OPTIONS[key][1][-1]:
			return b
	return null


func _ready() -> void:
	for k: String in Graphics.PRESETS:
		_ok("%s has a value for every level" % k, Graphics.OPTIONS.has(k) and Graphics.PRESETS[k].size() == 4
				and Graphics.PRESETS[k].all(func(i: int) -> bool: return i < Graphics.OPTIONS[k][1].size())
				and Graphics.PRESETS[k][2] == Graphics.OPTIONS[k][2])
	get_viewport().disable_3d = true
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	Graphics.set_option("quality", Graphics.BASSA, false)
	_ok("Bassa sets the shadows", Graphics.get_option("shadows") == 0 and is_equal_approx(g.daylight.sun.directional_shadow_max_distance, 150.0))
	_ok("Bassa sets the distances", g.world.terrain_radius == 6 and is_equal_approx(InstanceChunk.detail, 0.6))
	g.menu.open(false)
	g.menu._show_page("picture")
	Graphics.set_option("shadows", 3, false)
	_ok("one choice makes it Personalizzata", Graphics.get_option("quality") == Graphics.CUSTOM and Graphics.get_option("clouds") == 0)
	_ok("the menu shows it", _row(g.menu, "quality").selected == Graphics.CUSTOM)
	Graphics.set_option("quality", Graphics.ALTA, false)
	_ok("a level sets all again", Graphics.get_option("shadows") == 2 and g.world.terrain_radius == 10
			and InstanceChunk.detail == 1.0)
	_ok("the menu shows that too", _row(g.menu, "quality").selected == Graphics.ALTA)
	for k: String in Graphics.OPTIONS:
		for i in Graphics.OPTIONS[k][1].size():
			Graphics.set_option(k, i, false)
			await get_tree().process_frame
	_ok("every choice of every row can be set", true)
	Graphics.set_option("quality", Graphics.ALTA, false)
	await g.world.load_now(300.0)
	_ok("the map is whole after it", g.world.loaded.size() > 20)
	if DisplayServer.get_name() != "headless":
		get_viewport().disable_3d = false
		for i in 3:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(Game.option("out", "/tmp/shots") + "/graphics.png")
	print("%d wrong" % bad)
	get_tree().quit(1 if bad else 0)
