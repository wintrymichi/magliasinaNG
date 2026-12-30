class_name ReflectionEffect
extends CompositorEffect
## Runs rt_reflections.glsl on every frame; RayTracing fills what the rays search. The engine draws the reflections into a
## picture of their own (needs_separate_specular) and adds it after this: only between the sky and that moment, at
## POST_SKY, a change is seen, with and without MSAA.

var sky: Texture2D
var sky_of := -1                         ## Daylight.changed_at of `sky`
var drawn := 0                           ## frames, also without tracing: RayTracing sets it back
var ready_to_trace := false
var repeats := PackedFloat32Array()
var light := {}                          ## set by Daylight: sun_dir, sun, up, down, fog, fog_density, lamps
var _r := {}
var _rd: RenderingDevice
var _shader: RID
var _pipe: RID
var _frame: RID
var _sampler: RID


func setup(r: Dictionary) -> void:
	_r = r
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_SKY
	needs_separate_specular = true
	needs_normal_roughness = true
	access_resolved_depth = true
	_rd = RenderingServer.get_rendering_device()
	_shader = _rd.shader_create_from_spirv((load("res://shaders/rt_reflections.glsl") as RDShaderFile).get_spirv())
	_pipe = _rd.compute_pipeline_create(_shader)
	_frame = _rd.uniform_buffer_create(FRAME_BYTES)
	var s := RDSamplerState.new()
	s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	s.repeat_u = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
	_sampler = _rd.sampler_create(s)


const FRAME_BYTES := 64 * 2 + 16 * 6 + 128


func free_all() -> void:
	enabled = false
	for r: RID in [_frame, _sampler, _shader]:
		if r.is_valid():
			_rd.free_rid(r)
	_shader = RID()


static func _uniform(type: int, binding: int, ids: Array) -> RDUniform:
	var u := RDUniform.new()
	u.uniform_type = type
	u.binding = binding
	for i: RID in ids:
		u.add_id(i)
	return u


## What shaders/rt_world.glslinc declares.
static func world_uniforms(r: Dictionary, frame: RID) -> Array:
	const BUF := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	return [_uniform(RenderingDevice.UNIFORM_TYPE_ACCELERATION_STRUCTURE, 3, [r.tlas]),
		_uniform(RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE, 4, [r.sampler, r.pictures]),
		_uniform(BUF, 6, [r.positions]), _uniform(BUF, 7, [r.words]), _uniform(BUF, 8, [r.i16]), _uniform(BUF, 9, [r.i32]),
		_uniform(BUF, 10, [r.surfaces]), _uniform(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 11, [frame])]


static func _matrix(p: Projection) -> PackedFloat32Array:
	return [p.x.x, p.x.y, p.x.z, p.x.w, p.y.x, p.y.y, p.y.z, p.y.w, p.z.x, p.z.y, p.z.z, p.z.w, p.w.x, p.w.y, p.w.z, p.w.w]


func _render_callback(_type: int, data: RenderData) -> void:
	drawn += 1
	if not ready_to_trace or sky == null or not _shader.is_valid() or light.is_empty():
		return
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var sd: RenderSceneDataRD = data.get_render_scene_data()
	if b == null or not b.has_texture("forward_clustered", "specular") or not b.has_texture("forward_clustered", "normal_roughness"):
		return
	var size := b.get_internal_size()
	var f := PackedFloat32Array()
	f.append_array(_matrix(sd.get_cam_projection().inverse()))
	f.append_array(_matrix(Projection(sd.get_cam_transform())))
	var l: Dictionary = light
	f.append_array([l.sun_dir.x, l.sun_dir.y, l.sun_dir.z, RayTracing.RADIUS])
	f.append_array([l.sun.x, l.sun.y, l.sun.z, 1.0 if l.sun.length() > 0.001 else 0.0])
	f.append_array([l.up.x, l.up.y, l.up.z, 0.0])
	f.append_array([l.down.x, l.down.y, l.down.z, 1.0 if l.lamps else 0.0])
	f.append_array([l.fog.x, l.fog.y, l.fog.z, l.fog_density])
	var bytes := f.to_byte_array() + PackedInt32Array([size.x, size.y, 0, 0]).to_byte_array()
	var rep := repeats.duplicate()
	rep.resize(32)
	bytes += rep.to_byte_array()
	_rd.buffer_update(_frame, 0, bytes.size(), bytes)
	const TEX := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	var set_ := UniformSetCacheRD.get_cache(_shader, 0, [
		_uniform(RenderingDevice.UNIFORM_TYPE_IMAGE, 0, [b.get_texture("forward_clustered", "specular")]),
		_uniform(TEX, 1, [_sampler, b.get_depth_texture()]),
		_uniform(TEX, 2, [_sampler, b.get_texture("forward_clustered", "normal_roughness")]),
		_uniform(TEX, 5, [_sampler, RenderingServer.texture_get_rd_texture(sky.get_rid())])]
			+ world_uniforms(_r, _frame))
	var c := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(c, _pipe)
	_rd.compute_list_bind_uniform_set(c, set_, 0)
	_rd.compute_list_dispatch(c, (size.x + 7) / 8, (size.y + 7) / 8, 1)
	_rd.compute_list_end()
