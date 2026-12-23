"""Checks Lang/*.txt against Core/Text.cs: every key translated, no unknown key, the same {n} places as the English text.
Run: python3 beamng/launcher/Lang/check.py   (exit 1 with the list when something is wrong)"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANGS = ("de", "fr", "es", "pt", "pl", "ru", "uk")
STRING = r'"((?:[^"\\]|\\.)*)"'


def english():
    source = (HERE.parent / "Core" / "Text.cs").read_text(encoding="utf-8-sig")
    pattern = r'\["([\w.]+)"\] = new\[\] \{\s*' + STRING + r",\s*" + STRING + r"\s*\}"
    found = {m[1]: json.loads('"' + m[3] + '"') for m in re.finditer(pattern, source)}
    if len(found) != len(re.findall(r"\] = new\[\]", source)):
        sys.exit("Text.cs has a text this script cannot read")
    return found


def unescape(text):
    return text.replace("\\\\", "\0").replace("\\n", "\n").replace("\0", "\\")


def check(lang, en):
    problems, seen = [], {}
    for line in (HERE / (lang + ".txt")).read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        key, sep, text = line.partition("=")
        if not sep or key not in en:
            problems.append(f"unknown key: {line[:60]}")
        elif key in seen:
            problems.append(f"twice: {key}")
        seen[key] = unescape(text)
    for key, text in en.items():
        if key not in seen:
            # what reads the same in every language falls back to the English text
            if re.search(r"[^\W\d]{3,}", text) and text not in SAME:
                problems.append(f"missing: {key}")
        elif sorted(re.findall(r"\{\d\}", text)) != sorted(re.findall(r"\{\d\}", seen[key])):
            problems.append(f"other {{n}} places: {key}")
        elif text[:1].isspace() != seen[key][:1].isspace() or text.count("\n") != seen[key].count("\n"):
            problems.append(f"spaces or line breaks: {key}")
    return [f"{lang}: {p}" for p in problems]


SAME = {"Nightly", "BeamNG.drive", "BeamMP", "Online", "Online · {0} ms", "Offline", "Launcher {0}", "{0} min", "{0} h {1} min", "Ultra"}

if __name__ == "__main__":
    texts = english()
    wrong = [p for lang in LANGS for p in (check(lang, texts) if (HERE / (lang + ".txt")).exists() else [f"{lang}: no file"])]
    print("\n".join(wrong) or f"{len(texts)} texts, {len(LANGS)} languages: OK")
    sys.exit(1 if wrong else 0)
