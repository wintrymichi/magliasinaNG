class_name BoatPhysics
extends Mover
## How a boat swims, planes, leans, jumps and is pushed. It moves the game's one RigidBody3D (as JetFlight does for the jet).
##
## The hull is cut into small columns (stations along it, three a side). Each feels the weight of the water it pushes away under the
## wave that is there now, and the water that its piece of the bottom is driven into: that lifts the boat on to the surface when it is
## fast, slams when it comes down, and turns it in a bend. Nothing is added for planing.
## Axes as the car's: it looks along -Z. Real units; y = 0 of the model is the water on which it lies at rest.

const RHO := 1000.0
const G := 9.81
const PLACES := 9                      ## stations
const ACROSS := [0.30, 0.78]           ## of the chine's half width; the third column is the flare over the chine

## The hands, set by Boat or by a test.
var gas := 0.0                         ## -1 astern ... 1
var wheel := 0.0                       ## 1 right

var kind: BoatKind
var line: Dictionary
var lake: Lake
var mass := 1000.0
var com := Vector3.ZERO
var inertia := Vector3.ONE
var lever := 0.0                       ## where the gas lever is, it follows the hand
var turned := 0.0                      ## of the drive (rad), 1 right
var revs := 0.1                        ## part of the engine's most
var thrust := 0.0                      ## N
var speed := 0.0                       ## m/s forwards
var wet := 1.0                         ## part of the bottom that touches the water
var wet_bow := 0.0                     ## z of the foremost place that touches
var lifted := 0.0                      ## part of the weight that the speed carries
var slam := 0.0                        ## m/s, a hard blow of the water in this step
var aground := false
var draught := 0.0                     ## m, of the deepest place
var in_air := 0.0                      ## s since it left the water
var prop_wet := 1.0
var _p: PackedVector3Array = []        # the columns' feet
var _n: PackedVector3Array = []
var _a: PackedFloat32Array = []
var _tall: PackedFloat32Array = []
var _bottom: PackedFloat32Array = []   # 1 a piece of the bottom, 0 flare
var _station: PackedInt32Array = []
var _z: PackedFloat32Array = []
var _stiff := 0.0


func _init(k: BoatKind, l: Lake) -> void:
	kind = k
	lake = l
	line = BoatLines.TABLE[k.id]
	_cut()


func _at(key: String, z: float) -> float:
	var zs: Array = line.z
	for i in range(1, zs.size()):
		if z >= zs[i]:
			return lerpf(line[key][i - 1], line[key][i], (zs[i - 1] - z) / (zs[i - 1] - zs[i]))
	return line[key][zs.size() - 1]


func _cut() -> void:
	var stern: float = line.z[0]
	var stem: float = line.z[line.z.size() - 1]
	var dz := (stern - stem) / PLACES
	var volume := 0.0
	var moment := 0.0
	for i in PLACES:
		var z := stern - (i + 0.5) * dz
		_z.append(z)
		var ky := _at("keel", z)
		var cx := _at("chine_x", z)
		var cy := _at("chine_y", z)
		var sx := _at("sheer_x", z)
		var sy := _at("sheer_y", z)
		var climb := (_at("keel", z - dz * 0.5) - _at("keel", z + dz * 0.5)) / dz      # towards the bow
		for c in 3:
			var x := cx * float(ACROSS[c]) if c < 2 else (cx + sx) / 2.0
			var y := lerpf(ky, cy, ACROSS[c]) if c < 2 else cy + 0.25 * (sy - cy)
			var area := (cx * (0.54 if c == 0 else 0.46) if c < 2 else maxf(sx - cx, 0.0)) * dz
			var rise := (cy - ky) / maxf(cx, 0.05) if c < 2 else 1.5
			for side: int in [1, -1]:
				_p.append(Vector3(x * side, y, z))
				_n.append(Vector3(rise * side, -1.0, -climb).normalized())
				_a.append(area)
				_tall.append(sy - y)
				_bottom.append(1.0 if c < 2 else 0.0)
				_station.append(i)
				var v := area * clampf(-y, 0.0, sy - y)
				volume += v
				moment += v * z
	mass = RHO * volume
	com = Vector3(0, kind.high, moment / volume - kind.nose)
	var long := stern - stem
	var wide: float = _at("sheer_x", 0.0) * 2.0
	inertia = Vector3(mass * long * long * 0.060, mass * long * long * 0.064, mass * wide * wide * 0.16)


