class_name RayLight
extends CompositorEffect
## The light that is thrown about, traced with rays (menu row "Ray tracing"): runs after the depth pass and leaves its picture in the global shader parameter `rt_light`, which
## our surfaces read in the same frame in place of all light that comes from everywhere (shaders/light_field.gdshaderinc). Two kinds:
## - ray tracing: a path from every second pixel, one bounce, mixed over some pictures and over neighbours;
## - path tracing (`paths`): from every pixel with several bounces. While the camera stands still the pictures add up without an end, so a photo gets cleaner and cleaner.

const FAR := 220.0                       ## m from the eye; beyond it the light field and the sky do
const MIXED := 16.0                      ## pictures, while things move
const STEPS := ["light", "light_mix", "light_soft", "light_full"]

var ready_to_trace := false
var paths := false
var sky: Texture2D
var light := {}                          ## set by Daylight, see ReflectionEffect
var fill := Color()                      ## the Environment's one colour times its share; a: the sky's share
var tint := Color.WHITE                  ## of the sky's light
var lamps := PackedFloat32Array()        ## 8 numbers each: place, reach, colour, 0
var moved := Vector3.ZERO                ## by which the scene's zero has moved since the last picture
var gathered := 0                        ## pictures since the camera stands still
const SHADE := Color(0.82, 0.97, 1.25)   ## by day: the drawn sky is nearly white as a whole, and shade was browner than in the target pictures
const BLUEST := 1.6                      ## of the sky's light by day, blue to red
static var sky_gain := 1.0              ## of the sky by day
static var bounce_gain := 1.25           ## of what sunlit things throw back
var halves := int(Game.option("ray_step", "3"))                          ## a path for every so many pixels each way
var others := Game.option("ray_half", "1") == "1"   ## only every other one of them in a picture
var bounces := 3                         ## of path tracing
var _r := {}
var _rd: RenderingDevice
var _pipes := {}
var _frame: RID
var _lamps: RID
var _sampler: RID
var _tex := {}                           # name -> RID
var _size := Vector3i.ZERO
var _picture: Texture2DRD
var _old: Array[RID] = []
var _old_picture: Texture2DRD
var _old_for := 0
var _count := 0
var _was := Projection()                 # clip from world of the last picture
var _odd := false
var _stood := Transform3D()
var _lit := Vector3.INF

const MAX_LAMPS := 64
const FRAME_BYTES := 64 * 3 + 16 * 9


func setup(r: Dictionary) -> void:
	_r = r
	effect_callback_type = EFFECT_CALLBACK_TYPE_PRE_OPAQUE
	needs_normal_roughness = true
	access_resolved_depth = true
	_rd = RenderingServer.get_rendering_device()
	for n: String in STEPS:
		var s := _rd.shader_create_from_spirv((load("res://shaders/rt_%s.glsl" % n) as RDShaderFile).get_spirv())
		var list := RDPipelineSpecializationConstant.new()
		list.constant_id = 0
		list.value = Game.option("ray_pile", "1") == "1"
		_pipes[n] = [s, _rd.compute_pipeline_create(s, [list] if n == "light" else [])]
	_frame = _rd.uniform_buffer_create(FRAME_BYTES)
	_lamps = _rd.storage_buffer_create(MAX_LAMPS * 32)
	_sampler = _rd.sampler_create(RDSamplerState.new())


func free_all() -> void:
	enabled = false
	RenderingServer.global_shader_parameter_set("rt_light", null)
	if _picture:
		_picture.texture_rd_rid = RID()
	_free_old()
	for r: RID in _tex.values() + [_frame, _lamps, _sampler]:
		_rd.free_rid(r)
	for p: Array in _pipes.values():
		_rd.free_rid(p[0])
	_tex.clear()
	_pipes.clear()


func _free_old() -> void:
	_old_picture = null
	for r: RID in _old:
		_rd.free_rid(r)
	_old.clear()


func _make(size: Vector2i, step: int) -> void:
	_size = Vector3i(size.x, size.y, step)
	_old.append_array(_tex.values())         # the materials of this frame still hold the old picture
	_old_for = 10
	_old_picture = _picture
	_tex.clear()
	gathered = 0
	var f := RDTextureFormat.new()
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	for n: String in ["now", "soft_a", "soft_b", "place_0", "place_1", "sum_0", "sum_1", "full"]:
		f.format = RenderingDevice.DATA_FORMAT_R32G32B32A32_SFLOAT if n.begins_with("sum") else RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
		f.width = size.x if n == "full" else (size.x + step - 1) / step
		f.height = size.y if n == "full" else (size.y + step - 1) / step
		_tex[n] = _rd.texture_create(f, RDTextureView.new())
		_rd.texture_clear(_tex[n], Color(0, 0, 0, 0), 0, 1, 0, 1)
	_picture = Texture2DRD.new()
	_picture.texture_rd_rid = _tex.full
	RenderingServer.global_shader_parameter_set("rt_light", _picture)


