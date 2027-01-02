extends SceneTree
## The traffic without the map and without a picture: the queue before a customs post, what a step costs, cars in each other.
##   godot --headless --path godot/game --script res://tests/traffic_sim_test.gd -- --at=x,y --hour=17.5 --amount=3 --seconds=120 --out=<json>
## --block=1: the player's car stands in a lane near by; the others must get past it.
## --face=1: the player's car on a road with a lane each way, half beside the lane, in it, over the middle: which side do the others keep?
## --lights=1: who passes the traffic lights within 300 m, and with which lamp burning.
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
	if _option("lights", "") != "":
		quit(_lights(net, sim, seconds))
		return
	if _option("face", "") != "":
		quit(_face(net, sim))
		return
	var log := []
	var worst := 0.0
	var sum := 0.0
	var jumps := 0
	var pairs := {}
	var past := {}
	var hit := {}
	var met := {}
	var kinds := {}                         # all that drove in this time, by kind; the coaches by their livery too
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
			if not met.has(c.id):
				met[c.id] = true
				var what: String = TrafficKinds.ALL[c.kind].name + (" green" if c.paint == TrafficKinds.GREEN else "")
				kinds[what] = kinds.get(what, 0) + 1
			if c.p0.distance_to(c.p1) > maxf(c.v, 1.0) * 0.16 + 0.35:
				jumps += 1
		if i % int(10.0 / TrafficSim.DT) == 0:
			_say(sim, i * TrafficSim.DT)
		if i % 5 == 0:
			overlaps(sim, pairs)
		if i % 100 == 0 or i == steps - 1:
			log.append(sim.cars.map(func(c: TrafficAgent) -> Array:
				return [snappedf(c.p1.x + sim.base.x * 384.0 - 7230.0, 0.1), snappedf(-(c.p1.z - sim.base.y * 384.0) - 4731.0, 0.1), snappedf(c.v, 0.1), c.goal, snappedf(c.waited, 0.1), c.id, snappedf(c.d1.x, 0.01), snappedf(-c.d1.z, 0.01), c.long]))
	var why := {}
	for q: Array in pairs.values():
		var w: String = q[1].get_slice("  ", 0)
		w = "con" + (" join" if "join" in w else "") if "con" in w else w
		why[w] = why.get(w, 0) + 1
	print("  why: ", why)
	for q: Array in pairs.values():
		print("  in each other from %.0f s for %.1f s at %s" % [q[0], q[2] * 0.5, q[1]])
	print("kinds: ", kinds)
	print("a step: %.2f ms, the longest %.1f; %d cars; %.1f us a car; %d pairs of cars were in each other; %d jumps; passed %s" % [sum / steps, worst, sim.cars.size(),
			sum / steps * 1000.0 / maxi(sim.cars.size(), 1), pairs.size(), jumps, sim.passed])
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


## Pairs of cars whose boxes (shrunk by 5 cm all round) cut each other, within 650 m; written once each.
static func overlaps(sim: TrafficSim, pairs: Dictionary) -> int:
	var cells := {}
	var n := 0
	for c in sim.cars:
		if c.far2 > 650.0 * 650.0:
			continue                         # too far off to be seen, and not looked after (_guard)
		var k := Vector2i(floori(c.p1.x / 16.0), floori(c.p1.z / 16.0))
		for x in [-1, 0, 1]:
			for z in [-1, 0, 1]:
				for o: TrafficAgent in cells.get(k + Vector2i(x, z), []):
					if absf(o.p1.y - c.p1.y) > 2.5:
						continue
					var a: Dictionary = TrafficKinds.ALL[c.kind]
					var b: Dictionary = TrafficKinds.ALL[o.kind]
					if not TrafficSim.touch(c.p1 - o.p1, c.d1, c.long / 2.0 - 0.05, a.wide / 2.0 - 0.05, o.d1, o.long / 2.0 - 0.05, b.wide / 2.0 - 0.05):
						continue
					n += 1
					var id := Vector2i(mini(c.id, o.id), maxi(c.id, o.id))
					if not pairs.has(id):
						var say := func(q: TrafficAgent) -> String:
							return "%s link %d%s%s s %.1f/%.1f v %.1f long %.1f shift %.1f" % [q.id, q.link, " across" if sim.net.road[q.link] < 0 else "", " ring" if sim.net.flags[q.link] & TrafficNet.RING else "",
									q.s, sim.net.length(q.link), q.v, q.long, q.shift.length()]
						pairs[id] = [sim.time, relation(sim, c, o) + "  %.0f,%.0f  %s | %s" % [c.p1.x + sim.base.x * 384.0 - 7230.0, -(c.p1.z - sim.base.y * 384.0) - 4731.0, say.call(c), say.call(o)], 0]
					pairs[id][2] += 1
		if not cells.has(k):
			cells[k] = []
		cells[k].append(c)
	return n


