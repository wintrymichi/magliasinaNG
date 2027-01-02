class_name LightField
extends Node
## The light in the shade (menu row "Luce indiretta"): for the 3 x 3 tiles round the player a grid of 3 m that knows how much of the sky each place
## sees and how much light the sunlit ground and walls round it throw there. Nothing of it is in the packages: the graphics card
## makes it from the terrain, the collision cells and the trees, tile by tile, a little each frame (shaders/light_*.glsl), and
## the surfaces read it in shaders/light_field.gdshaderinc. A full round of a tile is SLICES frames.

const M := 5                             ## tiles along the grid's side: the lit ones and a ring that only stands in the way
const LIT := 1                           ## rings round the player's tile that get light
const SIDE := M * 384.0
const BYTES_OF_A_CELL := 24
const ROWS := 32                         ## of the 128 of a tile, in one step
const LAYERS := 16
const STEPS := 4 * LAYERS                ## steps of a round
const ROUNDS := 3
const SUN_ROWS := 128
const GAIN := 1.0
const A_FRAME := 256 * 1024              ## bytes of a tile's walls that go to the card in one frame
const STRIPS := 16                       ## threads for a triangle, as in light_solid.glsl
const SOFT_M := 110.0
const FADE_S := 0.9                      ## the light of a new tile comes softly
## Ground types of the collision -> kind (TONES in light_field.glslinc): 1 walls and roofs, 2 road, 3 stone, 4 grass, 5 gravel, 6 wood, 7 metal
const KINDS := {"ASPHALT": 2, "ASPHALT_OLD": 2, "COBBLESTONE": 3, "CONCRETE": 3, "DIRT": 5, "GRASS": 4, "GRAVEL": 5, "LEAVES_STRONG": 4, "LEAVES_THIN": 4,
		"METAL": 7, "ROCK": 5, "WOOD": 6, "WATER": 2}

var world: TicinoWorld
var daylight: Daylight
var on := false
var steps_a_frame := 1                   ## more behind the loading screen; 0: nothing at all (tests)
var rounds := ROUNDS
var hurry := false                       ## behind the loading screen: as much a frame as it takes
var pieces := 2                          ## frames over which the walls of a tile are laid into the grid
var clocked := false                     ## tests: the card's clock before and after each piece of work (tests/light_cost.gd)
var spent := {}                          ## tests: what took how long on the main thread since the test last emptied it, in microseconds
var _rd: RenderingDevice
var _pipes := {}                         # name -> [shader, pipeline]
var _tex := {}                           # name -> RID
var _shown := {}                         # name -> Texture2DRD / Texture3DRD
var _linear: RID
var _nearest: RID
var _sets := {}
var _buffers := {}                       # name -> [RID, bytes it holds, the set that reads it]: kept, for new ones at every tile stopped the picture
var _there := {}                         # tile -> true: stands in the grid
var _rounds := {}                        # tile -> [rounds done, step of the one that runs]
var _lit := {}                           # tile -> true: has had a whole round, the surfaces may read it
var _sunny := {}                         # tile -> the sun's number for which it was made
var _sun_no := 0
var _sun := Vector3.ZERO
var _tones := {}                         # zone -> PackedFloat32Array of its layers' colours
var _task := -1
var _made := {}
var _fades := Vector3(-1, -1, 1)         # the place whose light has just come, and how much of it is shown
var _laid := Vector2i(1 << 30, 0)
var _laying := {}                        # the tile whose walls are being laid: tile, parts, next, each (triangles a frame), corner, bytes, sent
var _doing := Vector2i(1 << 30, 0)
var _here := Vector2i(1 << 30, 0)


func _init(w: TicinoWorld, d: Daylight) -> void:
	name = "LightField"
	world = w
	daylight = d


func _ready() -> void:
	WorldOrigin.shifted.connect(func(_d: Vector3) -> void: _tell())


