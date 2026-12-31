extends Node
## Does the map come in time at 350 to 400 km/h? The car goes along the longest motorway of the open packages, by the clock and not with
## --fixed-fps, so that the disk and the workers have the time they have in the game. Under the car and a second ahead there must be road.
##   godot --headless --max-fps 60 --path godot/game res://tests/fast_test.tscn -- --packages=<f> --spawn=... [--car=1] [--kmh=400]
##       [--carry=1] [--metres=6000] [--least=26]
## --box=33,14,37,18: only lanes in these tiles, for a drive through central Lugano (with --least=8 --kmh=90 --slow=25).
## --least: m/s that a lane must allow to be on the way; less than a motorway's gives a longer way, for --carry=1.
## --carry=1 pulls the car along the lane; without it the car drives, as fast as the bends let it.

var g: Game
var net := TrafficNet.new()
var path := PackedVector3Array()         # metres from the corner of tile 0_0
var at := 0
var _box := Rect2i()                     # tiles that the way must stay in


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	net.load_file()
	if Game.option("box") != "":
		var b := Array(Game.option("box").split(",")).map(func(v: String) -> int: return int(v))
		_box = Rect2i(b[0], b[1], b[2] - b[0] + 1, b[3] - b[1] + 1)
	_find_path()
	var metres := minf(float(Game.option("metres", "6000")), _length() - 200.0)
	print("motorway of %.1f km from tile %s to %s" % [_length() / 1000.0, _tile(path[0]), _tile(path[-1])])
	var v := float(Game.option("kmh", "400")) / 3.6
	var carry := Game.option("carry") != ""
	g._to_car(CarSpec.all()[int(Game.option("car", "1"))])
	var t := _tile(path[0])
	var p := path[0] - Vector3(t.x * 384.0, 0, -t.y * 384.0)
	var d := path[4] - path[0]
	g.jump_to({"name": "fast", "tile": t, "p": p + Vector3(0, 0.3, 0), "yaw": atan2(-d.x, -d.z)}, true)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	var done := 0.0
	var top := 0.0
	var gone := 0                        # steps without road under the car, and a second ahead
	var gone_ahead := 0
	var steps := 0
	var off := 0.0
	var low := 0
	var t0 := Time.get_ticks_msec()
	g.car.linear_velocity = d.normalized() * minf(v, 55.0)
	var pos := path[0]
	var last := Time.get_ticks_usec()
	while done < metres and Time.get_ticks_msec() - t0 < 240000:
		await get_tree().physics_frame
		get_viewport().disable_3d = true
		steps += 1
		var dt := 1.0 / Engine.physics_ticks_per_second
		if carry:
			done += v * dt
			pos = _along(done)
			var next := _along(done + 5.0)
			var y := _road(pos, 3.0)
			gone += int(y == -INF)
			g.car.global_transform = Transform3D(Basis.looking_at((next - pos).normalized()), _scene(pos) + Vector3(0, 0.3, 0))
			g.car.linear_velocity = (next - pos).normalized() * v
			g.car.angular_velocity = Vector3.ZERO
		else:
			var here := g.car.global_position + Vector3(WorldOrigin.tile.x * 384.0, 0, -WorldOrigin.tile.y * 384.0)
			done = _nearest(here)
			off = maxf(off, Vector2(here.x - _along(done).x, here.z - _along(done).z).length())
			gone += int(_road(here, 3.0) == -INF)
			_steer(here, done, v)
			if here.y < _along(done).y - 6.0:
				low += 1
				if low > 5:
					print("fell under the road at %.0f m, tile %s" % [done, _tile(here)])
					break
		top = maxf(top, g.car.linear_velocity.length())
		if _road(_along(done + v), 4.0) == -INF:
			if gone_ahead % 60 == 0:
				print("   no road a second ahead at %.0f m, tile %s" % [done, _tile(_along(done + v))])
			gone_ahead += 1
	var s := (Time.get_ticks_msec() - t0) / 1000.0
	print("%.0f m in %.0f s, top %.0f km/h, at most %.1f m from the lane; no road under the car in %d steps, a second ahead in %d, of %d" % [
			done, s, top * 3.6, off, gone, gone_ahead, steps])
	print("passed" if gone == 0 and low == 0 and done >= metres - 1.0 else "FAILED")
	get_tree().quit()


