class_name Billows
extends Node3D
## Large clouds of smoke and dust that stay and drift: of a shell, of a house that comes down. The puffs are those of the tyres
## (smoke.gdshader), volumetric when the graphics say so; how many there are and how long they stay follows the same option.

const MANY := 5                          ## clouds at a time; the oldest gives way
const AMOUNT := [0, 12, 22, 26]          ## puffs, by Graphics' smoke
const LIFE := [0.0, 5.0, 9.0, 15.0]      ## s
const STEPS := 4

var car: Car
var _clouds: Array[GPUParticles3D] = []
var _looks: Array[ShaderMaterial] = []
var _ages := PackedFloat32Array()
var _next := 0


func _init(c: Car) -> void:
	car = c
	name = "Billows"


func _ready() -> void:
	WorldOrigin.shifted.connect(func(by: Vector3) -> void:
		for e in _clouds:
			e.position += by)
	Graphics.changed.connect(func(k: String) -> void:
		if k == "smoke":
			_clear())


func _clear() -> void:
	for e in _clouds:
		e.queue_free()
	_clouds.clear()
	_looks.clear()
	_ages.clear()
	_next = 0


## Made when the first is needed.
func arm() -> void:
	var level: int = Graphics.get_option("smoke")
	if not _clouds.is_empty() or level == 0:
		return
	var look := ShaderMaterial.new()
	look.shader = load("res://shaders/smoke.gdshader")
	look.render_priority = CarShade.SMOKE_BEFORE
	if level == 3:
		look.set_shader_parameter("steps", STEPS)
		look.set_shader_parameter("billows", Daylight.soft_noise)
	var behind: ShaderMaterial = look.duplicate()
	behind.render_priority = CarShade.SMOKE_BEHIND
	behind.set_shader_parameter("nearer", -1.0)
	look.next_pass = behind
	_looks = [look, behind]
	var quad := QuadMesh.new()
	quad.material = look
	for i in MANY * 2:                       # each with a ring that runs along the ground
		var ring := i >= MANY
		var e := GPUParticles3D.new()
		e.amount = maxi(AMOUNT[level] * (2 if ring else 3) / 3, 6)
		e.lifetime = 1.8 if ring else LIFE[level]
		e.one_shot = true
		e.explosiveness = 1.0 if ring else 0.93
		e.fixed_fps = 0
		e.local_coords = true
		e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		e.draw_order = GPUParticles3D.DRAW_ORDER_VIEW_DEPTH
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/smoke_move.gdshader")
		e.process_material = m
		e.draw_pass_1 = quad
		e.visibility_aabb = AABB(Vector3(-50, -15, -50), Vector3(100, 90, 100))
		e.emitting = false
		add_child(e)
		_clouds.append(e)
		_ages.append(INF)


## size: of a puff at its end (m), spread: m/s at the start, rise: m/s2, stays: share of the time.
func cloud(at: Vector3, size: float, colour: Color, spread: float, rise: float, stays: float, push := Vector3.ZERO, wave := 0.0) -> void:
	arm()
	if _clouds.is_empty():
		return
	_start(_next, at, size, colour, spread, rise, stays, 1.5, push, 0.0)
	if wave > 0.0:
		_start(_next + MANY, at, size * 0.55, Color(0.70, 0.66, 0.58, 0.45), 1.5, 0.02, 1.0, 2.6, Vector3.ZERO, wave)
	_next = (_next + 1) % MANY


func _start(i: int, at: Vector3, size: float, colour: Color, spread: float, rise: float, stays: float, drag: float, push: Vector3, ring: float) -> void:
	var e := _clouds[i]
	e.position = at
	var m: ShaderMaterial = e.process_material
	m.set_shader_parameter("from", Vector3.ZERO)
	m.set_shader_parameter("to", Vector3.ZERO)
	m.set_shader_parameter("push", push)
	m.set_shader_parameter("spread", spread)
	m.set_shader_parameter("ring", ring)
	m.set_shader_parameter("colour", colour)
	m.set_shader_parameter("kind", Vector4(size, rise, drag, stays))
	e.restart()
	_ages[i] = 0.0


func _process(dt: float) -> void:
	var some := false
	for i in _ages.size():
		_ages[i] += dt
		some = some or _ages[i] < _clouds[i].lifetime * 1.1
	if not some:
		return
	var inside := Projection(car.global_transform.affine_inverse())
	for m in _looks:
		m.set_shader_parameter("car_at", car.global_position + Vector3.UP * 0.6)
		m.set_shader_parameter("car_in", inside)
