"""Lint of the pipeline limited to real errors (ruff F821 undefined name, F811 redefined name, F401 unused
import), not style. The pipeline had findings before this check existed: they are the baseline in
ruff_baseline.json (file, code, message -> count; line numbers left out, they move with every edit), and only a
finding that is not in it fails. Fix one and run with --update to shrink the baseline.

    python beamng/pipeline/tests/ruff_check.py [--update]      (from the repository root or anywhere)
"""
import collections
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIPELINE = os.path.dirname(HERE)
BASELINE = os.path.join(HERE, "ruff_baseline.json")
SELECT = "F821,F811,F401"


def findings():
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "--select", SELECT, "--output-format", "json",
                        "--no-cache", "."], cwd=PIPELINE, capture_output=True, text=True)
    if r.returncode not in (0, 1) or not r.stdout.strip():      # no ruff in this Python: exit 1 and nothing on stdout
        sys.exit(f"ruff failed:\n{r.stderr}")
    out = json.loads(r.stdout or "[]")
    rel = lambda f: os.path.relpath(f, PIPELINE).replace(os.sep, "/")
    return [(rel(f["filename"]), f["code"], f["message"], f["location"]["row"]) for f in out]


def main():
    found = findings()
    count = collections.Counter("|".join(f[:3]) for f in found)
    if "--update" in sys.argv:
        with open(BASELINE, "w", encoding="utf-8") as fh:
            json.dump(dict(sorted(count.items())), fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        print(f"baseline: {sum(count.values())} findings in {len(count)} groups")
        return 0
    base = json.load(open(BASELINE, encoding="utf-8"))
    new = {k: n - base.get(k, 0) for k, n in count.items() if n > base.get(k, 0)}
    gone = {k: n - count.get(k, 0) for k, n in base.items() if n > count.get(k, 0)}
    for k, n in sorted(gone.items()):
        print(f"fixed (run --update to drop it from the baseline): {k} x{n}")
    if new:
        print("new ruff findings:")
        for f in found:
            if new.get("|".join(f[:3]), 0) > 0:
                print(f"  {f[0]}:{f[3]}: {f[1]} {f[2]}")
        return 1
    print(f"ruff {SELECT}: no new findings ({sum(count.values())} in the baseline)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
