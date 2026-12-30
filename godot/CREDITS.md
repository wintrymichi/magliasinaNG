# Credits of the Godot port

Every file that is not ours needs a line here: file, author, licence, address. `python shared/assets/check.py --repo` fails when a
binary file in git under `godot/` or `shared/` is missing from this page, and `python shared/assets/check.py PACKAGE_DIR` when an exported package
holds a file of BeamNG or one of unknown origin. **Nothing of BeamNG is in the port.**

## Files

| File | Author | Licence | Source |
|---|---|---|---|
| `textures/*.png` drawn by `shared/assets/make.py` (asphalt, setts, concrete, bark, leaves, grass, ground) | MagliasinaNG | CC BY-NC 4.0 | our code, no picture read |
| `meshes/*.tdm` drawn by `shared/assets/make.py` (trees, bushes, rocks, guard rails, street furniture) | MagliasinaNG | CC BY-NC 4.0 | our code; only the outer sizes of the replaced models were measured |
| Textures of buildings, signs, walls, tracks and shops of the level (list in `shared/asset_map.json`, "textures") | MagliasinaNG | CC BY-NC 4.0 | drawn by `beamng/pipeline`, checked writer by writer |
| Flag and arms of Neggio (in the town hall's texture) | Wikimedia Commons | public domain | `beamng/dati/neggio_bandiera.png`, `neggio_stemma.png` |

No asset of third parties is used yet. Allowed licences: CC0, CC BY, OFL (fonts), MIT, public domain.
Shop signs and posters carry the map's parody names, not real brands.

## Data of the map

The map is free for non-commercial use under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The full list is in
[docs/sources_and_licences.md](../docs/sources_and_licences.md); the game shows these lines:

- © swisstopo: swissALTI3D, swissSURFACE3D, SWISSIMAGE, swissBUILDINGS3D 3.0, swissTLM3D, swissNAMES3D.
- Official survey: Ufficio del catasto e dei riordini fondiari, Canton Ticino (geodienste.ch).
- Federal Register of Buildings and Dwellings (Federal Statistical Office).
- © OpenStreetMap contributors, ODbL 1.0.
- Copernicus DEM GLO-30 (© DLR e.V. / Airbus, provided under COPERNICUS by the EU and ESA).
