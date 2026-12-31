@tool
class_name InstanceChunk
extends MultiMeshInstance3D
## Repeated things (trees, lamps) of one square of a tile. The transforms are kept here and not in the MultiMesh: the
## headless Godot that makes the packages has no renderer, and a MultiMesh loses them there.

@export var mesh: Mesh
## 12 numbers an instance: the rows of its transform.
@export var xf: PackedFloat32Array
## An instance is drawn from x to y metres from the camera (y 0: no end) and grows out of the ground over the last z
## metres (world.gdshaderinc). The squares are too big to choose the detail level for a whole one.
@export var lod := Vector3.ZERO
## Every instance is within this many metres of the node.
@export var half := 0.0
## m: its tile is drawn so far, 0: no end. The instances go softly before (shaders/fade.gdshaderinc).
var last := 0.0

## The player's choices (Graphics "grass" and "detail"), the same numbers as in the shader's global parameters.
## Kept for the collision only: something else is drawn in its place (TreeLibrary.plant).
var silent := false
const SOFT := 0.1                      ## part of the distance, before and behind a change of level, in which both are drawn
static var _lock := Mutex.new()
static var grass := 1.0
static var detail := 1.0


## Sets the distances of anything of a tile that has detail levels. `n` keeps the packaged ones as meta.
static func apply(n: GeometryInstance3D) -> void:
	var own: Vector2 = n.get_meta("span", Vector2(n.visibility_range_begin, n.visibility_range_end))
	if own == Vector2.ZERO:
		return
	n.set_meta("span", own)
	var k := detail
	var h := 0.0
	var c := n as InstanceChunk
	if c:
		h = c.half
		own = Vector2(c.lod.x, c.lod.y)
		if c.lod.z > 0.0:
			k = grass
			c.visible = k > 0.0
	else:
		# whole meshes: the engine blends the two levels
		n.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		n.visibility_range_begin_margin = own.x * k * SOFT
		n.visibility_range_end_margin = own.y * k * SOFT
	var soft := SOFT if c and c.lod.z <= 0.0 else 0.0          # the same in world.gdshaderinc
	n.visibility_range_begin = maxf(own.x * k * (1.0 - soft) - h, 0.0)
	n.visibility_range_end = own.y * k * (1.0 + soft) + h if own.y > 0.0 else 0.0


## The materials of a thing that is drawn up to `m` metres from the car: copies that know it. On a worker thread.
static func set_last(n: GeometryInstance3D, m: float) -> void:
	if n is InstanceChunk:
		n.last = m
		return
	var mi := n as MeshInstance3D
	if mi == null or mi.mesh == null:
		return
	var id := StringName("last_%d" % m)
	for i in mi.mesh.get_surface_count():
		var a := mi.mesh.surface_get_material(i) as ShaderMaterial
		if a == null or not "/world_" in a.shader.resource_path:
			continue
		_lock.lock()
		var b: ShaderMaterial = a.get_meta(id) if a.has_meta(id) else null
		if b == null:
			b = ShaderMaterial.new()
			b.shader = a.shader
			b.render_priority = a.render_priority      # the order of the see-through road wear
			b.next_pass = a.next_pass
			for u: Dictionary in a.shader.get_shader_uniform_list():
				var v: Variant = a.get_shader_parameter(u.name)
				if v != null:
					b.set_shader_parameter(u.name, v)
			b.set_shader_parameter("last", m)
			a.set_meta(id, b)
		_lock.unlock()
		mi.set_surface_override_material(i, b)


## May run on a worker thread, before the node is in the scene.
func build() -> void:
	if multimesh != null or silent:
		return
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = lod != Vector3.ZERO or last > 0.0
	m.mesh = mesh
	m.instance_count = xf.size() / 12
	if m.use_custom_data:
		var buf := PackedFloat32Array()
		var tail := PackedFloat32Array([lod.x, lod.y, lod.z, last])
		for i in m.instance_count:
			buf.append_array(xf.slice(i * 12, i * 12 + 12))
			buf.append_array(tail)
		m.buffer = buf
	else:
		m.buffer = xf
	multimesh = m


func _enter_tree() -> void:
	build()
