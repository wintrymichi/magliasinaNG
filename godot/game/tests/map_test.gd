extends Node
## The map in the game: opens with its key, finds an address, goes there; R puts the car on the nearest road; the minimap. With a window and
## --out=<folder> it takes pictures.
##   godot --headless --max-fps 60 --path godot/game res://tests/map_test.tscn -- --packages=<f> --spawn=magliaso_paese

var g: Game
var bad := 0
var _n := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _key(k: Key, letter := 0) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = k
		e.keycode = k
		e.unicode = letter if down else 0
		e.pressed = down
		Input.parse_input_event(e)
		for i in 2:
			await get_tree().process_frame


func _type(t: String) -> void:
	for c in t:
		await _key(OS.find_keycode_from_string(c.to_upper()), c.unicode_at(0))


func _click(at: Vector2) -> void:
	for down: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE_BUTTON_LEFT
		e.pressed = down
		e.position = at
		e.global_position = at
		get_viewport().push_input(e, true)
		for i in 2:
			await get_tree().process_frame


func _shot(name: String) -> void:
	_n += 1
	if Game.option("out") == "" or DisplayServer.get_name() == "headless":
		return
	for i in 400:                                # until every square is there
		await get_tree().process_frame
		if i > 8 and not g.menu.map._map.tiles.busy() and g.menu.map.mid == g.menu.map._want_mid:
			break
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("out").path_join("%02d_%s.png" % [_n, name]))


func _where() -> Vector2:
	return MapRoads.from_scene(g.car.global_position)


## An address some way from the car whose road is in the packages that are open, as somebody would type it.
func _an_address() -> String:
	var p := TicinoMap.one().places
	var roads := TicinoMap.one().roads
	for i in p._streets.size():
		var n: int = p._a.first[i]
		var at := p._address_at(n)
		if p._numbers[n].is_valid_int() and at.distance_to(_where()) > 60.0 and at.distance_to(_where()) < 900.0:
			var r := roads.nearest(at, 60.0, NAN, Vector2.ZERO, p._streets[i])
			var text := MapRoads.bare("%s %s %s" % [p._streets[i], p._numbers[n], p._towns[p._a.town[i]]])
			if r and g.menu.map._can_drive(r.at) and p.search(text, _where())[0].get("line", -1) == i:
				return text
	return "magliaso"


func _ready() -> void:
	Controls.restore_defaults()
	g = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	var map := g.menu.map
	while not TicinoMap.one().places.ready() or not TicinoMap.one().roads.ready():
		await get_tree().process_frame
	for i in 90:
		await get_tree().process_frame
	_ok("the minimap is there while driving", g.minimap.visible)
	var mini := g.minimap
	for i in 1500:
		await get_tree().process_frame
		if not mini.ground.busy():
			break
	var here := Vector2i((mini._mid / 384.0).floor())
	_ok("the minimap has painted the ground here: %d tiles" % mini.ground.near.size(), mini.ground.near.has(here) and mini.ground.near[here][0] != null)
	_ok("and the large picture under it", mini.ground.far.size() > 0)
	var t0 := Time.get_ticks_usec()
	for i in 200:
		mini.look(0.0 if i % 2 else 0.5)
	var us := (Time.get_ticks_usec() - t0) / 200.0
	_ok("moving it costs little: %.0f us a frame" % us, us < 1000.0)
	print("     road \"%s\", limit %d, %.0f m" % [mini._name, mini._limit, mini._high])
	await _shot("minimappa")
	await _key(KEY_M, 109)
	_ok("M opens the map, the drive waits", map.visible and g.menu.visible and g.car.freeze and not g.minimap.visible)
	_ok("the map begins where the car is", map.mid.distance_to(_where()) < 5.0 and map._search.text == "")
	await _shot("aperta")
	var want := Game.option("address", _an_address())
	await _type(want)
	_ok("what is typed is looked for: %s" % map._search.text, map._finds.size() > 0 and map._search.text.length() == want.length())
	await _shot("ricerca")
	var f: Dictionary = map._finds[0] if map._finds else {}
	await _key(KEY_ENTER)
	_ok("Enter chooses the first: %s" % str(f.get("title")), map.picked.has("place") and map._post.visible and map._post.has_focus())
	if not map.picked.has("place"):
		get_tree().quit(1)
		return
	await _shot("scelta")
	var road: Vector2 = map.picked.at
	await _key(KEY_ENTER)
	_ok("Enter again goes there", not map.visible and not g.menu.visible)
	await g.ready_to_drive
	for i in 60:
		await get_tree().process_frame
	_ok("the car stands %.1f m from the place, %.0f m from the house, %s" % [_where().distance_to(road), _where().distance_to(f.at), g.car.wheels[0].ground],
			_where().distance_to(road) < 3.0)
	_ok("its wheels are on a street", g.car.wheels.all(func(w: Tyre) -> bool: return w.contact and w.ground in ["ASPHALT", "ASPHALT_OLD", "COBBLESTONE", "CONCRETE"]))
	_ok("the 3D picture is on again", not get_viewport().disable_3d)
	await _shot("arrivo")
	# off the road and turned over: R
	var asphalt := 0
	var tried := 0
	for d: Vector3 in [Vector3(45, 1.5, 0), Vector3(-60, 1.5, 30), Vector3(20, 2, 80), Vector3(0, 2, -130)]:
		var p := g.car.global_position + d
		var h := g.world.height_at(p)
		if is_nan(h):
			continue
		tried += 1
		p.y = h + 1.2
		g.car.place(p, 1.0, Vector3.DOWN if tried == 2 else Vector3.UP)
		g._now = g.car.global_transform
		var best := TicinoMap.one().roads.nearest(MapRoads.from_scene(p), 4000.0, p.y)
		await _key(KEY_R)
		while g.is_moving():
			await get_tree().process_frame
		for i in 40:
			await get_tree().process_frame
		var off := _where().distance_to(best.at)
		print("     R from %.0f m away: %.1f m from the nearest lane, up %.2f, on %s" % [best.dist, off, g.car.global_basis.y.y, g.car.wheels[0].ground])
		asphalt += int(off < 8.0 and g.car.global_basis.y.y > 0.9)
	_ok("R: on the nearest road, on its wheels", tried > 1 and asphalt == tried)
	# a click on the map
	await _key(KEY_M, 109)
	map.fly_to(_where(), 2.5)
	for i in 60:
		await get_tree().process_frame
	await _click(map._view.global_position + map._view.size * Vector2(0.62, 0.4))
	_ok("a click finds a road: %s" % str(map.picked.get("title")), map.picked.has("place"))
	await _shot("clic")
	await _key(KEY_ESCAPE)
	_ok("Esc puts the sign away", map.visible and map.picked.is_empty())
	for z: Array in [["canton", 110.0], ["region", 25.0], ["paese", 5.0], ["case", 0.5]]:
		map.fly_to(Vector2(7000, 30000) if z[1] > 50.0 else _where(), z[1])
		for i in 60:
			await get_tree().process_frame
		await _shot(z[0])
	await _key(KEY_ESCAPE)
	_ok("Esc again: back to the drive", not map.visible and not g.menu.visible)
	await _key(KEY_ESCAPE)
	await _shot("menu")
	g.menu.map_asked.emit()
	await get_tree().process_frame
	await _key(KEY_ESCAPE)
	_ok("out of the menu: back to the menu", not map.visible and g.menu.visible and g.menu._root.visible)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