func _took(what: String, t0: int) -> void:
	if clocked:
		spent[what] = spent.get(what, 0) + Time.get_ticks_usec() - t0


func set_on(v: bool) -> void:
	if v == on:
		return
	if v and RenderingServer.get_rendering_device() == null:
		return                                 # headless, or the compatibility renderer
	on = v
	if on:
		_setup()
	else:
		_let_go()
	_tell()


func _exit_tree() -> void:
	set_on(false)


func _setup() -> void:
	_rd = RenderingServer.get_rendering_device()
	for n: String in ["ground", "trees", "solid", "sun", "gather"]:
		var s := _rd.shader_create_from_spirv((load("res://shaders/light_%s.glsl" % n) as RDShaderFile).get_spirv())
		_pipes[n] = [s, _rd.compute_pipeline_create(s)]
	var side := M * 128
	_make("ground", RenderingDevice.DATA_FORMAT_R32_SFLOAT, side, 0)
	_make("floor", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, side, 0)
	_make("solid", RenderingDevice.DATA_FORMAT_R8_UINT, side * 2, 32)
	_make("sunny", RenderingDevice.DATA_FORMAT_R8_UNORM, side, LAYERS)
	_make("a", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, side, LAYERS)
	_make("b", RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, side, LAYERS)
	_make("c", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, side, LAYERS)
	var s := RDSamplerState.new()
	s.repeat_u = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
	s.repeat_v = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
	_nearest = _rd.sampler_create(s)
	s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	_linear = _rd.sampler_create(s)
	for n: String in ["ground", "a", "b", "c"]:
		var t: Texture = Texture2DRD.new() if n == "ground" else Texture3DRD.new()
		t.texture_rd_rid = _tex[n]
		_shown[n] = t
		RenderingServer.global_shader_parameter_set("light_" + n, t)


func _make(n: String, format: RenderingDevice.DataFormat, side: int, deep: int) -> void:
	var f := RDTextureFormat.new()
	f.format = format
	f.width = side
	f.height = side
	if deep > 0:
		f.texture_type = RenderingDevice.TEXTURE_TYPE_3D
		f.depth = deep
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT \
			| RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
	_tex[n] = _rd.texture_create(f, RDTextureView.new())
	_rd.texture_clear(_tex[n], Color(0, 0, 0, 0), 0, 1, 0, 1)


func _let_go() -> void:
	if _task >= 0:
		Pool.wait(_task)
		_task = -1
	_made = {}
	_stop_laying()
	for n: String in _shown:
		RenderingServer.global_shader_parameter_set("light_" + n, null)
	_shown.clear()
	for r: RID in _tex.values() + [_linear, _nearest]:
		_rd.free_rid(r)
	for b: Array in _buffers.values():
		_rd.free_rid(b[0])
	_buffers.clear()
	for p: Array in _pipes.values():
		_rd.free_rid(p[0])
	_tex.clear()
	_pipes.clear()
	_sets.clear()
	_there.clear()
	_rounds.clear()
	_lit.clear()
	_sunny.clear()
	_here = Vector2i(1 << 30, 0)


## Everything has to be looked at again: another place (a jump).
func clear() -> void:
	if on:
		_stop_laying()
	_there.clear()
	_rounds.clear()
	_lit.clear()
	_sunny.clear()


## Behind the loading screen: waits until the player's own tile has its light, `most` ms at the longest. The others follow while driving.
func wait_here(most := 5000) -> void:
	if not on or steps_a_frame == 0:
		return
	hurry = true
	var t0 := Time.get_ticks_msec()
	while on and not _lit.has(WorldOrigin.tile_at(world.focus)) and Time.get_ticks_msec() - t0 < most:
		await get_tree().process_frame
	hurry = false
	print("light of the place: %s after %d ms" % ["there" if _lit.has(WorldOrigin.tile_at(world.focus)) else "NOT there", Time.get_ticks_msec() - t0])


