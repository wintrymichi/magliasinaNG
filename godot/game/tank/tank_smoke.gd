class_name TankSmoke
extends Node3D
## What comes out of the barrel with a shell: a tongue of fire, grey smoke thrown ahead and to the sides by the muzzle brake, and the dust
## that the blast lifts off the ground below. Smoke shaders and movement are those of the explosions and of the tyres.

const LIFE := 3.6

var _fire: GPUParticles3D
var _smoke: GPUParticles3D
var _dust: GPUParticles3D


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	_fire = JetBlast._cloud(26, 0.45, 9.0)
	_smoke = JetBlast._cloud(46, LIFE, 0.0)
	_dust = JetBlast._cloud(40, LIFE, 0.0)
	for e: GPUParticles3D in [_fire, _smoke, _dust]:
		add_child(e)


static func _give(e: GPUParticles3D, from: Vector3, to: Vector3, push: Vector3, spread: float, kind: Vector4, colour: Color) -> void:
	var m: ShaderMaterial = e.process_material
	m.set_shader_parameter("from", from)
	m.set_shader_parameter("to", to)
	m.set_shader_parameter("push", push)
	m.set_shader_parameter("spread", spread)
	m.set_shader_parameter("kind", kind)
	m.set_shader_parameter("colour", colour)
	e.restart()


## m: the muzzle, the barrel points along its -z; ground: height of the ground there, NAN if it is not known.
func start(m: Transform3D, v: Vector3, ground: float) -> void:
	global_position = m.origin
	var way := -m.basis.z
	_give(_fire, Vector3.ZERO, way * 3.2, way * 16.0 + v * 0.5, 5.0, Vector4(1.7, 1.0, 4.0, 1.0), Color(0.10, 0.09, 0.08, 0.9))
	_give(_smoke, Vector3.ZERO, way * 4.5, way * 9.0 + v * 0.3, 5.5, Vector4(3.2, 0.5, 1.9, 0.9), Color(0.50, 0.49, 0.47, 0.42))
	var high := m.origin.y - ground
	if not is_nan(ground) and high < 4.5 and high > 0.0:
		var low := Vector3(0, 0.3 - high, 0)
		_give(_dust, low - way * 1.5, low + way * 3.5, Vector3(way.x * 3.0, 0.8, way.z * 3.0), 6.5 * clampf(3.0 / high, 0.7, 1.4), Vector4(3.4, -0.10, 1.7, 0.95),
				Color(0.50, 0.45, 0.37, 0.34))


func stop() -> void:
	for e: GPUParticles3D in [_fire, _smoke, _dust]:
		e.restart()
		e.emitting = false
