#!/usr/bin/env python3
"""The lines of the people and of the radio as texts to generate, many lines of one voice in one text.

    python3 godot/voices/batches.py OUT [name ...]      # writes OUT/batches.json and OUT/<name>_<n>.txt; without names: who has a voice in cast.json

Lines without a [direction] come first: a direction holds until the next one, it would colour the plain lines behind it.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
GAME = HERE.parent / "game"
MOST = 2600                              # characters of one text, about two minutes of speech


def lines():
    people = json.loads((GAME / "people/lines.json").read_text())
    out = [[x["id"], people["names"][x["who"]], x["text"]] for x in people["lines"] + [x for scene in people["scenes"] for x in scene["lines"]]]
    for key, piece in json.loads((GAME / "audio/radio/programme.json").read_text())["pieces"].items():
        out += [[f"radio_{key}_{i}", who, text] for i, (who, text) in enumerate(piece["lines"], 1)]
    return out


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    cast = json.loads((HERE / "cast.json").read_text())
    names = sys.argv[2:] or [n for n, v in cast.items() if v and n != "_"]
    batches = {}
    for name in names:
        rows, size = [[]], 0
        for line in sorted((x for x in lines() if x[1] == name), key=lambda x: x[2].startswith("[")):
            if rows[-1] and size + len(line[2]) > MOST:
                rows.append([])
                size = 0
            rows[-1].append(line)
            size += len(line[2]) + 9
        for i, row in enumerate(rows):
            batches[f"{name}_{i}".replace(" ", "_")] = row
    (out / "batches.json").write_text(json.dumps(batches, ensure_ascii=False, indent=1))
    for key, row in batches.items():
        text = "\n\n[pause]\n\n".join(x[2] for x in row)
        (out / f"{key}.txt").write_text(text)
        print(f"{key:24}{len(row):4} lines {len(text):6} credits")


if __name__ == "__main__":
    main()