## True when the tiles round the player have their light.
func done() -> bool:
	if not on:
		return true
	if _here != WorldOrigin.tile_at(world.focus):
		return false                        # just switched on, or a jump: not looked at this place yet
	for y in range(-M / 2, M / 2 + 1):
		for x in range(-M / 2, M / 2 + 1):
			if world.index.tiles.has(_here + Vector2i(x, y)) and not _there.has(_here + Vector2i(x, y)):
				return false
	return _next().x == 1 << 30


func _process(dt: float) -> void:
	if not on or steps_a_frame == 0:
		return
	var here := WorldOrigin.tile_at(world.focus)
	if here != _here:
		_here = here
		for t: Vector2i in _there.keys():
			if maxi(absi(t.x - here.x), absi(t.y - here.y)) > M / 2:
				_there.erase(t)
				_rounds.erase(t)
				_lit.erase(t)
				_sunny.erase(t)
		for t: Vector2i in _rounds.keys():
			if maxi(absi(t.x - here.x), absi(t.y - here.y)) > LIT:
				_rounds.erase(t)           # its neighbours may change: made anew when it comes back
	_fades.z = minf(_fades.z + minf(dt, 0.05) / FADE_S, 1.0)
	var t0 := Time.get_ticks_usec()
	_tell()
	_took("tell", t0)
	t0 = Time.get_ticks_usec()
	_look_at_the_sun()
	_took("sun", t0)
	if not _laying.is_empty():
		while _lay():
			if not hurry:
				return
		_stands(_laid)
		if not hurry:
			return
	if _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		Pool.wait(_task)
		_task = -1
		var d := _made
		_made = {}
		if clocked:
			print("light read %s: files and trees %.1f ms, tones %.1f ms, walls %d KB" % [d.tile, d.took[0] / 1e3, d.took[1] / 1e3, d.bytes.size() / 1024])
		if d.get("tile") == _doing and maxi(absi(_doing.x - here.x), absi(_doing.y - here.y)) <= M / 2:
			_begin(d)
			if _laying.is_empty():
				_stands(_doing)
			if not hurry:
				return
	if _task < 0:
		t0 = Time.get_ticks_usec()
		var t := _wanting()
		_took("look", t0)
		if t.x != 1 << 30:
			_doing = t
			t0 = Time.get_ticks_usec()
			_start(t)
			_took("start", t0)
	if hurry and not _laying.is_empty():
		return
	for i in 24 if hurry else steps_a_frame:
		if not _step():
			break


## A tile is in the grid: its neighbours and it get new light.
func _stands(t: Vector2i) -> void:
	if maxi(absi(t.x - _here.x), absi(t.y - _here.y)) > M / 2:
		return
	_there[t] = true
	for y in range(-1, 2):
		for x in range(-1, 2):
			_rounds.erase(t + Vector2i(x, y))
	_sunny.clear()


## The nearest tile that is missing in the grid and whose things the map has loaded.
func _wanting() -> Vector2i:
	for ring in M / 2 + 1:
		for y in range(-ring, ring + 1):
			for x in range(-ring, ring + 1):
				var t := _here + Vector2i(x, y)
				if maxi(absi(x), absi(y)) != ring or _there.has(t) or not world.index.tiles.has(t):
					continue
				if world.index.radii[t].has(TicinoWorld.TREES_R) and not world.loaded.has("objects_%d_%d_%d" % [t.x, t.y, TicinoWorld.TREES_R]):
					continue
				if not world.loaded.has("terrain_%d_%d_0" % [t.x, t.y]):
					continue
				return t
	return Vector2i(1 << 30, 0)


