class_name BikeMover
extends Mover
## How a motorbike moves. It drives the game's one body (Car.wings) in place of four wheels: two round tyres, a fork and a swing arm,
## gyroscopes, and a rider who weighs, moves and holds the bars.
##
## Nothing keeps it upright but what keeps a real one: the front tyre. To lean it the rider steers the other way for a moment,
## and the force at the road turns bike and rider over; in the bend that force holds the lean. So when the front slides it lies
## down, and when a sliding rear grips again it throws the rider off. A wheelie is the drive force times the height of the centre of
## mass, a stoppie the same with the front brake. Below walking pace the feet help. All forces act where the tyres touch.

enum { RIDES, DOWN }

const SUBSTEPS := 4
const HOLDS := 300.0                     ## Nm, what the rider's body does for the balance at speed, with the help
const CATCHES := 650.0                   ## Nm, with the help, against a bike that swings round
const RIDER_BOX := 3                     ## in boxes()
const PEGS_BOX := 4
const FAN: Array[float] = [0.0, 0.10, -0.10, 0.19, -0.19, 0.25]
const LOCK := 0.62                       ## rad, of the bars
const TIGHT := 2.3                       ## m, radius of the tightest turn
const G := 9.81
const MOVES_Z := 0.23                    ## m that the rider can move to the back or the front
const MOVES_X := 0.11                    ## and hang off to the inside
const ARM := 0.42                        ## m, rider's mass over the common centre
const STIFF := 52.0                      ## how fast the lean follows what the rider wants: 1/s2, 1/s
const DAMP := 12.5
const HELPS_REAR := 0.35                 ## of what the rear does not do yet, the part that the front does meanwhile
const YAW_DAMP := 3.5                    ## 1/s
const WHEELIE := 0.58                    ## rad that the help holds with the weight all the way back
const STOPPIE := 0.50
const LIES := 1.12                       ## rad of lean from which nobody saves it
const KNOCK := 4.5                       ## m/s of a blow that throws the rider off

## The bike fell: why (for the player), and the speed the rider had.
signal fell(why: String, velocity: Vector3)

var spec: BikeSpec
var state := RIDES
var aid := true                          ## the rider's help: how far up a wheelie and a stoppie go, how far over the lean
var tilt := 0.0                          ## what the rider wants: weight all the way back 1, to the front -1
var engine: CarEngine
var wheels: Array[Tyre] = []             ## 0 in front, 2 at the back; 1 and 3 stay in the air, for all who ask for four
var lean := 0.0                          ## rad, + to the right
var lean_rate := 0.0
var want := 0.0                          ## the lean the rider goes for now
var nose := 0.0                          ## rad, pitch over the ground: + the front is up
var nose_rate := 0.0
var bars := 0.0                          ## rad, + to the right
var rider := Vector3.ZERO                ## where the rider has moved: x to the right, y up, z to the back (m)
var feet := 1.0                          ## 1: a foot is on the ground
var tuck := 0.0                          ## behind the screen
var wheelie := false                     ## the front wheel is up, or the rear one
var stoppie := false
var up_s := 0.0                          ## seconds of it so far
var air_s := 0.0                         ## both are up
var pegs_touch := 0.0                    ## 0-1
var wobble := 0.0                        ## rad, of the bars, after a front that lands crooked
var clutch_trick := 0.0                  ## s: the rider pulls the clutch to lift the front
var _had: Array[Tyre] = []
var _side_f := 0.0                       ## N to the side that the two tyres have to give
var _side_r := 0.0
var _rider_v := Vector3.ZERO
var _want_rate := 0.0
var _wobble_v := 0.0
var _flat := 1.0                         ## cos of the angle between the spring and the ground's normal, per wheel: see _springs
var _tops: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var _struts: Array[Vector3] = [Vector3.DOWN, Vector3.DOWN]
var _squat: Array[Vector3] = [Vector3.UP, Vector3.UP]
var _slope := Vector3.UP
var _last_hit := 0.0
var _steady := 0.0                       ## s since it was put down: no fall in the first moments
var _rpm_was := 0.0
var _trick_wait := 0.0
var _high := 0.0                         ## how far up the front was a moment ago, for the word about a fall


