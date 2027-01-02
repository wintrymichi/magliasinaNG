class_name TankSmoke
extends MeshInstance3D
## What comes out of the barrel with a shell: a tongue of fire, smoke ahead and to both sides of the muzzle brake, and the dust that the blast
## sends over the ground below. One volume, shaders/muzzle_blast.gdshader; it is drawn only as long as there is something to see.

const LIFE := 3.2
const HALF := Vector3(10.0, 5.0, 11.0)
const MID := Vector3(0, 1.5, -6.0)

var _mat := ShaderMaterial.new()
var _age := LIFE


func _init() -> void:
	top_level = true
	visible = false
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# seen from inside too: the faces that look away are drawn
	var b := BoxMesh.new()
	b.size = HALF * 2.0
	var a := b.get_mesh_arrays()
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	for i in v.size():
		v[i] += MID
	a[Mesh.ARRAY_VERTEX] = v
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	mesh = m
	_mat.shader = load("res://shaders/muzzle_blast.gdshader")
	_mat.render_priority = CarShade.SMOKE_BEFORE
	_mat.set_shader_parameter("half_size", HALF)
	_mat.set_shader_parameter("mid", MID)
	_mat.set_shader_parameter("life", LIFE)
	material_override = _mat


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	_mat.set_shader_parameter("billows", Daylight.soft_noise)


## m: the muzzle, the barrel points along its -z; v: of the tank; ground: height of the ground there, NAN if it is not known.
func start(m: Transform3D, v: Vector3, ground: float) -> void:
	var way := -m.basis.z.normalized()
	var flat := Basis(Vector3.UP, atan2(-way.x, -way.z))
	global_transform = Transform3D(flat, m.origin)
	_mat.set_shader_parameter("way", flat.inverse() * way)
	_mat.set_shader_parameter("drift", flat.inverse() * v * 0.5)
	_mat.set_shader_parameter("ground", -99.0 if is_nan(ground) else minf(ground - m.origin.y, -0.3))
	_mat.set_shader_parameter("seed", randf() * 20.0)
	_age = 0.0
	_mat.set_shader_parameter("age", 0.016)
	visible = true


func stop() -> void:
	_age = LIFE
	visible = false


func _process(dt: float) -> void:
	if not visible:
		return
	_age += dt
	_mat.set_shader_parameter("age", _age)
	visible = _age < LIFE
