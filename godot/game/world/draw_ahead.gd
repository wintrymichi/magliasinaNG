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
	for mesh: Mesh in [TrafficModels.meshes[1][0], TrafficModels.halo, TrafficModels.signals[0]]:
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


## A puff of tyre smoke.
static func smoke() -> Array:
	var q := GPUParticles3D.new()
	q.amount = 2
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	q.process_material = ShaderMaterial.new()
	q.process_material.shader = load("res://shaders/smoke_move.gdshader")
	var quad := QuadMesh.new()
	quad.material = ShaderMaterial.new()
	quad.material.shader = load("res://shaders/smoke.gdshader")
	q.draw_pass_1 = quad
	q.visibility_aabb = AABB(Vector3(-9, -9, -9), Vector3(18, 18, 18))
	return [q]


## What the jet shows later: its flame, a band of smoke, the fire of a crash and its pieces.
## What an explosion shows, and the round before it.
static func explosion(x: Explosions) -> Array:
	var out := []
	for m: Mesh in [JetGun.tracer(), JetGun.flash()]:
		var f := MeshInstance3D.new()
		f.mesh = m
		f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		out.append(f)
	if TrafficModels.meshes:
		var w := MultiMeshInstance3D.new()
		w.multimesh = TrafficBodies.one_of(TrafficModels.wrecked(1, []), 0.0, 0.0, 0.0)
		out.append(w)
	var b := x._bursts[0]
	for p: GPUParticles3D in [b._fire, b._smoke]:
		var q := p.duplicate() as GPUParticles3D
		q.amount = 2
		q.one_shot = false
		q.emitting = true
		out.append(q)
	return out


## What a tank shell makes, with the clouds.
static func shell(x: Explosions) -> Array:
	var out := []
	for p: GPUParticles3D in [x._shells[0]._fire] + x.billows._clouds.slice(0, 1):
		var q := p.duplicate() as GPUParticles3D
		q.amount = 2
		q.one_shot = false
		q.emitting = true
		out.append(q)
	return out


static func jet(j: Jet) -> Array:
	var out := []
	for k in 2:
		var f := MeshInstance3D.new()
		f.mesh = (j.body.get_node("flame_%d" % k) as MeshInstance3D).mesh
		f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		out.append(f)
	var band := ImmediateMesh.new()
	band.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for p: Vector3 in [Vector3.ZERO, Vector3.RIGHT, Vector3.UP, Vector3(1, 1, 0)]:
		band.surface_set_color(Color.WHITE)
		band.surface_set_uv(Vector2(p.x, p.y))
		band.surface_set_normal(Vector3.UP)
		band.surface_add_vertex(p)
	band.surface_end()
	var b := MeshInstance3D.new()
	b.mesh = band
	b.material_override = j._smoke.material_override
	b.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	out.append(b)
	var fire := j.blast._fire.duplicate() as GPUParticles3D
	fire.amount = 2
	fire.one_shot = false
	fire.emitting = true
	out.append(fire)
	var bits := j.blast._bits.duplicate() as CPUParticles3D
	bits.amount = 2
	bits.local_coords = true                # else it asks for its place before it has one
	bits.one_shot = false
	bits.emitting = true
	out.append(bits)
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


