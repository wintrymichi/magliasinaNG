@tool
extends EditorPlugin
## The four changes of the plan done in the real editor, with the panel's own buttons, and pictures of it. It is on only with
## an override.cfg (not in git) in godot/game:
##
##   [editor_plugins]
##   enabled=PackedStringArray("res://addons/magliasinang/plugin.cfg", "res://tests/panel/plugin.cfg")
##
##   PANEL_OUT=/tmp/out PANEL_GLB=/tmp/casa.glb PANEL_TILE=18_10 xvfb-run -s "-screen 0 1920x1080x24" godot --editor --path godot/game
##
## The panel's settings (user://magliasinang.cfg) must point to folders of the test: it writes edits.

var dock: Node


func _enter_tree() -> void:
	if OS.has_environment("PANEL_OUT"):
		_run.call_deferred()


func _wait(s: float) -> void:
	await get_tree().create_timer(s).timeout


func _find(n: Node) -> Node:
	if n is VBoxContainer and "job" in n and "tiles" in n:
		return n
	for c in n.get_children():
		var f := _find(c)
		if f:
			return f
	return null


func _shot(what: String) -> void:
	await _wait(1.0)
	await RenderingServer.frame_post_draw
	EditorInterface.get_base_control().get_viewport().get_texture().get_image().save_png("%s/%s.png" % [OS.get_environment("PANEL_OUT"), what])


func _idle() -> void:
	await get_tree().process_frame
	while dock.buttons[0].disabled:
		await get_tree().process_frame
	print("PANEL: ", dock.said.text.replace("\n", " | "))


func _look(at: Vector3, from: Vector3) -> void:
	var cam := EditorInterface.get_editor_viewport_3d(0).get_camera_3d()
	cam.global_transform = Transform3D(Basis(), at + from).looking_at(at)


## The map changed on the other side: PANEL_AT and PANEL_FROM (x,y,z in the tile) are what to look at and from where. PANEL_KEEP:
## mine or map, to decide a conflict too.
func _update() -> void:
	var at := Vector3.ZERO
	var from := Vector3.ZERO
	var v := OS.get_environment("PANEL_AT").split_floats(",")
	at = Vector3(v[0], v[1], v[2])
	v = OS.get_environment("PANEL_FROM").split_floats(",")
	from = Vector3(v[0], v[1], v[2])
	_look(at, from)
	await _shot("6_mappa_prima")
	dock.update_map()
	await _idle()
	await _shot("7_aggiorna")
	if dock.go.visible:
		dock.go.pressed.emit()
		await _idle()
		_look(at, from)
		await _shot("8_mappa_dopo")
	if dock._versions.visible:
		dock.show_versions()
		print("PANEL: ", dock.said.text)
		await _shot("9_due_versioni")
		if OS.get_environment("PANEL_KEEP") != "":
			dock.resolve(OS.get_environment("PANEL_KEEP"))
			await _idle()
			dock.go.pressed.emit()
			await _idle()
			await _shot("10_scelta")
			dock.check()
			await _idle()


func _run() -> void:
	while EditorInterface.get_resource_filesystem().is_scanning():
		await _wait(0.5)
	await _wait(3.0)
	dock = _find(EditorInterface.get_base_control())
	var key := OS.get_environment("PANEL_TILE")
	for i in dock.tiles.item_count:
		if dock.tiles.get_item_metadata(i) == key:
			dock.tiles.select(i)
	var t0 := Time.get_ticks_msec()
	dock.open_tile()
	await _wait(2.0)
	var root: Node3D = dock.tile_root()
	print("PANEL: ", dock.said.text, " nodes ", root.get_node("Alberi_e_arredo").get_child_count(), " in ", Time.get_ticks_msec() - t0, " ms")
	print("PANEL: untouched, changes: ", MngTile.count(MngTile.draft(root)))
	if OS.get_environment("PANEL_DO") == "update":
		await _update()
		get_tree().quit()
		return
	var ground: MngGround = root.get_node("Terreno")
	var lamp: Node3D
	var tree: Node3D
	for n: Node3D in root.get_node("Alberi_e_arredo").get_children():
		if str(n.get_meta("mng_id")).begins_with("i:prop_italy_light_single") and lamp == null and n.position.x > 80 and n.position.x < 300 and n.position.z < -80 and n.position.z > -300:
			lamp = n
	for n: Node3D in root.get_node("Alberi_e_arredo").get_children():
		if str(n.get_meta("mng_id")).begins_with("i:tree_") and (tree == null or n.position.distance_to(lamp.position) < tree.position.distance_to(lamp.position)):
			tree = n
	var sel := EditorInterface.get_selection()
	var eye := Vector3(28, 22, 28)
	sel.clear()
	sel.add_node(lamp)
	_look(lamp.position, eye)
	await _shot("1_prima")
	var fixed: Node3D = root.get_node("Fissi_della_pipeline").get_child(0)
	sel.clear()
	sel.add_node(fixed)
	fixed.position += Vector3(3, 0, 0)
	await _wait(0.3)
	print("PANEL: a fixed piece went back: ", fixed.transform == fixed.get_meta("mng_was"), " | ", dock.about.text)
	# 1 the lamp, 2 the tree, 3 the ground, 4 the house
	lamp.position += Vector3(2.0, 0, 1.0)
	print("PANEL: tree ", tree.get_meta("mng_id"), " lamp ", lamp.get_meta("mng_id"))
	tree.get_parent().remove_child(tree)
	tree.queue_free()
	var at := lamp.position + Vector3(-14, 0, -14)
	at.y = ground.height_at(at.x, -at.z)
	ground.set_heights(ground.brush(at, 8.0, 0.5, MngGround.Mode.RAISE, ground.now.duplicate(), {}))
	var h := lamp.position + Vector3(12, 0, -22)
	h.y = ground.height_at(h.x + 6, -h.z - 4.5)
	var house := MngTile.add_house(root, OS.get_environment("PANEL_GLB"), h)
	sel.clear()
	sel.add_node(house)
	EditorInterface.save_scene()
	await _shot("2_dopo")
	dock.send()
	await _idle()
	await _shot("3_invia")
	t0 = Time.get_ticks_msec()
	dock.go.pressed.emit()
	await _idle()
	print("PANEL: sent in ", Time.get_ticks_msec() - t0, " ms")
	await _wait(1.0)
	root = dock.tile_root()
	print("PANEL: opened again, changes: ", MngTile.count(MngTile.draft(root)))
	_look(h, eye)
	await _shot("4_inviato")
	dock.check()
	await _idle()
	await _shot("5_controlla")
	get_tree().quit()