func _init(s: BikeSpec) -> void:
	spec = s
	engine = CarEngine.new(s)
	for i in 4:
		var w := BikeTyre.new()
		var a := i / 2
		w.radius = spec.tyres[a]
		w.cross = spec.round_r[a]
		w.inertia = spec.spins[a]
		w.spring = spec.spring[a]
		w.bump = spec.bump[a]
		w.rebound = spec.rebound[a]
		w.grip = spec.grip * (1.0 if a == 0 else spec.rear_grip)
		w.share = 1.0 if i == 2 else 0.0
		w.steers = i == 0
		wheels.append(w)
	var b := spec.wheelbase / 2.0
	_struts = [Vector3(0, -cos(spec.rake), -sin(spec.rake)), Vector3.DOWN]
	# the pull of the chain holds the rear up against the squat
	_squat = [-_struts[0], Vector3(0, 1.0, 0.24).normalized()]
	for a in 2:
		var w := wheels[a * 2]
		var at := Vector3(0, w.radius, -b if a == 0 else b)       # of the axle at rest
		var share := 0.5 + (spec.com.z if a == 1 else -spec.com.z) / spec.wheelbase
		var press := spec.mass * G * share * (cos(spec.rake) if a == 0 else 1.0)
		var sag := clampf((press - spec.preload_n[a]) / w.spring, 0.008, spec.give[a] * 0.6)
		_tops[a] = at - _struts[a] * (spec.give[a] - sag)
		w.hub = _tops[a]
		w.length = spec.give[a] - sag
	for i: int in [1, 3]:
		wheels[i].hub = wheels[i - 1].hub
		wheels[i].length = wheels[i - 1].length
	reset()


## What collides: the body, the wheels, the bars, the rider; the last only on a bike that lies.
static func boxes() -> Array:
	return [[Vector3(0.24, 0.50, 1.25), Vector3(0, 0.62, 0.05)], [Vector3(0.10, 0.34, 1.90), Vector3(0, 0.42, 0)],
			[Vector3(0.62, 0.06, 0.06), Vector3(0, 1.02, -0.40)], [Vector3(0.40, 0.60, 0.34), Vector3(0, 1.22, 0.12)],
			[Vector3(0.50, 0.06, 0.20), Vector3(0, 0.36, 0.15)]]


## Takes the game's body over. What it had for wheels is given back with leave().
func take(car: Car) -> void:
	_had = car.wheels
	car.fly(self, spec, boxes())
	car.wheels = wheels
	car.engine = engine
	car.placed.connect(_placed.bind(car))
	_lay_down(car, false)


func leave(car: Car) -> void:
	car.placed.disconnect(_placed)
	car.wheels = _had
	car.physics_material_override.friction = 0.35


func _placed(car: Car) -> void:
	reset()
	_lay_down(car, false)


## The bike without its rider slides on its side; or it stands again.
func _lay_down(car: Car, down: bool) -> void:
	car._ride_shapes[RIDER_BOX].set_deferred("disabled", down)
	car._ride_shapes[PEGS_BOX].set_deferred("disabled", not down)
	car.physics_material_override.friction = 0.42 if down else 0.15
	car.mass = spec.mass - (BikeSpec.RIDER if down else 0.0)
	car.center_of_mass = spec.com - (Vector3(0, 0.14, 0) if down else Vector3.ZERO)
	car.inertia = spec.inertia * (Vector3(0.6, 0.85, 0.5) if down else Vector3.ONE)


func reset() -> void:
	state = RIDES
	rolls = true
	for v: String in ["lean", "lean_rate", "want", "nose", "nose_rate", "bars", "tuck", "up_s", "air_s", "pegs_touch", "wobble", "clutch_trick", "_want_rate", "_wobble_v", "_last_hit", "_steady", "_high"]:
		set(v, 0.0)
	rider = Vector3.ZERO
	_rider_v = Vector3.ZERO
	feet = 1.0
	wheelie = false
	stoppie = false
	_slope = Vector3.UP
	_rpm_was = engine.rpm


## Of the axle now, in the bike's axes.
func axle(a: int) -> Vector3:
	return _tops[a] + _struts[a] * wheels[a * 2].length


## The road's normal under it.
func slope() -> Vector3:
	return _slope


func speed_now(car: Car) -> float:
	return car.linear_velocity.length()


func front() -> BikeTyre:
	return wheels[0]


func rear() -> BikeTyre:
	return wheels[2]


