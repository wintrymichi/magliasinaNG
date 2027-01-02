class_name TankMover
extends Mover
## How the tank moves: 56 tonnes on fourteen sprung wheels, two tracks that bite into the ground, a diesel that drives both and a steering
## gear that makes one run faster than the other. It drives the game's one body (Car.wings).
##
## Every road wheel presses its piece of track on the ground. That piece is a brush, as in Tyre: a small slip stretches it, a
## larger one makes it slide. So the tank holds on a slope, scrubs sideways when it turns, and a turn on the spot needs real force.
## Idlers and sprockets feel the ground too: with them it climbs steps.

const SUBSTEPS := 4
const G := 9.81
const POWER := 880000.0                 ## W at the ground
const PULL := 340000.0                   ## N, both tracks, at a crawl
const TOP := 20.0                        ## m/s
const TOP_BACK := 8.5
const BRAKES := 430000.0                 ## N
const STEER := 400000.0                  ## N that the steering gear gives to each track, one way and the other
const STEER_STIFF := 800000.0            ## N per m/s
const SPIN := 1.15                       ## rad/s on the spot
const SIDE_G := 7.5                      ## m/s2 in a bend, asked for at the most
const TRACK_KG := 3500.0                 ## what a track weighs for its drive, with all that turns with it
const REACH := 0.424                     ## m, from a road wheel's axle to the ground
const UP := 0.30                         ## m, how far a road wheel goes up, and down
const DOWN := 0.13
const SPRING := 302000.0                 ## N/m, a road wheel
const BUMP := 24000.0                    ## Ns/m
const REBOUND := 34000.0
const STOP := 1600000.0                  ## N/m at the end of the travel
const END_REACH := 0.385                 ## from the axle of idler and sprocket
const END_UP := 0.35                     ## m, how high above its axle the idler still finds an edge: the track climbs it
const END_FAN: Array[float] = [0.0, 0.20, 0.35]                    ## looked at ahead of the idler, behind the sprocket
const END_SPRING := 800000.0
const BITE := 22.0                       ## N per m of stretch, for each N of load
const DAMP := 1.1
const ACROSS := 0.55                     ## grip to the side, of that along the track
const FAN: Array[float] = [0.0, 0.22, -0.22]
const CRUSHED := 16                      ## collision layer of what the tank drives over (TankCrush)
const GEARS: Array[float] = [2.6, 4.6, 7.2, 10.6, 15.0, 20.5]       ## m/s at full revs
## The lower hull is shorter than the tracks: an edge meets them first.
const BOXES := [[Vector3(3.56, 0.50, 5.50), Vector3(0, 0.87, 0)], [Vector3(3.56, 0.42, 7.10), Vector3(0, 1.33, 0)], [Vector3(2.5, 0.72, 4.3), Vector3(0, 1.90, 0.55)]]

## A wheel on its piece of track.
class Station:
	var at := Vector3.ZERO               ## the axle at rest, in the hull's axes
	var side := 0                        ## 0 left, 1 right
	var road := true                     ## it has a spring; not the idler and the sprocket
	var lift := 0.0                      ## m above its place at rest
	var load := 0.0
	var point := Vector3.ZERO            ## of the ground, from the body's origin in the scene's axes
	var normal := Vector3.UP
	var ground := "default"
	var stretch := Vector2.ZERO          ## along, across (m)
	var slid := Vector2.ZERO             ## m/s of the track over the ground

var car: Car
var gas := 0.0
var brake := 0.0
var steer := 0.0                         ## + to the right
var hold := 0.0                          ## the parking brake
var belts := PackedFloat32Array([0, 0])  ## m/s, left and right, forwards +
var run := PackedFloat32Array([0, 0])    ## m, for the drawing
var lift := PackedFloat32Array()         ## of the road wheels, for the drawing
var thrust := 0.0                        ## what the engine gives, -1 to 1, after its lag
var back := false                        ## it reverses
var grounded := 0                        ## stations on the ground
var scrub := 0.0                         ## m/s that the tracks slide over the ground, for the sound
var stations: Array[Station] = []
var engine: CarEngine
var _had: Array[Tyre] = []
var _had_engine: CarEngine
var _shown: Array[Tyre] = []             ## two ends of each track, for sounds, dust and marks
var _rays: Array[PhysicsRayQueryParameters3D] = []


func _init(s: CarSpec) -> void:
	rolls = true
	engine = CarEngine.new(s)
	for side in 2:
		for k in 9:
			var st := Station.new()
			st.side = side
			var x := TankBody.TRACK_X * (-1.0 if side == 0 else 1.0)
			if k == 7:
				st.at = Vector3(x, TankBody.IDLER.y, TankBody.IDLER.x)
				st.road = false
			elif k == 8:
				st.at = Vector3(x, TankBody.SPROCKET.y, TankBody.SPROCKET.x)
				st.road = false
			else:
				st.at = Vector3(x, TankBody.ROAD_Y, TankBody.ROAD_Z[k])
			stations.append(st)
	lift.resize(14)
	for i in 4:
		var w := Tyre.new()
		w.hub = Vector3(TankBody.TRACK_X * (-1.0 if i % 2 == 0 else 1.0), 0.8, -2.0 if i < 2 else 2.0)
		w.radius = TankBody.ROAD_R
		_shown.append(w)


