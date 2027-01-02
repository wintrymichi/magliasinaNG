class_name BoatWake
extends RefCounted
## The boat's own waves and foam: wake.glsl on a square of 256 m that goes with the boat. Without a RenderingDevice
## (Compatibility, headless) there are none, and `ready` stays false.

const CELLS := 512
const CELL_M := 0.5                    ## 384 m are a whole number of them: a move of the origin does not show
const STEP := 1.0 / 60.0
const R := 6

var picture := Texture2DRD.new()       ## for the water's shader
var ready := false
var corner := Vector2i.ZERO            ## the square's first cell, counted from the scene's zero
var _rd: RenderingDevice
var _shader: RID
var _pipe: RID
var _states: Array[RID] = []
var _push: RID
var _out: RID
var _kernel: RID
var _sets: Array[RID] = []
var _turn := 0
var _left := 0.0
var _moved := Vector2i.ZERO            # not told to the card yet
var _stern := Vector2.INF              # of the last step, in the scene


func _init() -> void:
	_rd = RenderingServer.get_rendering_device()
	if _rd:
		RenderingServer.call_on_render_thread(_make)


## How deep water answers to a push, as weights of the cells round it (Tessendorf, Interactive Water Surfaces).
static func kernel() -> PackedFloat32Array:
	var line := PackedFloat32Array()
	line.resize(R * 2 * R * 2)
	const DQ := 0.01
	var g0 := 0.0
	for n in range(1, 1000):
		var q := n * DQ
		g0 += q * q * exp(-q * q)
	var out := PackedFloat32Array()
	var all := 0.0
	for j in range(-R, R + 1):
		for i in range(-R, R + 1):
			var r := sqrt(float(i * i + j * j))
			var g := 0.0
			for n in range(1, 1000):
				var q := n * DQ
				g += q * q * exp(-q * q) * _bessel(q * r)
			out.append(g / g0)
			all += g / g0
	# a level surface is not pushed: what the cut edge of the kernel lacks goes to the cells round its rim
	var rim := 0.0
	for j in range(-R, R + 1):
		for i in range(-R, R + 1):
			rim += smoothstep(2.0, 6.0, sqrt(float(i * i + j * j))) if i * i + j * j <= R * R + 4 else 0.0
	for j in range(-R, R + 1):
		for i in range(-R, R + 1):
			if i * i + j * j <= R * R + 4:
				out[(j + R) * (2 * R + 1) + i + R] -= all * smoothstep(2.0, 6.0, sqrt(float(i * i + j * j))) / rim
	return out


static func _bessel(x: float) -> float:
	if x < 8.0:
		var y := x * x
		return (57568490574.0 + y * (-13362590354.0 + y * (651619640.7 + y * (-11214424.18 + y * (77392.33017 + y * -184.9052456))))) \
				/ (57568490411.0 + y * (1029532985.0 + y * (9494680.718 + y * (59272.64853 + y * (267.8532712 + y)))))
	return sqrt(0.636619772 / x) * cos(x - 0.785398164)


func _make() -> void:
	_shader = _rd.shader_create_from_spirv((load("res://shaders/wake.glsl") as RDShaderFile).get_spirv())
	if not _shader.is_valid():
		return
	_pipe = _rd.compute_pipeline_create(_shader)
	var f := RDTextureFormat.new()
	f.width = CELLS
	f.height = CELLS
	f.format = RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT \
			| RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
	for i in 2:
		_states.append(_rd.texture_create(f, RDTextureView.new()))
		_rd.texture_clear(_states[i], Color(0, 0, 0, 0), 0, 1, 0, 1)
	_out = _rd.texture_create(f, RDTextureView.new())
	_rd.texture_clear(_out, Color(0, 0, 0, 0), 0, 1, 0, 1)
	f.format = RenderingDevice.DATA_FORMAT_R32_SFLOAT
	_push = _rd.texture_create(f, RDTextureView.new())
	var k := kernel().to_byte_array()
	_kernel = _rd.storage_buffer_create(k.size(), k)
	for i in 2:
		var u: Array[RDUniform] = []
		for e: Array in [[0, _states[i]], [1, _states[1 - i]], [2, _push], [3, _out]]:
			var x := RDUniform.new()
			x.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE
			x.binding = e[0]
			x.add_id(e[1])
			u.append(x)
		var b := RDUniform.new()
		b.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
		b.binding = 4
		b.add_id(_kernel)
		u.append(b)
		_sets.append(_rd.uniform_set_create(u, _shader, 0))
	_made.call_deferred()


