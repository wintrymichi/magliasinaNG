class_name TrafficSim
extends RefCounted
## The traffic round the player, without anything of the scene: it runs in a thread of its own (traffic.gd) and in tests.
##
## Each car follows the one ahead (the "intelligent driver model"), slows for bends, and at a junction asks for its way across: it gets
## it when the light is green, when nobody with priority comes, when the ways that touch it are free and when there is room behind the
## junction. So a queue leaves the junctions open, and cars from the side get in one by one. A customs post lets a car go every few seconds.

const DT := 0.1
const BRAKE := 2.2
const GAP := 2.0
## By the player's choice (none, few, normal, many, rush hour): most cars, traffic inside the canton, over the border, length of the
## queue before the customs, most cars a metre outside it.
const LIMITS := [0, 200, 450, 900, 1200]
const SHARE := [0.0, 0.3, 0.6, 1.2, 2.4]
const BORDER := [0.0, 0.3, 0.5, 1.0, 1.3]
const QUEUES := [0.0, 0.1, 0.3, 0.8, 1.3]
const DENSE := [0.0, 0.03, 0.03, 0.045, 0.065]
const REACH := 1100.0
const DROP := 1400.0
const JAM_M := 7.6                          ## one car in a queue
const PLAYER := -7

## hour, how much of the peak
const INSIDE_DAY := [[0, .05], [4.5, .05], [6, .4], [7.3, 1.0], [8.5, .85], [10, .6], [12, .8], [14, .65], [16, .85], [17.5, 1.0], [19, .7], [21, .3], [24, .05]]
const OUT_DAY := [[0, .02], [5, .03], [7, .12], [11, .25], [13, .35], [15, .55], [16.3, 1.0], [18.5, 1.0], [19.5, .55], [21, .15], [24, .02]]
const IN_DAY := [[0, .02], [4.5, .15], [5.5, .8], [6.5, 1.0], [8, .9], [9.5, .35], [14, .2], [18, .2], [22, .08], [24, .02]]
const QUEUE_DAY := [[0, 0], [14.5, 0], [15.5, .2], [16.5, .7], [17.3, 1.0], [18.2, .9], [19, .35], [19.8, 0], [24, 0]]

var net: TrafficNet
var time := 0.0
var hour := 17.5
var amount := 2
var cars: Array[TrafficAgent] = []
var on := {}                                ## link -> its cars, the foremost first
var active := {}                            ## link -> true
var before := {}                            ## link -> the links that lead to it
var sources: PackedInt32Array = []          ## active links that nothing active leads to
var held := {}                              ## way across -> number of cars it is kept for
var post_next := {}                         ## link -> when the next car may leave it (customs, the end of what is simulated)
var rng := RandomNumberGenerator.new()
var here := Vector3.ZERO                    ## the player, metres from the corner of tile 0_0
var heading := Vector3.FORWARD
var base := Vector2i.ZERO                   ## tile from whose corner the places are measured
var bodies: Array[TrafficAgent] = []        ## stand on the links but are driven by others: [0] the player
var body_places := []                       ## for each: [Vector3 place from tile 0_0's corner, velocity, length]
var honk := []                              ## cars that sound their horn in this step
var passed := {}                            ## customs post -> cars that went through
var _next_id := 1
var _cell := Vector2i(1 << 30, 0)
var _slow_in := 0.0
var _dens := {}                             ## link -> cars a metre wanted there
var _target := 0.0
var _scale := 1.0
var _inside := 1.0
var _out := 1.0
var _in := 0.0
var _queue := 1.0
var _rings := {}                            ## link of a roundabout -> [its metres, all its links]


func _init(n: TrafficNet) -> void:
	net = n
	rng.seed = 11


static func curve(c: Array, h: float) -> float:
	for i in range(1, c.size()):
		if h <= c[i][0]:
			return lerpf(c[i - 1][1], c[i][1], (h - c[i - 1][0]) / (c[i][0] - c[i - 1][0]))
	return c[-1][1]


func clear() -> void:
	cars.clear()
	on.clear()
	active.clear()
	before.clear()
	held.clear()
	post_next.clear()
	bodies.clear()
	sources = []
	_cell = Vector2i(1 << 30, 0)


# ---------------------------------------------------------------- one step
func step() -> void:
	time += DT
	honk.clear()
	_day()
	_around()
	_slow_in -= DT
	if _slow_in <= 0.0:
		_slow_in = 1.0
		_births()
	_put_bodies()
	for l: int in on.keys():
		var row: Array = on[l]
		if net.road[l] >= 0:
			_ask(l, row)
		_drive(l, row)
	_guard()
	for l: int in on.keys():
		_move(l)
	_take_bodies()
	var alive: Array[TrafficAgent] = []
	for c in cars:
		if not c.gone:
			alive.append(c)
	cars = alive
	_poses()


func _day() -> void:
	_inside = curve(INSIDE_DAY, hour) * SHARE[amount]
	_out = curve(OUT_DAY, hour) * BORDER[amount]
	_in = curve(IN_DAY, hour) * BORDER[amount]
	_queue = curve(QUEUE_DAY, hour) * QUEUES[amount]


## Metres of queue before customs post `p` now.
func queue_of(p: int) -> float:
	return net.posts[p * 5 + 4] * _queue


## Is this link part of the queue before a customs post?
func in_queue(l: int) -> bool:
	var p := net.post[l]
	if p < 0 or net.flags[l] & TrafficNet.OUTSIDE:
		return false
	return net.to_post[l] < queue_of(p) and net.flow_out[l] > net.posts[p * 5 + 3] * 0.35


