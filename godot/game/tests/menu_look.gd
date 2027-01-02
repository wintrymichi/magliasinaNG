extends Node
## Pictures of every page of the menu without loading the map, in seconds: --out=<folder> [--behind=<picture>] [--pages=cars,picture]


func _ready() -> void:
	var back := TextureRect.new()
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	back.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	back.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var file := Game.option("behind")
	if file:
		back.texture = ImageTexture.create_from_image(Image.load_from_file(file))
	add_child(back)
	var m := GameMenu.new()
	add_child(m)
	var s: CarSpec = Garage.specs()[0]
	m.cars.show_car(s, s.paint)
	m.open(true)
	await _shot("menu_entries")
	var pages := Game.option("pages")
	for k: String in (pages.split(",") if pages else PackedStringArray(m._pages.keys())):
		if k == "races":
			continue                             # wants a game
		m._show_page(k)
		m._entries[k].grab_focus()
		await _shot("menu_" + k)
	get_tree().quit()


func _shot(name_: String) -> void:
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("out", "/tmp/shots") + "/%s.png" % name_)
