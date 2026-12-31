class_name BlurEffect
extends CompositorEffect
## Runs motion_blur.glsl on the finished picture of the world, before exposure and glow. Film fills the car's place.

const FRAME_BYTES := 64 * 3 + 32 + 64

var shutter := 0.008                     ## seconds
var longest := 0.03                      ## parts of the picture's height
var frame_s := 0.016
const LEAP := 12.0                       ## m in one frame: the camera was put somewhere else, no blur
var leap := LEAP
var half := Vector3.ONE
var wheels := PackedFloat32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])      ## middle in the box, radius
var car := Transform3D.IDENTITY          ## middle of the drawn car
var _rd: RenderingDevice
var _shader: RID
var _pipe: RID
var _back: RID
var _back_pipe: RID
var _frame: RID
var _sampler: RID
var _then: Variant = null                # clip space from the scene, of the last frame
var _eye := Vector3.INF


func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
	access_resolved_color = true
	access_resolved_depth = true
	_rd = RenderingServer.get_rendering_device()
	if _rd == null:
		return
	_shader = _rd.shader_create_from_spirv((load("res://shaders/motion_blur.glsl") as RDShaderFile).get_spirv())
	_pipe = _rd.compute_pipeline_create(_shader)
	_back = _rd.shader_create_from_spirv((load("res://shaders/picture_back.glsl") as RDShaderFile).get_spirv())
	_back_pipe = _rd.compute_pipeline_create(_back)
	_frame = _rd.uniform_buffer_create(FRAME_BYTES)
	var s := RDSamplerState.new()
	s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	_sampler = _rd.sampler_create(s)


func free_all() -> void:
	enabled = false
	for r: RID in [_frame, _sampler, _shader, _back]:
		if r.is_valid():
			_rd.free_rid(r)
	_shader = RID()


## The scene moved by whole tiles: the camera's last place with it.
func shift(d: Vector3) -> void:
	if _then != null:
		_then = (_then as Projection) * Projection(Transform3D(Basis(), -d))
		_eye += d


func _render_callback(_type: int, data: RenderData) -> void:
	if not _shader.is_valid():
		return
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var sd: RenderSceneDataRD = data.get_render_scene_data()
	if b == null:
		return
	var proj := sd.get_cam_projection()
	var cam := sd.get_cam_transform()
	var then: Variant = _then
	var jumped := cam.origin.distance_to(_eye) > leap
	_then = proj * Projection(cam.affine_inverse())
	_eye = cam.origin
	if then == null or jumped or frame_s <= 0.0:
		return
	var f := ReflectionEffect._matrix(proj.inverse())
	f.append_array(ReflectionEffect._matrix(Projection(car.affine_inverse() * cam)))
	f.append_array(ReflectionEffect._matrix((then as Projection) * Projection(cam)))
	f.append_array([half.x, half.y, half.z, minf(shutter / frame_s, 1.0), longest, 0.0, 0.0, 0.0])
	f.append_array(wheels)
	var bytes := f.to_byte_array()
	_rd.buffer_update(_frame, 0, bytes.size(), bytes)
	var size := b.get_internal_size()
	var out := b.create_texture("ticino", "blurred", RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT,
			RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
			| RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT, RenderingDevice.TEXTURE_SAMPLES_1, size, 1, 1, true, false)
	const TEX := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	var set_ := UniformSetCacheRD.get_cache(_shader, 0, [
		ReflectionEffect._uniform(TEX, 0, [_sampler, b.get_color_texture()]),
		ReflectionEffect._uniform(TEX, 1, [_sampler, b.get_depth_texture()]),
		ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_IMAGE, 2, [out]),
		ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 3, [_frame])])
	var c := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(c, _pipe)
	_rd.compute_list_bind_uniform_set(c, set_, 0)
	_rd.compute_list_dispatch(c, (size.x + 7) / 8, (size.y + 7) / 8, 1)
	_rd.compute_list_add_barrier(c)
	const IMAGE := RenderingDevice.UNIFORM_TYPE_IMAGE
	_rd.compute_list_bind_compute_pipeline(c, _back_pipe)
	_rd.compute_list_bind_uniform_set(c, UniformSetCacheRD.get_cache(_back, 0, [
			ReflectionEffect._uniform(IMAGE, 0, [out]), ReflectionEffect._uniform(IMAGE, 1, [b.get_color_texture()])]), 0)
	_rd.compute_list_dispatch(c, (size.x + 7) / 8, (size.y + 7) / 8, 1)
	_rd.compute_list_end()

