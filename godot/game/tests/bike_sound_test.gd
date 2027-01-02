extends SceneTree
## The motorbikes' engines: each name is in the library, sounds at every speed, and its beat is the one of its firing order.
##   godot --headless --path godot/game --script res://tests/bike_sound_test.gd -- [--out=<folder for .wav>]

const BEATS := {"Single 350": 0.5, "Single 125": 0.5, "Two-stroke 125": 1.0, "Two-stroke 300": 1.0, "Supersport 600": 2.0}      # firings a turn
var bad := 0


func _init() -> void:
	var out := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out = a.get_slice("=", 1)
	for s: BikeSpec in BikeSpec.bikes():
		var sim: RefCounted = ClassDB.instantiate("EngineSim")
		if not sim.setup(s.sim, s.idle, s.limit):
			_say(false, "%s: no engine %s" % [s.name, s.sim])
			continue
		sim.run()
		sim.render(24000)
		var all := PackedVector2Array()
		for part: Array in [[s.idle, 0.0, 1.0], [s.limit * 0.5, 0.35, 1.0], [s.limit * 0.9, 1.0, 1.0], [s.limit * 0.6, 0.0, 0.7]]:
			sim.hold(part[0], part[1], false, 0.03)
			sim.render(9600)
			var x: PackedVector2Array = sim.render(int(48000 * part[2]))
			all.append_array(x)
			var sum := 0.0
			var top := 0.0
			for v in x:
				sum += v.x * v.x
				top = maxf(top, absf(v.x))
			var loud := sqrt(sum / x.size())
			var fine := loud > 0.01 and loud < 0.5 and top <= 1.01 and is_finite(loud)
			var more := ""
			if BEATS.has(s.sim) and part[1] > 0.0:
				var f: float = part[0] / 60.0 * BEATS[s.sim]
				var on := _tone(x, f) + _tone(x, f * 2.0) + _tone(x, f * 3.0)
				var off := _tone(x, f * 1.37) + _tone(x, f * 2.37) + _tone(x, f * 3.37)
				more = ", beat %.0f Hz %.1f times the rest" % [f, on / maxf(off, 1e-9)]
				fine = fine and on > off * 2.0
			_say(fine, "%s at %5.0f rpm, gas %.2f: level %.3f, peak %.2f%s" % [s.name, part[0], part[1], loud, top, more])
		if out:
			var w := AudioStreamWAV.new()
			w.format = AudioStreamWAV.FORMAT_16_BITS
			w.mix_rate = 48000
			w.stereo = true
			var d := PackedByteArray()
			d.resize(all.size() * 4)
			for i in all.size():
				d.encode_s16(i * 4, int(clampf(all[i].x, -1, 1) * 32000))
				d.encode_s16(i * 4 + 2, int(clampf(all[i].y, -1, 1) * 32000))
			w.data = d
			w.save_to_wav("%s/%s.wav" % [out, s.file])
	print("FAILED: %d" % bad if bad else "all passed")
	quit(1 if bad else 0)


func _say(good: bool, what: String) -> void:
	print("%s %s" % ["ok  " if good else "FAIL", what])
	bad += int(not good)


## How strong one frequency is.
static func _tone(x: PackedVector2Array, f: float) -> float:
	var re := 0.0
	var im := 0.0
	var n := mini(x.size(), 24000)
	for i in n:
		var a := TAU * f * i / 48000.0
		re += x[i].x * cos(a)
		im += x[i].x * sin(a)
	return sqrt(re * re + im * im) / n