## The tile whose light is to be worked on: the nearest with the fewest rounds, when all round it stands.
func _next() -> Vector2i:
	var best := Vector2i(1 << 30, 0)
	var least := ROUNDS * 100
	for y in range(-LIT, LIT + 1):
		for x in range(-LIT, LIT + 1):
			var t := _here + Vector2i(x, y)
			if not _there.has(t):
				continue
			var ready := true
			for k in 9:
				var o := t + Vector2i(k % 3 - 1, k / 3 - 1)
				ready = ready and (_there.has(o) or not world.index.tiles.has(o))
			var r: Array = _rounds.get(t, [0, 0])
			var cost: int = r[0] * 10 + absi(x) + absi(y) - (5 if r[1] > 0 else 0)
			if ready and r[0] < rounds and cost < least:
				least = cost
				best = t
	return best


# ---------------------------------------------------------------- a tile's things: on a worker
func _start(t: Vector2i) -> void:
	var zone: String = world.index.tiles[t]
	var cells := PackedStringArray()
	var at := PackedVector2Array()
	for y in 6:
		for x in 6:
			var c := t * 6 + Vector2i(x, y)
			if world.index.cells.has(c):
				cells.append(world.index.path(world.index.cells[c], "col/c_%d_%d.bin" % [c.x, c.y]))
				at.append(Vector2(x, y) * 64.0)
	var n: Node3D = world.loaded.get("objects_%d_%d_%d" % [t.x, t.y, TicinoWorld.TREES_R])
	_task = WorkerThreadPool.add_task(_read.bind(t, world.index.path(zone, "terrain/%d_%d.res" % [t.x, t.y]), cells, at,
			world.index.zones[zone].ground_types, n.get_meta("trees", {}) if n else {}, "" if _tones.has(zone) else zone, world._shaders.get(zone, {}).duplicate()))


## The mean colour of each layer of a zone's ground, linear.
func _tones_of(zone: String, par: Dictionary) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	out.resize(32 * 4)
	out.fill(0.1)
	var layers: TerrainLayers = load(world.index.path(zone, "terrain/layers.res"))
	for i in mini(layers.images.size(), 32) if layers and not par.is_empty() else 0:
		if world.index.zones[zone].layers[i].name == "Mud":          # the beds of the lakes: one sees the water
			for k in 3:
				out[i * 4 + k] = 0.03
			continue
		var im := layers.images[i].duplicate() as Image
		if im.is_compressed():
			im.decompress()
		im.clear_mipmaps()
		im.resize(1, 1, Image.INTERPOLATE_TRILINEAR)
		var c := im.get_pixel(0, 0).srgb_to_linear() * (par.layer_tint[i] as Color).srgb_to_linear()
		out[i * 4] = c.r
		out[i * 4 + 1] = c.g
		out[i * 4 + 2] = c.b
	return out


func _read(t: Vector2i, ground: String, cells: PackedStringArray, at: PackedVector2Array, types: Array, trees: Dictionary, new_zone: String, par: Dictionary) -> void:
	var t0 := Time.get_ticks_usec()
	var d: TerrainTileData = load(ground)
	var bytes := PackedByteArray()
	var parts := []                            # [corner in the tile, z0, verts, tris, count, kind]
	for i in cells.size():
		var f := FileAccess.get_file_as_bytes(cells[i])
		if f.size() < 10 or f[0] != 84:
			continue
		var base := bytes.size()
		var two := f[3] == 50                  # TCC2, see ColCell
		var z0 := f.decode_s32(4) * 0.01
		var o := 10
		for p in f.decode_u16(8):
			var g := f[o]
			var nv := f.decode_u16(o + 1)
			var nt := f.decode_u16(o + 3)
			o += 5
			var lift := 0.0
			if two:
				lift = (g >> 5) * 327.68
				g &= 31
			parts.append([at[i], z0 + lift, base + o, base + o + nv * 6, nt, KINDS.get(types[g], 1)])
			o += nv * 6 + nt * 6
		bytes.append_array(f)
	bytes.resize((bytes.size() + 7) / 4 * 4)
	var crowns := PackedFloat32Array()
	for c: Vector2i in trees:
		var rows: PackedFloat32Array = trees[c][0]
		for a in range(0, rows.size(), TreeLibrary.FLOATS):
			var v: Dictionary = TreeLibrary.all[int(rows[a + 13])]
			var s := Vector3(rows[a + 1], rows[a + 5], rows[a + 9]).length()
			var high := s * float(v.height)
			if high > 2.5:
				crowns.append_array([rows[a + 3], -rows[a + 11], rows[a + 7], roundf(high * 10.0) * 1000.0 + clampf(s * float(v.width) * 5.0, 8.0, 999.0)])
	var t1 := Time.get_ticks_usec()
	var tones := _tones_of(new_zone, par) if new_zone != "" else PackedFloat32Array()
	_made = {"tile": t, "zone": new_zone, "tones": tones, "heights": d.heights.to_byte_array() if d else PackedByteArray(), "layers": d.layers.get_data() if d else PackedByteArray(),
			"bytes": bytes, "parts": parts, "crowns": crowns, "took": [t1 - t0, Time.get_ticks_usec() - t1]}


