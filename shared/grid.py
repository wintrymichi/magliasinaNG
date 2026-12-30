"""The fixed numbers of the Ticino level: the tile grid, the terrain's height scale, the lists of the plan."""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICINO = os.path.join(ROOT, "beamng", "ticino")
LEVEL = "ticino"


def _load(*p):
    with open(os.path.join(TICINO, "zones", *p), encoding="utf-8") as f:
        return json.load(f)


class Grid:
    """cfg: zones/malcantone.json (the grid), plan: zones/ticino_plan.json, zones: {name: [bx0, by0, n]} core blocks."""

    def __init__(self, cfg=None, plan=None, zones=None):
        cfg, plan = cfg or _load("malcantone.json"), plan or _load("ticino_plan.json")
        self.x0, self.y0, self.sq = float(cfg["origin_x"]), float(cfg["origin_y"]), float(cfg["square"])
        self.B, self.C = int(cfg["block_samples"]), int(cfg["cell_samples"])
        self.tile_m = self.C * self.sq
        self.groups = {k: int(v["radius"]) for k, v in cfg["groups"].items()}
        self.z0, self.maxh = float(plan["z0"]), float(plan["maxHeight"])
        self.step = self.maxh / 65535.0                     # metres of one height step (5.3 cm)
        self.layers, self.types = list(plan["layers"]), list(plan["forestTypes"])
        self.type_index = {t: i for i, t in enumerate(self.types)}
        if zones is None:
            zones = {z: _load("ti", z + ".json")["core_blocks"] for z in plan["zones"]}
        self.zones = zones
        self._owner = {(bx + i, by + j): z for z, (bx, by, n) in zones.items() for i in range(n) for j in range(n)}

    def tile_of(self, x, y):
        return int(math.floor((x - self.x0) / self.tile_m)), int(math.floor((y - self.y0) / self.tile_m))

    def zone_of_tile(self, cx, cy):
        """The zone whose core holds the tile, or None."""
        k = self.B // self.C
        return self._owner.get((cx // k, cy // k))

    def radius(self, group):
        """Tiles a group is shown within (blocks.group_radius: the longest prefix)."""
        best = max((g for g in self.groups if group == g or group.startswith(g + "/")), key=len, default=None)
        return self.groups[best] if best else 6
