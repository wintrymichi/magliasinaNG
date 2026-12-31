extends Node
## Drives by itself and measures the ride; headless.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/drive_test.tscn -- --packages=... --spawn=... \
##       [--seconds=40] [--speed=14] [--pin=1]
## --pin=1 keeps the origin at tile 0, 0: the single precision error the floating origin is there to avoid.


func _ready() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var pin := Game.option("pin") != ""
	if pin:
		WorldOrigin.pinned = true
		var t := WorldOrigin.tile
		var d := -Vector3((0 - t.x) * 384.0, 0, -(0 - t.y) * 384.0)
		WorldOrigin.tile = Vector2i.ZERO
		WorldOrigin.shifted.emit(d)
	for i in 240:
		await get_tree().physics_frame
	var p0 := g.car.global_position
	var still := 0.0
	var vmax := 0.0
	for i in 240:
		await get_tree().physics_frame
		still = maxf(still, g.car.global_position.distance_to(p0))
		vmax = maxf(vmax, g.car.linear_velocity.length())
	print("%s origin, car at %s: at rest moves %.2f mm, speed up to %.2f mm/s" % ["pinned" if pin else "floating",
			g.car.global_position, still * 1000, vmax * 1000])
	var drv := SelfDriver.new()
	drv.top_speed = float(Game.option("speed", "14"))
	var acc := PackedFloat32Array()
	var length := PackedFloat32Array()
	var last := g.car.linear_velocity
	var lost := 0
	var told := -99
	var paved := 0
	var dist := 0.0
	var worst_tick := 0
	var steps := int(float(Game.option("seconds", "40")) * 120)
	var track := []
	var slip2 := 0.0
	var trace: FileAccess = FileAccess.open(Game.option("trace"), FileAccess.WRITE) if Game.option("trace") else null
	for i in steps:
		drv.drive(g.car, g.world)
		var t0 := Time.get_ticks_usec()
		var from := WorldOrigin.tile
		var p1 := g.car.global_position
		await get_tree().physics_frame
		if WorldOrigin.tile != from:
			# across a move of the origin the car must have gone just as far as its speed says
			var d := g.car.global_position - (p1 + WorldOrigin.to_scene(from)) - g.car.linear_velocity / 120.0
			print("origin moved from %s to %s at %.0f km/h: the car's step is off by %.2f mm" % [from, WorldOrigin.tile,
					g.car.speed * 3.6, d.length() * 1000])
		else:
			# how far the car moved against how far its speed says: the rounding of its position
			var e := g.car.global_position - p1 - g.car.linear_velocity / 120.0
			var e2 := g.car.global_position - p1 - last / 120.0
			slip2 += minf(Vector2(e.x, e.z).length_squared(), Vector2(e2.x, e2.z).length_squared())
		if trace and i > 600 and i < 2400:
			trace.store_line(",".join([i, g.car.speed] + g.car.wheels.map(func(w: Tyre) -> String: return "%.4f,%.0f,%s,%.3f" % [w.length, w.load, w.ground, w.point.y + g.car.global_position.y])))
		worst_tick = maxi(worst_tick, Time.get_ticks_usec() - t0)
		var v := g.car.linear_velocity
		dist += v.length() / 120.0
		if i > 600:
			acc.append((v.y - last.y) * 120.0)
			length.append(g.car.wheels[0].length)
		last = v
		if g.car.hit > 0.3 and i - told > 60:
			told = i
			print("%.1f s: hits %s at %d km/h, %.1f m/s" % [i / 120.0, g.car.hit_on.get_meta("stuff",
					g.world.ground_name(g.car.hit_on, g.car.global_position + g.car.hit_at)) if g.car.hit_on else "?", g.car.speed * 3.6, g.car.hit])
		if not g.car.wheels.any(func(w: Tyre) -> bool: return w.contact):
			lost += 1
		if g.car.wheels.all(func(w: Tyre) -> bool: return w.ground.begins_with("ASPHALT")):
			paved += 1
		if i % 240 == 0:
			track.append("%s %d km/h" % [WorldOrigin.tile_at(g.car.global_position), g.car.speed * 3.6])
	var sq := 0.0
	var worst := 0.0
	for a in acc:
		sq += a * a
		worst = maxf(worst, absf(a))
	# the shake from one step to the next, which only an error in the numbers can make on a smooth road
	var hf := 0.0
	for i in range(2, length.size()):
		hf += pow(length[i] - 2 * length[i - 1] + length[i - 2], 2)
	print("drove %.0f m, %d origin moves, in the air %d of %d steps, all four on asphalt %.0f %%" % [dist, WorldOrigin.shifts,
			lost, steps, 100.0 * paved / steps])
	print("vertical acceleration rms %.3f, worst %.1f m/s2; suspension noise %.4f mm; worst step %.1f ms" % [
			sqrt(sq / acc.size()), worst, sqrt(hf / length.size()) * 1000, worst_tick / 1000.0])
	print("position rounding rms %.4f mm a step" % (sqrt(slip2 / steps) * 1000))
	print("height %.1f, upright %.2f, worst add %.1f ms %s" % [g.car.global_position.y, g.car.global_basis.y.y,
			g.world.stats.worst_add_ms, g.world.stats.worst_kind])
	print(", ".join(track))
	get_tree().quit()