# ---------------------------------------------------------------- on the card
static func _slot(t: Vector2i) -> Vector2i:
	return Vector2i(posmod(t.x, M), posmod(t.y, M))


func _image(binding: int, n: String) -> RDUniform:
	return ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_IMAGE, binding, [_tex[n]])


func _sampled(binding: int, n: String, soft := true) -> RDUniform:
	return ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE, binding, [_linear if soft else _nearest, _tex[n]])


## A tile's things in one go (tests).
func _put(d: Dictionary) -> void:
	_begin(d)
	while not _laying.is_empty():
		_lay()


## Ground and trees of a tile; its walls follow with _lay(), a part each frame.
func _begin(d: Dictionary) -> void:
	if d.zone != "":
		_tones[d.zone] = d.tones
	if d.heights.is_empty():
		return
	var t: Vector2i = d.tile
	var s := _slot(t)
	var layers: PackedByteArray = d.layers
	layers.resize((layers.size() + 3) / 4 * 4)
	var t0 := Time.get_ticks_usec()
	for b: Array in [["heights", d.heights], ["layers", layers], ["tones", _tones[world.index.tiles[t]].to_byte_array()]]:
		_room(b[0], b[1].size())
		_rd.buffer_update(_buffers[b[0]][0], 0, b[1].size(), b[1])
	_took("upload rest", t0)
	t0 = Time.get_ticks_usec()
	if not _sets.has("ground"):
		_sets.ground = _rd.uniform_set_create([_image(0, "ground"), _image(1, "floor"), _image(2, "solid"), _image(3, "c"),
				_buffer(4, "heights"), _buffer(5, "layers"), _buffer(6, "tones")], _pipes.ground[0], 0)
	_run("ground", _sets.ground, PackedInt32Array([s.x, s.y, 0, 0]).to_byte_array(), Vector3i(16, 16, 1))
	_took("sets, runs", t0)
	var corner := Vector2(s) * 384.0
	if not d.crowns.is_empty():
		t0 = Time.get_ticks_usec()
		var b: PackedByteArray = d.crowns.to_byte_array()
		_room("crowns", b.size())
		_rd.buffer_update(_buffers.crowns[0], 0, b.size(), b)
		_took("upload rest", t0)
		t0 = Time.get_ticks_usec()
		if not _sets.has("crowns"):
			_sets.crowns = _rd.uniform_set_create([_image(0, "solid"), _sampled(1, "ground"), _buffer(2, "crowns")], _pipes.trees[0], 0)
		var n: int = d.crowns.size() / 4
		_run("trees", _sets.crowns, PackedFloat32Array([corner.x, corner.y, SIDE]).to_byte_array() + PackedInt32Array([n]).to_byte_array(), Vector3i((n + 63) / 64, 1, 1))
		_took("sets, runs", t0)
	if d.parts.is_empty():
		return
	t0 = Time.get_ticks_usec()
	_room("walls", d.bytes.size())
	if not _sets.has("walls"):
		_sets.walls = _rd.uniform_set_create([_image(0, "solid"), _sampled(1, "ground"), _image(2, "floor"), _buffer(3, "walls")], _pipes.solid[0], 0)
	var all := 0
	for p: Array in d.parts:
		all += p[4]
	_laying = {"tile": t, "parts": d.parts, "next": 0, "from": 0, "each": all / pieces + 64, "corner": corner, "bytes": d.bytes, "sent": 0}
	_took("sets, runs", t0)


