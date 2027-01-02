class_name HomeLights
## Who is at home: which share of the windows is lit at what hour, and where the windows lie in the two atlases of the houses, so that the shader
## (shaders/home_light.gdshaderinc) can tell one window from the next. Every window of every zone takes part, whatever its pack says of it.

## By the hour: share of the windows that are lit. Some burn all night.
const SHARE := [[0.0, 0.30], [1.0, 0.20], [2.5, 0.13], [4.5, 0.12], [5.5, 0.20], [6.5, 0.42], [8.0, 0.40], [9.5, 0.20], [16.0, 0.25], [18.0, 0.50],
		[19.5, 0.62], [21.5, 0.62], [23.0, 0.42], [24.0, 0.30]]

## x, y, width, height in pixels of the atlas; 1 a room, 2 a shop, 3 stairs or a bathroom. Openings: beamng/pipeline/bld_textures.py (pack), 4096 x 2048.
const OPENINGS := [
		212, 4, 422, 428, 2,  638, 4, 422, 428, 2,  1510, 4, 318, 336, 1,  1832, 4, 318, 336, 1,  2154, 4, 318, 336, 1,  2476, 4, 318, 336, 1,
		2798, 4, 318, 336, 1,  3120, 4, 318, 336, 1,  3442, 4, 318, 336, 1,  3764, 4, 318, 336, 1,  418, 444, 203, 333, 3,
		832, 444, 305, 329, 1,  1141, 444, 305, 329, 1,  1450, 444, 305, 329, 1,  1759, 444, 305, 329, 1,  2068, 444, 305, 329, 1,
		2377, 444, 305, 329, 1,  2686, 444, 305, 329, 1,  2995, 444, 305, 329, 1,  3304, 444, 209, 328, 1,  3517, 444, 204, 326, 1,
		3725, 444, 204, 326, 1,  4, 785, 204, 326, 1,  2210, 785, 204, 224, 1,  2418, 785, 204, 224, 1,  2626, 785, 204, 224, 1,
		3042, 785, 318, 220, 1,  3553, 785, 318, 220, 1,  4, 1119, 318, 220, 1,  515, 1119, 318, 220, 1,  1026, 1119, 318, 220, 1,
		1537, 1119, 318, 220, 1,  2048, 1119, 318, 220, 1,  2559, 1119, 318, 220, 1,  3070, 1119, 237, 219, 1,  3311, 1119, 237, 219, 1,
		3552, 1119, 237, 219, 1,  3793, 1119, 302, 212, 1,  4, 1347, 302, 212, 1,  310, 1347, 302, 212, 1,  616, 1347, 302, 212, 1,
		922, 1347, 302, 212, 1,  1228, 1347, 302, 212, 1,  1534, 1347, 302, 212, 1,  1840, 1347, 302, 212, 1,  2146, 1347, 275, 185, 1,
		2587, 1347, 408, 174, 1,  2999, 1347, 408, 174, 1,  556, 1567, 95, 118, 3,  655, 1567, 109, 98, 3]
## The upper strip of bld_house_atlas: beamng/blender/house_cells.py, 4096 x 444.
const CELLS := [
		132, 0, 256, 360, 1,  392, 0, 256, 360, 1,  652, 0, 256, 360, 1,  912, 0, 256, 360, 1,  1172, 0, 256, 360, 1,  2432, 0, 220, 440, 3,
		2916, 0, 512, 400, 2,  3432, 0, 512, 400, 2]
const STEP := 8                          ## pixels of the atlas to one of the picture
const ROWS := 256                        ## of the openings; the cells come below


## `made` of a material with one of the pictures of HomeWindows begins here (Surfaces).
const ATLASES := 100


## The number for the shader of a material without its hash, 0: it has no windows that are known.
static func atlas_of(plain: String) -> int:
	return ATLASES + int(HomeWindows.OF[plain]) if HomeWindows.OF.has(plain) else 0


## For each picture of HomeWindows which window a spot belongs to (0 none), and for each window its middle and kind: a row for each picture.
static func pictures() -> Array[Texture]:
	var layers: Array[Image] = []
	var long := 0
	for a: Array in HomeWindows.CELLS:
		long = maxi(long, a.size() / 5 + 1)
	var rows := Image.create_empty(long, HomeWindows.CELLS.size(), false, Image.FORMAT_RGBAH)
	for n in HomeWindows.CELLS.size():
		var a: Array = HomeWindows.CELLS[n]
		var im := Image.create_empty(256, 256, false, Image.FORMAT_R8)
		for i in a.size() / 5:
			var r := Rect2(a[i * 5], a[i * 5 + 1], a[i * 5 + 2], a[i * 5 + 3])
			var from := Vector2i((r.position / 8.0).round())
			im.fill_rect(Rect2i(from, Vector2i((r.end / 8.0).round()) - from), Color((i + 1) / 255.0, 0, 0))
			rows.set_pixel(i + 1, n, Color(r.get_center().x / 2048.0, r.get_center().y / 2048.0, a[i * 5 + 4], 1))
		layers.append(im)
	var which := Texture2DArray.new()
	which.create_from_images(layers)
	return [which, ImageTexture.create_from_image(rows)]


static func share(hour: float) -> float:
	for i in range(1, SHARE.size()):
		if hour <= SHARE[i][0]:
			return lerpf(SHARE[i - 1][1], SHARE[i][1], inverse_lerp(SHARE[i - 1][0], SHARE[i][0], hour))
	return SHARE[0][1]


## For every pixel the middle of its window (u, v of the atlas) and the kind.
static func picture() -> ImageTexture:
	var im := Image.create_empty(4096 / STEP, ROWS + 56, false, Image.FORMAT_RGBAH)
	for part in [[OPENINGS, 2048.0, 0], [CELLS, 444.0, ROWS]]:
		var a: Array = part[0]
		for i in range(0, a.size(), 5):
			var c := Color((a[i] + a[i + 2] * 0.5) / 4096.0, (a[i + 1] + a[i + 3] * 0.5) / part[1], a[i + 4], 1.0)
			var from := Vector2i(a[i], a[i + 1]) / STEP
			im.fill_rect(Rect2i(from + Vector2i(0, part[2]), (Vector2i(a[i] + a[i + 2], a[i + 1] + a[i + 3]) + Vector2i.ONE * (STEP - 1)) / STEP - from), c)
	return ImageTexture.create_from_image(im)
