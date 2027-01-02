class_name ShellBlast
extends Node3D
## What is seen of a tank shell that goes off: a flash, a ball of fire, sparks and smoking pieces. Smoke, dust and the pressure wave
## along the ground are Billows'.

var _fire: GPUParticles3D
var _sparks: CPUParticles3D
var _bits: CPUParticles3D
var _light := OmniLight3D.new()
var _age := INF


func _ready() -> void:
	WorldOrigin.shifted.connect(func(by: Vector3) -> void: position += by)
	var level: int = Graphics.get_option("smoke")
	_fire = JetBlast._cloud([10, 14, 20, 24][level], 1.15, 9.0)
	_fire.explosiveness = 0.94
	var look: ShaderMaterial = (_fire.draw_pass_1 as QuadMesh).material
	look.shader = load("res://shaders/blast_fire.gdshader")
	look.set_shader_parameter("glow", 14.0)
	look.set_shader_parameter("steps", [2, 3, 4, 5][level])
	look.set_shader_parameter("billows", Daylight.soft_noise)
	add_child(_fire)
	_sparks = _flying(46, 1.1, Vector3(0.014, 0.28, 0.014), true)
	_bits = _flying(40, 3.2, Vector3(0.22, 0.16, 0.12), false)
	_light.light_color = Color(1.0, 0.68, 0.38)
	_light.visible = false
	add_child(_light)


func _flying(n: int, seconds: float, size: Vector3, glows: bool) -> CPUParticles3D:
	var e := CPUParticles3D.new()
	e.amount = n
	e.lifetime = seconds
	e.one_shot = true
	e.emitting = false
	e.explosiveness = 1.0
	e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var box := BoxMesh.new()
	box.size = size
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.30, 0.25, 0.21)
	if glows:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(3.2, 1.25, 0.28)
		e.particle_flag_align_y = true
	else:
		e.angular_velocity_min = -600.0
		e.angular_velocity_max = 600.0
		e.angle_max = 360.0
		e.particle_flag_rotate_y = true
	box.material = m
	e.mesh = box
	e.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	e.emission_sphere_radius = 0.5
	e.spread = 78.0
	e.damping_min = 1.0
	e.damping_max = 6.0
	e.scale_amount_min = 0.3
	e.scale_amount_max = 1.2
	add_child(e)
	return e


func busy() -> bool:
	return _age < 1.2


## out: away from the surface that was hit.
func start(at: Vector3, out: Vector3, size: float, lit: bool) -> void:
	global_position = at
	_age = 0.0
	var m: ShaderMaterial = _fire.process_material
	m.set_shader_parameter("push", out * 5.0 + Vector3(0, 2.5, 0))
	m.set_shader_parameter("spread", size * 2.1)
	m.set_shader_parameter("kind", Vector4(size, 4.0, 4.5, 1.0))
	m.set_shader_parameter("colour", Color(0.16, 0.14, 0.125, 0.95))
	for e: CPUParticles3D in [_sparks, _bits]:
		e.direction = (out + Vector3(0, 0.5, 0)).normalized()
		e.initial_velocity_min = 8.0 if e == _bits else 16.0
		e.initial_velocity_max = 26.0 if e == _bits else 48.0
	_light.omni_range = size * 9.0
	_light.position = out * 1.5
	_light.visible = lit
	for e: Node in [_fire, _sparks, _bits]:
		e.restart()


func _process(dt: float) -> void:
	_age += dt
	if _light.visible:
		_light.light_energy = 60.0 * exp(-_age * 14.0) + 16.0 * exp(-_age * 4.0)
		_light.visible = _age < 1.3
