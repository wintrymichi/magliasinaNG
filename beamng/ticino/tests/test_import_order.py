"""package.py is in beamng/ticino and in beamng/pipeline: whatever the base imports first, the Ticino one must win."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_region_base_packs_with_the_ticino_package():
    code = ("import region_base, textures_dds, warmshape, package, os; "
            "print(os.path.basename(os.path.dirname(os.path.abspath(package.__file__))))")
    r = subprocess.run([sys.executable, "-c", code], cwd=os.path.dirname(HERE), capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.split()[-1] == "ticino", r.stdout + r.stderr[-800:]
