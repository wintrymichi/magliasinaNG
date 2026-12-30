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

## The player's choices (Graphics "grass" and "detail"), the same numbers as in the shader's global parameters.
## Kept for the collision only: something else is drawn in its place (TreeLibrary.plant).
var silent := false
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
	n.visibility_range_begin = maxf(own.x * k - h, 0.0)
	n.visibility_range_end = own.y * k + h if own.y > 0.0 else 0.0


## May run on a worker thread, before the node is in the scene.
func build() -> void:
	if multimesh != null or silent:
		return
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = lod != Vector3.ZERO
	m.mesh = mesh
	m.instance_count = xf.size() / 12
	if m.use_custom_data:
		var buf := PackedFloat32Array()
		var tail := PackedFloat32Array([lod.x, lod.y, lod.z, 0.0])
		for i in m.instance_count:
			buf.append_array(xf.slice(i * 12, i * 12 + 12))
			buf.append_array(tail)
		m.buffer = buf
	else:
		m.buffer = xf
	multimesh = m


func _enter_tree() -> void:
	build()
