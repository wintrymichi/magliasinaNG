"""Seed WORK with the light results kept in the repository (../dati) when they are missing.

The level build reads some small results (terrain colours, markings of the network, the undergrowth of the Strada
Cantonale ...) from WORK, where the steps that measure them write them; ../dati holds copies. Existing files in WORK
are never overwritten.
"""
import os, shutil
from config import WORK

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")


def main():
    n = 0
    for f in sorted(os.listdir(DATI)):
        dst = os.path.join(WORK, f)
        # v3.0.40: folders of dati (far_imposters) are read from there, not copied
        if os.path.isfile(os.path.join(DATI, f)) and not os.path.exists(dst):
            shutil.copy(os.path.join(DATI, f), dst)
            n += 1
    print(n, "files copied from dati to", WORK)


if __name__ == "__main__":
    main()
