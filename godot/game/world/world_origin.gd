extends Node
## The floating origin (autoload WorldOrigin).
##
## A place in the world is a tile (two integers, 384 m, BeamNG's grid) plus a position relative to the tile's
## south-west corner, in Godot axes. Single precision never sees a large number: the scene's zero is the corner of
## the tile `tile`, and it moves by whole tiles when the car gets far from it.

## Emitted after `tile` changed: everything already in the scene must move by `delta`.
signal shifted(delta: Vector3)

const TILE_M := 384.0
## The origin moves when the car is farther than this from the middle of the origin's tile. A move takes 40 to 50 ms, because
## every node of the scene (30,000) gets a new place in the same frame: so seldom while driving, but always before 2,048 m,
## up to where a position is exact to 0.12 mm, and earlier when the car stands, where nobody sees the long frame.
const SHIFT_M := 1800.0
const SHIFT_INSIDE_M := 830.0            # seen from the seat, half a millimetre is a pixel: below 1,024 m it is half of that
const SHIFT_FLYING_M := 3800.0           # exact to a quarter of a millimetre up to 4,096 m; 1,800 m would be a long frame every 8 s
const SHIFT_STANDING_M := 576.0          # more than half a tile plus a margin, so as not to go back and forth along an edge

var tile := Vector2i.ZERO:
	set(t):
		tile = t
		RenderingServer.global_shader_parameter_set("origin_m", Vector2(t) * TILE_M)
var shifts := 0
## Tests only: never move.
var pinned := false


## Position in the scene of `local` in tile `t`.
func to_scene(t: Vector2i, local := Vector3.ZERO) -> Vector3:
	return Vector3((t.x - tile.x) * TILE_M, 0.0, -(t.y - tile.y) * TILE_M) + local


func tile_at(p: Vector3) -> Vector2i:
	return tile + Vector2i(floori(p.x / TILE_M), floori(-p.z / TILE_M))


func local_at(p: Vector3) -> Vector3:
	return p - to_scene(tile_at(p))


## Sets the origin without telling anyone: only while the scene is still empty (a jump).
func reset(t: Vector2i) -> void:
	tile = t


## Call once per physics step, before anything uses positions, with the car's position. True if the origin moved.
func follow(p: Vector3, stands := false, inside := false, flies := false) -> bool:
	var far := SHIFT_FLYING_M if flies else SHIFT_STANDING_M if stands else (SHIFT_INSIDE_M if inside else SHIFT_M)
	if pinned or absf(p.x - TILE_M / 2) < far and absf(p.z + TILE_M / 2) < far:
		return false
	var t := tile_at(p)
	var delta := -to_scene(t)
	tile = t
	shifts += 1
	shifted.emit(delta)
	return true