## Which links are simulated: those round the player.
func _around() -> void:
	var c := Vector2i(floori(here.x / 128.0), floori(here.z / 128.0))
	if c == _cell:
		return
	var first := active.is_empty()
	_cell = c
	var far := {}
	var mid := Vector2i(floori(here.x / TrafficNet.CELL), floori(here.z / TrafficNet.CELL))
	var r := ceili(DROP / TrafficNet.CELL)
	var fresh: PackedInt32Array = []
	for x in range(-r, r + 1):
		for z in range(-r, r + 1):
			var d := Vector2(x, z).length() * TrafficNet.CELL
			if d > DROP:
				continue
			for l: int in net.cells.get(mid + Vector2i(x, z), PackedInt32Array()):
				if active.has(l):
					far[l] = true
				elif d <= REACH and not far.has(l):
					far[l] = true
					fresh.append(l)
	for l: int in active:
		if not far.has(l) and on.has(l):
			for a: TrafficAgent in on[l]:
				if not a.body:
					_remove(a)
			on.erase(l)
	active = far
	before.clear()
	for l: int in active:
		for k in range(net.first_next[l], net.first_next[l + 1]):
			var n := net.next[k]
			if active.has(n):
				if before.has(n):
					before[n].append(l)
				else:
					before[n] = [l]
	sources = []
	for l: int in active:
		if not before.has(l) and net.road[l] >= 0:
			sources.append(l)
	_wanted()
	for l in fresh:
		if net.road[l] >= 0:
			_fill(l, first)


## How many cars should be on each link.
func _wanted() -> void:
	_dens.clear()
	_target = 0.0
	var queued := 0.0
	for l: int in active:
		if net.road[l] < 0:
			continue
		var m := net.length(l)
		if in_queue(l):
			queued += m / JAM_M
			continue
		var d := (net.flow[l] * _inside + net.flow_out[l] * _out + net.flow_in[l] * _in) / 3600.0 / maxf(net.limit[l] / 3.0 * 0.8, 3.0)
		if d > 0.0:
			d = minf(d, DENSE[amount])
			_dens[l] = d
			_target += d * m
	_scale = clampf((LIMITS[amount] - queued * 0.9) / maxf(_target, 1.0), 0.15, 1.0)
	_target *= _scale


func _fill(l: int, all: bool) -> void:
	var m := net.length(l)
	if m < 6.0 or net.flags[l] & TrafficNet.RING:
		return
	var jam := in_queue(l)
	var each: float = JAM_M if jam else 1.0 / maxf(_dens.get(l, 0.0) * _scale, 1e-6)
	var s := m - (1.0 if jam else rng.randf() * each)
	while s > 5.0 and cars.size() < LIMITS[amount]:
		var k := TrafficKinds.pick(rng, net.flags[l] & TrafficNet.FAST > 0, net.rank[l] >= 75)
		if s < TrafficKinds.ALL[k].long + 0.5:
			break
		if not all or _apart(l, s) > 18.0:
			var c := _new(l, s, k, 0.0 if jam else net.speed(l, s) * 0.9)
			c.goal = _goal(l, jam)
		if jam:
			s -= TrafficKinds.ALL[k].long + GAP + rng.randf() * 1.6
		else:
			s -= maxf(-log(maxf(rng.randf(), 0.001)) * each, 14.0)


func _goal(l: int, jam: bool) -> int:
	if jam:
		return TrafficAgent.OUT if rng.randf() < 0.93 else TrafficAgent.INSIDE
	var a := net.flow[l] * _inside
	var b := net.flow_out[l] * _out
	var c := net.flow_in[l] * _in
	var r := rng.randf() * maxf(a + b + c, 0.001)
	return TrafficAgent.INSIDE if r < a else (TrafficAgent.OUT if r < a + b else TrafficAgent.IN)


## Metres between a place on a link and the player.
func _apart(l: int, s: float) -> float:
	return net.place(l, s, 0, 0).distance_to(here)


func _new(l: int, s: float, k: int, v: float) -> TrafficAgent:
	var c := TrafficAgent.new()
	c.id = _next_id
	_next_id += 1
	c.kind = k
	var t: Dictionary = TrafficKinds.ALL[k]
	c.long = t.long
	c.paint = TrafficKinds.paint(rng, k)
	c.link = l
	c.s = s
	c.v = v
	c.pace = clampf(rng.randfn(1.0 if t.long < 6.0 else 0.9, 0.09), 0.78, 1.2)
	c.headway = clampf(rng.randfn(1.25, 0.25), 0.8, 2.0) * (1.0 if t.long < 6.0 else 1.3)
	c.push = t.push * rng.randf_range(0.85, 1.2)
	c.change_in = rng.randf() * 2.0
	cars.append(c)
	_insert(c)
	return c


## Into the row of its link, by its place.
func _insert(c: TrafficAgent) -> void:
	if not on.has(c.link):
		on[c.link] = [c]
		return
	var row: Array = on[c.link]
	var i := row.size()
	while i > 0 and row[i - 1].s < c.s:
		i -= 1
	row.insert(i, c)


func _remove(c: TrafficAgent) -> void:
	c.gone = true
	for h: Array in c.holds:
		_let_go(h[0])
	c.holds.clear()


func _let_go(w: int) -> void:
	held[w] -= 1
	if held[w] <= 0:
		held.erase(w)


## A car is taken out of its lane, because it is a body of the physics from now on (traffic.gd calls it between two steps).
func take_out(c: TrafficAgent) -> void:
	if on.has(c.link):
		on[c.link].erase(c)
	_remove(c)


## A car that was only pushed a little drives on from `at` (metres from the corner of tile 0_0). False: there is no room now.
func put_back(c: TrafficAgent, at: Vector3) -> bool:
	if not active.has(c.link):
		return false
	var end := net.length(c.link)
	var mid := maxf(c.s - c.long / 2.0, 0.0)
	var on_lane := net.place(c.link, mid, 0, 0)
	var dir := (net.place(c.link, mid + 1.0, 0, 0) - on_lane).normalized()
	var off := at - on_lane
	off.y = 0.0
	var along := off.dot(dir)
	var s := c.s + along
	if (off - dir * along).length() > 2.0 or absf(along) > 6.0 or s < 0.5 or s > end - 0.1 or not _room(c.link, s, 0.5, -5.5):
		return false
	c.s = s
	c.shift = off - dir * along
	c.v = 0.0
	c.a = 0.0
	c.next = -2
	c.asked = -1
	c.gone = false
	c.around = 0.0
	c.aside = 0.0
	c.born = true
	cars.append(c)
	_insert(c)
	return true


