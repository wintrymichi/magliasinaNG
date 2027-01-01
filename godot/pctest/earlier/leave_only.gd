extends Node
## Presses the menu's own "Esci"; --how=0 nothing else, 1 the loads collected first, 2 sound off first, 3 sky/rest.
func _ready() -> void:
	while not get_tree().current_scene or not get_tree().current_scene.has_signal("ready_to_drive"):
		await get_tree().process_frame
	var g: Node = get_tree().current_scene
	var how := 0
	for a in OS.get_cmdline_user_args():
		if a.begins_with('--how='):
			how = int(a.get_slice('=', 1))
	await g.ready_to_drive
	await get_tree().create_timer(2.0).timeout
	var w: Node = g.world
	print("reading %d running %d ready %d growing %d leaving %d" % [w._reading.size(), w._running, w._ready_list.size(), w._growing.size(), w._leaving.size()])
	if how == 7:                       # while a place loads, a different moment each time
		g.menu.jump.emit(w.index.spawns[randi() % w.index.spawns.size()])
		await get_tree().create_timer(randf_range(0.05, 1.5)).timeout
		print("loading: reading %d running %d ready %d growing %d moving %s" % [w._reading.size(), w._running, w._ready_list.size(), w._growing.size(), g._moving])
	if how == 5 or how == 6:
		g.jump_to(w.index.spawns[w.index.spawns.size() / 2], true)
		var end := Time.get_ticks_msec() + 20000
		while Time.get_ticks_msec() < end and w._running - w._reading.size() < 3:
			await get_tree().process_frame
		print("busy: reading %d running %d ready %d growing %d" % [w._reading.size(), w._running, w._ready_list.size(), w._growing.size()])
	if how == 6:
		w.set_process(false)
		g.process_mode = Node.PROCESS_MODE_DISABLED
		while w._ready_list.size() + w._growing.size() < w._running - w._reading.size() :
			OS.delay_msec(5)
	if how == 1 or how == 6:
		g.process_mode = Node.PROCESS_MODE_DISABLED
		if how == 1:
			await get_tree().create_timer(1.0).timeout
		if w._tiles_task >= 0:
			WorkerThreadPool.wait_for_task_completion(w._tiles_task)
			w._tiles_task = -1
		for j: Dictionary in w._reading:
			for f: String in j.files:
				ResourceLoader.load_threaded_get(f)
		w._reading.clear()
		for j: Dictionary in w._ready_list + w._growing:
			for c: Node in j.get("kids", []):
				c.free()
			if j.node and not j.node.is_inside_tree():
				j.node.free()
		w._ready_list.clear()
		w._growing.clear()
	if how == 4:                       # wait until all is loaded
		await w.load_now(1e9)
	if how == 2:
		get_node("/root/Sound").free()
		await get_tree().create_timer(0.5).timeout
	if how == 3:                       # skips the engine's tidying up
		print("KILL")
		OS.kill(OS.get_process_id())
	for b: Node in g.find_children("*", "Button", true, false):
		if b.text == "Esci":
			b.pressed.emit()
