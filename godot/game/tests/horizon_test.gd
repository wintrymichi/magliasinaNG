extends Node
## The line of the mountains (world/horizon.gd):  godot --headless --path godot/game res://tests/horizon_test.tscn [-- --at=41,14,92,272,-258]


func _ready() -> void:
	var bad := 0
	# the lake off Castagnola: the sun of mid September goes behind the mountains long before it sets
	var a := Game.option("at", "41,14,92,272,-258").split_floats(",")
	var at := Vector3(a[0] * 384.0 + a[2], a[3], a[1] * 384.0 - a[4])
	var t := Time.get_ticks_usec()
	var h := Horizon.new()
	h.line = Horizon.look(at)
	print("first look with reading %.0f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	t = Time.get_ticks_usec()
	h.line = Horizon.look(at)
	print("a look %.0f ms, ground %.0f m" % [(Time.get_ticks_usec() - t) / 1000.0, Horizon.height(at.x, at.z)])
	var down := 0.0
	for i in 200:
		var hour := 16.0 + i * 0.02
		var s := h.sees(Daylight.sun_at(hour, 258))
		if s < 0.5 and down == 0.0:
			down = hour
	print("the sun goes behind the mountain at %.2f" % down)
	bad += int(down < 17.0 or down > 19.4)
	bad += int(h.sees(Daylight.sun_at(13.4, 258)) < 1.0)
	bad += int(Horizon.height(at.x, at.z) > 400.0)
	var high := Array(h.line).map(func(v: float) -> int: return roundi(rad_to_deg(atan(v))))
	print("degrees clockwise from north: ", high.filter(func(_v: int) -> bool: return true))
	print("horizon_test: %s" % ("ok" if bad == 0 else "%d WRONG" % bad))
	get_tree().quit(bad)