# ---------------------------------------------------------------- every physics step
func step(car: Car, dt: float) -> void:
	_steady += dt
	var xf := car.global_transform
	var b := xf.basis
	var v := car.linear_velocity
	var w := car.angular_velocity
	var ahead := Vector3(-b.z.x, 0, -b.z.z)
	# standing on a wheel the nose points at the sky: what is ahead is then what the belly looks at
	ahead = ahead.normalized() if ahead.length() > 0.2 else Vector3(-b.y.x, 0, -b.y.z).normalized() * signf(-b.z.y)
	car.speed = v.dot(ahead)
	lean = asin(clampf(-b.x.y, -1.0, 1.0))
	if b.y.y < 0.0:
		lean = signf(lean) * PI - lean
	lean_rate = w.dot(ahead)
	_springs(car, xf, dt)
	if state == DOWN:
		_lie(car, dt)
		return
	var f := front()
	var r := rear()
	if f.contact or r.contact:
		_slope = _slope.lerp(((f.normal if f.contact else Vector3.ZERO) + (r.normal if r.contact else Vector3.ZERO)).normalized(), minf(dt * 15.0, 1.0)).normalized()
	nose = asin(clampf(-b.z.dot(_slope), -1.0, 1.0))
	nose_rate = w.dot(b.x)
	_tricks(dt, f, r, car)
	_high = maxf(nose, _high - dt * 0.6)
	_move_rider(car, dt, ahead)

	var com := b * car.center_of_mass
	var side := ahead.cross(Vector3.UP)
	var shift := b * (rider * (BikeSpec.RIDER / spec.mass))
	var n_all := f.load + r.load
	# where the line between the two tyres is, under the centre of mass
	var under := com - Vector3(0, spec.com.y, 0)
	if n_all > 1.0:
		under = (f.point * f.load + r.point * r.load) / n_all
	var out := (com + shift - under).dot(side)
	var high := maxf((com - under).y, 0.25)
	_aim(car, dt, f, r)
	var turn_over := STIFF * (want - lean) + DAMP * (_want_rate - lean_rate)     # rad/s2 that the rider wants
	var push := (n_all * out - spec.inertia.z * turn_over) / high               # N to the side at the road for it
	var fore := push
	if f.contact and r.contact:
		# the front's share of it; the rear follows when the bike turns, and turning faster than the bend is held back
		var back := (com - r.point).dot(ahead) / spec.wheelbase
		var turns := push / spec.mass / maxf(car.speed, 3.0)
		fore = push * back + (push * (1.0 - back) - r.force.y) * HELPS_REAR
		fore += (turns + w.y) * YAW_DAMP * spec.inertia.y / spec.wheelbase * smoothstep(3.0, 8.0, car.speed)
	_side_f = fore
	_side_r = push - fore if r.contact else 0.0
	_steer(car, dt, f, fore, v, w, com, ahead)

	# ------------ engine, brakes and tyres in small steps
	var pedals := _hands(car, dt, f, r, com + shift, high, ahead)
	var h := dt / SUBSTEPS
	var along: Array[Vector3] = []
	var across: Array[Vector3] = []
	var vel: Array[Vector2] = []
	var two: Array[BikeTyre] = [f, r]
	for t in two:
		var d := t.normal.cross(b.x).normalized()
		if t.steers:
			d = d.rotated(t.normal, -t.steer)
		var s := d.cross(t.normal)
		var p := v + w.cross(t.point - com)
		along.append(d)
		across.append(s)
		vel.append(Vector2(p.dot(d), p.dot(s)))
	var total: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO]
	var spins := Vector2(f.spin, r.spin)
	car.abs_on = false
	car.tc_on = false
	car.esc = 0.0
	var e := engine
	e.open = car.handbrake > 0.3 or clutch_trick > 0.0
	e.keep = wheelie or stoppie or lift_wanted(car) or absf(lean) > 0.7
	e.clutch = move_toward(e.clutch, car.clutch, dt * (14.0 if car.clutch > e.clutch else 7.0 if lift_wanted(car) else 3.5))
	e.slipping = car.gas > 0.1 and absf(e.rpm_in(e.gear, car.speed / r.radius)) < spec.idle * 1.3 and not lift_wanted(car)
	e.holds_on = INF
	e.holds_back = INF
	if aid and not car.drift:
		# a clutch that gives way before the rear tyre does: shifts down in a bend, and the flywheel after a shift up
		var room := _spare(r, _side_r) * r.radius
		e.holds_back = maxf(room - pedals.z, 0.0)
		e.holds_on = room if car.traction_aid else INF
	for k in SUBSTEPS:
		e.throttle = pedals.x
		if car.traction_aid and not car.drift and r.contact and r.spin * r.radius > absf(car.speed) + 0.5 and r.slip > 1.0:
			e.throttle *= clampf(1.0 - (r.slip - 1.0) * 1.3, 0.0, 1.0)
			car.tc_on = pedals.x > 0.1
		var t := e.step(h, r.spin, 1.0 / r.inertia)
		for a in 2:
			var brake: float = pedals.y if a == 0 else pedals.z
			if car.abs_aid and two[a].slip > 0.95 and absf(car.speed) > 1.5 and not (a == 1 and car.handbrake > 0.3 and not (aid and absf(lean) > 0.35)):
				brake *= clampf(1.0 - (two[a].slip - 0.95) * 2.2, 0.0, 1.0)
				car.abs_on = car.abs_on or brake > 20.0 and two[a].contact
			total[a] += two[a].step(h, vel[a], t if a == 1 else 0.0, brake)
	var ground := Vector3.ZERO
	for a in 2:
		var t := two[a]
		t.angle = fposmod(t.angle + t.spin * dt, TAU)
		t.force = total[a] / SUBSTEPS
		if t.contact:
			var q := t.normal * t.load + along[a] * t.force.x + across[a] * t.force.y
			ground += q
			car.apply_force(q, t.point)
	e.update(dt, r.spin if not wheelie else car.speed / r.radius, r.slip < 1.3, pedals.y / maxf(spec.brakes.x, 1.0))

	# ------------ what turns it besides the road: rider, feet, gyroscopes, crank
	var turn := -shift.cross(ground)
	turn += _rider_v_change * ARM * BikeSpec.RIDER
	turn += _balance(car, dt, f, r, turn_over, n_all * out - (across[0] * f.force.y + across[1] * r.force.y).dot(side) * high, ahead)
	var gyro := -b.x * (f.spin * f.inertia + r.spin * r.inertia)
	turn -= w.cross(gyro)
	turn += b.x * ((f.spin - spins.x) / dt * f.inertia + (r.spin - spins.y) / dt * r.inertia)
	turn += b.x * clampf((e.rpm - _rpm_was) * PI / 30.0 / dt, -6000.0, 6000.0) * spec.engine_inertia
	_rpm_was = e.rpm
	car.apply_torque(turn)
	var wind := spec.drag * lerpf(1.0, spec.drag_tucked, tuck) * v.length()
	car.apply_force(-v * wind, com + b.y * 0.08)
	_watch(car, dt, ahead)


