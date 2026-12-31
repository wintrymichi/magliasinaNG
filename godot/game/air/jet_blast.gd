class_name JetBlast
extends Node3D
## The end of a flight: a ball of fire that turns into black smoke, pieces that fly, a flash. Nothing of it hits anything.

const LIFE := 4.5

var _fire: GPUParticles3D
var _smoke: GPUParticles3D
var _bits: CPUParticles3D
var _light := OmniLight3D.new()
var _age := INF


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	_fire = _cloud(70, 1.7, "jet_fire")
	_smoke = _cloud(90, LIFE, "smoke")
	_bits = CPUParticles3D.new()
	_bits.amount = 34
	_bits.lifetime = 3.0
	_bits.one_shot = true
	_bits.emitting = false
	_bits.explosiveness = 1.0
	var box := PrismMesh.new()
	box.size = Vector3(0.45, 0.2, 0.05)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.10, 0.10, 0.11)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	box.material = m
	_bits.mesh = box
	_bits.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	_bits.emission_sphere_radius = 1.5
	_bits.direction = Vector3.UP
	_bits.spread = 75.0
	_bits.initial_velocity_min = 9.0
	_bits.initial_velocity_max = 34.0
	_bits.angular_velocity_min = -500.0
	_bits.angular_velocity_max = 500.0
	_bits.angle_min = -180.0
	_bits.angle_max = 180.0
	_bits.particle_flag_rotate_y = true
	_bits.scale_amount_min = 0.25
	_bits.scale_amount_max = 1.1
	add_child(_bits)
	_light.omni_range = 140.0
	_light.light_color = Color(1.0, 0.6, 0.3)
	_light.visible = false
	add_child(_light)


func _cloud(n: int, seconds: float, shader: String) -> GPUParticles3D:
	var e := GPUParticles3D.new()
	e.amount = n
	e.lifetime = seconds
	e.fixed_fps = 0
	e.local_coords = true
	e.one_shot = true
	e.explosiveness = 0.88 if shader == "jet_fire" else 0.55
	e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	e.draw_order = GPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	var move := ShaderMaterial.new()
	move.shader = load("res://shaders/smoke_move.gdshader")
	e.process_material = move
	var quad := QuadMesh.new()
	quad.material = ShaderMaterial.new()
	quad.material.shader = load("res://shaders/%s.gdshader" % shader)
	e.draw_pass_1 = quad
	e.visibility_aabb = AABB(Vector3(-90, -40, -90), Vector3(180, 160, 180))
	e.emitting = false
	add_child(e)
	return e


func start(at: Vector3, push: Vector3) -> void:
	global_position = at
	_age = 0.0
	var fire: ShaderMaterial = _fire.process_material
	fire.set_shader_parameter("push", push * 0.5 + Vector3(0, 6, 0))
	fire.set_shader_parameter("spread", 15.0)
	fire.set_shader_parameter("kind", Vector4(13.0, 3.0, 1.6, 1.0))
	fire.set_shader_parameter("colour", Color(0.10, 0.09, 0.08, 0.95))
	var dark: ShaderMaterial = _smoke.process_material
	dark.set_shader_parameter("push", push * 0.4 + Vector3(0, 9, 0))
	dark.set_shader_parameter("spread", 8.0)
	dark.set_shader_parameter("kind", Vector4(17.0, 1.6, 0.8, 1.0))
	dark.set_shader_parameter("colour", Color(0.09, 0.085, 0.08, 0.8))
	for e: Node in [_fire, _smoke, _bits]:
		e.restart()


func _process(dt: float) -> void:
	_age += dt
	_light.visible = _age < 1.4
	if _light.visible:
		_light.light_energy = 40.0 * exp(-_age * 3.0)