func take(c: Car) -> void:
	car = c
	_had = c.wheels
	_had_engine = c.engine
	c.fly(self, c.spec if c.spec.kind == "tank" else Garage.find("Carro armato"), BOXES)
	c.wheels = _shown
	c.engine = engine
	c.collision_mask |= Car.LOOSE | Car.FIXED
	c.placed.connect(reset)
	_rays.clear()
	for i in FAN.size():
		var q := PhysicsRayQueryParameters3D.new()
		q.exclude = [c.get_rid()]
		q.collision_mask = Car.GROUND | CRUSHED
		_rays.append(q)
	reset()


func leave() -> void:
	car.placed.disconnect(reset)
	car.wheels = _had
	car.engine = _had_engine


func reset() -> void:
	belts.fill(0.0)
	thrust = 0.0
	back = false
	for st in stations:
		st.stretch = Vector2.ZERO
		st.lift = 0.0
		st.load = 0.0


func step(c: Car, dt: float) -> void:
	var xf := c.global_transform
	var fwd := -xf.basis.z
	c.speed = c.linear_velocity.dot(fwd)
	_ground(c, xf, dt)
	_drive(c, xf, dt)
	_engine(dt)
	_tell(c)


# ---------------------------------------------------------------- springs
func _ground(c: Car, xf: Transform3D, dt: float) -> void:
	var space := c.get_world_3d().direct_space_state
	var up := xf.basis.y
	var ahead := -xf.basis.z
	grounded = 0
	for k in stations.size():
		var st := stations[k]
		var reach := REACH if st.road else END_REACH
		var high := UP if st.road else END_UP
		var low := DOWN if st.road else 0.0
		var axle := xf.basis * st.at
		var best := INF                       # m from the axle at rest down to where the axle is now
		var hit := {}
		for i in FAN.size():
			var d := FAN[i] if st.road else END_FAN[i] * signf(-st.at.z)
			var q := _rays[i]
			q.from = xf.origin + axle + ahead * d + up * high
			q.to = q.from - up * (high + low + reach)
			var h := space.intersect_ray(q)
			if h:
				var l: float = (q.from - h.position).dot(up) - high - sqrt(reach * reach - d * d)
				if l < best:
					best = l
					hit = h
		if hit.is_empty() or best > low:
			st.load = 0.0
			st.stretch = Vector2.ZERO
			st.lift = move_toward(st.lift, -low, dt * 2.5)
			if st.road:
				lift[k % 9 + st.side * 7] = st.lift
			continue
		var was := st.lift
		st.lift = clampf(-best, -low, high)
		var rate := clampf((st.lift - was) / dt, -5.0, 5.0)
		st.point = hit.position - xf.origin
		st.normal = hit.normal if hit.normal.dot(up) > 0.55 else up
		if c.ground_of.is_valid():
			st.ground = c.ground_of.call(hit.collider, hit.position)
		var f := 0.0
		if st.road:
			f = SPRING * (st.lift + DOWN) + (BUMP if rate > 0.0 else REBOUND) * rate
			f += maxf(st.lift - UP * 0.75, 0.0) * STOP
			lift[k % 9 + st.side * 7] = st.lift
		else:
			f = END_SPRING * st.lift + 40000.0 * maxf(rate, 0.0)
		st.load = clampf(f * st.normal.dot(up), 0.0, 320000.0)
		if st.load > 0.0:
			grounded += 1
			c.apply_force(st.normal * st.load, st.point)


