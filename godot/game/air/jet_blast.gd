class_name JetBlast
extends Node3D
## An explosion: a ball of fire that turns into black smoke, pieces that fly, a flash. Nothing of it hits anything. The jet's own
## end is the largest; world/explosions.gd has a row of them for what is shot at.

const LIFE := 4.5

var _fire: GPUParticles3D
var _smoke: GPUParticles3D
var _bits: CPUParticles3D
var _light := OmniLight3D.new()
var _age := INF
var _bright := 1.0
var _much := 1.0


## much: share of the puffs and pieces, for those of which there are many at a time.
func _init(much := 1.0) -> void:
	_much = much


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	_fire = _cloud(roundi(70 * _much), 1.7, 9.0)
	_smoke = _cloud(roundi(90 * _much), LIFE, 0.0)
	add_child(_fire)
	add_child(_smoke)
	_bits = CPUParticles3D.new()
	_bits.amount = maxi(roundi(34 * _much), 6)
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
	_bits.angular_velocity_min = -500.0
	_bits.angular_velocity_max = 500.0
	_bits.angle_min = -180.0
	_bits.angle_max = 180.0
	_bits.particle_flag_rotate_y = true
	add_child(_bits)
	_light.light_color = Color(1.0, 0.6, 0.3)
	_light.visible = false
	add_child(_light)


static func _cloud(n: int, seconds: float, glow: float) -> GPUParticles3D:
	var e := GPUParticles3D.new()
	e.amount = n
	e.lifetime = seconds
	e.fixed_fps = 0
	e.local_coords = true
	e.one_shot = true
	e.explosiveness = 0.88 if glow > 0.0 else 0.55
	e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	e.draw_order = GPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	var move := ShaderMaterial.new()
	move.shader = load("res://shaders/smoke_move.gdshader")
	e.process_material = move
	var quad := QuadMesh.new()
	quad.material = ShaderMaterial.new()
	quad.material.shader = load("res://shaders/jet_fire.gdshader")
	quad.material.set_shader_parameter("glow", glow)
	e.draw_pass_1 = quad
	e.visibility_aabb = AABB(Vector3(-90, -40, -90), Vector3(180, 160, 180))
	e.emitting = false
	return e


func busy() -> bool:
	return _age < 1.2


## size: the ball of fire in metres; soot: 1 burning fuel, 0 the dust of a small charge in the ground.
func start(at: Vector3, push: Vector3, size := 13.0, soot := 1.0, lit := true) -> void:
	global_position = at
	_age = 0.0
	var k := size / 13.0
	var fire: ShaderMaterial = _fire.process_material
	fire.set_shader_parameter("push", push * 0.5 + Vector3(0, 6, 0) * k)
	fire.set_shader_parameter("spread", 15.0 * k)
	fire.set_shader_parameter("kind", Vector4(size, 3.0 * k, 1.6, lerpf(0.35, 1.0, soot)))
	fire.set_shader_parameter("colour", Color(0.10, 0.09, 0.08, 0.95))
	var dark: ShaderMaterial = _smoke.process_material
	dark.set_shader_parameter("push", push * 0.4 + Vector3(0, 9, 0) * k)
	dark.set_shader_parameter("spread", 8.0 * k)
	dark.set_shader_parameter("kind", Vector4(size * 1.3, 1.6 * k * soot, lerpf(1.8, 0.8, soot), lerpf(0.55, 1.0, soot)))
	dark.set_shader_parameter("colour", Color(0.30, 0.27, 0.23, 0.55).lerp(Color(0.07, 0.065, 0.06, 0.85), soot))
	_bits.initial_velocity_min = 9.0 * sqrt(k)
	_bits.initial_velocity_max = 34.0 * sqrt(k)
	_bits.scale_amount_min = 0.25 * sqrt(k)
	_bits.scale_amount_max = 1.1 * sqrt(k)
	_light.omni_range = 140.0 * k
	_bright = 40.0 if lit else 0.0
	for e: Node in [_fire, _smoke, _bits]:
		e.restart()


func _process(dt: float) -> void:
	_age += dt
	_light.visible = _age < 1.4 and _bright > 0.0
	if _light.visible:
		_light.light_energy = _bright * exp(-_age * 3.0)