## Cars that come into the picture from outside, out of side streets, and as many more or fewer as the hour wants.
func _births() -> void:
	_wanted()
	var free := 0
	for c in cars:
		if c.goal == TrafficAgent.INSIDE:
			free += 1
	for l in sources:
		var rate := net.flow[l] * _inside * _scale + net.flow_out[l] * _out + net.flow_in[l] * _in
		var p := net.post[l]
		if in_queue(l):
			rate = maxf(rate, net.posts[p * 5 + 2] * 1.1)
		if rng.randf() < rate / 3600.0:
			_enter(l)
	# the customs' other side
	for p in net.posts.size() / 5:
		var l := int(net.posts[p * 5 + 1])
		if l >= 0 and active.has(l) and before.has(l) and rng.randf() < net.posts[p * 5 + 3] * _in / 3600.0:
			_enter(l)
	var missing := _target - cars.size()
	if missing > _target * 0.08 and cars.size() < LIMITS[amount] and _dens:
		var some: Array = _dens.keys()
		for i in mini(40, int(missing * 0.25) + 1):
			var l: int = some[rng.randi() % some.size()]
			var m := net.length(l)
			if rng.randf() > _dens[l] * m * 0.6 or m < 14.0 or net.flags[l] & TrafficNet.RING:
				continue
			var s := rng.randf_range(8.0, m - 2.0)
			var to := net.place(l, s, 0, 0) - here
			var d := to.length()
			if d < 260.0 or d < 480.0 and to.dot(heading) > 0.0 or not _room(l, s, 12.0, 16.0):
				continue
			_new(l, s, TrafficKinds.pick(rng, net.flags[l] & TrafficNet.FAST > 0, net.rank[l] >= 75), net.speed(l, s) * 0.8).goal = _goal(l, false)
	elif cars.size() > maxf(_target * 1.25, 30.0) and _queue <= 0.0:
		for i in 6:
			var c: TrafficAgent = cars[rng.randi() % cars.size()]
			if not c.gone and c.far2 > 500.0 * 500.0:
				on[c.link].erase(c)
				_remove(c)


func _enter(l: int) -> void:
	if cars.size() >= LIMITS[amount]:
		return
	var k := TrafficKinds.pick(rng, net.flags[l] & TrafficNet.FAST > 0, net.rank[l] >= 75)
	var long: float = TrafficKinds.ALL[k].long
	if net.length(l) < long + 1.0 or not _room(l, long, 6.0, 0.0) or _apart(l, 0.0) < (60.0 if net.flags[l] & TrafficNet.OUTSIDE else 110.0):
		return
	var v := net.speed(l, long) * 0.8
	var row: Array = on.get(l, [])
	if row:
		v = minf(v, row[-1].v + 2.0)
	_new(l, long, k, v).goal = TrafficAgent.OUT if in_queue(l) else _goal(l, false)


## Free road round a place on a link?
func _room(l: int, s: float, ahead: float, behind: float) -> bool:
	for c: TrafficAgent in on.get(l, []):
		if c.s - c.long < s + ahead and c.s > s - 6.0 - behind - c.v * 1.5:
			return false
	return true


# ---------------------------------------------------------------- the player and what was hit
func _put_bodies() -> void:
	for i in body_places.size():
		var b: Array = body_places[i]
		var p: Vector3 = b[0]
		var c := Vector2i(floori(p.x / TrafficNet.CELL), floori(p.z / TrafficNet.CELL))
		for x in [-1, 0, 1]:
			for z in [-1, 0, 1]:
				for l: int in net.cells.get(c + Vector2i(x, z), PackedInt32Array()):
					if active.has(l):
						_put_body(l, p, b[1], b[2], i == 0)


## A body stands in the way on every link it is near enough to.
func _put_body(l: int, p: Vector3, vel: Vector3, long: float, player: bool) -> void:
	var a := net.first_pt[l]
	var b := net.first_pt[l + 1] - 1
	var px := p.x * 100.0
	var pz := p.z * 100.0
	var best := 210.0 * 210.0
	var s := -1.0
	var dir := Vector3.ZERO
	var at := Vector2.ZERO
	var pt := net.pt
	for i in range(a, b):
		var k := i * 3
		var x := float(pt[k])
		var z := float(pt[k + 2])
		var dx := pt[k + 3] - x
		var dz := pt[k + 5] - z
		var m := dx * dx + dz * dz
		if m < 1.0:
			continue
		var u := clampf(((px - x) * dx + (pz - z) * dz) / m, 0.0, 1.0)
		var ex := px - x - dx * u
		var ez := pz - z - dz * u
		var d := ex * ex + ez * ez
		if d < best and absf(p.y - pt[k + 1] * 0.01) < 4.0:
			best = d
			at = Vector2(x + dx * u, z + dz * u)
			s = net.pt_s[i] + (net.pt_s[i + 1] - net.pt_s[i]) * u
			dir = Vector3(dx, 0, dz) / sqrt(m)
	if s < 0.0:
		return
	var g := TrafficAgent.new()
	g.body = true
	g.id = PLAYER if player else 0
	g.link = l
	g.long = long
	g.s = s + long / 2.0
	g.v = vel.dot(dir)
	g.beside = Vector3(px - at.x, 0, pz - at.y).dot(dir.cross(Vector3.UP)) * 0.01
	g.next = -1
	bodies.append(g)
	_insert(g)


func _take_bodies() -> void:
	for g in bodies:
		if on.has(g.link):
			on[g.link].erase(g)
	bodies.clear()


# ---------------------------------------------------------------- junctions
func _choose(c: TrafficAgent) -> void:
	var l := c.link
	c.next = _way_from(c, l)
	c.turn = 0
	if c.next >= 0 and (net.flags[l] & TrafficNet.RING == 0 and net.first_next[l + 1] - net.first_next[l] > 1
			or net.flags[l] & TrafficNet.RING and net.flags[c.next] & TrafficNet.RING == 0):
		c.turn = _bend(c.next)


