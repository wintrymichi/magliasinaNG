class_name ChunkRange
extends RefCounted
## Repeated things (InstanceChunk) have their list of places on the card only near where they are drawn. In the middle of Lugano 4,200 of 5,600
## were of near detail levels, drawn to 50 m, in tiles out to 1.5 km: with Direct3D 12 each takes 64 KB for some hundred bytes.

const IN_M := 60.0                       ## m before the distance to which it is drawn: there
const AHEAD_S := 3.0                     ## and as far as the car gets in so many seconds
const OUT_M := 60.0                      ## so much farther: away
const A_FRAME := 300                     ## chunks looked at in a frame
const MAKE := 12                         ## lists made in a frame

var _tiles: Array = []
var _at := 0
static var off := Game.option("chunks") == "all"      # tests: everything is there, as before


## On a worker, before the nodes are in the scene and after InstanceChunk.apply. `here`: the car, in the axes of the tile. Gives back those
## that are worth looking at.
static func sort_out(kids: Array[Node], here: Vector3) -> Array:
	var out := []
	for k in kids:
		var c := k as InstanceChunk
		if c == null or c.silent:
			continue
		c.waits = not off and c.visibility_range_end > 0.0 and c.position.distance_to(here) > c.visibility_range_end + IN_M
		if c.visibility_range_end > 0.0 and not off:
			out.append(c)
	return out


## Every frame.
func step(world: TicinoWorld) -> void:
	var left := A_FRAME
	var makes := MAKE
	var ahead := IN_M + world.velocity.length() * AHEAD_S
	var rounds := 0
	while left > 0:
		if _tiles.is_empty():
			if rounds > 0:
				return
			rounds += 1
			for k: String in world.loaded:
				if world.loaded[k].has_meta("chunks"):
					_tiles.append(world.loaded[k])
			_at = 0
			if _tiles.is_empty():
				return
		var tile: Variant = _tiles[-1]
		if not is_instance_valid(tile) or tile.is_queued_for_deletion():
			_tiles.pop_back()
			_at = 0
			continue
		var list: Array = tile.get_meta("chunks")
		var here: Vector3 = world.focus - tile.position
		while _at < list.size() and left > 0:
			var v: Variant = list[_at]
			_at += 1
			left -= 1
			if not is_instance_valid(v):
				continue
			var c: InstanceChunk = v
			var far := c.position.distance_to(here) - c.visibility_range_end
			if c.waits:
				if far < ahead or c.visibility_range_end <= 0.0:
					c.come()
					makes -= 1
					if makes == 0:
						return
			elif far > ahead + OUT_M and c.visibility_range_end > 0.0 and not c.has_meta("hidden"):      # one with a gap has another list, that stays
				c.leave()
		if _at >= list.size():
			_tiles.pop_back()
			_at = 0
		left -= 1
