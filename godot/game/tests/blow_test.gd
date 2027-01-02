extends Node
## The same row of blows as the game gives them to the sounds, on a plane without a map: recorded to a WAV and measured.
## It also gives an explosion that breaks forty things at once. Real time, about 45 s.
##   godot --headless --path godot/game res://tests/blow_test.tscn -- [--out=<wav>]

## what is written, change of speed (m/s), what was hit, what broke ("" nothing), s to listen
const ROW := [
	["a touch at walking pace", 0.5, "stone", "", 1.2], ["a bump", 1.8, "metal", "", 1.5], ["into a wall, 30 km/h", 6.0, "stone", "", 3.0],
	["head-on, 60 km/h", 14.0, "stone", "", 3.5], ["into another car", 8.0, "metal", "", 3.0], ["through a house wall", 4.0, "stone", "wall", 4.5],
	["through an inner wall", 1.5, "stone", "inner", 2.0], ["a shop window", 1.0, "glass", "glass", 2.5], ["a lamp post", 2.5, "metal", "metal", 2.5],
	["a guard rail parts", 2.5, "metal", "rail", 3.0], ["a trunk snaps", 5.0, "wood", "wood", 1.6], ["the tree lands", 0.0, "wood", "fall", 3.0],
	["a hedge", 0.8, "leaves", "leaves", 2.0], ["a plastic bin", 0.6, "plastic", "plastic", 1.5]]

var car := Car.new()
var sound: CarSound
var marks := []
var rec := AudioEffectRecord.new()
var t0 := 0
var _next := []
var worst := 0


func _ready() -> void:
	seed(5)
	process_physics_priority = -5
	Engine.max_fps = 60
	AudioServer.add_bus_effect(0, rec)
	AudioServer.set_bus_volume_db(0, 0.0)
	car.spec = CarSpec.all()[0]
	car.freeze = true
	add_child(car)
	sound = CarSound.new(car)
	car.add_child(sound)
	var cam := Camera3D.new()
	cam.position = Vector3(0, 2.2, 6.0)
	car.add_child(cam)
	cam.make_current()
	await _for(0.5)
	rec.set_recording_active(true)
	t0 = Time.get_ticks_msec()
	for r: Array in ROW:
		_mark(r[0])
		_next = r
		await _for(r[4])
	_mark("against a rail for 3 s")
	for i in 360:
		_next = ["", randf_range(0.3, 0.8), "metal", "", 0.0]
		await get_tree().physics_frame
	await _for(0.6)
	if sound.get("blows"):
		_mark("forty things in an explosion")
		var before: Dictionary = sound.blows.stats.duplicate()
		var t := Time.get_ticks_usec()
		for i in 40:
			sound.blows.broke(["wall", "metal", "wood", "glass", "stone"][i % 5], Vector3(randf_range(-20, 20), 1, randf_range(-30, -5)), 0.0)
		print("forty at once: %d us, %d played, %d left out" % [Time.get_ticks_usec() - t, sound.blows.stats.played - before.played, sound.blows.stats.dropped - before.dropped])
		await _for(4.0)
		before = sound.blows.stats.duplicate()
		for i in 6:
			sound.blows.broke("rail", Vector3(i * 4.0 - 10.0, 1, -12), 0.0)
		await _for(2.0)
		print("six rails torn off at once: %d sounds" % (sound.blows.stats.played - before.played))
		assert(Sound.count("rail_break") == 0 or sound.blows.stats.played - before.played >= 5)   # a build without the recordings
		print(sound.blows.stats, "; slowest blow %d us" % worst)
		assert(sound.blows.stats.most <= BlowSound.MOST)
	_mark("end")
	rec.set_recording_active(false)
	var wav := rec.get_recording()
	if Game.option("out"):
		wav.save_to_wav(Game.option("out"))
	_measure(wav)
	get_tree().quit()


func _physics_process(_dt: float) -> void:
	car.hit = 0.0
	if _next.is_empty():
		return
	var r := _next
	_next = []
	var at := Vector3(0, 0.6, -2.0)
	var t := Time.get_ticks_usec()
	if r[3] == "fall":
		if sound.get("blows"):
			sound.blows.fell("wood", at + Vector3(3, 0, -6), 1.1)
		else:
			sound.shot(sound._any("hit_wood"), at + Vector3(3, 0, -6), 1.1, 0.75)
		return
	car.hit = r[1]
	car.hit_at = at
	var on := Node.new()
	on.set_meta("stuff", r[2])
	add_child(on)
	car.hit_on = on
	if r[3] and sound.get("blows"):
		sound.blows.broke(r[3], car.global_position + at, r[1])
	worst = maxi(worst, Time.get_ticks_usec() - t)


func _for(s: float) -> void:
	await get_tree().create_timer(s).timeout


func _mark(what: String) -> void:
	marks.append([what, (Time.get_ticks_msec() - t0) / 1000.0])


func _measure(wav: AudioStreamWAV) -> void:
	var d := wav.data
	var bytes := 4 if wav.stereo else 2
	for i in marks.size() - 1:
		var a := int(marks[i][1] * wav.mix_rate)
		var b := mini(int(marks[i + 1][1] * wav.mix_rate), d.size() / bytes)
		var sum := 0.0
		var top := 0
		for k in range(a, b, 3):
			var v := d.decode_s16(k * bytes)
			sum += float(v) * v
			top = maxi(top, absi(v))
		print("%-30s %5.1f s  %6.1f dB rms  %6.1f dB peak" % [marks[i][0], marks[i][1], linear_to_db(sqrt(sum / maxi((b - a) / 3, 1)) / 32768.0 + 1e-6),
				linear_to_db(top / 32768.0 + 1e-6)])
