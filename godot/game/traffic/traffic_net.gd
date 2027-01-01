class_name TrafficNet
extends RefCounted
## The roads of the traffic, all Ticino in one file (godot/export/traffic_net.py makes it and says what each array is).
##
## A link is a lane between two junctions, or a way across a junction (`road` is -1). Places are whole centimetres from the corner of
## tile 0_0, in Godot's axes, so nothing is lost far from there.

const FILE := "res://traffic/ticino.net"
const CELL := 256.0
const POLE := 8                        ## numbers of a pole in `poles`
enum { RING = 1, FAST = 2, TUNNEL = 4, ACROSS = 8, GATE = 16, OUTSIDE = 32 }

var pt: PackedInt32Array
var pt_s: PackedFloat32Array
var pt_v: PackedByteArray              # third parts of m/s
var first_pt: PackedInt32Array
var flags: PackedByteArray
var node: PackedInt32Array
var road: PackedInt32Array
var limit: PackedByteArray
var rank: PackedByteArray
var left: PackedInt32Array
var right: PackedInt32Array
var sign_at: PackedByteArray           # 1 give way, 2 stop
var light: PackedInt32Array            # number of a light, or -1
var first_next: PackedInt32Array
var next: PackedInt32Array
var from: PackedInt32Array             # of a way across: the lane it leaves
var first_con: PackedInt32Array
var con: PackedInt32Array              # ways that touch this one
var con_who: PackedInt32Array          # 1: this one gives way, -1: the other does, 0: who comes first
var con_mine: PackedFloat32Array       # m along this one where they begin to touch
var con_theirs: PackedFloat32Array     # m along the other where they end to touch
var flow: PackedInt32Array             # cars an hour at the peak: inside the canton, to the customs, from them
var flow_out: PackedInt32Array
var flow_in: PackedInt32Array
var way_out: PackedInt32Array          # the next link on the way to a customs post
var to_post: PackedInt32Array          # m from the end of the link to it
var post: PackedInt32Array
var lights: PackedFloat32Array         # four each: whole round, begin and length of the green, shift
var poles: PackedFloat32Array          # POLE each: the light, x, y, z in metres, where its drivers look to (x, z), the kind, metres its arm is longer
var heads: PackedInt32Array            # the lanes that have a light, by its number
var posts: PackedFloat32Array          # five each: link out, link in, cars an hour that pass, wanted, m of queue
var post_names: Array = []
var count := 0
var cells := {}                        # Vector2i -> links that begin, end or have their middle there


func load_file(path := FILE) -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return false
	var size := f.get_32()
	var b := f.get_buffer(f.get_length() - 4).decompress(size, FileAccess.COMPRESSION_GZIP)
	if b.size() != size or b.slice(0, 4).get_string_from_ascii() != "TNET" or b.decode_s32(4) != 1:
		return false
	var at := 12
	var a := {}
	for i in b.decode_s32(8):
		var name := b.slice(at, at + 16).get_string_from_ascii()
		var kind := char(b[at + 16])
		var n := b.decode_s32(at + 20)
		at += 24
		var bytes: int = n * {"f": 4, "i": 4, "h": 2, "b": 1}[kind]
		a[name] = [kind, b.slice(at, at + bytes)]
		at += bytes
	post_names = JSON.parse_string(b.slice(at + 4).get_string_from_utf8())
	for k: String in ["pt", "first_pt", "node", "road", "left", "right", "first_next", "next", "from", "first_con", "con", "way_out",
			"to_post", "heads"]:
		set(k, a[k][1].to_int32_array())
	for k: String in ["pt_s", "lights", "poles", "posts"]:
		set(k, a[k][1].to_float32_array())
	for k: String in ["pt_v", "flags", "limit", "rank"]:
		set(k, a[k][1])
	sign_at = a["sign"][1]
	for k: String in ["light", "flow", "flow_out", "flow_in"]:
		set(k, _shorts(a[k][1]))
	con_mine = _tenths(a.con_mine[1])
	con_theirs = _tenths(a.con_theirs[1])
	con_who = _bytes(a.con_who[1])
	post = _bytes(a.post[1])
	count = flags.size()
	for i in count:
		var p := first_pt[i]
		var q := first_pt[i + 1] - 1
		var last := Vector2i(1 << 30, 0)
		for k: int in [p, (p + q) >> 1, q]:
			var c := Vector2i(floori(pt[k * 3] * 0.01 / CELL), floori(pt[k * 3 + 2] * 0.01 / CELL))
			if c != last and (k != q or not cells.has(c) or not i in cells[c].slice(-3)):
				if not cells.has(c):
					cells[c] = PackedInt32Array()
				cells[c].append(i)
			last = c
	return true


static func _shorts(b: PackedByteArray) -> PackedInt32Array:
	var o := PackedInt32Array()
	o.resize(b.size() / 2)
	for i in o.size():
		o[i] = b.decode_s16(i * 2)
	return o


static func _tenths(b: PackedByteArray) -> PackedFloat32Array:
	var o := PackedFloat32Array()
	o.resize(b.size() / 2)
	for i in o.size():
		o[i] = b.decode_s16(i * 2) * 0.1
	return o


static func _bytes(b: PackedByteArray) -> PackedInt32Array:
	var o := PackedInt32Array()
	o.resize(b.size())
	for i in o.size():
		o[i] = b.decode_s8(i)
	return o


func length(l: int) -> float:
	return pt_s[first_pt[l + 1] - 1]


## The number of the point of link `l` at or before `s` (never the last one).
func seek(l: int, s: float) -> int:
	var a := first_pt[l]
	var b := first_pt[l + 1] - 1
	while b - a > 1:
		var m := (a + b) >> 1
		if pt_s[m] <= s:
			a = m
		else:
			b = m
	return a


## Place on a link, in metres from the corner `ox`, `oz` (cm).
func place(l: int, s: float, ox: int, oz: int) -> Vector3:
	var a := seek(l, s)
	var d := pt_s[a + 1] - pt_s[a]
	var u := (s - pt_s[a]) / d if d > 0.001 else 0.0
	var i := a * 3
	return Vector3((pt[i] - ox + (pt[i + 3] - pt[i]) * u) * 0.01, (pt[i + 1] + (pt[i + 4] - pt[i + 1]) * u) * 0.01,
			(pt[i + 2] - oz + (pt[i + 5] - pt[i + 2]) * u) * 0.01)


## The lamp of a light that burns at this time: 2 green, 1 yellow, 3 red and yellow together, 0 red.
func lamp(g: int, time: float) -> float:
	var t := fposmod(time - lights[g * 4 + 3] - lights[g * 4 + 1], lights[g * 4])
	var green := lights[g * 4 + 2]
	return 2.0 if t < green else (1.0 if t < green + 3.0 else (3.0 if t > lights[g * 4] - 1.0 else 0.0))


func speed(l: int, s: float) -> float:
	var a := seek(l, s)
	var d := pt_s[a + 1] - pt_s[a]
	return (pt_v[a] + (pt_v[a + 1] - pt_v[a]) * clampf((s - pt_s[a]) / d if d > 0.001 else 0.0, 0.0, 1.0)) / 3.0
