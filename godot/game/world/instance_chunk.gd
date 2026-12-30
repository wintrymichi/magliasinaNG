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


## May run on a worker thread, before the node is in the scene.
func build() -> void:
	if multimesh != null:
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
