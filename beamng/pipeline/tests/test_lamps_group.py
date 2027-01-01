"""lamps: a level without the group props/street_lights gets it (the stages no longer make it), with its name in the group above."""
import json
import os

import bng
import lamps

LV = "levels/z"


def rows(root, rel):
    with open(os.path.join(root, LV, "main/MissionGroup", rel), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def test_the_group_is_made_once(tmp_path):
    root = str(tmp_path)
    d = os.path.join(root, LV, "main/MissionGroup/props")
    os.makedirs(d)
    with open(os.path.join(d, "items.level.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"name": "osm", "class": "SimGroup", "__parent": "props"}) + "\n")
    for n in (1, 2):
        data = "".join(json.dumps({"class": "TSStatic", "n": k}) + "\n" for k in range(n)).encode()
        lamps.write_lights(bng.LevelFiles(root), LV, data)
        assert len(rows(root, "props/street_lights/items.level.json")) == n
        assert [o["name"] for o in rows(root, "props/items.level.json")] == ["osm", "street_lights"]