func _render_callback(_type: int, data: RenderData) -> void:
	if _pipes.is_empty():
		return
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var sd: RenderSceneDataRD = data.get_render_scene_data()
	if b == null or not b.has_texture("forward_clustered", "normal_roughness"):
		return
	var size := b.get_internal_size()
	var step := 1 if paths else halves
	var half := others and not paths
	if Vector3i(size.x, size.y, step) != _size:
		_make(size, step)
	elif not _old.is_empty():
		_old_for -= 1
		if _old_for <= 0:
			_free_old()
	if not ready_to_trace or sky == null or light.is_empty():
		_rd.texture_clear(_tex.full, Color(0, 0, 0, 0), 0, 1, 0, 1)
		return
	_count += 1
	var eye := sd.get_cam_transform()
	var clip := sd.get_cam_projection()
	var l: Dictionary = light
	# the same view as before, the same light: a photo goes on growing
	var still: bool = eye.is_equal_approx(_stood) and moved == Vector3.ZERO and _lit.is_equal_approx(l.sun + l.sun_dir)
	gathered = gathered + 1 if still else 0
	_stood = eye
	_lit = l.sun + l.sun_dir
	var bytes := PackedFloat32Array()
	bytes.append_array(ReflectionEffect._matrix(clip.inverse()))
	bytes.append_array(ReflectionEffect._matrix(Projection(eye)))
	bytes.append_array(ReflectionEffect._matrix(_was * Projection(Transform3D(Basis(), -moved))))
	_was = clip * Projection(eye.affine_inverse())
	moved = Vector3.ZERO
	bytes.append_array([l.sun_dir.x, l.sun_dir.y, l.sun_dir.z, RayTracing.RADIUS, l.sun.x, l.sun.y, l.sun.z, 2.5,
			l.up.x, l.up.y, l.up.z, bounce_gain, l.down.x, l.down.y, l.down.z, 0.0, fill.r, fill.g, fill.b, fill.a,
			FAR, 6.0 if gathered < 8 else 30.0, 65536.0 if paths and still else MIXED, 1.0 if still else 0.0, tint.r, tint.g, tint.b, 0.0])
	var many := mini(lamps.size() / 8, MAX_LAMPS)
	var all := bytes.to_byte_array() + PackedInt32Array([size.x, size.y, step, _count, bounces if paths else 1, int(half), many, int(l.lamps)]).to_byte_array()
	_rd.buffer_update(_frame, 0, all.size(), all)
	if many > 0:
		_rd.buffer_update(_lamps, 0, many * 32, lamps.slice(0, many * 8).to_byte_array())
	# asked now: the question makes the engine do waiting work, which it may not in the middle of a compute list
	var heaven := RenderingServer.texture_get_rd_texture(sky.get_rid())
	const IMG := RenderingDevice.UNIFORM_TYPE_IMAGE
	var depth := b.get_depth_texture()
	var normal := b.get_texture("forward_clustered", "normal_roughness")
	var new := "1" if _odd else "0"
	var old := "0" if _odd else "1"
	_odd = not _odd
	var u := ReflectionEffect._uniform
	var frame: RDUniform = u.call(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 4, [_frame])
	var groups := Vector2i((_rd.texture_get_format(_tex.now).width + 7) / 8, (_rd.texture_get_format(_tex.now).height + 7) / 8)
	var c := _rd.compute_list_begin()
	_bind(c, "light", [u.call(IMG, 0, [_tex.now]), _seen(1, depth), _seen(2, normal), _seen(3, heaven), frame,
			u.call(RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER, 5, [_lamps])])
	_rd.compute_list_bind_uniform_set(c, UniformSetCacheRD.get_cache(_pipes.light[0], 1, RayTracing.trace_uniforms(_r)), 1)
	_rd.compute_list_dispatch(c, (groups.x + 1) / 2 if half else groups.x, groups.y, 1)
	_rd.compute_list_add_barrier(c)
	_bind(c, "light_mix", [u.call(IMG, 0, [_tex["sum_" + new]]), u.call(IMG, 1, [_tex["place_" + new]]), _seen(2, depth), _seen(3, normal), frame, _seen(5, _tex.now),
			_seen(6, _tex["sum_" + old]), _seen(7, _tex["place_" + old])])
	_rd.compute_list_dispatch(c, groups.x, groups.y, 1)
	var from: RID = _tex["sum_" + new]
	for i in 4:
		_rd.compute_list_add_barrier(c)
		var to: RID = _tex.soft_a if i % 2 == 0 else _tex.soft_b
		_bind(c, "light_soft", [u.call(IMG, 0, [to]), _seen(1, from), _seen(2, _tex["place_" + new]), frame])
		var push := PackedInt32Array([1 << i, 0, 0, 0]).to_byte_array()
		_rd.compute_list_set_push_constant(c, push, push.size())
		_rd.compute_list_dispatch(c, groups.x, groups.y, 1)
		from = to
	_rd.compute_list_add_barrier(c)
	_bind(c, "light_full", [u.call(IMG, 0, [_tex.full]), _seen(1, from), _seen(2, _tex["place_" + new]), _seen(3, depth), frame, _seen(5, normal)])
	_rd.compute_list_dispatch(c, (size.x + 7) / 8, (size.y + 7) / 8, 1)
	_rd.compute_list_end()


func _seen(binding: int, t: RID) -> RDUniform:
	return ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE, binding, [_sampler, t])


func _bind(c: int, n: String, uniforms: Array) -> void:
	_rd.compute_list_bind_compute_pipeline(c, _pipes[n][1])
	_rd.compute_list_bind_uniform_set(c, UniformSetCacheRD.get_cache(_pipes[n][0], 0, uniforms), 0)
