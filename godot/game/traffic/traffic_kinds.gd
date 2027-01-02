class_name TrafficKinds
## What drives in the traffic: sizes (hub: a wheel's radius; head, tail: height of the lamps, cabin: from where to where it is, z), how it speeds up, how often it is seen, and its paints (all without a make).

const ALL := [
	{"name": "city", "long": 3.60, "wide": 1.64, "high": 1.52, "hub": 0.29, "head": 0.80, "tail": 0.96, "cabin": [-0.7, 1.6], "kg": 950.0, "push": 1.5, "share": 16.0},
	{"name": "hatch", "long": 4.25, "wide": 1.79, "high": 1.46, "hub": 0.315, "head": 0.71, "tail": 0.88, "cabin": [-0.65, 1.75], "kg": 1280.0, "push": 1.7, "share": 30.0},
	{"name": "estate", "long": 4.72, "wide": 1.83, "high": 1.48, "hub": 0.325, "head": 0.69, "tail": 0.88, "cabin": [-0.75, 2.05], "kg": 1520.0, "push": 1.8, "share": 15.0},
	{"name": "saloon", "long": 4.70, "wide": 1.82, "high": 1.43, "hub": 0.325, "head": 0.69, "tail": 0.86, "cabin": [-0.8, 1.5], "kg": 1500.0, "push": 1.9, "share": 9.0},
	{"name": "suv", "long": 4.48, "wide": 1.86, "high": 1.66, "hub": 0.355, "head": 0.88, "tail": 1.01, "cabin": [-0.7, 1.95], "kg": 1680.0, "push": 1.7, "share": 22.0},
	{"name": "van", "long": 5.40, "wide": 1.98, "high": 2.30, "hub": 0.345, "head": 0.91, "tail": 1.21, "cabin": [-1.6, 2.68], "kg": 2300.0, "push": 1.3, "share": 7.0},
	{"name": "lorry", "long": 8.60, "wide": 2.45, "high": 3.40, "hub": 0.5, "head": 0.82, "tail": 0.79, "kg": 9500.0, "push": 0.9, "share": 3.0},
	{"name": "bus", "long": 11.80, "wide": 2.55, "high": 3.10, "hub": 0.48, "head": 0.78, "tail": 0.99, "kg": 13000.0, "push": 0.9, "share": 1.0},
	{"name": "police_estate", "long": 4.72, "wide": 1.83, "high": 1.48, "hub": 0.325, "head": 0.69, "tail": 0.88, "cabin": [-0.75, 2.05], "kg": 1750.0, "push": 2.2, "share": 0.9},
	{"name": "police_suv", "long": 4.48, "wide": 1.86, "high": 1.66, "hub": 0.355, "head": 0.88, "tail": 1.01, "cabin": [-0.7, 1.95], "kg": 1850.0, "push": 2.0, "share": 0.7},
	{"name": "coach", "long": 12.10, "wide": 2.55, "high": 3.38, "hub": 0.50, "head": 0.81, "tail": 1.10, "kg": 13500.0, "push": 0.9, "share": 0.6},
]
## Paints: sRGB and how often (white, greys and black are most of a Swiss car park).
const PAINTS := [
	[Color(0.90, 0.90, 0.89), 24.0], [Color(0.07, 0.07, 0.08), 21.0], [Color(0.33, 0.35, 0.37), 19.0], [Color(0.62, 0.64, 0.66), 14.0],
	[Color(0.10, 0.17, 0.33), 8.0], [Color(0.55, 0.06, 0.07), 5.0], [Color(0.20, 0.36, 0.55), 3.0], [Color(0.31, 0.24, 0.19), 2.0],
	[Color(0.16, 0.27, 0.20), 1.5], [Color(0.78, 0.42, 0.10), 1.0], [Color(0.75, 0.68, 0.55), 1.5], ]
const BUS := 7
const LORRY := 6
const POLICE := [8, 9]
const COACH := 10
## Pictures instead of a paint (traffic/liveries.webp): the number of the first, then police estate, police SUV, yellow bus, yellow coach, and
## the white and green coach of the Blenio valley.
const LIVERY := 16
const GREEN := LIVERY + 4
## The Blenio valley from Biasca to the Lukmanier: metres east and south of the corner of tile 0_0 (BeamNG's x + 7230, -(y + 4731)).
const BLENIO := [Vector2(13530, -45031), Vector2(12530, -48231), Vector2(11030, -50731), Vector2(8230, -56731),
	Vector2(5730, -64731), Vector2(7230, -72731), Vector2(16730, -72731), Vector2(18230, -49731), Vector2(16430, -45031)]


static func _of(rng: RandomNumberGenerator, weights: Array) -> int:
	var sum := 0.0
	for w: float in weights:
		sum += w
	var r := rng.randf() * sum
	for i in weights.size():
		r -= weights[i]
		if r <= 0.0:
			return i
	return 0


static var only := []                    ## tests: only these kinds drive


static func in_blenio(at: Vector3) -> bool:
	return Geometry2D.is_point_in_polygon(Vector2(at.x, at.z), PackedVector2Array(BLENIO))


## `at`: metres from the corner of tile 0_0.
static func pick(rng: RandomNumberGenerator, motorway: bool, main_road: bool, at: Vector3) -> int:
	if only:
		return only[rng.randi() % only.size()]
	var w := []
	for k: Dictionary in ALL:
		w.append(k.share)
	if motorway:
		w[LORRY] = 13.0
		w[0] = 8.0
		w[BUS] = 0.0
	elif not main_road:
		w[LORRY] = 0.8
		w[BUS] = 0.0
		w[COACH] = 0.0
	elif in_blenio(at):
		w[BUS] = 0.0
		w[COACH] = 14.0                 # few cars there, and the valley's bus is what one looks for
	return _of(rng, w)


static func paint(rng: RandomNumberGenerator, kind: int, at: Vector3) -> float:
	if kind == COACH:
		return GREEN if in_blenio(at) else LIVERY + 3
	if kind == BUS:
		return LIVERY + 2
	if kind in POLICE:
		return LIVERY + POLICE.find(kind)
	if kind in [5, LORRY] and rng.randf() < 0.6:
		return 0.0
	return _of(rng, PAINTS.map(func(p: Array) -> float: return p[1]))