## The springs, as Car._suspension, but the wheel may lean and the bike stand on one wheel: the rays go down in the wheel's own
## plane, and the force at the road is the one that holds the spring in balance, with what the tyre pushes sideways and along.
func _springs(car: Car, xf: Transform3D, dt: float) -> void:
	var space := car.get_world_3d().direct_space_state
	var b := xf.basis
	for a in 2:
		var w: BikeTyre = wheels[a * 2]
		var k := b * _struts[a]
		var top := b * _tops[a]
		var plane := b.x
		if a == 0:
			plane = plane.rotated(b * -_struts[0], -bars)
		var down := (-w.normal).slide(plane)
		down = down.normalized() if down.length() > 0.3 and w.contact else (Vector3.DOWN.slide(plane).normalized() if absf(plane.y) < 0.95 else -b.y)
		var on := maxf(k.dot(down), 0.3)
		var roll := plane.cross(down)                     # the way it rolls: z of the wheel, forwards
		if roll.dot(-b.z) < 0.0:
			roll = -roll
		var most: float = spec.give[a]
		var centre := top + k * w.length
		var before := w.length
		var best := INF
		var hit := {}
		var q := car._rays[a]
		for d in FAN:
			if car.speed < 0.0:
				d = -d
			q.from = xf.origin + centre + roll * d - down * 0.15
			q.to = q.from + down * (w.radius + most + 0.25)
			var h := space.intersect_ray(q)
			if h.is_empty():
				continue
			var tilt := maxf(absf((h.normal as Vector3).dot(down)), 0.45)
			var reach := sqrt(w.radius * w.radius - d * d) + w.cross * (1.0 / tilt - 1.0) * (1.0 if d == 0.0 else 0.0)
			if d != 0.0 and h.normal.y > 0.9:
				reach += w.cross * (1.0 / tilt - 1.0)
			var l: float = w.length + ((h.position - xf.origin - centre).dot(down) - reach) / on
			if l < best - (0.0 if d == 0.0 else 0.0005):
				best = l
				hit = h
		best -= w.bumps(dt, car.speed)
		w.contact = best <= most
		if not w.contact:
			w.length = minf(before + 1.6 * dt, most)
			w.compression = most - w.length
			w.load = 0.0
			w.normal = Vector3.UP if absf(b.y.y) > 0.3 else w.normal
			w.camber = 0.0
			w.point = top + k * w.length + down * w.radius
			continue
		var n: Vector3 = hit.normal if (hit.normal as Vector3).dot(down) < -0.4 else -down
		w.normal = n
		w.camber = asin(clampf(-plane.dot(n), -1.0, 1.0))
		w.length = clampf(best, -0.10, most)
		w.compression = most - w.length
		w.point = top + k * w.length + down * (w.radius - w.cross) - n * w.cross
		var rate := clampf((before - w.length) / dt, -4.0, 4.0)
		var s := w.spring * w.compression + spec.preload_n[a] * minf(w.compression / 0.01, 1.0) + (w.bump if rate > 0.0 else w.rebound) * rate
		if w.length < 0.02:
			s += (0.02 - w.length) * 130000.0 * (1.0 if rate > -0.1 else 0.4)      # the rubber stop swallows most of it
		# N: along the spring, the road's push and the tyre's force together are the spring's force
		var hold := b * _squat[a]
		var ahead := n.cross(plane).normalized()
		var per := ahead * w.force.x + ahead.cross(n) * w.force.y
		per = per / w.load if w.load > 50.0 else Vector3.ZERO
		w.load = clampf(s / clampf(n.dot(hold) + per.limit_length(1.4).dot(hold), 0.45, 1.6), 0.0, 12000.0)
		if car.ground_of.is_valid():
			w.ground = car.ground_of.call(hit.collider, hit.position)


