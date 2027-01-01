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
	{"name": "bus", "long": 11.80, "wide": 2.55, "high": 3.10, "hub": 0.48, "head": 0.78, "tail": 0.99, "kg": 13000.0, "push": 0.9, "share": 0.9},
]
## Paints: sRGB and how often (white, greys and black are most of a Swiss car park).
const PAINTS := [
	[Color(0.90, 0.90, 0.89), 24.0], [Color(0.07, 0.07, 0.08), 21.0], [Color(0.33, 0.35, 0.37), 19.0], [Color(0.62, 0.64, 0.66), 14.0],
	[Color(0.10, 0.17, 0.33), 8.0], [Color(0.55, 0.06, 0.07), 5.0], [Color(0.20, 0.36, 0.55), 3.0], [Color(0.31, 0.24, 0.19), 2.0],
	[Color(0.16, 0.27, 0.20), 1.5], [Color(0.78, 0.42, 0.10), 1.0], [Color(0.75, 0.68, 0.55), 1.5], [Color(0.93, 0.74, 0.08), 0.0],
]
const BUS := 7
const BUS_PAINT := 11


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


static func pick(rng: RandomNumberGenerator, motorway: bool, main_road: bool) -> int:
	var w := []
	for k: Dictionary in ALL:
		w.append(k.share)
	if motorway:
		w[6] = 13.0
		w[0] = 8.0
	elif not main_road:
		w[6] = 0.8
		w[7] = 0.0
	return _of(rng, w)


static func paint(rng: RandomNumberGenerator, kind: int) -> float:
	if kind == BUS:
		return BUS_PAINT
	if kind >= 5 and rng.randf() < 0.6:
		return 0.0
	return _of(rng, PAINTS.map(func(p: Array) -> float: return p[1]))
