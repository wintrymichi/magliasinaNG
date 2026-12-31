"""godot/export/rebuild.txt, read by godot_rebuild.yml: "steps: <finish steps, in order>", then zone names, "all" and "base", one a line."""
import json


def read(text, every):
    rows = [r for r in (r.split("#")[0].strip() for r in text.splitlines()) if r]
    steps = " ".join(r[len("steps:"):].strip() for r in rows if r.startswith("steps:"))
    names = [r for r in rows if not r.startswith("steps:")]
    zones = list(every) if "all" in names else [n for n in names if n != "base"]
    bad = [z for z in zones if z not in every] + [s for s in steps.split() if not s.isidentifier()]
    if bad:
        raise SystemExit(f"rebuild.txt: {bad} not known")
    return {"zones": json.dumps(zones), "steps": steps, "base": "yes" if {"base", "all"} & set(names) else "no"}
