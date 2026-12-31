class_name JetTrail
extends MeshInstance3D
## A band of smoke or vapour from one point of the jet: broader and thinner with its age.

const EVERY := 0.045                    ## s between two points

var colour := Color.WHITE
var life := 5.0
var wide := Vector2(0.25, 4.0)          ## m, when it comes out and at the end of its life
var amount := 0.0                       ## what comes out now, 0...1
var _at: Array[Vector3] = []            # newest first, in this node's axes
var _age := PackedFloat32Array()
var _much := PackedFloat32Array()
var _way := PackedFloat32Array()        # m along the band, for the picture
var _since := 0.0
var _mesh := ImmediateMesh.new()


func _init(c: Color, seconds: float, width: Vector2) -> void:
	colour = c
	life = seconds
	wide = width
	mesh = _mesh
	top_level = true
	cast_shadow = SHADOW_CASTING_SETTING_OFF
	extra_cull_margin = 200.0
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/jet_trail.gdshader")
	material_override = m


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: global_position += d)


func clear() -> void:
	_at.clear()
	_age.clear()
	_much.clear()
	_way.clear()
	_mesh.clear_surfaces()


func update(from: Vector3, dt: float) -> void:
	_since += dt
	for i in _age.size():
		_age[i] += dt
	while not _age.is_empty() and _age[-1] > life:
		_at.pop_back()
		_age.resize(_age.size() - 1)
		_much.resize(_much.size() - 1)
		_way.resize(_way.size() - 1)
	var here := from - global_position
	if _at.is_empty():
		if amount < 0.02:
			_mesh.clear_surfaces()
			return
		global_position = from                 # small numbers
		here = Vector3.ZERO
	if _since >= EVERY:
		_since = 0.0
		if amount >= 0.02 or (not _much.is_empty() and _much[0] > 0.0):
			var way := _way[0] + _at[0].distance_to(here) if not _at.is_empty() else 0.0
			_at.push_front(here)
			_age.insert(0, 0.0)
			_much.insert(0, amount if amount >= 0.02 else 0.0)
			_way.insert(0, way)
	_draw_band(here)


func _draw_band(here: Vector3) -> void:
	_mesh.clear_surfaces()
	var cam := get_viewport().get_camera_3d()
	if _at.size() < 2 or cam == null:
		return
	var eye := cam.global_position - global_position
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	var n := _at.size()
	var side := Vector3.RIGHT
	for i in range(-1, n):
		var p := here if i < 0 else _at[i]
		var before := here if i <= 0 else _at[i - 1]
		var after := _at[mini(maxi(i, 0) + 1, n - 1)] if i >= 0 else _at[0]
		var s := (after - before).cross(p - eye)
		if s.length_squared() > 1e-6:
			side = s.normalized()
		var t := 0.0 if i < 0 else _age[i] / life
		var w := lerpf(wide.x, wide.y, sqrt(t)) * 0.5
		var c := colour
		c.a *= (amount if i < 0 else _much[i]) * pow(1.0 - t, 1.4)
		var u := _way[0] + _at[0].distance_to(here) if i < 0 else _way[i]
		for k: float in [0.0, 1.0]:
			_mesh.surface_set_color(c)
			_mesh.surface_set_uv(Vector2(k, u))
			_mesh.surface_set_normal(Vector3.UP)
			_mesh.surface_add_vertex(p + side * w * (k * 2.0 - 1.0))
	_mesh.surface_end()
