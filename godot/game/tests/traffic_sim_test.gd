extends SceneTree
## The traffic without the map and without a picture: the queue before a customs post, what a step costs, cars in each other.
##   godot --headless --path godot/game --script res://tests/traffic_sim_test.gd -- --at=x,y --hour=17.5 --amount=3 --seconds=120 --out=<json>
## --block=1: the player's car stands in a lane near by; the others must get past it.
## x, y: BeamNG's metres (Ponte Tresa -650,-2600; Agno 2300,700; Lugano 5000,2500).

func _option(name: String, or_else: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % name):
			return a.get_slice("=", 1)
	return or_else


func _initialize() -> void:
	var net := TrafficNet.new()
	var t := Time.get_ticks_msec()
	if not net.load_file():
		printerr("FAILED: no road file")
		quit(1)
		return
	print("read in %d ms: %d links, %d points" % [Time.get_ticks_msec() - t, net.count, net.pt.size() / 3])
	var sim := TrafficSim.new(net)
	var at := _option("at", "-650,-2600").split_floats(",")
	sim.here = Vector3(at[0] + 7230.0, 280.0, -(at[1] + 4731.0))
	sim.base = Vector2i(floori(sim.here.x / 384.0), floori(-sim.here.z / 384.0))
	sim.hour = float(_option("hour", "17.5"))
	sim.amount = int(_option("amount", "3"))
	var seconds := float(_option("seconds", "90"))
	var log := []
	var worst := 0.0
	var sum := 0.0
	var jumps := 0
	var past := {}
	var hit := {}
	var steps := int(seconds / TrafficSim.DT)
	for i in steps:
		var a := Time.get_ticks_usec()
		sim.step()
		var ms := (Time.get_ticks_usec() - a) / 1000.0
		if i == 0 and _option("block", "") != "":
			_block(sim)
		if sim.body_places:
			for c in sim.cars:
				if c.aside > 2.5:
					past[c.id] = true
				if c.p1.distance_to(sim.body_places[0][0] - Vector3(sim.base.x * 384.0, 0, -sim.base.y * 384.0)) < 1.5:
					hit[c.id] = true
		if i > 0:
			sum += ms
			worst = maxf(worst, ms)
		else:
			print("first step %.0f ms, %d links, %d cars" % [ms, sim.active.size(), sim.cars.size()])
		for c in sim.cars:
			if c.p0.distance_to(c.p1) > maxf(c.v, 1.0) * 0.16 + 0.35:
				jumps += 1
		if i % int(10.0 / TrafficSim.DT) == 0:
			_say(sim, i * TrafficSim.DT)
		if i % 100 == 0 or i == steps - 1:
			log.append(sim.cars.map(func(c: TrafficAgent) -> Array:
				return [snappedf(c.p1.x + sim.base.x * 384.0 - 7230.0, 0.1), snappedf(-(c.p1.z - sim.base.y * 384.0) - 4731.0, 0.1), snappedf(c.v, 0.1), c.goal, snappedf(c.waited, 0.1), c.id, snappedf(c.d1.x, 0.01), snappedf(-c.d1.z, 0.01), c.long]))
	var inside := overlaps(sim)
	print("a step: %.2f ms, the longest %.1f; %d cars; %.1f us a car; %d pairs in each other; %d jumps; passed %s" % [sum / steps, worst, sim.cars.size(),
			sum / steps * 1000.0 / maxi(sim.cars.size(), 1), inside, jumps, sim.passed])
	if sim.body_places:
		print("%d cars went round the one that stands there, %d through it" % [past.size(), hit.size()])
	if _option("out", "") != "":
		FileAccess.open(_option("out", ""), FileAccess.WRITE).store_string(JSON.stringify(log))
	quit(0)


## On the busiest road with a lane each way within 250 m.
func _block(sim: TrafficSim) -> void:
	var best := 0.0
	for l: int in sim.active:
		var n := sim.net
		if n.road[l] < 0 or n.left[l] >= 0 or n.right[l] >= 0 or n.length(l) < 60.0 or n.flags[l] or n.to_post[l] > 0 and n.to_post[l] < 2500:
			continue
		var p := n.place(l, n.length(l) / 2.0, 0, 0)
		if p.distance_to(sim.here) < 400.0 and n.flow[l] > best:
			best = n.flow[l]
			sim.body_places = [[p, Vector3.ZERO, 4.0]]
	print("the player stands at ", sim.body_places, " flow ", best)


func _say(sim: TrafficSim, t: float) -> void:
	var stand := 0
	var v := 0.0
	var long := 0
	for c in sim.cars:
		stand += int(c.v < 0.5)
		v += c.v
		long += int(c.waited > 30.0)
	print("%4d s: %d cars, %d stand, mean %.0f km/h, %d wait over 30 s" % [t, sim.cars.size(), stand, v / maxi(sim.cars.size(), 1) * 3.6, long])


## Cars whose boxes cut each other.
static func overlaps(sim: TrafficSim) -> int:
	var n := 0
	var grid := {}
	for c in sim.cars:
		var k := Vector2i(floori(c.p1.x / 15.0), floori(c.p1.z / 15.0))
		for x in [-1, 0, 1]:
			for z in [-1, 0, 1]:
				for o: TrafficAgent in grid.get(k + Vector2i(x, z), []):
					if absf(o.p1.y - c.p1.y) < 2.5 and _cut(c, o):
						n += 1
						if n < 12:
							print("  in each other: %d (link %d s %.1f v %.1f) and %d (link %d s %.1f v %.1f) at %.0f,%.0f" % [c.id, c.link, c.s, c.v, o.id, o.link, o.s, o.v,
								c.p1.x + sim.base.x * 384.0 - 7230.0, -(c.p1.z - sim.base.y * 384.0) - 4731.0])
		grid.get_or_add(k, []).append(c)
	return n


static func _cut(a: TrafficAgent, b: TrafficAgent) -> bool:
	var d := Vector2(b.p1.x - a.p1.x, b.p1.z - a.p1.z)
	var fa := Vector2(a.d1.x, a.d1.z).normalized()
	var fb := Vector2(b.d1.x, b.d1.z).normalized()
	var wa: float = TrafficKinds.ALL[a.kind].wide / 2.0 - 0.1
	var wb: float = TrafficKinds.ALL[b.kind].wide / 2.0 - 0.1
	for f: Vector2 in [fa, fa.orthogonal(), fb, fb.orthogonal()]:
		var ra := absf(f.dot(fa)) * a.long / 2.0 + absf(f.dot(fa.orthogonal())) * wa
		var rb := absf(f.dot(fb)) * b.long / 2.0 + absf(f.dot(fb.orthogonal())) * wb
		if absf(d.dot(f)) > ra + rb:
			return false
	return true
