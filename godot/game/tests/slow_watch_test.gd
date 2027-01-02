extends Node
## What the log says by itself when the game is slow (SlowWatch): nothing while it is fast, one line after two slow seconds, with the name of the
## part that is to blame, not more often than every 10 s, and the count goes again afterwards.
##   godot --headless --path godot/game res://tests/slow_watch_test.tscn -- --packages=<f> --spawn=magliaso_paese

class Blame extends Node:
	var ms := 0
	func _process(_dt: float) -> void:
		OS.delay_msec(ms)

var bad := 0


func _ok(what: String, yes: bool) -> void:
	print(("ok      " if yes else "FAILED  ") + what)
	bad += int(not yes)


func _ready() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	var b := Blame.new()
	b.name = "Blame"
	add_child(b)
	await g.ready_to_drive
	await g.world.load_now(1e9)
	await _for(8.0)
	var w := g.slow_watch
	_ok("fast: no line, and nothing that counts", w.lines == 0 and w._frames == null)
	b.ms = 60
	await _for(1.5)
	_ok("slow for a moment: no line yet", w.lines == 0)
	await _for(3.0)
	_ok("slow for longer: a line", w.lines == 1)
	_ok("it names the one to blame: " + w._frames.means(), "Blame" in w._frames.means())
	await _for(4.0)
	_ok("not again at once", w.lines == 1)
	await _for(6.0)
	_ok("still slow after 10 s: another", w.lines == 2)
	b.ms = 0
	await _for(SlowWatch.KEEP + 3.0)
	_ok("fast again: the count is gone", w._frames == null and not SlowFrames.on and w.lines == 2)
	print("slow_watch_test: ", "FAILED %d" % bad if bad else "all ok")
	get_tree().quit(mini(bad, 1))


func _for(s: float) -> void:
	var t := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t < s * 1000.0:
		await get_tree().process_frame