## The way across that this car takes at the end of link `l`; the same answer every time it is asked, so a car can look
## several junctions ahead. -1: the road ends there.
func _way_from(c: TrafficAgent, l: int) -> int:
	var a := net.first_next[l]
	var b := net.first_next[l + 1]
	if a == b:
		return -1
	if b - a == 1:
		return net.next[a]
	if c.goal == TrafficAgent.OUT:
		var w := net.way_out[l]
		if w >= 0 and net.road[w] < 0:
			return w
	var of := net.flow_in if c.goal == TrafficAgent.IN else net.flow
	var sum := 0.0
	for k in range(a, b):
		sum += _weight(of, net.next[k])
	var r := (((c.id * 73856093) ^ (l * 19349663)) % 65521) / 65521.0 * sum
	for k in range(a, b):
		r -= _weight(of, net.next[k])
		if r <= 0.0:
			return net.next[k]
	return net.next[b - 1]


func _weight(of: PackedInt32Array, w: int) -> float:
	var to := net.next[net.first_next[w]]
	# out of a roundabout sooner or later; a road that ends in the houses gets few
	return of[w] + 0.2 if active.has(to) else of[w] + 0.1


## -1: this way across turns left, 1: right.
func _bend(w: int) -> int:
	var i := net.first_pt[w] * 3
	var j := (net.first_pt[w + 1] - 1) * 3
	var pt := net.pt
	var ax := float(pt[i + 3] - pt[i])
	var az := float(pt[i + 5] - pt[i + 2])
	var bx := float(pt[j] - pt[j - 3])
	var bz := float(pt[j + 2] - pt[j - 1])
	var x := (ax * bz - az * bx) / maxf(sqrt((ax * ax + az * az) * (bx * bx + bz * bz)), 1.0)
	return 1 if x > 0.4 else (-1 if x < -0.4 else 0)


## The cars near the end of a lane ask for their way across, the foremost first.
func _ask(l: int, row: Array) -> void:
	var end := net.length(l)
	for i in row.size():
		var c: TrafficAgent = row[i]
		if c.body:
			return
		if c.next == -2:
			_choose(c)
		var d := end - c.s
		if c.asked == l:
			# the queue beyond held it up and the light is red by now: it stays before the line
			if net.light[l] >= 0 and c.next >= 0 and net.lamp(net.light[l], time) == 0.0 and d > c.v * c.v / 7.0 + 0.3 and _give_back(c):
				c.asked = -1
			continue
		if d > c.v * c.v / (2.0 * BRAKE) + c.v * 0.8 + 6.0:
			return
		if c.next == -1 or not active.has(c.next):
			if not _leave_ok(l, c, d):
				return
			c.asked = l
			continue
		if d < 4.0 and c.v < 1.0:
			c.waited += DT
		if not _may(l, c, d):
			return
		c.asked = l
		c.waited = 0.0
		c.holds.append([c.next, -1.0])
		held[c.next] = held.get(c.next, 0) + 1


## The way across that a car has got is free again.
func _give_back(c: TrafficAgent) -> bool:
	for h: Array in c.holds:
		if h[0] == c.next:
			c.holds.erase(h)
			_let_go(c.next)
			return true
	return false


## The road ends here, or what is simulated: with a queue beyond, cars leave as slowly as the customs lets them.
func _leave_ok(l: int, c: TrafficAgent, d: float) -> bool:
	if c.next == -1 or not in_queue(l):
		return true
	if d > 3.0 or time < post_next.get(l, 0.0):
		return false
	post_next[l] = time + 3600.0 / net.posts[net.post[l] * 5 + 2]
	return true


func _may(l: int, c: TrafficAgent, d: float) -> bool:
	var w := c.next
	# the light
	var n := net.light[l]
	if n >= 0:
		var g := n * 4
		var round_ := net.lights[g]
		var t := fposmod(time - net.lights[g + 3] - net.lights[g + 1], round_)
		if t > net.lights[g + 2]:
			# yellow: who cannot stop any more goes
			if t > net.lights[g + 2] + 3.0 or c.v * c.v / (2.0 * 3.5) < d:
				return false
	if net.flags[l] & TrafficNet.GATE and not _checked(l, c, d):
		return false
	if net.sign_at[l] == 2 and c.waited < 0.6 and (d > 3.0 or c.v > 0.6):
		return false
	var a := net.first_con[w]
	var b := net.first_con[w + 1]
	var to := net.next[net.first_next[w]]
	# a roundabout where everybody waits for the next one's place: all move up together
	var stuck := c.waited > 12.0 and net.flags[l] & TrafficNet.RING
	if (b > a or net.flags[l] & TrafficNet.GATE) and not stuck:
		if not _room_beyond(w, to, c):
			return false
	if net.flags[to] & TrafficNet.RING and not net.flags[l] & TrafficNet.RING and not _ring_open(to, c.long):
		return false
	if b == a:
		return true
	var v := maxf(c.v, 2.5)
	var clear_in := d / v + (net.length(w) + c.long) / maxf(v, 4.5)
	var patient := c.waited < 7.0
	if c.v < 2.5 and time > c.gave_at + 25.0 and _let_in(l, a, b):
		c.gave_at = time
	if time < c.gave_at + 3.5 and c.v < 3.0:
		return false
	for k in range(a, b):
		var o := net.con[k]
		if held.has(o) or on.has(o):
			if not _gone_by(o, net.con_theirs[k]):
				return false
		if net.con_who[k] == 1:
			var from := net.from[o]
			if net.light[l] >= 0 and net.light[from] >= 0 and not _green(from):
				continue
			if _coming(from, o, 0.0, clear_in + (0.9 if patient else -0.6), patient, 0):
				return false
	return true


