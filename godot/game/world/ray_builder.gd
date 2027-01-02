class_name RayBuilder
## Search trees for rays, built by the graphics card in our own compute shaders (shaders/bvh_*.glsl): Godot's own ones need Vulkan and a card with ray queries, and with
## Direct3D 12 there are none. A mesh is built once; the tree of all things round the camera, which points at the meshes' trees, whenever something comes or goes.

const TRI := 64                          ## bytes of a triangle
const NODE := 64

var rd: RenderingDevice
var tris: RID                            ## all meshes' triangles, in the order of their trees
var nodes: RID
var things: RID                          ## 64 bytes each: the way back into the mesh, its tree
var tops: RID                            ## nodes of the tree of things; the first is its root
var max_tris: int
var max_things: int
var used := 0                            ## triangles
var _pipes := {}
var _scratch := {}                       # name -> [RID, bytes]
var _sets := {}


func _init(device: RenderingDevice, triangles: int, many: int) -> void:
	rd = device
	max_tris = triangles
	max_things = many
	tris = rd.storage_buffer_create(triangles * TRI)
	nodes = rd.storage_buffer_create(triangles * NODE)
	things = rd.storage_buffer_create(many * 64)
	tops = rd.storage_buffer_create(many * NODE)
	for n: String in ["tris", "sort", "tree", "fit", "things"]:
		var s := rd.shader_create_from_spirv((load("res://shaders/bvh_%s.glsl" % n) as RDShaderFile).get_spirv())
		_pipes[n] = [s, rd.compute_pipeline_create(s)]


func free_all() -> void:
	for b: Array in _scratch.values():
		rd.free_rid(b[0])
	for r: RID in [tris, nodes, things, tops]:
		rd.free_rid(r)
	for p: Array in _pipes.values():
		rd.free_rid(p[0])
	_scratch.clear()
	_sets.clear()
	_pipes.clear()


## What the last tree needed on the way, with room for a larger one.
func scratch(n: String, bytes: int) -> RID:
	if not _scratch.has(n) or _scratch[n][1] < bytes:
		if _scratch.has(n):
			rd.free_rid(_scratch[n][0])
			_sets.clear()                # those that read it are gone with it
		var size := maxi(nearest_po2(maxi(bytes, 4)), 65536)
		_scratch[n] = [rd.storage_buffer_create(size), size]
	return _scratch[n][0]


func _uniforms(n: String, key: String, buffers: Array) -> RID:
	if not _sets.has(key) or not rd.uniform_set_is_valid(_sets[key]):
		var u: Array[RDUniform] = []
		for i in buffers.size():
			if buffers[i] is RID:
				u.append(ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER, i, [buffers[i]]))
		_sets[key] = rd.uniform_set_create(u, _pipes[n][0], 0)
	return _sets[key]


## A mesh whose surfaces' corners, words and indices lie in the scratch buffers "positions", "words" and "indices".
## `parts`: [first float of the corners, first word, words a vertex, place of the UV, first index, triangles, surface's number, flags]. Gives the root, -1 without room.
func mesh(parts: Array, box: AABB) -> int:
	var n := 0
	for p: Array in parts:
		n += p[5]
	if n == 0 or used + n > max_tris:
		return -1
	var first := used
	used += n
	var slots := maxi(nearest_po2(n), 1024)
	_make_room(slots)
	scratch("positions", 4)
	scratch("words", 4)
	scratch("indices", 4)
	var c := rd.compute_list_begin()
	rd.compute_list_bind_compute_pipeline(c, _pipes.tris[1])
	rd.compute_list_bind_uniform_set(c, _uniforms("tris", "tris", [_scratch.keys_[0], _scratch.raw[0], _scratch.positions[0], _scratch.words[0], _scratch.indices[0]]), 0)
	var s := Vector3.ONE / maxf(box.get_longest_axis_size(), 0.001)        # the same for all: a flat mesh cut by height first made poor trees
	var head := PackedFloat32Array([box.position.x, box.position.y, box.position.z, 0.0, s.x, s.y, s.z, 0.0]).to_byte_array()
	var at := 0
	for p: Array in parts:
		var push := head + PackedInt32Array([p[0], p[1], p[2], p[3], p[4], p[5], at, p[6], p[7], 0, 0, 0]).to_byte_array()
		rd.compute_list_set_push_constant(c, push, push.size())
		rd.compute_list_dispatch(c, (p[5] + 63) / 64, 1, 1)
		at += p[5]
	_tree(c, n, slots, first, false)
	rd.compute_list_end()
	return first