# ---------------------------------------------------------------- tracks
func _drive(c: Car, xf: Transform3D, dt: float) -> void:
	var mean := (belts[0] + belts[1]) / 2.0
	# the brake pedal reverses once it stands, as in the cars
	if gas > 0.05:
		if back and mean > -0.6 or not back:
			back = false
	elif brake > 0.05 and absf(mean) < 0.5:
		back = true
	elif brake < 0.05 and absf(mean) < 0.3:
		back = false
	var push := (-brake if back else gas) if gas < 0.05 or not back else 0.0
	car.shove = push
	var stop := maxf(hold, (gas if back else brake))
	thrust = move_toward(thrust, push, dt * (1.1 if absf(push) > absf(thrust) else 5.0))
	var top := TOP_BACK if thrust < 0.0 else TOP
	var pull := minf(PULL, POWER / maxf(absf(mean), 0.5)) * thrust * (1.0 - smoothstep(top * 0.94, top * 1.02, mean * signf(thrust)))
	var v := c.linear_velocity
	var fast := absf(c.speed)
	var turn := steer * minf(SPIN, SIDE_G / maxf(fast, 0.1)) * (-1.0 if back and mean < -0.3 else 1.0)
	var apart := turn * TankBody.TRACK_X * 2.0          # m/s that the left track must be faster
	var idle := absf(push) < 0.02 and stop < 0.02
	if idle and absf(mean) < 0.6:
		stop = 0.35                                # it stands without a foot on the brake
	var com := xf.basis * c.center_of_mass
	var wet := Tyre.wet
	var ahead: Array[Vector3] = []
	var side: Array[Vector3] = []
	var vel: Array[Vector2] = []
	var most: Array[float] = []
	var total: Array[Vector2] = []
	var roll := [0.0, 0.0]
	for st in stations:
		var f := (-xf.basis.z).slide(st.normal).normalized()
		var s := f.cross(st.normal)
		ahead.append(f)
		side.append(s)
		total.append(Vector2.ZERO)
		if st.load <= 0.0:
			vel.append(Vector2.ZERO)
			most.append(0.0)
			continue
		var q := v + c.angular_velocity.cross(st.point - com)
		vel.append(Vector2(q.dot(f), q.dot(s)))
		var g: Array = Tyre.GROUND.get(st.ground, Tyre.GROUND["default"])
		# links bite into soft ground and slide on hard one: less apart than tyres
		most.append(lerpf(g[0], 0.80, 0.6) * (1.0 - 0.25 * wet) * st.load)
		roll[st.side] += st.load * (0.025 + 0.9 * g[1])
	var h := dt / SUBSTEPS
	scrub = 0.0
	for n in SUBSTEPS:
		var ground := [0.0, 0.0]
		for i in stations.size():
			if most[i] <= 0.0:
				continue
			var st := stations[i]
			var slip := Vector2(belts[st.side] - vel[i].x, -vel[i].y)
			st.stretch += slip * h
			var k := st.load * BITE
			var f := st.stretch * k + slip * st.load * DAMP
			var over := Vector2(f.x, f.y / ACROSS).length() / most[i]
			if over > 1.0:
				f /= over
				st.stretch = f / k
				st.slid = slip
			else:
				st.slid = Vector2.ZERO
			total[i] += f
			ground[st.side] += f.x
		var gear := clampf((apart - (belts[0] - belts[1])) * STEER_STIFF, -STEER, STEER)
		for s in 2:
			var b: float = belts[s] + (pull / 2.0 + (gear if s == 0 else -gear) - ground[s]) / TRACK_KG * h
			# brakes and what it takes to roll hold the track, or let it go on at the speed of the turn
			var rest := apart / 2.0 * (1.0 if s == 0 else -1.0)
			b = move_toward(b, rest, (stop * BRAKES / 2.0 + roll[s]) / TRACK_KG * h)
			belts[s] = clampf(b, -24.0, 24.0)
	for i in stations.size():
		if most[i] > 0.0:
			var f := total[i] / SUBSTEPS
			c.apply_force(ahead[i] * f.x + side[i] * f.y, stations[i].point)
			scrub += stations[i].slid.length() / stations.size()
	for s in 2:
		run[s] = fposmod(run[s] + belts[s] * dt, 10000.0)
	c.apply_central_force(-v * v.length() * 5.0)


# ---------------------------------------------------------------- the engine as it is heard
func _engine(dt: float) -> void:
	var v := maxf(absf(belts[0]), absf(belts[1]))
	var e := engine
	if e.gear < 1 or back:
		e.gear = 1
	var r := v / GEARS[e.gear - 1]
	if r > 0.97 and e.gear < GEARS.size():
		e.gear += 1
		e.shifted.emit(e.gear, false)
	elif e.gear > 1 and v < GEARS[e.gear - 2] * 0.62:
		e.gear -= 1
		e.shifted.emit(e.gear, true)
	r = v / GEARS[e.gear - 1]
	var work := maxf(absf(thrust), absf(steer) * 0.75)
	var s := e.spec
	var to := maxf(lerpf(s.idle, s.limit * 0.97, r), lerpf(s.idle, 1500.0, work))
	e.rpm = lerpf(e.rpm, to, 1.0 - exp(-dt * 4.0))
	e.throttle = clampf(work * 0.9 + 0.1 * r, 0.0, 1.0)
	e.load = e.throttle
	e.boost = move_toward(e.boost, work, dt * 0.8)


## The two ends of each track as if they were tyres, for all who only look at wheels.
func _tell(c: Car) -> void:
	for i in 4:
		var w := _shown[i]
		var s := i % 2
		var st := stations[s * 9 + (1 if i < 2 else 5)]
		w.contact = st.load > 0.0
		w.ground = st.ground
		w.point = st.point if w.contact else c.global_basis * (w.hub - Vector3(0, 0.8, 0))
		w.normal = st.normal
		w.load = st.load / 12.0                 # as heavy as a car's wheel: sounds and dust are made for those
		w.spin = belts[s] / w.radius
		w.slide = st.slid
		w.slip = 1.4 if st.slid.length() > 0.8 else 0.0
		w.angle = fposmod(w.angle + w.spin / Engine.physics_ticks_per_second, TAU)


## Nm and N at once: the gun throws the tank back.
func kick(way: Vector3, at: Vector3, ns: float) -> void:
	car.apply_impulse(-way * ns, at - car.global_position)