## In a crawl a car lets one in that has been waiting at the side for long: without this nobody ever gets into a queue or a
## full roundabout.
func _let_in(l: int, a: int, b: int) -> bool:
	for k in range(a, b):
		if net.con_who[k] != -1:
			continue
		var side := net.from[net.con[k]]
		var row: Array = on.get(side, [])
		if row and side != l:
			var x: TrafficAgent = row[0]
			if x.waited > 8.0 and x.asked != side and x.next == net.con[k]:
				return true
	return false


func _green(l: int) -> bool:
	var g := net.light[l] * 4
	return fposmod(time - net.lights[g + 3] - net.lights[g + 1], net.lights[g]) < net.lights[g + 2]


## Have all the cars that `o` is kept for passed the place `past` on it?
func _gone_by(o: int, past: float) -> bool:
	var still: int = held.get(o, 0)
	for x: TrafficAgent in on.get(o, []):
		if x.s - x.long < past + 0.5:
			return false
		if not x.body:
			still -= 1
	if still > 0:
		# those with their nose on the next link already
		var to := net.next[net.first_next[o]]
		var m := net.length(o)
		for x: TrafficAgent in on.get(to, []):
			if x.trail.size() > 0 and x.trail[0] == o:
				if m + x.s - x.long < past + 0.5:
					return false
				still -= 1
	return still <= 0


## Is somebody with priority on the way to `o` who would be there within `within` seconds?
func _coming(l: int, o: int, ahead: float, within: float, patient: bool, deep: int) -> bool:
	var m := net.length(l)
	# before a red light only who has got the way already comes
	var red := net.light[l] >= 0 and not _green(l)
	for x: TrafficAgent in on.get(l, []):
		if red and x.asked != l:
			return false
		var d := ahead + m - x.s
		if d > within * 36.0:
			return false
		if o >= 0 and x.next >= 0 and x.next != o or x.asked == l and x.next < 0:
			continue
		if x.body and x.v < 0.5:
			continue
		if not patient and x.v < 2.5:
			continue
		if x.asked != l and x.waited > 1.5 and x.v < 0.5:
			continue                         # it waits itself, for room or for others
		if d / maxf(x.v, 1.2) < within:
			return true
	if not red and ahead + m < within * 14.0 and deep < 6:
		for q: int in before.get(l, []):
			if net.road[q] < 0 and not (held.has(q) or on.has(q)):
				# a car before that junction that has not got its way yet may still stop there, unless it goes round a ring
				if net.flags[l] & TrafficNet.RING == 0 and net.first_con[q] < net.first_con[q + 1]:
					continue
			if _coming(q if net.road[q] >= 0 else q, -1 if net.road[q] >= 0 else l, ahead + m, within, patient, deep + 1):
				return true
			if net.road[q] < 0 and _coming(net.from[q], q, ahead + m + net.length(q), within, patient, deep + 2):
				return true
	return false


## Behind the junction there must be room for the whole car, so that nobody stands on it.
func _room_beyond(w: int, to: int, c: TrafficAgent) -> bool:
	if not active.has(to):
		return true
	var need := c.long + GAP
	var free := net.length(to)
	var l := to
	var row: Array = on.get(l, [])
	# the next lane may be shorter than the car (a piece of a roundabout)
	var hops := 0
	while row.is_empty() and free < need + 2.0 and hops < 3:
		if net.first_next[l + 1] - net.first_next[l] == 0:
			return true
		l = net.next[net.first_next[l]]
		row = on.get(l, [])
		free += net.length(l) if row.is_empty() else 0.0
		hops += 1
	if row:
		var x: TrafficAgent = row[-1]
		if x.v > 5.0:
			return true
		free = (free if l != to else 0.0) + x.s - x.long + x.v * 1.0
	# those who are on their way there
	for q: int in before.get(to, []):
		if held.has(q):
			for h: TrafficAgent in on.get(q, []):
				if not h.body:
					need += h.long + GAP
			for h: TrafficAgent in on.get(net.from[q], []):
				if h.asked == h.link and h.next == q:
					need += h.long + GAP
	return free >= need


## A roundabout takes a car only while there is air in it: a full one stands still for ever, each car waiting for the next.
func _ring_open(l: int, long: float) -> bool:
	if not _rings.has(l):
		var all := [l]
		var m := 0.0
		var i := 0
		while i < all.size() and i < 60:
			m += net.length(all[i])
			for k in range(net.first_next[all[i]], net.first_next[all[i] + 1]):
				var n := net.next[k]
				if net.flags[n] & TrafficNet.RING and not n in all:
					all.append(n)
			i += 1
		var r := [m, all]
		for q: int in all:
			_rings[q] = r
	var full := long + GAP
	for q: int in _rings[l][1]:
		for x: TrafficAgent in on.get(q, []):
			full += x.long + GAP
		if net.road[q] >= 0:
			for w: int in before.get(q, []):
				if held.has(w) and not net.flags[w] & TrafficNet.RING:
					full += held[w] * 6.0
	return full < maxf(_rings[l][0] * 0.62, long + 3.0)


## The customs: everybody stops at the line, some are looked at longer.
func _checked(l: int, c: TrafficAgent, d: float) -> bool:
	if _queue <= 0.02 and rng.randf() > 0.4:
		return d < 3.0 and c.v < 4.0 and time > post_next.get(l, 0.0) or c.v < 1.0 and d < 3.0
	if d > 2.5 or c.v > 0.7:
		return false
	if c.post_at < 0.0:
		var mean := 3600.0 / net.posts[net.post[l] * 5 + 2] if net.post[l] >= 0 else 5.0
		mean = maxf(mean - 3.4, 0.6)       # the next one needs so long to come up to the line
		c.post_at = time + (mean * 0.55 if rng.randf() < 0.93 else mean * 7.0)
	if time < c.post_at:
		return false
	c.post_at = -1.0
	var p := net.post[l]
	passed[p] = passed.get(p, 0) + 1
	return true


