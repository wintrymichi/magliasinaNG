"""Files derived from the game install, taken from the released level when the game is missing.

The level build copies a few things out of the BeamNG.drive install (BEAMNG_GAME): grey copies of
vanilla textures for the buildings, the material definitions of the vanilla tree models, the
sizes of those models. A released level (config.REFERENCE_ZIP, e.g. magliaso_pura_v1.1.zip)
already contains all of them; a build without the game (a cloud build of v2.0) takes them from
there.
"""
import io, json, os, zipfile

from config import BEAMNG_GAME, REFERENCE_ZIP

LEVEL = "levels/magliaso_pura"          # the reference zip's level, also in a Ticino zone build


def have_game():
    return os.path.isdir(os.path.join(BEAMNG_GAME, "content"))


def reference():
    if not os.path.exists(REFERENCE_ZIP):
        raise FileNotFoundError(f"neither the game ({BEAMNG_GAME}) nor the reference level ({REFERENCE_ZIP})")
    return zipfile.ZipFile(REFERENCE_ZIP)


def copy(rel, dst):
    """Copy levels/<level>/<rel> of the reference level to dst."""
    with reference() as z:
        data = z.read(f"{LEVEL}/{rel}")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(data)


def read_json(rel):
    with reference() as z:
        return json.loads(z.read(f"{LEVEL}/{rel}").decode("utf-8"))


def tree_sizes():
    """Height and crown width (m) of the vanilla tree models at scale 1, from the reference level:
    the scale of every tree there and the height/crown measured for it (work/trees.npz of v1.0)."""
    f = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "asset_bounds.json")
    return json.load(open(f))
