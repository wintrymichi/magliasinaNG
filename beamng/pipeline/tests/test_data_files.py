"""Every file of beamng/dati that the code names is in git: a full build of main stopped after an hour for one that was not."""
import os
import re

PIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OPTIONAL = {"case_auto_colori.json"}            # the code works without it


def test_the_data_files_the_code_names_exist():
    have = {f for _, _, fs in os.walk(os.path.join(PIPE, "..", "dati")) for f in fs}
    missing = []
    for f in sorted(os.listdir(PIPE)):
        if f.endswith(".py"):
            with open(os.path.join(PIPE, f), encoding="utf-8") as h:
                named = re.findall(r'(?:"dati"|\bDATI),\s*"([\w-]+\.\w+)"', h.read())
            missing += [(f, n) for n in named if n not in have and n not in OPTIONAL]
    assert not missing