## The kinds of thing the map is made of: shader, vertex format, whether it is one of many in a MultiMesh, whether it casts a shadow.
## Godot builds a program for each at the first picture that has one, some 30 of them in the first metres of a drive. All
## those of a drive are in here: `tests/kinds.gd` looks for more. A new shader or vertex format of the exporter belongs here.
const NTU := Mesh.ARRAY_FORMAT_VERTEX | Mesh.ARRAY_FORMAT_NORMAL | Mesh.ARRAY_FORMAT_TANGENT | Mesh.ARRAY_FORMAT_TEX_UV
const NTCU := NTU | Mesh.ARRAY_FORMAT_COLOR
const UV2 := Mesh.ARRAY_FORMAT_TEX_UV2
const ROW := Mesh.ARRAY_FORMAT_CUSTOM0      # four bytes (type 0)
const TREE := NTCU | Mesh.ARRAY_FORMAT_CUSTOM0 | Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
const WORLD := [
	["terrain", Mesh.ARRAY_FORMAT_VERTEX | Mesh.ARRAY_FORMAT_TEX_UV, false, true],
	["far", NTCU & ~Mesh.ARRAY_FORMAT_TEX_UV, false, false],
	["water", NTU, false, true],
	["world_opaque", NTU, false, true], ["world_opaque", NTCU, false, true], ["world_opaque", NTCU, true, true],
	["world_opaque_2s", NTU, false, true], ["world_opaque_2s", NTCU, false, true],
	["world_scissor", NTU, false, true], ["world_scissor", NTCU, false, true], ["world_scissor", NTCU, true, true], ["world_scissor", NTCU, true, false],
	["world_scissor_2s", NTU, false, true], ["world_scissor_2s", NTCU, false, true],
	["world_blend", NTU, false, true], ["world_blend", NTCU, false, true], ["world_blend_2s", NTU, false, true],
	# the small parts of the houses (house_looks), with a second UV
	["world_opaque", NTU | UV2, false, false], ["world_opaque", NTCU | UV2, false, false],
	["world_opaque_2s", NTU | UV2, false, false], ["world_opaque_2s", NTCU | UV2, false, false],
	["world_blend", NTU | UV2, false, false], ["world_blend", NTCU | UV2, false, false],
	# packages with many materials in a surface (BUILDER 15)
	["world_opaque_many", NTU | ROW, false, true], ["world_opaque_many", NTCU | ROW, false, true],
	["world_opaque_many", NTU | ROW, false, false], ["world_opaque_many", NTCU | ROW, false, false],
	["world_opaque_many_2s", NTU | ROW, false, true], ["world_opaque_many_2s", NTCU | ROW, false, true],
	["world_opaque_many_2s", NTU | ROW, false, false], ["world_opaque_many_2s", NTCU | ROW, false, false],
	["world_scissor_many", NTU | ROW, false, true], ["world_scissor_many", NTCU | ROW, false, true],
	["world_scissor_many_2s", NTU | ROW, false, true], ["world_scissor_many_2s", NTCU | ROW, false, true],
	["world_blend_many", NTU | ROW, false, true], ["world_blend_many", NTCU | ROW, false, true], ["world_blend_many_2s", NTU | ROW, false, true],
	["world_blend_many", NTU | ROW, false, false], ["world_blend_many", NTCU | ROW, false, false],
	# the same with the house or piece of each vertex in a second UV (manifest format 2)
	["world_opaque_many", NTU | ROW | UV2, false, true], ["world_opaque_many", NTCU | ROW | UV2, false, true],
	["world_opaque_many", NTU | ROW | UV2, false, false], ["world_opaque_many", NTCU | ROW | UV2, false, false],
	["world_opaque_many_2s", NTU | ROW | UV2, false, true], ["world_opaque_many_2s", NTCU | ROW | UV2, false, true],
	["world_opaque_many_2s", NTU | ROW | UV2, false, false], ["world_opaque_many_2s", NTCU | ROW | UV2, false, false],
	["world_scissor_many", NTU | ROW | UV2, false, true], ["world_scissor_many", NTCU | ROW | UV2, false, true],
	["world_scissor_many_2s", NTU | ROW | UV2, false, true], ["world_scissor_many_2s", NTCU | ROW | UV2, false, true],
	["world_blend_many", NTU | ROW | UV2, false, true], ["world_blend_many", NTCU | ROW | UV2, false, true],
	["world_blend_many", NTU | ROW | UV2, false, false], ["world_blend_many", NTCU | ROW | UV2, false, false],
	["tree_wood", TREE, true, true], ["tree_leaves", TREE, true, true], ["tree_far", NTU, true, true],
	["far_wood", NTU, true, false], ["far_wood_shadow", NTU, true, false], ["tree_shadow", NTU, true, false],
	["tree_wood", TREE, true, false], ["tree_leaves", TREE, true, false],
	["grass", (TREE | Mesh.ARRAY_FORMAT_CUSTOM1) & ~Mesh.ARRAY_FORMAT_TEX_UV, true, false],
]


static func world() -> Array:
	var out := []
	for k: Array in WORLD:
		var mesh := _triangle(k[1])
		var mat := ShaderMaterial.new()
		mat.shader = load("res://shaders/%s.gdshader" % k[0])
		mesh.surface_set_material(0, mat)
		var n: GeometryInstance3D
		if k[2]:
			var m := MultiMesh.new()
			m.transform_format = MultiMesh.TRANSFORM_3D
			m.use_custom_data = true
			m.mesh = mesh
			m.instance_count = 1
			m.buffer = PackedFloat32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0])
			n = MultiMeshInstance3D.new()
			n.multimesh = m
		else:
			n = MeshInstance3D.new()
			n.mesh = mesh
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if k[3] else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		out.append(n)
	return out


static func _triangle(format: int) -> ArrayMesh:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP])
	a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2])
	var flags := 0
	if format & Mesh.ARRAY_FORMAT_NORMAL:
		a[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	if format & Mesh.ARRAY_FORMAT_TANGENT:
		a[Mesh.ARRAY_TANGENT] = PackedFloat32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1])
	if format & Mesh.ARRAY_FORMAT_COLOR:
		a[Mesh.ARRAY_COLOR] = PackedColorArray([Color.WHITE, Color.WHITE, Color.WHITE])
	if format & Mesh.ARRAY_FORMAT_TEX_UV:
		a[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN])
	if format & UV2:
		a[Mesh.ARRAY_TEX_UV2] = a[Mesh.ARRAY_TEX_UV]
	if format & Mesh.ARRAY_FORMAT_CUSTOM0:
		if format >> Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT & 7 == Mesh.ARRAY_CUSTOM_RGBA8_UNORM:
			var c := PackedByteArray()
			c.resize(12)
			a[Mesh.ARRAY_CUSTOM0] = c
		else:
			var c := PackedFloat32Array()
			c.resize(12)
			a[Mesh.ARRAY_CUSTOM0] = c
		flags = MeshFile.flags(a)
	if format & Mesh.ARRAY_FORMAT_CUSTOM1:
		a[Mesh.ARRAY_CUSTOM1] = a[Mesh.ARRAY_CUSTOM0]
		flags |= Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, flags)
	return m