# ---------------------------------------------------------------- driving
func _drive(l: int, row: Array) -> void:
	var end := net.length(l)
	var roads := net.road[l] >= 0
	if net.left[l] >= 0 or net.right[l] >= 0:
		row = row.duplicate()                # who changes lane leaves the list meanwhile
	for i in row.size():
		var c: TrafficAgent = row[i]
		if c.body:
			continue
		var want := net.speed(l, c.s) * c.pace
		var look := c.v * c.v / (2.0 * BRAKE) + 30.0
		# the car ahead, here or on the way it takes
		var gap := 1e6
		var ahead_v := 0.0
		var ahead: TrafficAgent = null
		for j in range(i - 1, -1, -1):
			if c.around <= 0.0 or not row[j].body:
				ahead = row[j]
				break
		if ahead:
			gap = ahead.s - ahead.long - c.s
			ahead_v = ahead.v
		var line := 1e6
		if roads and c.asked != l:
			line = end - c.s
		var at := l
		var far := end - c.s
		var hops := 0
		var nx := c.next
		while far < look and hops < 9 and (at == l and line > 1e5 or at != l):
			if net.road[at] < 0:
				nx = net.next[net.first_next[at]]
			elif at != l:
				nx = _way_from(c, at)
			if nx < 0 or not active.has(nx):
				break
			var there := net.pt_v[net.first_pt[nx]] / 3.0 * c.pace
			want = minf(want, sqrt(there * there + 2.0 * 1.8 * maxf(far, 0.0)))
			if ahead == null:
				var r: Array = on.get(nx, [])
				if r and (c.around <= 0.0 or not r[-1].body):
					ahead = r[-1]
					if ahead == c:
						ahead = null
						break
					gap = far + ahead.s - ahead.long
					ahead_v = ahead.v
			at = nx
			far += net.length(nx)
			hops += 1
			# a short lane between two junctions: slow enough to stop at its end too, where it will have to ask
			if net.road[at] >= 0 and net.length(at) < 25.0 and (net.sign_at[at] or net.light[at] >= 0 or not net.flags[at] & TrafficNet.RING and _crossed(at)):
				want = minf(want, sqrt(9.0 + 2.0 * 1.8 * maxf(far, 0.0)))
		# who left the same lane for another way: its tail may still be here
		var out := l if roads else net.from[l]
		var start := end - c.s if roads else -c.s
		if start < look and net.first_next[out + 1] - net.first_next[out] > (0 if roads else 1):
			for k in range(net.first_next[out], net.first_next[out + 1]):
				if net.next[k] == l:
					continue
				var r: Array = on.get(net.next[k], [])
				if r and r[-1] != c and not r[-1].body and r[-1].s - r[-1].long < 4.0 and (roads or r[-1].s > c.s):
					var g: float = start + r[-1].s - r[-1].long
					if g < gap:
						gap = g
						ahead = r[-1]
						ahead_v = ahead.v
		if ahead and ahead.body and absf(ahead_v) < 0.3 and gap > 0.5:
			# room to pull out and pass
			if gap < 10.0 and c.v < 0.5:
				c.held_up += DT
				if c.held_up > 3.0 and int(c.held_up / DT) % 5 == 0 and ahead.beside > -0.6 and _free_beside(l, c, gap):
					# only as far as it takes: who stands half beside the road is passed without crossing its middle
					c.wide_of = clampf(0.85 + TrafficKinds.ALL[c.kind].wide * 0.5 + 0.6 - ahead.beside, 0.4, 2.9)
					c.around = gap + ahead.long + c.long + 2.0
					c.held_up = 0.0
			gap = maxf(gap - 4.0, 0.4)
		elif c.v > 2.0:
			c.held_up = 0.0
		if c.around > 0.0:
			want = minf(want, 4.5)
			for g: TrafficAgent in row:
				if not g.body:
					continue
				if g.s - g.long > c.s and g.v > 1.0:
					c.around = 0.0               # it drives on by itself: back behind it
				elif g.s - g.long <= c.s and g.s + 1.0 > c.s - c.long:
					c.around = maxf(c.around, g.s + 1.0 - c.s + c.long)       # still beside it: not back in yet
		c.a = _follow(c, want, gap, ahead_v)
		if line < 1e5:
			c.a = minf(c.a, _follow(c, want, line + GAP - 0.8, 0.0))
		if ahead and ahead.id == PLAYER and c.held_up > 6.0:
			c.held_up = -8.0 - rng.randf() * 10.0
			honk.append(c)
		c.change_in -= DT
		if c.change_in <= 0.0 and roads:
			c.change_in = 0.8
			_lanes(l, c, row, i, want, gap, ahead_v)


## Does anybody cross at the end of this lane?
func _crossed(l: int) -> bool:
	for k in range(net.first_next[l], net.first_next[l + 1]):
		var w := net.next[k]
		if net.first_con[w] < net.first_con[w + 1]:
			return true
	return false


## The last look before two cars touch, whatever the rules say: near a junction each car compares its places in the next moments with
## those of the others, and brakes if they meet. Of two that both move only one does: the one that has the other more in front of it.
func _guard() -> void:
	var grid := {}
	for c in cars:
		if not c.born:
			var k := Vector2i(floori(c.p1.x / 16.0), floori(c.p1.z / 16.0))
			if grid.has(k):
				grid[k].append(c)
			else:
				grid[k] = [c]
	for c in cars:
		if c.born or c.gone or c.far2 > 700.0 * 700.0:
			continue
		var l := c.link
		if net.road[l] >= 0 and c.around <= 0.0 and c.s > c.long + 3.0 and (net.length(l) - c.s > 9.0 or c.asked != l):
			continue                         # in its lane, where it follows the one ahead
		if time < c.free_till:
			continue
		var stop := _in_the_way(c, grid)
		if stop:
			c.a = minf(c.a, -7.0 if c.v > 0.5 else -2.0)
			if c.v < 0.5:
				c.kept += DT
				if c.kept > 5.0 + c.id % 5:
					c.kept = 0.0
					c.free_till = time + 2.5
		else:
			c.kept = maxf(c.kept - DT, 0.0)


