class_name Lake
extends RefCounted
## The lakes for what swims on them: where there is water and how high it is at this moment. A lake of the packages is a level
## rectangle a tile, which runs on under the land; its bed is the terrain (world.height_at).
##
## The waves are the same as those that LakeWaves draws: a few sines whose length and time go a whole number of times into
## 384 m and 384 s, so neither a move of the origin nor the clock's new start can be seen.

## Whole waves in 384 m to the east and to the south, and the height (m).
const WAVES := [Vector3(10, 15, 0.050), Vector3(26, 14, 0.055), Vector3(41, -19, 0.042), Vector3(-32, 60, 0.028), Vector3(78, 52, 0.018), Vector3(70, -106, 0.011)]
const ROUND := TAU / 384.0

static var wind := 1.0                 ## how high the waves are now; 0 is a mirror
static var clock := 0.0                ## s, the one of the water's picture (Daylight)
static var _omega := PackedFloat32Array()

var world: TicinoWorld
var flat := NAN                        ## tests: one lake everywhere, at this height
var _rects: Array = []                 ## [Rect2 in the scene (x, z), level]
var _in := 0


func _init(w: TicinoWorld = null) -> void:
	world = w


## Waves go as fast as in deep water, to the next whole number of them in 384 s.
static func omega() -> PackedFloat32Array:
	if _omega.is_empty():
		for w: Vector3 in WAVES:
			_omega.append(roundf(sqrt(9.81 * Vector2(w.x, w.y).length() * ROUND) / ROUND) * ROUND)
	return _omega


static func wave(x: float, z: float) -> float:
	var h := 0.0
	var o := omega()
	for i in WAVES.size():
		var w: Vector3 = WAVES[i]
		h += w.z * sin((w.x * x + w.y * z) * ROUND - o[i] * clock)
	return h * wind


## How fast the surface rises there (m/s).
static func wave_speed(x: float, z: float) -> float:
	var v := 0.0
	var o := omega()
	for i in WAVES.size():
		var w: Vector3 = WAVES[i]
		v -= w.z * o[i] * cos((w.x * x + w.y * z) * ROUND - o[i] * clock)
	return v * wind


## Looks for the lakes of the tiles round `p`. Cheap enough for some times a second.
func look(p: Vector3, reach := 500.0) -> void:
	_rects.clear()
	if world == null:
		return
	for k: String in world.loaded:
		if not k.begins_with("objects"):
			continue
		var tile: Node3D = world.loaded[k]
		if not is_instance_valid(tile) or maxf(absf(tile.position.x + 192.0 - p.x), absf(tile.position.z - 192.0 - p.z)) > reach + 192.0:
			continue
		if not tile.has_meta("lake_rects"):
			if tile.has_meta("growing"):
				continue
			var found := []
			for c in tile.get_children():
				if c is MeshInstance3D and c.mesh and "gen.water" in c.mesh.resource_path:
					var b: AABB = c.mesh.get_aabb()
					found.append([Rect2(c.position.x + b.position.x, c.position.z + b.position.z, b.size.x, b.size.z), c.position.y + b.end.y])
			if found.is_empty():
				continue                       # perhaps its parts are not all there yet
			tile.set_meta("lake_rects", found)
		for r: Array in tile.get_meta("lake_rects"):
			var q: Rect2 = r[0]
			q.position += Vector2(tile.position.x, tile.position.z)
			_rects.append([q, tile.position.y + float(r[1])])


## The lake's level at `p`, NAN where there is none (also where the ground is over it).
func level_at(p: Vector3) -> float:
	if not is_nan(flat):
		return flat
	for r: Array in _rects:
		if (r[0] as Rect2).grow(0.05).has_point(Vector2(p.x, p.z)):
			return r[1]
	return NAN


## Metres of water at `p`, 0 on land or where there is no lake.
func depth_at(p: Vector3) -> float:
	var l := level_at(p)
	if is_nan(l):
		return 0.0
	if not is_nan(flat):
		return 50.0
	var g := world.height_at(p)
	return 0.0 if is_nan(g) else maxf(l - g, 0.0)


func rects() -> Array:
	return _rects


func shift(d: Vector3) -> void:
	for r: Array in _rects:
		r[0] = Rect2((r[0] as Rect2).position + Vector2(d.x, d.z), (r[0] as Rect2).size)
