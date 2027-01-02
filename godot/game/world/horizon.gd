class_name Horizon
extends RefCounted
## The mountains all round as a line: how steeply one looks up at the ridge in 256 directions from where the camera is. It tells whether the sun
## stands behind a mountain (the haze then does not glow in front of it, Daylight) and what a lake mirrors where the screen does
## not show it (shader global horizon_line, water.gdshader).
##
## Out of world/horizon.bin: the highest ground every 96 m of the whole map (tools/make_horizon.gd). A worker walks over it, 10 ms; houses and
## trees are not in it, their shadows are the card's matter.

const FILE := "res://world/horizon.bin"
const CELL := 96.0
const ROUND := 256
const MOVED := 40.0                      ## m until it is looked at again
const NEAR := 190.0                      ## closer than this the heights are too coarse
const FAR := 45000.0

static var _h := PackedByteArray()       # decimetres, u16, rows from the south
static var _from := Vector2i.ZERO        # the first tile
static var _w := 0
static var _rows := 0

var line := PackedFloat32Array()         ## tangent of the ridge's height, clockwise from north; empty until it is known
var _made := PackedFloat32Array()
var still := false                       ## tests: only what take() was given
var _at := Vector3.INF
var _task := -1
var _picture: ImageTexture


static func _read() -> void:
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null:
		push_error("%s is missing" % FILE)
		_w = -1
		return
	var n := PackedInt32Array()
	for i in 4:
		n.append(f.get_32() << 32 >> 32)
	_h = f.get_buffer(f.get_length() - f.get_position()).decompress(n[2] * n[3] * 2, FileAccess.COMPRESSION_ZSTD)
	_from = Vector2i(n[0], n[1])
	_rows = n[3]
	_w = n[2]


## The highest ground within 96 m of a place, in metres east and north of tile 0, 0.
static func height(east: float, north: float) -> float:
	var x := east / CELL - _from.x * 4.0
	var y := north / CELL - _from.y * 4.0
	var i := int(x)
	var j := int(y)
	if x < 0.0 or y < 0.0 or i >= _w - 1 or j >= _rows - 1:
		return 0.0
	var k := (j * _w + i) * 2
	var a := lerpf(_h.decode_u16(k), _h.decode_u16(k + 2), x - i)
	var b := lerpf(_h.decode_u16(k + _w * 2), _h.decode_u16(k + _w * 2 + 2), x - i)
	return lerpf(a, b, y - j) * 0.1


static func look(at: Vector3) -> PackedFloat32Array:
	if _w == 0:
		_read()
	var out := PackedFloat32Array()
	out.resize(ROUND)
	if _w <= 0:
		return out
	for i in ROUND:
		var a := TAU * i / ROUND
		var east := sin(a)
		var north := cos(a)
		var most := 0.0
		var d := NEAR
		while d < FAR:
			most = maxf(most, (height(at.x + east * d, at.z + north * d) - at.y - d * d / 1.5e7) / d)      # the earth is round, and the air bends light a little
			d += maxf(70.0, d * 0.035)
		out[i] = most
	return out


func _look(at: Vector3) -> void:
	_made = look(at)


## Once a picture, `eye` in the scene.
func update(eye: Vector3) -> void:
	if still:
		return
	var at := Vector3(eye.x + WorldOrigin.tile.x * WorldOrigin.TILE_M, eye.y, WorldOrigin.tile.y * WorldOrigin.TILE_M - eye.z)
	if _task >= 0:
		if not WorkerThreadPool.is_task_completed(_task):
			return
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		take(_made)
	if at.distance_to(_at) > MOVED:
		_at = at
		_task = WorkerThreadPool.add_task(_look.bind(at), false, "horizon")


func take(l: PackedFloat32Array) -> void:
	line = l
	var im := Image.create_from_data(ROUND, 1, false, Image.FORMAT_RF, line.to_byte_array())
	if _picture == null:
		_picture = ImageTexture.create_from_image(im)
		RenderingServer.global_shader_parameter_set("horizon_line", _picture)
	else:
		_picture.update(im)


func stop() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
	RenderingServer.global_shader_parameter_set("horizon_line", null)


## How much of the sun is over the ridge: 0 to 1. `to`: towards it, in the scene.
func sees(to: Vector3) -> float:
	if line.is_empty():
		return 1.0
	var x := fposmod(atan2(to.x, -to.z) / TAU, 1.0) * ROUND
	var i := int(x)
	var ridge := lerpf(line[i % ROUND], line[(i + 1) % ROUND], x - i)
	return smoothstep(-0.012, 0.012, to.y / maxf(Vector2(to.x, to.z).length(), 0.001) - ridge)