func _in_the_way(c: TrafficAgent, grid: Dictionary) -> bool:
	var half: float = TrafficKinds.ALL[c.kind].wide / 2.0
	var near: Array[TrafficAgent] = []
	var k := Vector2i(floori(c.p1.x / 16.0), floori(c.p1.z / 16.0))
	for x in range(-1, 2):
		for z in range(-1, 2):
			for o: TrafficAgent in grid.get(k + Vector2i(x, z), []):
				if o == c or o.body and c.around > 0.0:       # it passes that one, see _drive
					continue
				var d := o.p1 - c.p1
				var m := (c.long + o.long) / 2.0 + (maxf(c.v, 1.5) + o.v) * SOON[-1] + 0.5
				if absf(d.y) > 2.5 or d.x * d.x + d.z * d.z > m * m:
					continue
				var mine := d.dot(c.d1)
				if mine < -c.long * 0.5 or o.v > 1.5 and c.v > 1.5 and (mine < -d.dot(o.d1) or mine == -d.dot(o.d1) and c.id < o.id):
					continue                 # that one looks out
				if touch(c.p1 - o.p1, c.d1, c.long / 2.0, half, o.d1, o.long / 2.0, TrafficKinds.ALL[o.kind].wide / 2.0):
					continue                 # too late: they part as they go on
				near.append(o)
	if near.is_empty():
		return false
	_look_ahead(c)
	for o in near:
		var w: float = TrafficKinds.ALL[o.kind].wide / 2.0
		var moves := o.v > 1.5
		if moves:
			_look_ahead(o)
		for i in SOON.size():
			var a: Array = c.soon[i]
			var at: Vector3 = o.soon[i][0] if moves else o.p1
			if touch(a[0] - at, a[1], c.long / 2.0, half + 0.08, o.soon[i][1] if moves else o.d1, o.long / 2.0, w):
				return true
	return false


const SOON := [0.35, 0.7, 1.05, 1.4]        ## s


func _look_ahead(c: TrafficAgent) -> void:
	if c.soon_at == time:
		return
	c.soon_at = time
	c.soon.clear()
	for t: float in SOON:
		c.soon.append(_pose_at(c, maxf(c.v, 1.5) * t))


## Where the car will be `m` metres on: [place, direction].
func _pose_at(c: TrafficAgent, m: float) -> Array:
	var a := _point(c, c.s + m - c.long * 0.19)
	var b := _point(c, c.s + m - c.long * 0.81)
	var d := a - b
	var at := (a + b) * 0.5 + c.shift
	if c.aside > 0.0:
		at += Vector3.UP.cross(d).normalized() * c.aside
	return [at, d.normalized() if d.length_squared() > 0.01 else c.d1]


func _point(c: TrafficAgent, s: float) -> Vector3:
	var l := c.link
	if s < net.length(l):
		return _behind(c, c.s - s)
	for i in 3:
		s -= net.length(l)
		var n := net.next[net.first_next[l]] if net.road[l] < 0 else (c.next if l == c.link else _way_from(c, l))
		if n < 0:
			s += net.length(l)
			break
		l = n
		if s < net.length(l):
			break
	return net.place(l, s, base.x * 38400, -base.y * 38400)


## May a car pull out to pass what stands in its lane? Not on a roundabout or a motorway, and only with nobody coming.
func _free_beside(l: int, c: TrafficAgent, gap: float) -> bool:
	if net.flags[l] & (TrafficNet.RING | TrafficNet.FAST | TrafficNet.GATE) or c.long > 9.0:
		return false
	for x in cars:
		if x == c:
			continue
		var to := x.p1 - c.p1
		if absf(to.x) > 100.0 or absf(to.z) > 100.0:
			continue
		var ahead := to.dot(c.d1)
		var off := to.dot(c.d1.cross(Vector3.UP))
		if ahead < -8.0 or absf(to.y) > 5.0:
			continue
		if x.d1.dot(c.d1) < 0.3:
			if x.v > 0.5 and ahead < 95.0 and absf(off) < 25.0 or ahead < gap + 22.0 and absf(off + 2.7) < 2.5:
				return false
		elif x.around > 0.0 and ahead < 25.0 or ahead > 0.0 and ahead < gap + 14.0 and absf(off) < 4.0:
			return false                     # somebody passes already, or stands right behind it
	return true


## The intelligent driver model (Treiber): speed up towards `want`, keep a gap of time to the car ahead.
func _follow(c: TrafficAgent, want: float, gap: float, ahead_v: float) -> float:
	var v := c.v
	var free := 1.0 - pow(v / maxf(want, 0.5), 4.0) if v <= want else -minf((v - want) * 1.2, 3.5) / c.push
	if gap > 1e5:
		return c.push * free
	if gap < 0.3:
		return -8.0 if v > 0.0 else 0.0
	var safe := GAP + maxf(0.0, v * c.headway + v * (v - ahead_v) / (2.0 * sqrt(c.push * BRAKE)))
	return maxf(c.push * (free - (safe / gap) * (safe / gap)) if free > 0.0 else minf(c.push * free, c.push * (1.0 - (safe / gap) * (safe / gap))), -8.0)


## Change of lane: because the way goes there, to get past, and back to the right.
func _lanes(l: int, c: TrafficAgent, row: Array, i: int, want: float, gap: float, ahead_v: float) -> void:
	var le := net.left[l]
	var ri := net.right[l]
	if le < 0 and ri < 0 or c.asked == l:
		return
	var end := net.length(l)
	var must := net.way_out[l] if c.goal == TrafficAgent.OUT else -1
	if must >= 0 and (must == le or must == ri):
		if _change(c, l, must, 0.5 if end - c.s < 80.0 else 1.0):
			return
		return
	if end - c.s < 40.0:
		return
	if le >= 0 and active.has(le) and c.long < 9.0 and gap < c.v * 3.0 + 12.0 and ahead_v < want - 2.0 and c.v > 6.0:
		_change(c, l, le, 1.0)
	elif ri >= 0 and active.has(ri) and c.v > 10.0 and _room(ri, c.s, c.v * 2.8, 4.0):
		_change(c, l, ri, 1.0)