func _tricks(dt: float, f: BikeTyre, r: BikeTyre, car: Car) -> void:
	var was := wheelie or stoppie
	var moves := car.speed > 1.5
	wheelie = r.contact and not f.contact and moves and nose > 0.05
	stoppie = f.contact and not r.contact and moves and nose < -0.03
	up_s = (up_s + dt if was else 0.0) if wheelie or stoppie else 0.0
	air_s = air_s + dt if not f.contact and not r.contact else 0.0


## Does the rider want the front up?
func lift_wanted(car: Car) -> bool:
	return tilt > 0.3 and car.gas > 0.25


var _rider_v_change := Vector3.ZERO      ## of the rider, as an arm for the turning that this gives the bike

## The rider's weight: back for a wheelie, forward for a stoppie, and a little to the inside of the bend. Arms and legs are a spring,
## and who throws the weight back pulls the front up when the arms are stretched.
func _move_rider(car: Car, dt: float, ahead: Vector3) -> void:
	var v := car.speed
	var hang := smoothstep(8.0, 18.0, v)
	# standing on the pegs for a stoppie and for a pull at the bars
	var to := Vector3(clampf(want / 0.8, -1.0, 1.0) * MOVES_X * hang, -0.03 * absf(want) * hang + 0.10 * absf(tilt), tilt * MOVES_Z)
	tuck = move_toward(tuck, 1.0 if v > 28.0 and car.gas > 0.8 and absf(tilt) < 0.2 and absf(want) < 0.25 else 0.0, dt * 2.5)
	to.y -= 0.10 * tuck
	to.z -= 0.05 * tuck
	var acc := ((to - rider) * 190.0 - _rider_v * 17.0).limit_length(14.0)
	_rider_v += acc * dt
	rider += _rider_v * dt
	# a push on the bike against the one on the rider, ARM over the centre: turning about x and z
	var b := car.global_basis
	_rider_v_change = b.y.cross(-(b.x * acc.x + b.z * acc.z))
	feet = move_toward(feet, 1.0 if v < 1.6 and absf(lean) < 0.5 else 0.0, dt * 5.0)


