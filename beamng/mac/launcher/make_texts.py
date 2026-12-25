"""The launcher's texts for the Mac app: Italian and English out of the Windows launcher's Core/Text.cs, the other languages from
its Lang/*.txt, the Mac's own from Texts/. Also writes keys.txt: every key the Swift code uses (the app checks them with --texts).
Run: python3 make_texts.py OUT_FOLDER"""
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIN = HERE.parents[1] / "launcher"
STRING = r'"((?:[^"\\]|\\.)*)"'

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
source = (WIN / "Core" / "Text.cs").read_text(encoding="utf-8-sig")
found = re.findall(r'\["([\w.]+)"\] = new\[\] \{\s*' + STRING + r",\s*" + STRING + r"\s*\}", source)
if len(found) != len(re.findall(r"\] = new\[\]", source)):
    sys.exit("Text.cs has a text this script cannot read")
for i, lang in enumerate(("it", "en"), 1):
    lines = (f[0] + "=" + json.loads('"' + f[i] + '"').replace("\\", "\\\\").replace("\n", "\\n") for f in found)
    (out / (lang + ".txt")).write_text("\n".join(lines) + "\n", encoding="utf-8")
for f in [*(WIN / "Lang").glob("*.txt"), *(HERE / "Texts").glob("*.txt")]:
    shutil.copy(f, out / f.name)

code = "\n".join(f.read_text(encoding="utf-8") for f in (HERE / "Sources" / "MagliasinaNG").glob("*.swift"))
known = {f[0] for f in found} | {line.split("=")[0] for line in (HERE / "Texts" / "mac.en.txt").read_text(encoding="utf-8").splitlines()}
used = set(re.findall(r'T\["([a-z][\w.]*\w)"\]', code)) | set(re.findall(r'T\.f\("([\w.]+)"', code)) | {"online.players", "online.players.one"}
used |= {"board.fwd", "board.rev", "spawn.mid", "spawn.pura", "race.001", "race.002", "race.003", "race.004", "race.005"}
missing = sorted(used - known)
if missing:
    sys.exit("no text for: " + ", ".join(missing))
(out / "keys.txt").write_text("\n".join(sorted(used)) + "\n", encoding="utf-8")
print(f"{len(found)} texts of the Windows launcher, {len(used)} used by the Mac app")