## Boxes that collide with the shore: [size, middle].
func boxes() -> Array:
	var stern: float = line.z[0]
	var stem: float = line.z[line.z.size() - 1]
	var long := stern - stem
	var w: float = _at("chine_x", 0.0)
	var top: float = _at("sheer_y", 0.0)
	var low: float = _at("keel", 0.0)
	return [[Vector3(w * 2.0, top - low - 0.16, long * 0.66), Vector3(0, (top + low) / 2.0 + 0.08, stern - long * 0.33)],
			[Vector3(w * 1.0, top + 0.10, long * 0.24), Vector3(0, top / 2.0 + 0.12, stern - long * 0.78)],
			[Vector3(0.10, maxf(top - low - 0.05, 0.2), long * 0.80), Vector3(0, (top + low) / 2.0, stern - long * 0.42)]]


func reset() -> void:
	gas = 0.0
	wheel = 0.0
	lever = 0.0
	turned = 0.0
	revs = kind.idle / kind.limit
	slam = 0.0
	in_air = 0.0
	_stiff = 0.0


## One physics step.
func step(car: Car, dt: float) -> void:
	push(car, dt)
	car.speed = speed


func push(body: RigidBody3D, dt: float) -> void:
	var xf := body.global_transform
	var b := xf.basis
	var mid := b * body.center_of_mass
	var v := body.linear_velocity
	var spin := body.angular_velocity
	var fwd := -b.z
	speed = v.dot(fwd)
	_engine(dt)

	# the water's height along the middle line and a little aside: a wave is longer than the boat is wide
	var level := lake.level_at(xf.origin)
	var high := PackedFloat32Array()
	var tilt := PackedFloat32Array()
	var rises := PackedFloat32Array()
	for z in _z:
		var o := xf.origin + b * Vector3(0, 0, z)
		var l := level if not is_nan(level) else lake.level_at(o)
		if is_nan(l):
			high.append(-INF)
			tilt.append(0.0)
			rises.append(0.0)
			continue
		var h := Lake.wave(o.x, o.z)
		var s := Lake.wave(o.x + b.x.x * 0.7, o.z + b.x.z * 0.7) - h
		high.append(l + h)
		tilt.append(s / 0.7)
		rises.append(Lake.wave_speed(o.x, o.z))

	var force := Vector3.ZERO
	var turn := Vector3.ZERO
	var touched := 0.0
	var all := 0.0
	var lift := 0.0
	var stiff := 0.0
	var soft := 1.0 / (1.0 + _stiff * dt * 2.2 / mass)      # a stiff spring must not throw it in one step
	var hardest := 0.0
	var stern: float = line.z[0]
	var front := maxf(stern - wet_bow, 0.8)
	wet_bow = stern
	draught = 0.0
	for i in _p.size():
		var a := _a[i]
		var bottom := _bottom[i]
		all += a * bottom
		var r := b * _p[i]
		var k := _station[i]
		var d := high[k] + tilt[k] * _p[i].x - xf.origin.y - r.y
		if d <= 0.0:
			continue
		r -= mid
		var deep := minf(d, _tall[i])
		var f := Vector3(0, RHO * G * a * deep, 0)
		var vp := v + spin.cross(r)
		vp.y -= rises[k]
		var w := minf(d / 0.07, 1.0)
		var n := b * _n[i]
		var into := vp.dot(n)
		var c := 0.5 * RHO * a * w * kind.lift * (vp.length() + 0.6)
		if into < 0.0:
			c *= 0.35                                          # it lets go of the water more easily than it goes in
		if bottom == 0.0:
			c *= 0.5
		else:                                                  # the water presses most where the bottom meets it first
			c *= lerpf(0.30, 2.3, clampf((stern - _p[i].z) / front, 0.0, 1.0))
		stiff += c
		var push := -n * into * c * soft
		f += push
		if bottom > 0.0:
			touched += a * w
			lift += push.y
			draught = maxf(draught, d)
			if w > 0.5 and _p[i].z < wet_bow:
				wet_bow = _p[i].z
			if into > 2.0 and w < 1.0 or into > 4.0:
				hardest = maxf(hardest, into)
			# friction along the bottom
			var along := vp - n * into
			f -= along * along.length() * 0.5 * RHO * kind.drag * a * w
		force += f
		turn += r.cross(f)
	_stiff = stiff
	wet = touched / maxf(all, 0.01)
	lifted = clampf(lift / (mass * G), 0.0, 1.5)
	slam = hardest
	in_air = 0.0 if wet > 0.02 else in_air + dt

	# the wave that a hull makes when it is as fast as its own wave: the hump before it planes
	var long: float = stern - line.z[line.z.size() - 1]
	var fr := absf(speed) / sqrt(G * long * 0.85)
	force -= fwd * signf(speed) * mass * G * wet * (0.050 * exp(-pow((fr - 0.55) / 0.24, 2.0)) + 0.030 * smoothstep(0.1, 0.4, fr) * (1.0 - lifted * 0.8))
	# keel and chines hold it against sliding sideways
	var side := b.x
	var slide := v.dot(side)
	var keel := (absf(slide) * 260.0 + absf(speed) * 42.0 + 60.0) * long * minf(draught, 0.5) * 2.0
	force -= side * slide * keel / (1.0 + keel * dt * 2.0 / mass)
	var about := spin.dot(Vector3.UP)
	var swing := keel * long * long * 0.22
	turn.y -= about * swing / (1.0 + swing * dt * 2.0 / inertia.y)
	# and the water brakes every turn
	var own := spin * b
	turn -= b * (own * inertia * Vector3(1.1, 0.9 + absf(speed) * 0.02, 1.5) * minf(wet * 1.6, 1.0))

	# drive and rudder
	var prop: Vector3 = b * Vector3(line.prop)
	var place := xf.origin + prop
	var pl := lake.level_at(place)
	prop_wet = clampf((pl + Lake.wave(place.x, place.z) - place.y) / 0.16, 0.0, 1.0) if not is_nan(pl) else 0.0
	var rp := prop - mid
	var way := fwd.rotated(b.y, turned * kind.vector)          # it pushes the stern to the other side
	var t := way * thrust * prop_wet
	# the leg or rudder: a fin that meets the water aslant, faster in the propeller's stream
	var rudder := b * Vector3(line.drive.x, line.prop.y + 0.1, line.drive.z) - mid
	var vr := v + spin.cross(rudder)
	var stream := Vector2(vr.dot(fwd) + sqrt(absf(thrust) * 0.006) * signf(thrust), vr.dot(side))
	var slant := atan2(stream.y, maxf(absf(stream.x), 0.3)) + turned * signf(stream.x)
	var hold := 0.5 * RHO * kind.fin * stream.length_squared() * clampf(slant, -0.4, 0.4) * 2.6 * prop_wet
	t -= side * clampf(hold, -mass * 6.0, mass * 6.0)
	force += t
	turn += rp.cross(t)
	# a deep V leans into the bend
	var bend := -spin.dot(Vector3.UP)
	var want := clampf(atan(bend * speed / G) * kind.lean, -0.55, 0.55)
	var bank := asin(clampf(-b.x.y, -1.0, 1.0))
	turn += b.z * (bank - want) * mass * 5.5 * minf(wet * 2.0, 1.0) * clampf(absf(speed) / 9.0, 0.0, 1.0)

	force -= v * v.length() * 0.6 * 1.9 * 0.45                  # air
	force -= fwd * speed * absf(speed) * mass * 0.0042 * (1.0 - absf(lever)) * prop_wet      # a propeller that is not driven is a brake
	body.apply_central_force(force)
	body.apply_torque(turn)


