"""pytest setup for the pipeline tests (see docs/tests.md).

The tests use small synthetic inputs only: no downloads, no WORK data, no level. config.py reads its paths from the
MAGLIASO_* variables (environment, then beamng/pipeline/.env) and creates DATA and WORK at import, so they point into a
temporary folder here, before any test module imports a pipeline module. MAGLIASO_ENV_FILE=os.devnull keeps a
developer's own .env out of the tests."""
import os
import sys
import tempfile

PIPELINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP = tempfile.mkdtemp(prefix="mng_tests_")
for key, sub in (("MAGLIASO_ROOT", "root"), ("MAGLIASO_DATASET", "dataset"), ("MAGLIASO_BEAMNG_USER", "user")):
    os.environ[key] = os.path.join(_TMP, sub)
os.makedirs(os.environ["MAGLIASO_DATASET"])   # config.py wants the dataset folder to exist
os.environ["MAGLIASO_ENV_FILE"] = os.devnull
os.environ["MAGLIASO_BEAMNG_GAME"] = os.path.join(_TMP, "nonexistent")
os.environ.setdefault("MAGLIASO_NO_PHOTO_TEXTURES", "1")
if PIPELINE not in sys.path:
    sys.path.insert(0, PIPELINE)
