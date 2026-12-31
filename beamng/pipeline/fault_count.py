"""Counts the faults that are repaired by rule in every zone, so that a round of zones shows them before and after.

A step that repairs a fault has a function that only reads the finished level and counts what is still wrong:

    def faults(root):               # root holds levels/
        return {"blind_fronts": 12, "wall_slits": 340}

and its module stands in COUNTERS. swap_buildings.py calls count() before its first step and after its last one, level_check.py at the end of
every build. The names of all modules together are unique. A counter that fails is a warning and gives no number: it never stops a build.

    python fault_count.py LEVELROOT [REPORT.json]
"""
import importlib
import json
import sys
import time

COUNTERS = ["marking_sense", "cartelloni", "sign_names", "hand_signs", "house_faults", "calm_lines", "piazze", "stone_kerbs"]         # module names, in the order of build_level.FINISH


def count(root, modules=None):
    out = {}
    for name in COUNTERS if modules is None else modules:
        t = time.time()
        try:
            got = importlib.import_module(name).faults(root)
        except Exception as e:                  # a number for the report is not worth a zone
            print(f"::warning::fault_count: {name}: {type(e).__name__}: {e}", flush=True)
            continue
        if set(got) & set(out):
            raise ValueError(f"fault_count: {name} counts {sorted(set(got) & set(out))} a second time")
        out.update({k: int(v) for k, v in got.items()})
        print(f"fault_count: {name} {time.time() - t:.0f} s", flush=True)
    return out


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    n = count(a[0])
    print("faults:", json.dumps(n))
    if len(a) > 1:
        with open(a[1], "w", encoding="utf-8") as f:
            json.dump(n, f, indent=1)


if __name__ == "__main__":
    main()
