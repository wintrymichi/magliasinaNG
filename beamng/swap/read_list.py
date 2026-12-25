"""beamng/swap/list.txt as the matrix of swap_buildings.yml: [{"name", "steps": "a b", "redo": "c d"}]. A wrong line stops it."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORDS = re.compile(r"[a-z][a-z0-9_]*(,[a-z][a-z0-9_]*)*")


def read(text):
    out = []
    for line in text.splitlines():
        w = line.split("#")[0].split()
        if not w:
            continue
        kw = dict(x.split("=", 1) for x in w[1:] if "=" in x)
        if not re.fullmatch(r"malcantone|ti_m?\d+_m?\d+", w[0]) or len(kw) != len(w) - 1 or set(kw) - {"steps", "redo"} \
                or "steps" not in kw or not all(WORDS.fullmatch(v) for v in kw.values()):
            raise ValueError(f"list.txt: not '<zone or malcantone> steps=a,b [redo=c]': {line}")
        out.append({"name": w[0], "steps": kw["steps"].replace(",", " "), "redo": kw.get("redo", "").replace(",", " ")})
    if not out or len({o["name"] for o in out}) < len(out):
        raise ValueError("list.txt: no level, or a level on two lines")
    return out


if __name__ == "__main__":
    try:
        print(json.dumps(read(open(os.path.join(HERE, "list.txt"), encoding="utf-8").read())))
    except ValueError as e:
        sys.exit(str(e))