func _change(c: TrafficAgent, l: int, to: int, care: float) -> bool:
	if not active.has(to):
		return false
	var s := clampf(c.s * net.length(to) / maxf(net.length(l), 1.0), 0.0, net.length(to) - 0.1)
	for x: TrafficAgent in on.get(to, []):
		if x.s > s:
			if x.s - x.long - s < 2.0 + maxf(c.v - x.v, 0.0) * 2.5 * care + c.v * 0.35 * care:
				return false
		elif s - c.long - x.s < 2.0 + maxf(x.v - c.v, 0.0) * 3.0 * care + x.v * 0.4 * care:
			return false
	c.shift += net.place(l, c.s, 0, 0) - net.place(to, s, 0, 0)
	c.turn = -1 if to == net.left[l] else 1
	on[l].erase(c)
	c.link = to
	c.s = s
	c.next = -2
	c.change_in = 4.0
	_insert(c)
	return true


func _move(l: int) -> void:
	var row: Array = on[l]
	var end := net.length(l)
	var i := 0
	while i < row.size():
		var c: TrafficAgent = row[i]
		if c.body or c.gone:
			i += 1
			continue
		if c.born:
			c.born = false
			_pose(c)
			c.p0 = c.p1
			c.d0 = c.d1
		var v := maxf(c.v + c.a * DT, 0.0)
		c.lamp = move_toward(c.lamp, 1.0 if c.a < -0.7 or v < 0.2 and c.a < 0.2 else 0.0, 0.5)
		var ds := (c.v + v) * 0.5 * DT
		c.v = v
		c.s += ds
		if c.around > 0.0 or c.aside > 0.0:
			c.around = maxf(c.around - ds, 0.0)
			var was := c.aside
			c.aside = move_toward(c.aside, c.wide_of if c.around > 0.0 else 0.0, ds * 0.5)
			c.veer = lerpf(c.veer, (c.aside - was) / maxf(ds, 0.01), 0.3)
		if c.shift != Vector3.ZERO:
			c.shift = c.shift.move_toward(Vector3.ZERO, maxf(0.14, c.v * 0.008))
		for h in range(c.holds.size() - 1, -1, -1):
			if c.holds[h][1] >= 0.0:
				c.holds[h][1] += ds
				if c.holds[h][1] > c.long + 0.5:
					_let_go(c.holds[h][0])
					c.holds.remove_at(h)
		if c.s < end:
			i += 1
			continue
		# over the end of the link
		row.remove_at(i)
		var to := c.next if net.road[l] >= 0 else net.next[net.first_next[l]]
		if to < 0 or not active.has(to):
			if to < 0 and c.far2 < 70.0 * 70.0 and net.flags[l] & TrafficNet.OUTSIDE == 0:
				# it stops at the end of its street while somebody looks
				c.s = end - 0.05
				c.v = 0.0
				row.insert(i, c)
				i += 1
				continue
			_remove(c)
			continue
		if net.road[l] < 0:
			for h: Array in c.holds:
				if h[0] == l:
					h[1] = c.s - end
			c.next = -2
		c.trail.insert(0, l)
		if c.trail.size() > 5:
			c.trail.resize(5)
		c.s -= end
		c.link = to
		if not on.has(to):
			on[to] = []
		on[to].append(c)
	if row.is_empty():
		on.erase(l)


# ---------------------------------------------------------------- places
func _poses() -> void:
	var px := here.x - base.x * WorldTile
	var pz := here.z + base.y * WorldTile
	for c in cars:
		c.p0 = c.p1
		c.d0 = c.d1
		_pose(c)
		var x := c.p1.x - px
		var z := c.p1.z - pz
		c.far2 = x * x + z * z


const WorldTile := 384.0


## All places are measured from another tile's corner from now on.
func rebase(tile: Vector2i) -> void:
	var d := Vector3((base.x - tile.x) * WorldTile, 0, -(base.y - tile.y) * WorldTile)
	if d != Vector3.ZERO:
		base = tile
		for c in cars:
			c.p0 += d
			c.p1 += d


func _pose(c: TrafficAgent) -> void:
	var half := c.long * 0.31            # half the distance of the axles
	var a := _behind(c, c.long * 0.5 - half)
	var b := _behind(c, c.long * 0.5 + half)
	c.p1 = (a + b) * 0.5 + c.shift + Vector3(0, c.lift, 0)
	var d := a - b
	if c.shift != Vector3.ZERO:
		d += -c.shift.normalized() * minf(0.14 / DT / maxf(c.v, 3.0), 0.12) * d.length()
	if c.aside > 0.0:
		var left := Vector3.UP.cross(d).normalized()
		c.p1 += left * c.aside
		d += left * c.veer * d.length()
	if d.length_squared() > 0.01:
		c.d1 = d.normalized()


## Do two rectangles on the ground overlap? `o`: middle of the first from the middle of the second; directions, half lengths and widths.
static func touch(o: Vector3, da: Vector3, la: float, wa: float, db: Vector3, lb: float, wb: float) -> bool:
	var p := Vector2(o.x, o.z)
	var a := Vector2(da.x, da.z).normalized()
	var b := Vector2(db.x, db.z).normalized()
	var c := absf(a.dot(b))
	var s := absf(a.cross(b))
	return absf(p.dot(a)) < la + lb * c + wb * s and absf(p.cross(a)) < wa + lb * s + wb * c \
			and absf(p.dot(b)) < lb + la * c + wa * s and absf(p.cross(b)) < wb + la * s + wa * c


## The place `m` metres behind the front of a car, on the links it came by.
func _behind(c: TrafficAgent, m: float) -> Vector3:
	var s := c.s - m
	var l := c.link
	var ox := base.x * 38400
	var oz := -base.y * 38400
	for k in c.trail:
		if s >= 0.0:
			break
		l = k
		s += net.length(k)
	return net.place(l, s, ox, oz)       # before the first link: straight on backwards