## Why they could meet: the ways across the junction that each is on, was on last or waits for, and what the file says of the two.
static func relation(sim: TrafficSim, a: TrafficAgent, b: TrafficAgent) -> String:
	var n := sim.net
	var way := func(c: TrafficAgent) -> int:
		if n.road[c.link] < 0:
			return c.link
		if c.s < c.long and c.trail and n.road[c.trail[0]] < 0:
			return c.trail[0]
		return c.next if n.length(c.link) - c.s < 12.0 else -1
	var x: int = way.call(a)
	var y: int = way.call(b)
	if x < 0 or y < 0:
		return "lane"
	if x == y:
		return "same way"
	var out := PackedStringArray()
	if n.from[x] == n.from[y]:
		out.append("part")
	if n.next[n.first_next[x]] == n.next[n.first_next[y]]:
		out.append("join")
	for q: Array in [[x, y], [y, x]]:
		for k in range(n.first_con[q[0]], n.first_con[q[0] + 1]):
			if n.con[k] == q[1]:
				out.append("con %d %.1f-%.1f" % [n.con_who[k], n.con_mine[k], n.con_theirs[k]])
	return " ".join(out) if out else "not known"


## Nobody may be on the left half without a reason, and nobody far over it for a car that stands half beside the lane.
func _face(net: TrafficNet, sim: TrafficSim) -> int:
	var bad := 0
	sim.step()
	_block(sim)
	var mid: Vector3 = sim.body_places[0][0]
	var lane := -1
	for l: int in sim.active:
		if net.road[l] >= 0 and net.place(l, net.length(l) / 2.0, 0, 0).distance_to(mid) < 0.1:
			lane = l
	var d := (net.place(lane, net.length(lane) / 2.0 + 1.0, 0, 0) - mid).normalized()
	var right := d.cross(Vector3.UP)
	sim.cars.clear()
	sim.on.clear()
	for beside: float in [3.5, 1.6, 0.0, -1.5]:
		sim.body_places = [[mid + right * beside, Vector3.ZERO, 4.4]]
		var most := 0.0
		var by := {}
		var touched := 0
		for i in int(210.0 / TrafficSim.DT):
			if i % int(35.0 / TrafficSim.DT) == 0:
				for old in sim.cars.duplicate():
					sim._remove(old)
				sim._new(lane, net.length(lane) / 2.0 - 25.0, 1, 8.0).next = -1        # one alone, nobody comes
			sim.step()
			for c in sim.cars:
				var to: Vector3 = c.p1 - (sim.body_places[0][0] - Vector3(sim.base.x * 384.0, 0, -sim.base.y * 384.0))
				if c.link != lane or to.length() > 30.0:
					continue
				most = maxf(most, c.aside)
				by[c.id] = by.get(c.id, false) or to.dot(d) > 4.0
				touched += int(TrafficSim.touch(to, c.d1, c.long / 2.0, 0.88, d, 2.2, 0.88))
		var past: int = by.values().count(true)
		var ok: bool = touched == 0 and (most == 0.0 and past > 0 if beside > 3.0 else (most < 1.3 and past > 0 if beside > 1.0 else (past > 0 if beside == 0.0 else most == 0.0)))
		bad += 0 if ok else 1
		print("%s the player %.1f m right of the lane's middle: %d of %d passed, at most %.1f m to the left, %d touched" % ["ok  " if ok else "FAIL", beside, past, by.size(), most, touched])
	return bad


func _lights(net: TrafficNet, sim: TrafficSim, seconds: float) -> int:
	var near := {}
	for i in range(0, net.poles.size(), TrafficNet.POLE):
		var to := Vector2(net.poles[i + 1] - sim.here.x, net.poles[i + 3] - sim.here.z)
		if to.length() < 300.0:
			near[int(net.poles[i])] = [0, 0, 0, 0, 0]           # passed on red, yellow, green, red and yellow; the longest queue
	var was := {}
	for i in int(seconds / TrafficSim.DT):
		sim.step()
		var waits := {}
		for c in sim.cars:
			var l: int = was.get(c.id, -1)
			if l >= 0 and c.link != l and near.has(net.light[l]) and (net.from[c.link] == l if net.road[c.link] < 0 else false):
				# who got the way in the last moment passes the line up to two seconds late
				var lamp := int(net.lamp(net.light[l], sim.time))
				near[net.light[l]][1 if lamp == 0 and net.lamp(net.light[l], sim.time - 2.0) == 1.0 else lamp] += 1
			if near.has(net.light[c.link]) and c.v < 0.5:
				waits[net.light[c.link]] = waits.get(net.light[c.link], 0) + 1
			was[c.id] = c.link
		for g: int in waits:
			near[g][4] = maxi(near[g][4], waits[g])
	var fails := 0
	for g: int in near:
		var n: Array = near[g]
		fails += 1 if n[0] > 1 + n[2] / 50 else 0
		var at := net.place(net.heads[g], net.length(net.heads[g]), 0, 0)
		print("light %d at %.0f, %.0f: %d on green, %d on yellow, %d on red, %d on red and yellow, up to %d cars wait" % [g,
				at.x - 7230.0, -at.z - 4731.0, n[2], n[1], n[0], n[3], n[4]])
	printerr("FAILED: %d" % fails if fails or near.is_empty() else "all passed")
	return 1 if fails or near.is_empty() else 0
