class_name Casters
extends RefCounted
## Which things of the tiles throw a shadow. In the middle of Lugano half of all draws were for shadows (5,000 of 9,600, 31.12.2026),
## many of them of things that lie flat on the ground or whose shadow is thinner than a pixel from here.
##
## What lies on the ground never does. Anything else does while it is nearer than REACH times its height.

const REACH := 70.0
const LEAST := 60.0                      ## m, also for the lowest things
const MOST := 650.0                      ## m, daylight.gd has no shadows beyond it: higher things need no look
const SLACK := 1.08                      ## it stops so much farther away than it began
const A_FRAME := 250                     ## things looked at in a frame
## Parts of the paths of flat things (roads themselves can be bridges, and stay).
const FLAT := [".road_wear", ".yard_wear", ".sidewalks", ".markings", ".stop_paint", ".parking_paint", ".signal_lines", ".roundabout_fill", ".water", ".sterrata"]
## Thin things on the walls of the houses: high as a mesh, but their shadow is a few centimetres deep.
const ON_WALLS := [".relief.", ".house_extras", ".house_details"]
const WALL_REACH := 90.0

var _tiles: Array = []
var _at := 0
static var off := Game.option("casters") == "all"      # tests: as before


## On a worker, before the nodes are in the scene: [node, middle, reach + half its size] of what is worth looking at.
static func sort_out(kids: Array[Node]) -> Array:
	var out := []
	if off:
		return out
	for c in kids:
		var g := c as GeometryInstance3D
		if g == null or g.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			continue
		var many := g as InstanceChunk
		var mesh: Mesh = many.mesh if many else g.mesh if g is MeshInstance3D else null
		var path: String = mesh.resource_path if mesh else g.get_meta("away", "")
		if FLAT.any(func(f: String) -> bool: return f in path):
			g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		if mesh == null:
			continue                       # its level is far away, Levels brings it when it is near
		var box := mesh.get_aabb()
		var reach := clampf(box.size.y * (g.scale.y if many == null else _tallest(many.xf)) * REACH, LEAST, INF)
		if ON_WALLS.any(func(f: String) -> bool: return f in path):
			reach = WALL_REACH
		if reach >= MOST:
			continue
		out.append([g, c.position if many else g.transform * box.get_center(), reach + (many.half if many else box.size.length() / 2.0)])
	return out


static func _tallest(xf: PackedFloat32Array) -> float:
	var most := 0.0
	for i in range(0, xf.size(), 12):
		most = maxf(most, xf[i + 5])
	return most


## Every frame.
func step(world: TicinoWorld) -> void:
	var left := A_FRAME
	while left > 0:
		if _tiles.is_empty():
			for k: String in world.loaded:
				if world.loaded[k].has_meta("casters"):
					_tiles.append(world.loaded[k])
			_at = 0
			if _tiles.is_empty():
				return
			left = mini(left, A_FRAME / 2)     # a round begins at most every second frame or so
		var tile: Variant = _tiles[-1]
		if not is_instance_valid(tile) or tile.is_queued_for_deletion():
			_tiles.pop_back()
			_at = 0
			continue
		var list: Array = tile.get_meta("casters")
		var here: Vector3 = world.focus - tile.position
		while _at < list.size() and left > 0:
			var e: Array = list[_at]
			_at += 1
			left -= 1
			if not is_instance_valid(e[0]):
				continue
			var g: GeometryInstance3D = e[0]
			var on := g.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var near: bool = here.distance_squared_to(e[1]) < e[2] * e[2] * (SLACK * SLACK if on else 1.0)
			if near != on:
				g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if near else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if _at >= list.size():
			_tiles.pop_back()
			_at = 0
		left -= 1