func _tile(p: Vector3) -> Vector2i:
	return Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))


func _scene(p: Vector3) -> Vector3:
	return p - Vector3(WorldOrigin.tile.x * 384.0, 0, -WorldOrigin.tile.y * 384.0)


func _road(p: Vector3, up: float) -> float:
	var a := _scene(p)
	var q := PhysicsRayQueryParameters3D.create(a + Vector3(0, up, 0), a - Vector3(0, 4, 0), 1, [g.car.get_rid()])
	var h := g.get_world_3d().direct_space_state.intersect_ray(q)
	return h.position.y if h else -INF


var _s := PackedFloat32Array()

func _length() -> float:
	return _s[-1]


func _along(s: float) -> Vector3:
	var i := clampi(_s.bsearch(s) - 1, 0, path.size() - 2)
	return path[i].lerp(path[i + 1], clampf((s - _s[i]) / maxf(_s[i + 1] - _s[i], 0.001), 0.0, 1.0))


func _nearest(p: Vector3) -> float:
	var best := INF
	for i in range(maxi(at - 2, 0), mini(at + 60, path.size())):
		var d := Vector2(p.x - path[i].x, p.z - path[i].z).length_squared()
		if d < best:
			best = d
			at = i
	var j := mini(at + 1, path.size() - 1)
	var dir := (path[j] - path[maxi(at - 1, 0)]).normalized()
	return _s[at] + (p - path[at]).dot(dir)


func _steer(here: Vector3, s: float, v: float) -> void:
	var car := g.car
	var look := 8.0 + car.linear_velocity.length() * 0.45
	var l := (_along(s + look) - here) * car.global_basis
	car.steer = clampf(atan(2.0 * l.x / l.length_squared() * Car.WHEELBASE) / 0.35, -1, 1)
	var want := v
	for k in 12:                             # the bends of the next 400 m, with room to brake
		var x := s + k * 35.0
		var a := (_along(x + 25.0) - _along(x)).normalized()
		var b := (_along(x + 50.0) - _along(x + 25.0)).normalized()
		var bend := maxf(a.angle_to(b) / 25.0, 0.00001)
		want = minf(want, sqrt(7.0 / bend + 2.0 * 6.0 * k * 35.0))
	car.gas = clampf((want - car.speed) * 0.5, 0, 1)
	car.brake = clampf((car.speed - want - 1.0) * 0.2, 0, 1)


## The longest chain of motorway lanes whose tiles are all in the open packages.
func _find_path() -> void:
	var fast := func(l: int) -> bool: return net.speed(l, 0.0) > float(Game.option("least", "26")) and net.length(l) > 5.0 and _there(l)
	var best := 0.0
	var chain := []
	var seen := {}
	for l in net.count:
		if seen.has(l) or not fast.call(l):
			continue
		var c := [l]
		var long := net.length(l)
		var k := l
		var mine := {l: true}
		while true:
			var to := -1
			for i in range(net.first_next[k], net.first_next[k + 1]):
				var n := net.next[i]
				if not mine.has(n) and _there(n) and net.speed(n, 0.0) > float(Game.option("least", "26")) - 4.0 and (to < 0 or net.speed(n, 0.0) > net.speed(to, 0.0)):
					to = n
			if to < 0:
				break
			mine[to] = true
			seen[to] = true
			c.append(to)
			long += net.length(to)
			k = to
		if long > best:
			best = long
			chain = c
	for l: int in chain:
		for i in range(net.first_pt[l], net.first_pt[l + 1]):
			var p := Vector3(net.pt[i * 3], net.pt[i * 3 + 1], net.pt[i * 3 + 2]) * 0.01
			if path.is_empty() or path[-1].distance_to(p) > 0.5:
				_s.append(_s[-1] + path[-1].distance_to(p) if path else 0.0)
				path.append(p)


func _there(l: int) -> bool:
	for i: int in [net.first_pt[l], net.first_pt[l + 1] - 1]:
		var t := _tile(Vector3(net.pt[i * 3], 0, net.pt[i * 3 + 2]) * 0.01)
		if not g.world.index.radii.has(t) or _box and not _box.has_point(t):
			return false
	return true
