class_name TerrainTileData
extends Resource
## The terrain of one tile, made by tools/build_pack.gd.

## 257 x 257 altitudes in metres, rows from the south.
@export var heights: PackedFloat32Array
## 258 x 258 layers with one square of border from the neighbours, rows from the south; 255 = hole.
@export var layers: Image
## 257 x 257, the normal's x and z (Godot axes).
@export var normals: Image
## How far down the vertices of the coarse detail levels go: 129 wide, the levels 2, 4, 8, 16, 32 one over the other.
@export var drops: Image
@export var has_holes := false
@export var low := 0.0
@export var high := 0.0


## Altitude at `x` metres east and `n` metres north of the corner, as the terrain's triangles have it.
func height_at(x: float, n: float) -> float:
	var fx := clampf(x / 1.5, 0.0, 255.9999)
	var fy := clampf(n / 1.5, 0.0, 255.9999)
	var i := int(fx)
	var j := int(fy)
	fx -= i
	fy -= j
	var k := j * 257 + i
	var b := heights[k + 1]
	var c := heights[k + 257]
	var d := heights[k + 258]
	if fy >= fx:
		return heights[k] + (d - c) * fx + (c - heights[k]) * fy
	return heights[k] + (b - heights[k]) * fx + (d - b) * fy


func layer_at(x: float, n: float) -> int:
	var i := clampi(int(x / 1.5), 0, 255)
	var j := clampi(int(n / 1.5), 0, 255)
	return layers.get_data()[(j + 1) * 258 + i + 1]