## Which lean the rider goes for.
func _aim(car: Car, dt: float, f: BikeTyre, r: BikeTyre) -> void:
	var v := maxf(car.speed, 0.0)
	var most := spec.max_lean
	if aid:
		# who feels the road does not lean farther than it holds
		var g := minf(f.grip_now() if f.contact else r.grip_now(), r.grip_now() if r.contact else f.grip_now())
		most = minf(most, atan(g * 0.86))
		if car.brake > 0.1:
			most *= 1.0 - 0.18 * car.brake
	else:
		most += 0.06
	# a bike that is being braked must be up again before it stands
	var soon := maxf(v - car.brake * 3.0, 0.0) if aid else v
	most = minf(most, atan(soon * soon / (G * (TIGHT + 1.1 if aid else TIGHT))))
	if wheelie:
		most = minf(most, 0.30)
	elif stoppie and aid:
		most = minf(most, 0.15)
	var to := car.steer * most
	var rate := spec.roll_rate * lerpf(1.0, 0.55, clampf((v - 12.0) / 45.0, 0.0, 1.0))
	# a smooth way there, as fast as an arm can push. Laid over faster than it falls, the bike would leave the ground
	var light := smoothstep(0.1, 0.5, (f.load + r.load) / (spec.mass * G)) if not wheelie and not stoppie else 1.0
	var left := to - want
	rate = minf(rate, sqrt((6.0 if absf(to) > absf(want) else 12.0) * absf(left)))      # a lean takes as long to stop as to begin
	var go := clampf(left * 5.0, -rate, rate)
	_want_rate = move_toward(_want_rate, go * light, dt * (8.5 if absf(go) > absf(_want_rate) and go * want >= 0.0 else 13.0))
	want += _want_rate * dt
	# the hands follow a bike that goes over on its own, but never farther than the rider would lean it
	var far := maxf(most, absf(to)) if aid else 1.5
	want = clampf(want, clampf(lean - 0.35, -1.5, far), clampf(lean + 0.35, -far, 1.5))


## The bars. The front wheel runs after its own way by itself, as its trail makes it do; the rider's push turns it away from
## there just so much that the tyre gives the force to the side that the lean needs.
func _steer(car: Car, dt: float, f: BikeTyre, push: float, v: Vector3, w: Vector3, com: Vector3, ahead: Vector3) -> void:
	var speed := car.speed
	var slow := car.steer * atan(spec.wheelbase / TIGHT)
	var to := slow
	if speed > 1.2 and f.contact:
		var d := f.normal.cross(car.global_basis.x).normalized()
		var p := v + w.cross(f.point - com)
		var runs := atan2(p.dot(d.cross(f.normal)), maxf(p.dot(d), 0.5))
		var slip := f.slip_for(push)
		if aid:
			slip = clampf(slip, -BikeTyre.PEAK * 1.05, BikeTyre.PEAK * 1.05)
		to = lerpf(slow, runs + slip, smoothstep(1.5, 4.0, speed))
	elif not f.contact:
		to = clampf(-lean * 0.15, -0.1, 0.1)
	# a front that comes down crooked or hops shakes the bars, the faster the more
	var kick := clampf(f.slide.y, -6.0, 6.0) * smoothstep(900.0, 2600.0, f.load) * smoothstep(1.2, 2.5, f.slip) * smoothstep(12.0, 30.0, speed)
	_wobble_v += (kick * 9.0 - wobble * 2900.0 - _wobble_v * lerpf(14.0, 5.0, clampf(speed / 60.0, 0.0, 1.0))) * dt
	wobble = clampf(wobble + _wobble_v * dt, -0.14, 0.14)
	# bars, wheel and arms have weight: without this the bars and the leaning fork shook each other at every step
	var was := f.steer - wobble * 0.5
	var now := was + clampf((clampf(to, -LOCK, LOCK) - was) * (1.0 - exp(-dt * 70.0)), -dt * 7.0, dt * 7.0)
	f.steer = clampf(now + wobble * 0.5, -LOCK, LOCK)
	bars = f.steer


## What a tyre still has for brakes and gas beside the force to the side that it has to give (N).
func _spare(t: BikeTyre, side: float) -> float:
	if not t.contact:
		return 0.0
	var used := minf(maxf(absf(side), absf(t.force.y)) / maxf(t.most, 1.0), 1.0)
	return t.most * clampf(sqrt(1.0 - used * used) * 0.94, 0.08, 0.94)


