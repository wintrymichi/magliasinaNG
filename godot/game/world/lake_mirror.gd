class_name LakeMirror
extends SubViewport
## The lake as a true mirror (Graphics' lake): the scene drawn once more from under the water, at half the size, only while
## a lake is in the picture. Without it water.gdshader mirrors what the screen shows, and the sky.
##
## The camera under the water has the main camera's place and view mirrored, and turned over so that it is no mirror image
## itself: the picture stands on its head and the shader reads it that way. What lies between it and the surface is ground
## seen from below, which is not drawn; only the water has to be left out (WATER_LAYER).

const WATER_LAYER := 1 << 10
const FAR_M := 2500.0                    ## a lake farther off keeps the plain way
const LOOK_S := 0.4

var world: TicinoWorld
var daylight: Daylight
var drawn := 0                           ## for the tests: pictures with a mirror
var _cam := Camera3D.new()
var _env := Environment.new()
var _in := 0.0
var _level := NAN
var _first := 20                         # pictures at the start, also without a lake: the card prepares its programs
var _boxes: Array[AABB] = []             # of the lakes near by, in the scene


func _init(w: TicinoWorld, d: Daylight) -> void:
	world = w
	daylight = d


func _ready() -> void:
	size = Vector2i(16, 16)
	render_target_update_mode = UPDATE_DISABLED
	use_hdr_2d = true
	msaa_3d = MSAA_DISABLED
	positional_shadow_atlas_size = 0
	mesh_lod_threshold = 3.0
	_cam.cull_mask = 0xFFFFF & ~WATER_LAYER
	_cam.environment = _env
	_cam.attributes = CameraAttributesPractical.new()       # not the eye that gets used to the light
	_cam.compositor = Compositor.new()                      # no motion blur, no rays
	add_child(_cam)
	_cam.make_current()
	process_priority = 100                                  # after the camera's move
	RenderingServer.global_shader_parameter_set("lake_picture", get_texture())
	WorldOrigin.shifted.connect(func(_d: Vector3) -> void: _in = 0.0)


func _exit_tree() -> void:
	RenderingServer.global_shader_parameter_set("lake_mirror", Vector4.ZERO)


## Finds the lakes round the camera, and takes all water out of the mirror's picture.
func _look(eye: Vector3) -> void:
	_boxes.clear()
	_level = NAN
	var best := INF
	for key: String in world.loaded:
		var tile: Node = world.loaded[key]
		if not is_instance_valid(tile):
			continue
		if not tile.has_meta("lakes"):
			var found := []
			for c in tile.get_children():
				if c is MeshInstance3D and c.mesh and ".water" in c.mesh.resource_path:
					c.layers = WATER_LAYER
					if "gen.water" in c.mesh.resource_path:       # the lakes; rivers have other names
						found.append(c)
			tile.set_meta("lakes", found)
		for c: Variant in tile.get_meta("lakes"):
			if not is_instance_valid(c) or not c.is_inside_tree():
				continue
			var box: AABB = c.global_transform * c.get_aabb()
			if box.size.y > 0.5:
				continue
			var far := Vector2(maxf(maxf(box.position.x - eye.x, eye.x - box.end.x), 0.0), maxf(maxf(box.position.z - eye.z, eye.z - box.end.z), 0.0)).length()
			if far < FAR_M and eye.y > box.end.y:
				_boxes.append(box)
				if far < best:
					best = far
					_level = box.end.y


func _process(dt: float) -> void:
	var main := get_parent().get_viewport()
	var eye := main.get_camera_3d()
	if eye == null or main.disable_3d:
		render_target_update_mode = UPDATE_DISABLED
		return
	_in -= dt
	if _in <= 0.0:
		_in = LOOK_S
		_look(eye.global_position)
	var seen := false
	if not is_nan(_level):
		var planes := eye.get_frustum()
		for b in _boxes:
			if absf(b.end.y - _level) < 0.5 and planes.all(func(p: Plane) -> bool: return not p.is_point_over(b.get_support(-p.normal))):
				seen = true
				break
	var level := _level
	if _first > 0:
		_first -= 1
		if not seen:
			level = eye.global_position.y - 60.0
	render_target_update_mode = UPDATE_ALWAYS if seen or _first > 0 else UPDATE_DISABLED
	RenderingServer.global_shader_parameter_set("lake_mirror", Vector4(_level, 1.0, 0, 0) if seen else Vector4.ZERO)
	if not seen and _first == 0:
		return
	drawn += 1 if seen else 0
	var want := Vector2i(Vector2(main.get_visible_rect().size) * main.get_screen_transform().get_scale() * 0.5).max(Vector2i(16, 16))
	if want != size:
		size = want
	var t := eye.get_camera_transform()
	var m := Basis.from_scale(Vector3(1, -1, 1))
	_cam.global_transform = Transform3D(m * t.basis * m, Vector3(t.origin.x, 2.0 * level - t.origin.y, t.origin.z))
	_cam.fov = eye.fov
	_cam.near = eye.near
	_cam.far = eye.far
	var e := daylight.env
	for k: String in ["background_mode", "sky", "ambient_light_source", "ambient_light_sky_contribution", "ambient_light_color", "ambient_light_energy", "reflected_light_source",
			"fog_enabled", "fog_sky_affect", "fog_density", "fog_aerial_perspective", "fog_sun_scatter", "fog_light_color"]:
		if _env.get(k) != e.get(k):
			_env.set(k, e.get(k))
