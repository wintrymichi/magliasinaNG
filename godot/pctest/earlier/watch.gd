extends Node
## As --shot: start, then load everything; a thread tells every 5 s where it is, also when the main thread stands still.
var frame := 0
var stage := "start"
var text := ""
var stop := false
var th := Thread.new()


func _ready() -> void:
	th.start(_tell)
	pass


func _exit_tree() -> void:
	stop = true
	th.wait_to_finish()


func _process(_d: float) -> void:
	frame += 1
	var g: Node = get_tree().current_scene
	if g and g.get("world") and frame % 5 == 0:
		var w: Node = g.world
		var near := func(l: Array) -> int: return l.filter(func(j: Dictionary) -> bool: return j.get("prio", 0.0) <= 1e9).size()
		text = "loaded %d running %d reading %d ready %d growing %d | near: nq %d q %d far %d jobs %d %s | budget %s proc %s menu %s" % [w.loaded.size(), w._running, w._reading.size(), w._ready_list.size(),
				w._growing.size(), near.call(w._near_queue), near.call(w._queue), near.call(w.index.far.queue), near.call(w._jobs.values()), w._jobs.keys().slice(0, 4), w.budget_ms, w.can_process(), g.menu.visible]


func _tell() -> void:
	while not stop:
		for i in 25:
			OS.delay_msec(200)
			if stop:
				return
		print("%d s frame %d %s: %s" % [Time.get_ticks_msec() / 1000, frame, stage, text])
