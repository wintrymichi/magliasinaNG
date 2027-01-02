class_name Film
extends Node
## What a camera adds to the picture: shutter (motion blur), an eye that gets used to dark and light (exposure), focus,
## and the colours, corners and grain of a film. Each is a row of Graphics and can be switched off.

const SHUTTER := [0.0, 0.007, 0.014]     ## s, by Graphics' motion_blur
const LONGEST := [0.0, 0.020, 0.045]
const GRADES := [
	[1.0, 1.0, 0.0, 0.0, 0.0],                ## contrast, saturation, tint, corners, grain
	[1.05, 1.06, 0.5, 0.0, 0.0],
	[1.12, 1.10, 1.0, 0.12, 0.02],
]

var game: Game
var attributes := CameraAttributesPractical.new()
var blur: BlurEffect
var _hull := {}                          # name of a car -> box of its body
var _layer := CanvasLayer.new()
var _rect := ColorRect.new()
var _mat := ShaderMaterial.new()


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	game.daylight.set_attributes(attributes)
	attributes.auto_exposure_speed = 1.4
	attributes.dof_blur_near_enabled = false
	_layer.layer = -1                        # under the panels and the menu
	_mat.shader = load("res://shaders/film.gdshader")
	_rect.material = _mat
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_layer.add_child(_rect)
	add_child(_layer)
	Graphics.changed.connect(_apply)
	for k: String in ["motion_blur", "exposure", "film"]:
		_apply(k)
	WorldOrigin.shifted.connect(func(d: Vector3) -> void:
		if blur:
			blur.shift(d))


func _exit_tree() -> void:
	if blur:
		blur.free_all()


func _apply(key: String) -> void:
	var i := Graphics.get_option(key)
	match key:
		"motion_blur":
			if i == 0 and blur:
				game.daylight.remove_effect(blur)
				blur.free_all()
				blur = null
			elif i > 0:
				if blur == null:
					if RenderingServer.get_rendering_device() == null:
						return
					blur = BlurEffect.new()
					game.daylight.add_effect(blur)
				blur.shutter = SHUTTER[i]
				blur.longest = LONGEST[i]
		"exposure":
			game.daylight.set_eye(i == 1)
		"film":
			var g: Array = GRADES[i]
			var e := game.daylight.env
			e.adjustment_enabled = i > 0
			e.adjustment_contrast = g[0]
			e.adjustment_saturation = g[1]
			e.adjustment_color_correction = _curve(g[2]) if i > 0 else null
			_layer.visible = i > 0
			_mat.set_shader_parameter("corners", g[3])
			_mat.set_shader_parameter("grain", g[4])


## Shadows a little towards blue-green, lights a little towards warm, whites not quite white.
static func _curve(k: float) -> GradientTexture1D:
	var g := Gradient.new()
	g.offsets = [0.0, 0.25, 0.5, 0.75, 1.0]
	g.colors = [Color(0, 0.010 * k, 0.020 * k), Color(0.25 - 0.022 * k, 0.25 - 0.004 * k, 0.25 + 0.010 * k), Color(0.5, 0.5, 0.5 - 0.008 * k),
			Color(0.75 + 0.022 * k, 0.75 + 0.006 * k, 0.75 - 0.018 * k), Color(1, 1 - 0.012 * k, 1 - 0.045 * k)]
	var t := GradientTexture1D.new()
	t.gradient = g
	t.width = 256
	return t


func _process(dt: float) -> void:
	if blur:
		blur.frame_s = dt
		var flies := game.ride != null
		if flies:
			var box := game.ride.blur_box()
			if box:
				blur.car = box.car
				blur.half = box.half
			blur.wheels.fill(0.0)
		else:
			if not _hull.has(game.car.spec.name):
				_hull[game.car.spec.name] = _hull_of(game.body)
			var box: AABB = _hull[game.car.spec.name]
			blur.car = game.body.global_transform * Transform3D(Basis(), box.get_center())
			blur.half = box.size / 2.0 + Vector3(0.03, 0.02, 0.03)
			for i in 4:
				var w: Vector3 = game.body.wheels[i].position - box.get_center()
				var at := [w.x, w.y, w.z, game.car.wheels[i].radius + 0.02]
				for k in 4:
					blur.wheels[i * 4 + k] = at[k]
		blur.leap = BlurEffect.LEAP + (game.car.linear_velocity.length() * dt * 1.5 if flies and game.ride.airborne() else 0.0)
	if _layer.visible:
		_mat.set_shader_parameter("seed", float(Engine.get_frames_drawn() % 97) * 13.0)
	_focus()


## The box of the car's body without its wheels, in the body's axes.
static func _hull_of(body: Node3D) -> AABB:
	var out := AABB()
	for m: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null or body.wheels.any(func(w: Node) -> bool: return w == m or w.is_ancestor_of(m)):
			continue
		var t := Transform3D.IDENTITY
		var n: Node = m
		while n != body:
			t = (n as Node3D).transform * t
			n = n.get_parent()
		var b := t * m.mesh.get_aabb()
		out = out.merge(b) if out.has_volume() else b
	return out


## In the menu the car stands before a soft background; on the road only what is very far may be soft.
func _focus() -> void:
	var i := Graphics.get_option("focus")
	var show := i > 0 and (game.menu.at_start or game.menu.shows_car())
	attributes.dof_blur_far_enabled = show or i == 2
	if show:
		attributes.dof_blur_far_distance = 10.0
		attributes.dof_blur_far_transition = 30.0
		attributes.dof_blur_amount = 0.09
	elif i == 2:
		attributes.dof_blur_far_distance = 160.0
		attributes.dof_blur_far_transition = 900.0
		attributes.dof_blur_amount = 0.035