func _made() -> void:
	picture.texture_rd_rid = _out
	ready = true


func free_all() -> void:
	ready = false
	picture.texture_rd_rid = RID()
	if _rd:
		RenderingServer.call_on_render_thread(_free)


func _free() -> void:
	for r: RID in _sets + _states + [_out, _push, _kernel, _shader]:
		if r.is_valid():
			_rd.free_rid(r)
	_sets.clear()


## Calm water again: the boat was put somewhere else.
func clear() -> void:
	_stern = Vector2.INF
	if ready:
		RenderingServer.call_on_render_thread(func() -> void:
			for t in _states + [_out]:
				_rd.texture_clear(t, Color(0, 0, 0, 0), 0, 1, 0, 1))


func shift(d: Vector3) -> void:
	corner += Vector2i(roundi(d.x / CELL_M), roundi(d.z / CELL_M))
	if _stern != Vector2.INF:
		_stern += Vector2(d.x, d.z)


## Once a picture. `p`: the boat's physics, `t`: where it is drawn.
func update(p: BoatPhysics, t: Transform3D, v: Vector3, dt: float) -> void:
	if not ready:
		return
	_left = minf(_left + dt, STEP * 3.0)
	var fwd := Vector2(-t.basis.z.x, -t.basis.z.z).normalized()
	var at := Vector2(t.origin.x, t.origin.z)
	# more of the square lies behind the boat
	var mid := at + Vector2(v.x, v.z).limit_length(20.0) * -3.0
	var want := Vector2i(roundi(mid.x / CELL_M / 8.0), roundi(mid.y / CELL_M / 8.0)) * 8 - Vector2i(CELLS, CELLS) / 2
	while _left >= STEP:
		_left -= STEP
		var by := want - corner
		if maxi(absi(by.x), absi(by.y)) >= CELLS:
			clear()
			by = Vector2i.ZERO
		corner = want
		var stern: float = p.line.z[0]
		var tail := at - fwd * (stern + 0.3)
		if _stern == Vector2.INF or _stern.distance_to(tail) > 4.0:
			_stern = tail
		# the weight that the water carries now, where the hull touches it
		var long := maxf(stern - p.wet_bow, 1.2) / 2.0
		var wide: float = p._at("chine_x", 0.0)
		var deep := clampf(p.mass * 1.35 / (1000.0 * PI * 0.67 * long * wide), 0.0, 0.5) * minf(p.wet * 4.0, 1.0)
		var q := (at - fwd * (stern - long)) / CELL_M - Vector2(corner)
		var run := clampf(p.speed / 9.0, 0.0, 1.0)
		var power := clampf(absf(p.thrust) / p.kind.pull, 0.0, 1.0) * p.prop_wet
		var a := _stern / CELL_M - Vector2(corner)
		var b := tail / CELL_M - Vector2(corner)
		_stern = tail
		var f := PackedFloat32Array([q.x, q.y, fwd.x, fwd.y, long / CELL_M, wide / CELL_M, deep, run * minf(p.wet * 3.0, 1.0) * 0.9, a.x, a.y, b.x, b.y,
				maxf(power * 0.9, run * 0.75) * minf(p.wet * 4.0, 1.0), (wide * 0.9 + 0.3) / CELL_M, clampf((p.slam - 2.0) / 5.0, 0.0, 1.0), CELL_M]).to_byte_array()
		var last := PackedFloat32Array([STEP, 0.08, 11.0, 0.0]).to_byte_array()
		RenderingServer.call_on_render_thread(_step.bind(f, by, last, _turn))
		_turn = 1 - _turn


func _step(f: PackedByteArray, by: Vector2i, last: PackedByteArray, turn: int) -> void:
	if _sets.is_empty():
		return
	for n in 2:
		var c := _rd.compute_list_begin()
		_rd.compute_list_bind_compute_pipeline(c, _pipe)
		_rd.compute_list_bind_uniform_set(c, _sets[turn], 0)
		var bytes := f + PackedInt32Array([by.x, by.y, n, CELLS]).to_byte_array() + last
		_rd.compute_list_set_push_constant(c, bytes, bytes.size())
		_rd.compute_list_dispatch(c, CELLS / 8, CELLS / 8, 1)
		_rd.compute_list_end()
