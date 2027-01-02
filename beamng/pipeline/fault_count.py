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
import multiprocessing
import os
import sys
import time

import tilepool

COUNTERS = ["marking_sense", "cartelloni", "sign_names", "hand_signs", "house_faults", "calm_lines", "round_greens", "piazze", "stone_kerbs", "street_order", "shop_pictures"]         # module names, in the order of build_level.FINISH


def _child(name, root, pipe):
    tilepool.MAIN_PID = os.getpid()             # this process does the work of the main one: its counter keeps its workers
    try:
        got = {k: int(v) for k, v in importlib.import_module(name).faults(root).items()}
    except Exception as e:                      # a number for the report is not worth a zone
        got = f"{type(e).__name__}: {e}"
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576
    except ImportError:
        peak = 0
    pipe.send((got, peak))
    pipe.close()


def _one(name, root):
    """The numbers of one counter (or what went wrong, as text) and its peak of memory in GB. In a process of its own: all counters in the process of
    the swap left 5.5 GB behind in Lugano, and the workers of the houses' counter then ran out of memory (2026-12-31)."""
    here, there = multiprocessing.Pipe(duplex=False)
    if "fork" not in multiprocessing.get_all_start_methods():          # Windows: in this process
        _child(name, root, there)
        return here.recv()
    p = multiprocessing.get_context("fork").Process(target=_child, args=(name, root, there))
    p.start()
    there.close()
    try:
        got = here.recv()
    except EOFError:
        got = ("its process died, most likely out of memory", 0)
    p.join()
    return got


def count(root, modules=None):
    out = {}
    for name in COUNTERS if modules is None else modules:
        t = time.time()
        sys.stdout.flush()
        got, peak = _one(name, root)
        if isinstance(got, str):
            print(f"::warning::fault_count: {name}: {got}", flush=True)
            continue
        if set(got) & set(out):
            raise ValueError(f"fault_count: {name} counts {sorted(set(got) & set(out))} a second time")
        out.update(got)
        print(f"fault_count: {name} {time.time() - t:.0f} s, {peak:.1f} GB", flush=True)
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
