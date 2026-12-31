class_name TextureArrays
## The texture arrays that all zones share (tools/layers.json): made of layers that build_pack.gd compressed one by one.
## A set is a letter and a size: a colour, t colour with transparency, n normal, o occlusion/roughness/metal; 1: 1024, 2: 2048.

const KINDS := {
	"a": [Image.USED_CHANNELS_RGB, false],
	"t": [Image.USED_CHANNELS_RGBA, false],
	"n": [Image.USED_CHANNELS_RG, true],
	"o": [Image.USED_CHANNELS_RGB, false],
}


static func layer(img: Image, s: String) -> Image:
	var px := 1024 * int(s[1])
	img.convert(Image.FORMAT_RGBA8 if s[0] == "t" else Image.FORMAT_RGB8)
	if img.get_size() != Vector2i(px, px):
		img.resize(px, px, Image.INTERPOLATE_BILINEAR)
	img.generate_mipmaps(KINDS[s[0]][1])
	img.compress_from_channels(Image.COMPRESS_S3TC, KINDS[s[0]][0])
	return img


## Writes a set's array as Godot's own .ctexarray: a Texture2DArray has no pixels to save in a headless Godot, and this one is
## read straight into the graphics card. files: layer -> its file. A layer without one is grey: no zone here uses it.
static func write(path: String, s: String, files: Dictionary) -> Error:
	var most := 0
	for i: int in files:
		most = maxi(most, i + 1)
	var none := _none(s, 1024 * int(s[1]) if most > 0 else 4)
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		return FileAccess.get_open_error()
	f.store_buffer("GSTL".to_ascii_buffer())
	for v in [1, maxi(most, 1), 0, 0, 0, 0, 0, 0]:             # version, layers, array and not cube, then nothing
		f.store_32(v)
	for i in maxi(most, 1):
		var img: Image = load(files[i]) if files.has(i) else none
		if img == null or img.get_format() != none.get_format() or img.get_size() != none.get_size():
			return ERR_INVALID_DATA
		f.store_32(0)                                          # plain pixels
		f.store_16(img.get_width())
		f.store_16(img.get_height())
		f.store_32(img.get_mipmap_count())
		f.store_32(img.get_format())
		f.store_buffer(img.get_data())
	return f.get_error()


static func _none(s: String, px: int) -> Image:
	var img := Image.create_empty(px, px, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.5, 0.5, 1.0) if s[0] == "n" else Color.GRAY)
	img.convert(Image.FORMAT_RGBA8 if s[0] == "t" else Image.FORMAT_RGB8)
	img.generate_mipmaps()
	img.compress_from_channels(Image.COMPRESS_S3TC, KINDS[s[0]][0])
	return img
