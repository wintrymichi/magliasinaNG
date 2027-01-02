class_name BoatSpray
extends Node3D
## Water in the air: two sheets that the bow throws aside, the propeller's fountain, and a burst when the hull comes down hard.
## The emitters stand still and the boat's place is a number (as TyreSmoke), so a move of the origin moves the drops too.

const AMOUNT := [180, 180, 160, 90]
const SPEEDS := 16.0

var _e: Array[GPUParticles3D] = []
var _last: Array[Vector3] = []
var _slam := 0.0
var _bow := NAN                        # where the sheets start and how much they throw, without the jumps from wave to wave
var _much := 0.0


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	quad.material = ShaderMaterial.new()
	quad.material.shader = load("res://shaders/spray.gdshader")
	quad.material.render_priority = CarShade.SMOKE_BEFORE
	for i in 4:
		var e := GPUParticles3D.new()
		e.amount = AMOUNT[i]
		e.lifetime = 1.1
		e.fixed_fps = 0
		e.local_coords = true
		e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		e.process_material = ShaderMaterial.new()
		e.process_material.shader = load("res://shaders/smoke_move.gdshader")
		e.draw_pass_1 = quad
		e.emitting = false
		add_child(e)
		_e.append(e)
		_last.append(Vector3.INF)


func stop() -> void:
	for i in _e.size():
		_e[i].emitting = false
		_last[i] = Vector3.INF
	_bow = NAN
	_much = 0.0


func update(p: BoatPhysics, t: Transform3D, v: Vector3, level: float, dt: float) -> void:
	if is_nan(level):
		stop()
		return
	var k := 1.0 - exp(-dt * 4.0)
	_much = lerpf(_much, smoothstep(5.0, 17.0, p.speed) * minf(p.wet * 4.0, 1.0), k)
	_bow = p.wet_bow if is_nan(_bow) else lerpf(_bow, p.wet_bow, k)
	var fast := _much
	_slam = maxf(_slam - dt * 2.5, clampf((p.slam - 2.0) / 5.0, 0.0, 1.0))
	var b := t.basis
	var heel := -b.x.y                                     # right side low: more from there
	var wide := p._at("chine_x", _bow + 0.5)
	for i in 2:
		var side := 1.0 if i == 0 else -1.0
		var at := t * Vector3(side * maxf(wide, 0.25), 0.0, _bow + 0.5)
		at.y = level + Lake.wave(at.x, at.z) + 0.03
		var a := clampf(fast * (0.75 + 1.6 * side * heel) + _slam, 0.0, 1.0) * p.kind.spray
		var out := b.x * side * (1.6 + p.speed * 0.13 + 3.0 * _slam) + Vector3.UP * (0.9 + p.speed * 0.065 + 2.4 * _slam) + v * 0.42
		_throw(i, at, a, out, Vector4(0.9 + 0.7 * a, -7.5, 1.1, 0.75), 0.75 + 0.6 * _slam, 0.55)
	var power := clampf(p.thrust / p.kind.pull, 0.0, 1.0)
	var tail := t * Vector3(0, 0, float(p.line.z[0]) + 0.35)
	tail.y = level + Lake.wave(tail.x, tail.z) + 0.02
	# behind a fast boat a fountain stands over the propeller
	var jet := smoothstep(13.0, 30.0, p.speed) * p.prop_wet * p.kind.spray
	_throw(2, tail, clampf(jet, 0.0, 1.0), Vector3.UP * (1.2 + p.speed * 0.12) + v * 0.30, Vector4(1.5, -7.0, 0.7, 1.0), 0.7, 0.5)
	# and white water bubbles up when it starts
	var boil := power * (1.0 - smoothstep(4.0, 14.0, p.speed)) * p.prop_wet
	_throw(3, tail, boil, Vector3.UP * 0.9 - b.z * -0.8, Vector4(0.8, -4.0, 2.0, 0.5), 0.8, 0.4)


func _throw(i: int, at: Vector3, much: float, push: Vector3, kind: Vector4, spread: float, thick: float) -> void:
	var e := _e[i]
	at -= position
	if much < 0.04:
		e.emitting = false
		_last[i] = Vector3.INF
		return
	if _last[i] == Vector3.INF or _last[i].distance_to(at) > 8.0:
		_last[i] = at
	var m: ShaderMaterial = e.process_material
	m.set_shader_parameter("from", _last[i])
	m.set_shader_parameter("to", at)
	m.set_shader_parameter("push", push)
	m.set_shader_parameter("spread", spread)
	m.set_shader_parameter("kind", kind)
	m.set_shader_parameter("colour", Color(0.90, 0.94, 0.96, thick * (0.4 + 0.6 * minf(much, 1.0))))
	_last[i] = at
	e.amount_ratio = clampf(0.2 + 0.8 * much, 0.0, 1.0)
	e.visibility_aabb = AABB(at - Vector3(60, 10, 60), Vector3(120, 30, 120))
	e.emitting = true