## Gas and the two brakes as the rider's hands and foot give them: (gas, Nm in front, Nm at the back). With the help the rider has a
## feeling for the balance: the front goes up as far as the weight is back, not over.
func _hands(car: Car, dt: float, f: BikeTyre, r: BikeTyre, com: Vector3, high: float, ahead: Vector3) -> Vector3:
	var gas := car.gas
	var brake := car.brake
	if not engine.own_clutch and absf(car.speed) < 0.4 and gas < 0.05 and brake < 0.05:
		brake = 0.2
	var fore := brake * spec.brakes.x
	var aft := brake * spec.brakes.y * 0.75 + car.handbrake * spec.handbrake
	_trick_wait -= dt
	clutch_trick = maxf(clutch_trick - dt, 0.0)
	if car.speed < 0.5 and car.brake > 0.1 and gas < 0.05 and f.contact and r.contact:
		# walks it back with the feet
		if car.speed > -1.1:
			car.apply_force(-ahead * 240.0 * brake, r.point)
		return Vector3.ZERO
	if not aid:
		return Vector3(gas, fore, aft)
	# what the lean takes of the grip is not there for the brakes; and at walking pace a leaned bike that stops falls
	fore = minf(fore, _spare(f, _side_f) * f.radius)
	aft = minf(aft, maxf(_spare(r, _side_r) * r.radius, car.handbrake * spec.handbrake * (1.0 - smoothstep(0.25, 0.5, absf(lean)))))      # locking it is for an upright bike
	var n := spec.mass * G
	var strong := maxf(engine.torque_at(engine.rpm) * absf(engine.ratio()) * spec.driveline, 1.0)
	if r.contact and car.traction_aid and not car.drift and absf(lean) > 0.1:
		gas = minf(gas, _spare(r, _side_r) * r.radius / strong)
	# weight at the back holds the front down
	if r.contact and (brake < 0.05 or gas > 0.1 and nose > 0.03):
		var to := 0.10 + (WHEELIE - 0.10) * clampf(tilt, 0.0, 1.0) * (1.0 - smoothstep(0.16, 0.38, absf(lean)))      # down before it leans too far
		var arm := (com - r.point).dot(ahead)
		var tall := maxf((com - r.point).y, 0.3)
		var spin_up := 26.0 * (to - nose) - 8.5 * nose_rate
		var pull := (spec.inertia.x * spin_up + n * arm) / tall       # N at the rear tyre
		if not f.contact or nose > 0.05:
			gas = minf(gas, clampf((pull * r.radius) / strong, 0.0, 1.0))
			if pull < 0.0:
				aft = maxf(aft, minf(-pull * r.radius, spec.handbrake))
		elif lift_wanted(car) and car.gas > 0.7 and _trick_wait <= 0.0 and not engine.own_clutch and engine.gear in [1, 2, 3] \
				and car.speed > 2.5 and engine.shifting <= 0.0 and strong / r.radius * tall < n * arm * 1.15 and absf(lean) < 0.25:
			# not enough engine for it: clutch in, revs up, and let go
			clutch_trick = 0.24
			_trick_wait = 1.5
		if lift_wanted(car) and car.gas > 0.7 and engine.automatic and engine.gear > 1 and engine.shifting <= 0.0 \
				and nose < 0.1 and engine.rpm_in(engine.gear - 1, r.spin) < spec.limit * 0.72:
			engine.shift_to(engine.gear - 1)
	if f.contact and fore > 0.0:
		var trick := clampf(-tilt, 0.0, 1.0) * smoothstep(2.0, 6.0, car.speed) * (1.0 - smoothstep(0.15, 0.35, absf(lean)))
		var to := 0.03 + (STOPPIE - 0.03) * trick
		var arm := (f.point - com).dot(ahead)
		var tall := maxf((com - f.point).y, 0.3)
		var spin_up := 26.0 * (to + nose) + 8.5 * nose_rate
		var pull := (spec.inertia.x * spin_up + n * arm) / tall
		if trick > 0.3:
			if r.load < n * 0.12:
				fore = clampf(pull * f.radius, 0.0, fore)
				aft = 0.0
		else:
			# the rear stays on the road: one that hangs in the air swings round, and throws the rider off when it lands
			var light := 1.0 - smoothstep(n * 0.06, n * 0.20, r.load)
			pull = (spec.inertia.x * spin_up + clampf(f.load, n * 0.3, n) * arm) / tall      # what turns it back is what the front carries now
			fore = lerpf(fore, clampf(pull * f.radius, 0.0, fore), light)
			aft *= 1.0 - light
			if not r.contact:
				gas = 0.0
	return Vector3(gas, fore, aft)


