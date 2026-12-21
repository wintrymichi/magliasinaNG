"""pytest setup for the pipeline tests (see docs/tests.md).

The tests use small synthetic inputs only: no downloads, no WORK data, no level. config.py reads its paths from the
MAGLIASO_* variables and creates DATA and WORK at import, so they point into a temporary folder here, before any
test module imports a pipeline module; without them config.py would fall back to michi's Windows paths."""
import os
import sys
import tempfile

PIPELINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP = tempfile.mkdtemp(prefix="mng_tests_")
for key, sub in (("MAGLIASO_ROOT", "root"), ("MAGLIASO_DATASET", "dataset"), ("MAGLIASO_BEAMNG_USER", "user")):
    os.environ[key] = os.path.join(_TMP, sub)
os.environ["MAGLIASO_BEAMNG_GAME"] = os.path.join(_TMP, "nonexistent")
os.environ.setdefault("MAGLIASO_NO_PHOTO_TEXTURES", "1")
if PIPELINE not in sys.path:
    sys.path.insert(0, PIPELINE)
