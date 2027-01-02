extends Node
## The pages "Auto" and "Cambio e aiuti" of the menu, with pictures when there is a display. While the game has no
## /root/Driving of its own, a stand-in of the same shape takes its place.

class StandIn extends Node:
	signal changed(key: String)
	const OPTIONS := {"mode": ["Guida", ["Normale", "Drift"], 0, "Drift lascia partire la coda."],
			"gearbox": ["Cambio", ["Automatico", "Sequenziale", "Leva ad H"], 0, "Chi sceglie la marcia."],
			"abs": ["ABS", ["No", "Sì"], 1, "Le ruote non si bloccano in frenata."]}
	var values := {}
	func get_option(k: String) -> int:
		return values.get(k, OPTIONS[k][2])
	func set_option(k: String, i: int) -> void:
		values[k] = i
		changed.emit(k)

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _shot(file: String) -> void:
	for i in 4:
		await get_tree().process_frame
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(Game.option("out", "/tmp/shots") + "/%s.png" % file)


func _ready() -> void:
	await get_tree().process_frame           # the root takes no new nodes during _ready
	if not has_node("/root/Driving"):
		var stand := StandIn.new()
		stand.name = "Driving"
		get_tree().root.add_child(stand)
	var driving := get_node("/root/Driving")
	var before: int = driving.get_option("gearbox")
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	g.menu.open(true)
	g.menu._show_page("cars")
	var page := g.menu.cars
	_ok("a card for each vehicle, the one in use marked", page._cards.size() == Garage.specs().filter(func(s: CarSpec) -> bool: return s.kind != "foot").size()
			and page._cards[g.car.spec.name].button_pressed)
	await _shot("cars_0")
	for s in CarSpec.all():
		page._cards[s.name].pressed.emit()
		_ok("%s: in use, %s, %d CV" % [s.name, CarsPage.drive(s), CarsPage.power(s)],
				g.car.spec.name == s.name and page._cards[s.name].button_pressed)
	(page._colours.get_child(3) as Button).pressed.emit()
	_ok("the colour changes and has a name", page.paint.is_equal_approx(page._colours.get_child(3).get_meta("paint"))
			and page._paint_name.text != "" and page._paint_name.text != "Di serie")
	var turn := g._turn
	var drag := InputEventMouseMotion.new()
	drag.button_mask = MOUSE_BUTTON_MASK_LEFT
	drag.relative = Vector2(-100, 0)
	g.menu._drag(drag)
	await get_tree().process_frame
	await get_tree().process_frame
	_ok("dragging turns the view", g._turn - turn > 0.7)
	await _shot("cars_1")
	g.daylight.hour = 23.0
	await _shot("cars_night")
	_ok("a lamp on the car at night", g._lamp.visible and g._lamp.light_energy > 0.0)
	g.daylight.hour = 16.5
	var had := Settings.last_car()
	Settings.remember_car("Sportiva", Color(0.1, 0.2, 0.3))
	g._last_car()
	_ok("the car of the last time comes back", g.car.spec.name == "Sportiva" and page.paint.is_equal_approx(Color(0.1, 0.2, 0.3)))
	Settings.remember_car(had[0] if had else "", had[1] if had else Color.WHITE)
	g.menu._show_page("driving")
	_ok("a row for each help", g.menu.find_children("*", "OptionButton", true, false).size() >= driving.OPTIONS.size())
	await _shot("driving")
	driving.set_option("gearbox", 1)
	_ok("a choice is taken", driving.get_option("gearbox") == 1)
	driving.set_option("gearbox", before)
	g.menu._show_page("controls")
	await _shot("controls")
	_ok("a row for each action", g.menu._rows.size() == Controls.ACTIONS.size() and g.menu._rows.keys()[-1].begins_with("gear_"))
	g.menu.close()
	await get_tree().process_frame
	await get_tree().process_frame
	_ok("driving puts the view back", g.camera.v_offset == 0.0 and g.camera.h_offset == 0.0)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