func _buffer(binding: int, n: String) -> RDUniform:
	return ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER, binding, [_buffers[n][0]])


## A buffer of this name with room for so many bytes. A larger one than before takes its place, and the sets that read it go with the old one.
func _room(n: String, bytes: int) -> void:
	const FIRST := {"heights": 257 * 257 * 4, "layers": 258 * 258, "tones": 512, "crowns": 64 * 1024, "walls": 3 * 1024 * 1024}
	if _buffers.has(n) and _buffers[n][1] >= bytes:
		return
	if _buffers.has(n):
		_rd.free_rid(_buffers[n][0])
		_sets.erase(_buffers[n][2])
	var size: int = (maxi(FIRST[n], bytes * 5 / 4 if _buffers.has(n) else bytes) + 3) / 4 * 4
	_buffers[n] = [_rd.storage_buffer_create(size), size, {"crowns": "crowns", "walls": "walls"}.get(n, "ground")]


## The next part of the walls. False when that was the last.
func _lay() -> bool:
	var t0 := Time.get_ticks_usec()
	var l := _laying
	if l.sent < l.bytes.size():
		var some := mini(A_FRAME, l.bytes.size() - l.sent)
		_rd.buffer_update(_buffers.walls[0], l.sent, some, l.bytes.slice(l.sent, l.sent + some))
		l.sent += some
		_took("upload walls", t0)
		return true
	var left: int = l.each
	if clocked:
		_rd.capture_timestamp("light<solid")
	var c := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(c, _pipes.solid[1])
	_rd.compute_list_bind_uniform_set(c, _sets.walls, 0)
	while left > 0 and l.next < l.parts.size():
		var p: Array = l.parts[l.next]
		var n := mini(p[4] - l.from, left)
		var at: Vector2 = l.corner + p[0]
		var push := PackedFloat32Array([at.x, at.y, p[1], SIDE]).to_byte_array() + PackedInt32Array([p[2], p[3] + l.from * 6, n, p[5]]).to_byte_array()
		if n > 0:
			_rd.compute_list_set_push_constant(c, push, push.size())
			_rd.compute_list_dispatch(c, (n * STRIPS + 63) / 64, 1, 1)
		left -= n
		l.from += n
		if l.from >= p[4]:
			l.from = 0
			l.next += 1
	_rd.compute_list_end()
	if clocked:
		_rd.capture_timestamp("light>solid")
	_took("lay", t0)
	if l.next < l.parts.size():
		return true
	_laid = l.tile
	_stop_laying()
	return false


func _stop_laying() -> void:
	_laying = {}


func _run(n: String, set_: RID, push: PackedByteArray, groups: Vector3i) -> void:
	if clocked:
		_rd.capture_timestamp("light<" + n)
	var c := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(c, _pipes[n][1])
	_rd.compute_list_bind_uniform_set(c, set_, 0)
	_rd.compute_list_set_push_constant(c, push, push.size())
	_rd.compute_list_dispatch(c, groups.x, groups.y, groups.z)
	_rd.compute_list_end()
	if clocked:
		_rd.capture_timestamp("light>" + n)


## The sun's place and light: when they have changed enough, every tile gets new rounds.
func _look_at_the_sun() -> void:
	var l: Dictionary = daylight._light
	if l.is_empty():
		return
	var now: Vector3 = l.sun_dir * (1.0 + l.sun.length())
	if now.distance_to(_sun) > 0.035 * _sun.length() and _next().x == 1 << 30 or _sun == Vector3.ZERO:
		_sun = now
		_sun_no += 1
		for t: Vector2i in _rounds:
			_rounds[t] = [0, 0]