## What the rider's body and feet add where the front tyre cannot: a lot when standing, a little at speed.
func _balance(car: Car, dt: float, f: BikeTyre, r: BikeTyre, turn_over: float, road: float, ahead: Vector3) -> Vector3:
	var out := Vector3.ZERO
	if not f.contact and not r.contact:
		# in the air the weight and the legs still turn it a little
		out += car.global_basis.x * clampf(tilt * 55.0 - nose_rate * 16.0, -75.0, 75.0)
		out += ahead * clampf(-lean * 90.0 - lean_rate * 30.0, -60.0, 60.0)
		out -= Vector3.UP * car.angular_velocity.y * 12.0
		return out
	var v := absf(car.speed)
	if aid and lift_wanted(car) and car.gas > 0.7 and r.contact and clutch_trick <= 0.0:
		# both arms at the bars and the legs against the pegs: what a good rider gets out of a small bike
		out += car.global_basis.x * spec.pull * (1.0 - smoothstep(0.10, 0.42, nose)) * (1.0 - smoothstep(18.0, 30.0, v))
	var most := lerpf(950.0, HOLDS if aid else 110.0, smoothstep(1.5, 9.0, v))
	if not f.contact:
		most = maxf(most, 600.0 if aid else 240.0)
	elif not r.contact:
		most = maxf(most, 200.0)
	out += ahead * clampf(spec.inertia.z * turn_over - road, -most, most)
	if aid and v > 3.0:
		# a bike that goes sideways is brought back in line before the rear bites and throws the rider off
		var flat := Vector3(car.linear_velocity.x, 0, car.linear_velocity.z)
		var off := ahead.signed_angle_to(flat, Vector3.UP) if car.speed > 0.0 else 0.0
		var bends := -G * tan(clampf(lean, -0.9, 0.9)) / v
		var caught := smoothstep(0.07, 0.20, absf(off)) * (1.0 - 0.7 * car.handbrake) * smoothstep(3.0, 6.0, v)
		out += Vector3.UP * clampf((bends + off * 5.0 - car.angular_velocity.y) * spec.inertia.y * 9.0, -CATCHES, CATCHES) * caught
	if not f.contact:
		# on one wheel it follows its lean, and the hips hold it straight
		var goes := G * tan(clampf(lean, -0.5, 0.5)) / maxf(v, 4.0)
		out += Vector3.UP * clampf((-goes - car.angular_velocity.y) * (900.0 if aid else 190.0), -420.0 if aid else -260.0, 420.0 if aid else 260.0)
	elif not r.contact:
		out += Vector3.UP * clampf(-car.angular_velocity.y * (260.0 if aid else 120.0), -400.0 if aid else -200.0, 400.0 if aid else 200.0)
	return out


## Falls: too far over, over backwards or forwards, or knocked off.
func _watch(car: Car, dt: float, _ahead: Vector3) -> void:
	var over := absf(lean)
	pegs_touch = smoothstep(spec.max_lean - 0.015, spec.max_lean + 0.10, over) if front().contact or rear().contact else 0.0
	if _steady < 0.4:
		return
	var v := car.linear_velocity
	var was := car._last_v
	if car.hit > KNOCK:
		fall(car, "Botta: sei volato dalla moto.", was)
	elif over > LIES:
		var why := "Ti sei appoggiato a terra."
		if _high > 0.55:
			why = "Ti sei ribaltato all'indietro: meno gas, o freno dietro."
		elif car.speed > 4.0:
			why = "L'anteriore ha perso aderenza." if front().slip > rear().slip else "Il posteriore è partito."
			if absf(lean_rate) > 5.0:
				why = "Il posteriore ha ripreso aderenza di colpo e ti ha lanciato."
		fall(car, why, v)
	elif nose > 1.20 and rear().contact or nose > 0.6 and car.hit > 0.3:
		fall(car, "Ti sei ribaltato all'indietro: meno gas, o freno dietro.", v)
	elif nose < -1.10 or nose < -0.7 and car.hit > 0.3:
		fall(car, "Ti sei ribaltato in avanti: meno freno davanti.", v)


func fall(car: Car, why: String, velocity: Vector3) -> void:
	if state == DOWN:
		return
	state = DOWN
	rolls = false
	wheelie = false
	stoppie = false
	_lay_down(car, true)
	fell.emit(why, velocity)


## On its side: the boxes of the body slide over the road, the wheels run out.
func _lie(car: Car, dt: float) -> void:
	for i: int in [0, 2]:
		var w: BikeTyre = wheels[i]
		w.contact = false
		w.load = 0.0
		w.slip = 0.0
		w.slide = Vector2.ZERO
		w.spin = move_toward(w.spin, 0.0, dt * 9.0)
		w.angle = fposmod(w.angle + w.spin * dt, TAU)
	engine.throttle = 0.0
	engine.open = true
	engine.step(dt, 0.0, 1.0)
	engine.rpm = move_toward(engine.rpm, 0.0, dt * 2600.0)
	engine.stalled = engine.rpm < 500.0
	pegs_touch = 0.0
	feet = 0.0
	car.apply_central_force(-car.linear_velocity * car.linear_velocity.length() * spec.drag)
