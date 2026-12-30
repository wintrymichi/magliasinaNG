class_name TerrainLayers
extends Resource
## The colour textures of the terrain's layers, all of one size, with mipmaps. Images and not a Texture2DArray: the
## headless Godot that makes the packages has no renderer, and an array loses its pixels there.

@export var images: Array[Image] = []
