extends Node
## The map's roads and addresses, without the map: what the search finds, which road is the nearest, how long it takes.
##   godot --headless --path godot/game res://tests/map_data_test.tscn

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _ready() -> void:
	var roads := MapRoads.new()
	var t := Time.get_ticks_msec()
	_ok("the roads are there", roads.load_file())
	print("     %d names, %d ms" % [roads.names.size(), Time.get_ticks_msec() - t])
	var places := MapPlaces.new()
	t = Time.get_ticks_msec()
	_ok("the addresses are there", places.load_file())
	print("     %d ms" % (Time.get_ticks_msec() - t))
	var home := Vector2(8700, 3830)                  # Magliaso
	# what one types -> the title and a part of the line under it
	for q: Array in [["via cantonale 53 magliaso", "Via Cantonale 53", "Magliaso"], ["piazza della riforma 1", "Piazza della Riforma 1", "Lugano"],
			["p.za della riforma lug", "Piazza della Riforma", "Lugano"], ["magliaso", "Magliaso", ""], ["passo del san gottardo", "Passo del San Gottardo", "Passo"], ["AIROLO", "Airolo", "Paese"],
			["via san gottardo 12a", "", ""], ["bellinzona", "Bellinzona", ""], ["6900 via nassa 5", "Via Nassa 5", "Lugano"], ["via nassa 999", "Via Nassa", "non c'è"],
			["monte brè", "", ""], ["lugano-agno", "Lugano-Agno", "Aeroporto"], ["qwxyz", null, ""]]:
		t = Time.get_ticks_usec()
		var f := places.search(q[0], home)
		var us := Time.get_ticks_usec() - t
		if q[1] == null:
			_ok("nothing for " + q[0], f.is_empty())
			continue
		_ok("%s -> %s (%.0f ms)" % [q[0], f.slice(0, 4).map(func(r: Dictionary) -> String: return "%s, %s" % [r.title, r.sub]), us / 1000.0],
				not f.is_empty() and (q[1] == "" or f[0].title.begins_with(q[1])) and (q[2] == "" or q[2] in f[0].sub) and us < 120000)
	# in front of the house: on its own street, not far
	var far := PackedFloat32Array()
	var own := 0
	var of := 0
	t = Time.get_ticks_usec()
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for k in 1500:
		var n := rng.randi_range(0, places._numbers.size() - 1)
		var i: int = (places._a.first as PackedInt32Array).bsearch(n, false) - 1
		var r := roads.nearest(places._address_at(n), 6000.0, NAN, Vector2.ZERO, places._streets[i])
		if r.is_empty():
			far.append(9999.0)
			continue
		far.append(r.dist)
		if r.name:
			of += 1
			own += int(MapRoads.bare(r.name) == MapRoads.bare(places._streets[i]))
	far.sort()
	print("     1500 addresses: %.2f ms each, half within %.0f m, 85 %% within %.0f m, 99 %% within %.0f m; %d of %d named roads are the address's own street" % [
			(Time.get_ticks_usec() - t) / 1.5e6, far[750], far[1275], far[1485], own, of])
	_ok("the way to the door is short", far[750] < 30.0 and far[1275] < 90.0)      # the others are huts on the alps
	_ok("it is the right street", own > of * 0.8)
	# the lane on the right, the way the car looked
	var r1 := roads.nearest(home, 500.0, NAN, Vector2(0, 1))
	var r2 := roads.nearest(home, 500.0, NAN, Vector2(0, -1))
	_ok("the car goes on the way it looked", r1.dir.y >= 0.0 and r2.dir.y <= 0.0)
	var back := MapRoads.place(r1, "x")
	_ok("place and back", MapRoads.from_tile(back.tile, back.p).distance_to(r1.at) < 0.02)
	_ok("its front looks along the road", Vector2(-sin(back.yaw), cos(back.yaw)).distance_to(r1.dir) < 0.01)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
