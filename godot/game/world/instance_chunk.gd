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

## Kept for the collision only: something else is drawn in its place (TreeLibrary.plant).
var silent := false
## Of every instance one number for its shader (INSTANCE_CUSTOM.z), or empty: RoadPlants.hedges.
var kinds := PackedFloat32Array()
## What build(true) made; it is drawn from when the node enters the scene (TicinoWorld.MESHES_A_FRAME).
var made: MultiMesh
## Too far away to be drawn: its list of places is not on the card (ChunkRange).
var waits := false
const SOFT := 0.1                      ## part of the distance, before and behind a change of level, in which both are drawn
## The same numbers as in the shader's global parameters; the second is the player's choice (Graphics "detail").
static var grass := 1.0
static var detail := 1.0
## While the choice changes a few nodes a frame (TicinoWorld.shift_detail): what the shaders still go by. Things are then there for both.
static var detail_was := 1.0


## Sets the distances of anything of a tile that has detail levels. `n` keeps the packaged ones as meta.
static func apply(n: GeometryInstance3D) -> void:
	var own: Vector2 = n.get_meta("span", Vector2(n.visibility_range_begin, n.visibility_range_end))
	if own == Vector2.ZERO and not n.has_meta("span") and not n.has_meta("cells"):      # with "span": the last level, standing in for all the finer ones
		return
	n.set_meta("span", own)
	var k := minf(detail, detail_was)
	var k_end := maxf(detail, detail_was)
	var h: float = n.get_meta("half", 0.0)               # of a mesh that holds pieces of a whole tile: each measures by its own middle
	var c := n as InstanceChunk
	if c:
		h = c.half
		own = Vector2(c.lod.x, c.lod.y)
		if c.lod.z > 0.0:
			k = grass
			k_end = grass
			c.visible = k > 0.0
	else:
		# Whole meshes: the shader needs the point from which the engine measures. Not the engine's own fade: it draws solid
		# things among the see-through ones, whose order then jumps from frame to frame.
		if own_shaders(n):
			if not n.has_meta("mid"):
				n.set_meta("mid", (n as MeshInstance3D).mesh.get_aabb().get_center())
			var m: Vector3 = n.get_meta("mid")
			n.set_instance_shader_parameter("whole", Vector4(m.x, m.y, m.z, 1.0))
			n.set_instance_shader_parameter("whole_span", own)
	var soft := SOFT if (c and c.lod.z <= 0.0) or (c == null and own_shaders(n)) else 0.0          # the same in world.gdshaderinc
	n.visibility_range_begin = maxf(own.x * k * (1.0 - soft) - h, 0.0)
	n.visibility_range_end = own.y * k_end * (1.0 + soft) + h if own.y > 0.0 else 0.0


## True if every surface has one of the world's shaders, which can change over softly.
static func own_shaders(n: GeometryInstance3D) -> bool:
	var mi := n as MeshInstance3D
	if mi and mi.has_meta("soft"):
		return mi.get_meta("soft")               # its mesh may be away (Levels)
	if mi == null or mi.mesh == null:
		return false
	mi.set_meta("soft", _own(mi.mesh))
	return mi.get_meta("soft")


static func _own(mesh: Mesh) -> bool:
	for i in mesh.get_surface_count():
		var a := mesh.surface_get_material(i) as ShaderMaterial
		if a == null or not "/world_" in a.shader.resource_path:
			return false
	return true


## May the fine levels of this mesh be away (Levels)? WorldSound listens for all water. Here and not in Levels: the pack builder
## runs without autoloads and cannot use a script that names them.
static func may_leave(path: String) -> bool:
	return not ".water" in path


## A thing that is drawn up to `m` metres from the car. A number of the node and not a copy of its material: making copies on
## the loading threads can stop the loading for ever (docs/lezioni/godot.md).
static func set_last(n: GeometryInstance3D, m: float) -> void:
	if n is InstanceChunk:
		n.last = m
	elif own_shaders(n):
		n.set_instance_shader_parameter("last", m)


## May run on a worker thread, before the node is in the scene.
func build(later := false) -> void:
	if multimesh != null or made != null or silent or waits:
		return
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = lod != Vector3.ZERO or last > 0.0 or not kinds.is_empty()
	m.mesh = mesh
	m.instance_count = xf.size() / 12
	if m.use_custom_data:
		var buf := PackedFloat32Array()
		var tail := PackedFloat32Array([lod.x, lod.y, lod.z, last])
		for i in m.instance_count:
			buf.append_array(xf.slice(i * 12, i * 12 + 12))
			if kinds:
				tail[2] = kinds[i]
			buf.append_array(tail)
		m.buffer = buf
	else:
		m.buffer = xf
	if later:
		made = m
	else:
		multimesh = m


func come() -> void:
	waits = false
	build()


func leave() -> void:
	waits = true
	multimesh = null


func _enter_tree() -> void:
	build()
	if made:
		multimesh = made
		made = null
