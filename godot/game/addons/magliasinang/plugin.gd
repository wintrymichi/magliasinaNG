@tool
extends EditorPlugin

const Dock := preload("dock.gd")

var dock: Control
var scroll: ScrollContainer
var _from := PackedFloat32Array()
var _done := {}
var _down := false


func _enter_tree() -> void:
	dock = Dock.new()
	dock.plugin = self
	dock.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll = ScrollContainer.new()
	scroll.name = "MagliasinaNG"
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size.x = 330
	scroll.add_child(dock)
	add_control_to_dock(DOCK_SLOT_RIGHT_UR, scroll)
	set_input_event_forwarding_always_enabled()
	EditorInterface.get_selection().selection_changed.connect(_selected)


func _exit_tree() -> void:
	EditorInterface.get_selection().selection_changed.disconnect(_selected)
	remove_control_from_docks(scroll)
	scroll.queue_free()


func _selected() -> void:
	dock.selected(EditorInterface.get_selection().get_selected_nodes())


## What the pipeline makes goes back to its place while it is dragged, and the panel says why.
func _process(_dt: float) -> void:
	for n in EditorInterface.get_selection().get_selected_nodes():
		if n is Node3D and n.has_meta("mng_id") and not n.get_meta("mng_can") and n.transform != n.get_meta("mng_was"):
			n.transform = n.get_meta("mng_was")
			dock.selected([n])


func _forward_3d_gui_input(cam: Camera3D, e: InputEvent) -> int:
	var root: Node3D = dock.tile_root()
	if root == null or not dock.shape.button_pressed:
		return AFTER_GUI_INPUT_PASS
	var g: MngGround = root.get_node_or_null("Terreno")
	if g == null:
		return AFTER_GUI_INPUT_PASS
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed:
			_down = true
			_from = g.now.duplicate()
			_done = {}
			_touch(g, cam, e.position)
		elif _down:
			_down = false
			var u := get_undo_redo()
			u.create_action("Modella il terreno")
			u.add_do_method(g, "set_heights", g.now)
			u.add_undo_method(g, "set_heights", _from)
			u.commit_action(false)
			EditorInterface.mark_scene_as_unsaved()
		return AFTER_GUI_INPUT_STOP
	if e is InputEventMouseMotion and _down:
		_touch(g, cam, e.position)
		return AFTER_GUI_INPUT_STOP
	return AFTER_GUI_INPUT_PASS


func _touch(g: MngGround, cam: Camera3D, at: Vector2) -> void:
	var p: Variant = g.hit(cam.project_ray_origin(at), cam.project_ray_normal(at))
	if p != null:
		g.set_heights(g.brush(p, dock.radius.value, dock.metres.value, dock.mode.selected, _from, _done))
		if _done.get("road", false):
			dock.say("Il pennello non tocca il terreno sotto strade e marciapiedi: l'erba uscirebbe dall'asfalto.")