## The tree of things. `places`: 12 numbers each, `roots`: the tree of each one's mesh; `groups`: [place of the group in the scene, first, count, how far from the eye one of
## them counts, cut: each comes as 2^cut pieces].
func all_things(places: PackedFloat32Array, roots: PackedInt32Array, groups: Array, eye: Vector3, reach: float) -> void:
	var n := 0
	for g: Array in groups:
		n += g[2] << (g[4] as int)
	var slots := maxi(nearest_po2(n), 1024)
	_make_room(slots)
	var b := places.to_byte_array()
	rd.buffer_update(scratch("places", max_things * 48), 0, b.size(), b)
	b = roots.to_byte_array()
	rd.buffer_update(scratch("roots", max_things * 4), 0, b.size(), b)
	var c := rd.compute_list_begin()
	rd.compute_list_bind_compute_pipeline(c, _pipes.things[1])
	rd.compute_list_bind_uniform_set(c, _uniforms("things", "things", [_scratch.keys_[0], _scratch.raw[0], _scratch.places[0], nodes, things, _scratch.roots[0]]), 0)
	var at := 0
	for g: Array in groups:
		var push := PackedFloat32Array([g[0].x, g[0].y, g[0].z, g[3], eye.x, eye.y, eye.z, reach]).to_byte_array() + PackedInt32Array([g[1], g[2], g[4], at]).to_byte_array()
		rd.compute_list_set_push_constant(c, push, push.size())
		var pieces: int = g[2] << (g[4] as int)
		rd.compute_list_dispatch(c, (pieces + 63) / 64, 1, 1)
		at += pieces
	_tree(c, n, slots, 0, true)
	rd.compute_list_end()


func _make_room(slots: int) -> void:
	scratch("keys_", slots * 8)
	scratch("raw", slots * 64)
	scratch("parents", slots * 8)
	scratch("been", slots * 4)


func _tree(c: int, n: int, slots: int, first: int, top: bool) -> void:
	rd.compute_list_add_barrier(c)
	rd.compute_list_bind_compute_pipeline(c, _pipes.sort[1])
	rd.compute_list_bind_uniform_set(c, _uniforms("sort", "sort", [_scratch.keys_[0]]), 0)
	_go(c, [n, first, first, int(top), 0, 0, slots, 0], slots - n, 512)
	_go(c, [n, first, first, int(top), 1, 0, slots, 0], slots, 1024)
	var h := 2048
	while h <= slots:
		_go(c, [n, first, first, int(top), 2, h, slots, 0], slots / 2, 512)
		var k := h / 2
		while k > 1024:
			_go(c, [n, first, first, int(top), 3, k, slots, 0], slots / 2, 512)
			k /= 2
		_go(c, [n, first, first, int(top), 4, 0, slots, 0], slots, 1024)
		h *= 2
	var push := [n, first, first, int(top), 0, 0, slots, 0]
	var to: RID = tops if top else nodes
	rd.compute_list_bind_compute_pipeline(c, _pipes.tree[1])
	rd.compute_list_bind_uniform_set(c, _uniforms("tree", "tree%d" % int(top), [_scratch.keys_[0], _scratch.raw[0], to, tris, _scratch.parents[0], _scratch.been[0]]), 0)
	_go(c, push, n, 64)
	rd.compute_list_bind_compute_pipeline(c, _pipes.fit[1])
	rd.compute_list_bind_uniform_set(c, _uniforms("fit", "fit%d" % int(top), [_scratch.keys_[0], _scratch.raw[0], to, null, _scratch.parents[0], _scratch.been[0]]), 0)
	_go(c, push, n, 64)


func _go(c: int, push: Array, all: int, group: int) -> void:
	if all <= 0:
		return
	var b := PackedInt32Array(push).to_byte_array()
	rd.compute_list_set_push_constant(c, b, b.size())
	rd.compute_list_dispatch(c, (all + group - 1) / group, 1, 1)
	rd.compute_list_add_barrier(c)
