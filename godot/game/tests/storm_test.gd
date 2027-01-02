extends Node
## A thunderstorm in the whole game, without a picture: lightning, thunder after its distance, roofs asked, a wet road, and all gone again
## when the sun is chosen. Needs Carabietta's zone.

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _ready() -> void:
	get_viewport().disable_3d = true
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	Graphics.set_option("weather", 6, false)
	Driving.set_option("wet_grip", 1)
	var w := g.weather
	g.menu.visible = false
	g.car.gas = 0.4
	var heard := false
	for i in 60 * 40:
		await get_tree().process_frame
		heard = heard or w._claps.any(func(p: AudioStreamPlayer3D) -> bool: return p.playing)
	_ok("flashes: %d in 40 s" % w.bolts, w.bolts >= 2 and w.bolts < 30)
	_ok("thunder is heard", heard)
	_ok("the rain is heard", w._loops.rain_hard.playing)
	_ok("the roofs are known: %d of %d" % [_known(w), w._order.size()], _known(w) > w._order.size() * 0.9)
	_ok("the road is slippery: %.2f" % Tyre.wet, Tyre.wet > 0.9)
	Driving.set_option("wet_grip", 0)
	await get_tree().process_frame
	await get_tree().process_frame
	_ok("the switch gives the grip back", Tyre.wet == 0.0)
	Driving.set_option("wet_grip", 1)
	# far away and back: no square of the old place may stay
	g.jump_to(g._find_spawn("magliaso_paese"), false)
	for i in 600:
		await get_tree().process_frame
	_ok("after a jump the roofs are known: %d" % _known(w), _known(w) > w._order.size() * 0.5)
	Graphics.set_option("weather", 0, false)
	for i in 120:
		await get_tree().process_frame
	_ok("sun: dry, silent, no drops", Tyre.wet == 0.0 and not w._loops.rain_hard.playing and w._drops.is_empty() and g.daylight.flash == 0.0)
	print("all passed" if bad == 0 else "%d FAILED" % bad)
	get_tree().quit(bad)


func _known(w: Weather) -> int:
	return w._heights.count(Weather.NOTHING) * -1 + w._heights.size()
