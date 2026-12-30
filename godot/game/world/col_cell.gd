class_name ColCell
## Reads a collision cell of the BeamNG map (beamng/ticino/collision.py, TCC1 and TCC2) as Godot shapes.

const CELL_M := 64.0
const PER_TILE := 6
const XY_OFF := 16384


## {ground type: PackedVector3Array of triangles}, in Godot axes from the cell's south-west corner.
static func read(data: PackedByteArray) -> Dictionary:
	var out := {}
	var magic := data.slice(0, 4).get_string_from_ascii()
	if magic != "TCC1" and magic != "TCC2":
		push_error("not a collision cell")
		return out
	var z0 := data.decode_s32(4)
	var o := 10
	for p in data.decode_u16(8):
		var g := data[o]
		var nv := data.decode_u16(o + 1)
		var nt := data.decode_u16(o + 3)
		o += 5
		var lift := 0
		if magic == "TCC2":
			lift = (g >> 5) * 32768
			g &= 31
		var v := PackedVector3Array()
		v.resize(nv)
		for i in nv:
			v[i] = Vector3((data.decode_u16(o) - XY_OFF) * 0.01, (data.decode_u16(o + 4) + z0 + lift) * 0.01,
					-(data.decode_u16(o + 2) - XY_OFF) * 0.01)
			o += 6
		var tris: PackedVector3Array = out.get(g, PackedVector3Array())
		var a := tris.size()
		tris.resize(a + nt * 3)
		for i in nt * 3:
			tris[a + i] = v[data.decode_u16(o)]
			o += 2
		out[g] = tris
	return out
