@tool
class_name InstanceChunk
extends MultiMeshInstance3D
## Repeated things (trees, lamps) of one square of a tile. The transforms are kept here and not in the MultiMesh: the
## headless Godot that makes the packages has no renderer, and a MultiMesh loses them there.

@export var mesh: Mesh
## 12 numbers an instance: the rows of its transform.
@export var xf: PackedFloat32Array


## May run on a worker thread, before the node is in the scene.
func build() -> void:
	if multimesh != null:
		return
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.mesh = mesh
	m.instance_count = xf.size() / 12
	m.buffer = xf
	multimesh = m


func _enter_tree() -> void:
	build()
