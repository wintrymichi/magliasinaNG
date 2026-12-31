"""Is the game installed here? A build without it (a workflow) takes the material definitions of the game's own tree models
from dati/forest_materials.json: names, numbers and paths into the game's files, no picture."""
import os
import shutil

from config import BEAMNG_GAME

FOREST_MATERIALS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "forest_materials.json")


def have_game():
    return os.path.isdir(os.path.join(BEAMNG_GAME, "content"))


def forest_materials(dst):
    """dati/forest_materials.json written to dst."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(FOREST_MATERIALS, dst)
