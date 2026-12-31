extends SceneTree
## Which script takes how long in a frame while the car is carried through the map: every _process and _physics_process is switched off
## and called from here with a clock. Headless, so nothing of the drawing is in it.
##   godot --headless --max-fps 100 --path godot/game --script res://tests/frame_cost.gd -- --packages=<f> --spawn=lugano_lungolago \
##       [--speed=25] [--metres=1200] [--yaw=<degrees>] [--traffic=2] [--lift=40]
## It goes `lift` metres above the ground, or it would break the houses on its way.
var here := {}                 # node -> [has _process, has _physics_process]
var sums := {}                 # name -> [sum, worst, frames over 2 ms, name of the worst moment]
var frames := []
var steps := []
var g: Node
var on := false
var parts := [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]      # of destruction: looking round, preparing, things, walls


func _initialize() -> void:
	go.call_deferred()


func _take(n: Node) -> void:
	if n.get_script() == null or here.has(n):
		return
	var p := n.is_processing()
	var f := n.is_physics_processing()
	if p or f:
		here[n] = [p, f]
		n.set_process(false)
		n.set_physics_process(false)


func _run(what: String, i: int, dt: float) -> float:
	var all := 0.0
	for n: Variant in here.keys():
		if not is_instance_valid(n):
			here.erase(n)
			continue
		if not here[n][i] or not n.is_inside_tree() or not n.can_process():
			continue
		var t := Time.get_ticks_usec()
		n.call("_process" if i == 0 else "_physics_process", dt)
		var ms := (Time.get_ticks_usec() - t) / 1000.0
		all += ms
		if on:
			var k := what + " " + (n.get_script() as Script).resource_path.get_file().get_basename()
			var s: Array = sums.get_or_add(k, [0.0, 0.0, 0, ""])
			s[0] += ms
			if ms > s[1]:
				s[1] = ms
				s[3] = str(g.world.took) if "world" in k else ""
			if ms > 2.0:
				s[2] += 1
			if k == "step destruction":
				var took: Array = n.took
				for q in took.size():
					parts[q][0] += took[q] / 1000.0
					parts[q][1] = maxf(parts[q][1], took[q] / 1000.0)
	return all


func _physics_process(dt: float) -> bool:
	if on:
		var t := Time.get_ticks_usec()
		_run("step", 1, dt)
		steps.append((Time.get_ticks_usec() - t) / 1000.0)
	return false


func go() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	root.disable_3d = true
	root.add_child(g)
	await g.ready_to_drive
	await g.world.load_now(700.0)
	for i in 200:
		await process_frame
	var option := func(k: String, or_else: String) -> String: return g.option(k) if g.option(k) != "" else or_else
	var speed := float(option.call("speed", "25"))
	var way := Vector3(0, 0, -1).rotated(Vector3.UP, deg_to_rad(float(option.call("yaw", str(rad_to_deg(g.car.global_rotation.y))))))
	var left := float(option.call("metres", "1200"))
	var high: float = g.car.global_position.y + float(option.call("lift", "40"))
	on = true
	var last := Time.get_ticks_usec()
	var physics := []
	while left > 0.0:
		await process_frame
		for n in root.find_children("*", "Node", true, false) if Engine.get_process_frames() % 30 == 0 or here.is_empty() else []:
			_take(n)
		var now := Time.get_ticks_usec()
		var dt := (now - last) / 1000000.0
		last = now
		g.car.global_position += way * speed * minf(dt, 0.1)
		g.car.global_position.y = high
		g.car.linear_velocity = way * speed
		left -= speed * minf(dt, 0.1)
		var ms := _run("frame", 0, dt)
		frames.append(ms)
		physics.append(Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0)
	on = false
	var tell := func(what: String, list: Array) -> void:
		list.sort()
		print("COST %-14s mean %.2f, median %.2f, 99 %% %.2f, longest %.2f ms, of %d" % [what, list.reduce(func(a: float, b: float) -> float: return a + b, 0.0) / list.size(),
				list[list.size() / 2], list[int(list.size() * 0.99)], list[-1], list.size()])
	var n := frames.size()
	tell.call("scripts", frames)
	tell.call("physics scripts", steps)
	tell.call("physics all", physics)
	var ks := sums.keys()
	ks.sort_custom(func(a: String, b: String) -> bool: return sums[a][0] > sums[b][0])
	for k: String in ks.slice(0, 22):
		print("COST %-30s mean %.3f  longest %.2f  over 2 ms %d  %s" % [k, sums[k][0] / n, sums[k][1], sums[k][2], sums[k][3]])
	print("COST destruction: ", parts.map(func(q: Array) -> String: return "%.3f/%.2f" % [q[0] / n, q[1]]), ", walls broken: ", g.destruction.stats.walls)
	quit()