func _engine(dt: float) -> void:
	lever = move_toward(lever, clampf(gas, -1.0, 1.0), dt * 1.8)
	turned = move_toward(turned, wheel * kind.turn * lerpf(1.0, 0.42, smoothstep(6.0, kind.top * 0.9, absf(speed))), dt * 1.3)
	var open := maxf(lever, 0.0)
	var most := minf(kind.pull, kind.power / maxf(absf(speed), 1.0))
	var fade := 1.0 - pow(clampf(speed / kind.top, 0.0, 1.0), 5.0)
	if lever >= 0.0:
		thrust = most * open * fade
	else:
		thrust = kind.pull * 0.38 * lever * clampf(1.0 + speed / 4.5, 0.0, 1.0)
	# the propeller slips most at the start; out of the water it races
	var idle := kind.idle / kind.limit
	var go := clampf(absf(speed) / kind.top, 0.0, 1.0)
	var want := idle
	if absf(lever) > 0.02:
		want = clampf(maxf(go * 0.92 * smoothstep(0.0, 0.3, absf(lever)), idle) + 0.58 * absf(lever) * (1.0 - go * 0.75) * (1.0 if lever > 0.0 else 0.6), idle, 1.0)
		want = lerpf(1.02 if absf(lever) > 0.3 else want, want, prop_wet)
	revs = move_toward(revs, want, dt * (1.6 if want > revs else 0.9) * (2.5 if prop_wet < 0.5 else 1.0))
