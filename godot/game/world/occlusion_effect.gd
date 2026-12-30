class_name OcclusionEffect
extends CompositorEffect
## Ray traced ambient occlusion. Runs after the depth pass and leaves its picture in the global shader parameter `rt_ao`,
## which our own shaders (world, terrain) read as AO in the same frame: so only the sky's light gets weaker, never the
## sun's. The engine's own SSAO picture cannot be used for this: the engine draws it after PRE_OPAQUE.

const REACH := 6.0                       ## m
const FAR := 220.0
const STRENGTH := 1.0

var ready_to_trace := false
var rays := 4                            ## for each pixel of the half size picture; 16 neighbours share theirs
var picture := Texture2DRD.new()
var repeats := PackedFloat32Array()
var _r := {}
var _rd: RenderingDevice
var _shader: RID
var _pipe: RID
var _soft: RID
var _soft_pipe: RID
var _frame: RID
var _sampler: RID
var _full: RID
var _half: RID
var _size := Vector2i.ZERO
var _old: Array[RID] = []
var _old_picture: Texture2DRD
var _old_for := 0                        # frames


func setup(r: Dictionary) -> void:
	_r = r
	effect_callback_type = EFFECT_CALLBACK_TYPE_PRE_OPAQUE
	needs_normal_roughness = true
	access_resolved_depth = true
	_rd = RenderingServer.get_rendering_device()
	_shader = _rd.shader_create_from_spirv((load("res://shaders/rt_occlusion.glsl") as RDShaderFile).get_spirv())
	_pipe = _rd.compute_pipeline_create(_shader)
	_soft = _rd.shader_create_from_spirv((load("res://shaders/rt_occlusion_soft.glsl") as RDShaderFile).get_spirv())
	_soft_pipe = _rd.compute_pipeline_create(_soft)
	_frame = _rd.uniform_buffer_create(ReflectionEffect.FRAME_BYTES)
	_sampler = _rd.sampler_create(RDSamplerState.new())


## The white picture that `rt_ao` holds while nothing is traced.
static func none() -> void:
	RenderingServer.global_shader_parameter_set("rt_ao", null)


func free_all() -> void:
	enabled = false
	none()
	picture.texture_rd_rid = RID()
	_free_old()
	for r: RID in [_full, _half, _frame, _sampler, _shader, _soft]:
		if r.is_valid():
			_rd.free_rid(r)
	_shader = RID()


func _make(size: Vector2i) -> void:
	_size = size
	# the materials of this frame still hold the old picture
	_old.append_array([_full, _half].filter(func(r: RID) -> bool: return r.is_valid()))
	_old_for = 10
	var f := RDTextureFormat.new()
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT
	f.format = RenderingDevice.DATA_FORMAT_R8_UNORM
	f.width = size.x
	f.height = size.y
	_full = _rd.texture_create(f, RDTextureView.new())
	f.format = RenderingDevice.DATA_FORMAT_R16G16_SFLOAT
	f.width = (size.x + 1) / 2
	f.height = (size.y + 1) / 2
	_half = _rd.texture_create(f, RDTextureView.new())
	_old_picture = picture                   # its picture on the card goes with it
	picture = Texture2DRD.new()
	picture.texture_rd_rid = _full
	RenderingServer.global_shader_parameter_set("rt_ao", picture)


func _free_old() -> void:
	_old_picture = null
	for r: RID in _old:
		_rd.free_rid(r)
	_old.clear()


func _render_callback(_type: int, data: RenderData) -> void:
	if not _shader.is_valid():
		return
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var sd: RenderSceneDataRD = data.get_render_scene_data()
	if b == null or not b.has_texture("forward_clustered", "normal_roughness"):
		return
	var size := b.get_internal_size()
	if size != _size:
		_make(size)
	elif not _old.is_empty():
		_old_for -= 1
		if _old_for <= 0:
			_free_old()
	if not ready_to_trace:
		_rd.texture_clear(_full, Color.WHITE, 0, 1, 0, 1)
		return
	var back := ReflectionEffect._matrix(sd.get_cam_projection().inverse())
	var f := back.duplicate()
	f.append_array(ReflectionEffect._matrix(Projection(sd.get_cam_transform())))
	f.resize(32 + 20)
	var rep := repeats.duplicate()
	rep.resize(32)
	var bytes := f.to_byte_array() + PackedInt32Array([size.x, size.y, 0, 0]).to_byte_array() + rep.to_byte_array()
	_rd.buffer_update(_frame, 0, bytes.size(), bytes)
	const TEX := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	const BUF := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	const IMG := RenderingDevice.UNIFORM_TYPE_IMAGE
	var depth := b.get_depth_texture()
	var normal := b.get_texture("forward_clustered", "normal_roughness")
	var first := UniformSetCacheRD.get_cache(_shader, 0, [ReflectionEffect._uniform(IMG, 0, [_half]),
			ReflectionEffect._uniform(TEX, 1, [_sampler, depth]), ReflectionEffect._uniform(TEX, 2, [_sampler, normal])]
			+ ReflectionEffect.world_uniforms(_r, _frame))
	var second := UniformSetCacheRD.get_cache(_soft, 0, [ReflectionEffect._uniform(IMG, 0, [_full]),
			ReflectionEffect._uniform(TEX, 1, [_sampler, depth]), ReflectionEffect._uniform(TEX, 2, [_sampler, normal]),
			ReflectionEffect._uniform(TEX, 3, [_sampler, _half])])
	var push := PackedInt32Array([rays]).to_byte_array() + PackedFloat32Array([REACH, FAR, STRENGTH]).to_byte_array()
	var c := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(c, _pipe)
	_rd.compute_list_bind_uniform_set(c, first, 0)
	_rd.compute_list_set_push_constant(c, push, push.size())
	_rd.compute_list_dispatch(c, (size.x + 15) / 16, (size.y + 15) / 16, 1)
	_rd.compute_list_add_barrier(c)
	_rd.compute_list_bind_compute_pipeline(c, _soft_pipe)
	_rd.compute_list_bind_uniform_set(c, second, 0)
	_rd.compute_list_set_push_constant(c, back.to_byte_array(), 64)
	_rd.compute_list_dispatch(c, (size.x + 7) / 8, (size.y + 7) / 8, 1)
	_rd.compute_list_end()
