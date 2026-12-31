class_name DrawAhead
extends Node3D
## Draws things that only come into the picture later (vehicles, dust and pieces of a house) in the first pictures of the
## world, too small to be seen: the card's programs for them are then made behind the loading screen, not at the first hit.
## ShaderWarmup is not enough, its little picture has other effects switched on, and for the card that is another program.
## CarDamage.draw_ahead does the same for the car's own parts.

const PICTURES := 20

var _make: Callable                      # gives the things as Array[Node3D]
var _things: Array = []
var _drawn := 0


func _init(make: Callable) -> void:
	_make = make


func _ready() -> void:
	_again()
	Graphics.changed.connect(func(_key: String) -> void: _again())        # other effects, other programs


func _again() -> void:
	for n: Node3D in _things:
		n.queue_free()
	_things = _make.call()
	_drawn = 0
	for n: Node3D in _things:
		n.scale = Vector3.ONE * 0.001
		if n is GeometryInstance3D:
			n.extra_cull_margin = 1000.0
		add_child(n)


func _process(_dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if _things.is_empty() or cam == null or get_viewport().disable_3d:
		return
	_drawn += 1
	for n: Node3D in _things:
		# particles do not take the scale of their node, dust would hang before the road as a brown pane: so far off, under the ground
		n.global_position = cam.global_position - cam.global_basis.z * (300.0 if n is GPUParticles3D else 3.0) + (Vector3.DOWN * 80.0 if n is GPUParticles3D else Vector3.ZERO)
	if _drawn > PICTURES:
		for n: Node3D in _things:
			n.queue_free()
		_things.clear()


## A vehicle of the traffic (one with see-through glass), its points of light, a traffic light.
static func traffic() -> Array:
	var out := []
	if TrafficModels.meshes.is_empty():
		return out
	for mesh: Mesh in [TrafficModels.meshes[1][0], TrafficModels.halo, TrafficModels.signal_head]:
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_colors = true
		m.use_custom_data = true
		m.mesh = mesh
		m.instance_count = 1
		m.buffer = PackedFloat32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 7, 0, 0, 0, 0, 0, 0])
		var n := MultiMeshInstance3D.new()
		n.multimesh = m
		if mesh == TrafficModels.halo:
			n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		out.append(n)
	return out


## A lump of wall, a brick, dust and flakes.
static func rubble(r: Rubble) -> Array:
	var out := []
	for d: Dictionary in [r._lumps[0], r._bricks[0]]:
		var n := MeshInstance3D.new()
		n.mesh = d.mesh
		out.append(n)
	for p: GPUParticles3D in [r._dust[0], r._flakes[0]]:
		var q := GPUParticles3D.new()
		q.amount = 2
		q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		q.process_material = p.process_material
		q.draw_pass_1 = p.draw_pass_1
		q.visibility_aabb = p.visibility_aabb
		out.append(q)
	return out