## One step of the work. False when there is nothing to do.
func _step() -> bool:
	var t0 := Time.get_ticks_usec()
	var t := _next()
	_took("look", t0)
	if t.x == 1 << 30:
		return false
	t0 = Time.get_ticks_usec()
	var l: Dictionary = daylight._light
	var to := Vector3(l.sun_dir.x, -l.sun_dir.z, l.sun_dir.y)
	# first the sun's way to all that the rays can hit
	for k in 9:
		var o := t + Vector2i(k % 3 - 1, k / 3 - 1)
		if not _there.has(o) or _sunny.get(o, -1) == _sun_no:
			continue
		if not _sets.has("sun"):
			_sets.sun = _rd.uniform_set_create([_sampled(0, "ground"), _sampled(1, "solid", false), _image(2, "sunny")], _pipes.sun[0], 0)
		var at := _slot(o)
		_run("sun", _sets.sun, PackedFloat32Array([to.x, to.y, to.z, 0.0]).to_byte_array() + PackedInt32Array([at.x, at.y, 0, 128, 0, LAYERS]).to_byte_array()
				+ PackedFloat32Array([SIDE, 420.0]).to_byte_array(), Vector3i(16, 16, LAYERS))
		_sunny[o] = _sun_no
		_took("step", t0)
		return true
	if not _sets.has("gather"):
		_sets.gather = _rd.uniform_set_create([_sampled(0, "ground"), _sampled(1, "solid", false), _sampled(2, "sunny"), _sampled(3, "floor"),
				_image(4, "a"), _image(5, "b"), _image(6, "c")], _pipes.gather[0], 0)
	var r: Array = _rounds.get(t, [0, 0])
	var s := _slot(t)
	var step: int = r[1]
	_run("gather", _sets.gather, PackedFloat32Array([l.sun.x, l.sun.y, l.sun.z, r[0], to.x, to.y, to.z, 0.0]).to_byte_array()
			+ PackedInt32Array([s.x, s.y, step % 4 * ROWS, ROWS, step / 4, 1]).to_byte_array() + PackedFloat32Array([SIDE, GAIN]).to_byte_array(), Vector3i(16, ROWS / 8, 1))
	_rounds[t] = [r[0], step + 1] if step + 1 < STEPS else [r[0] + 1, 0]
	if step + 1 == STEPS and not _lit.has(t):
		_lit[t] = true
		_fades = Vector3(s.x, s.y, 1.0 if hurry else 0.0)
	_took("step", t0)
	return true


## Where the grid lies now, for the shaders.
func _tell() -> void:
	if not on:
		RenderingServer.global_shader_parameter_set("light_at", Vector4.ZERO)
		return
	var there := 0
	for t: Vector2i in _lit:
		there |= 1 << (posmod(t.y, M) * M + posmod(t.x, M))
	RenderingServer.global_shader_parameter_set("light_there", there)
	RenderingServer.global_shader_parameter_set("light_new", _fades)
	var o := _slot(WorldOrigin.tile)
	RenderingServer.global_shader_parameter_set("light_at", Vector4(o.x / float(M), o.y / float(M), 1.0 / SIDE, 1.0))
	var mid := WorldOrigin.to_scene(_here if _here.x != 1 << 30 else WorldOrigin.tile, Vector3(192, 0, -192))
	RenderingServer.global_shader_parameter_set("light_middle", Vector4(mid.x, mid.z, 384.0 * (LIT + 0.5), SOFT_M))
	var e := daylight.env
	var share := 1.0 - e.ambient_light_sky_contribution
	var c := e.ambient_light_color.srgb_to_linear() * share * e.ambient_light_energy
	RenderingServer.global_shader_parameter_set("light_all", Vector4(c.r, c.g, c.b, maxf(e.ambient_light_sky_contribution, 0.05)))
