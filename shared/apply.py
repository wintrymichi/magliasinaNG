"""Works out what the shared edits change in a finished level, and does it.

Several edits of one thing (or one terrain sample) make a chain of states: what it was, after the first edit, after the second...
The map must be in one of them; then it gets the last. So a level that has the edits already does not change, one that has only
the first gets the second, and a level the pipeline changed there meanwhile is a conflict. An edit in conflict is left out
whole, with every edit that builds on it; nothing is chosen for the owner.
"""
import os
from collections import defaultdict

import numpy as np

from . import edits as ed
from . import glb, turn
from .edits import MODEL, changes, digest, distance
from .level import FIND_M

LAMP_LIGHT = {"prop_italy_light_single": ("props/street_lights/SpotLight", (1.2, 0.0, 8.4))}     # the light in the lamp's axes
LIGHT_M = 0.5


class Plan:
    """status {edit id: pending / applied / absorbed / conflict / note / deferred}, conflicts [dict], actions, terrain."""

    def __init__(self):
        self.status, self.conflicts, self.actions, self.ground, self.tiles = {}, [], [], [], defaultdict(set)

    def of(self, what):
        return sorted(i for i, s in self.status.items() if s == what)


# ------------------------------------------------------------------ the light of a street lamp
def _light_place(st, offset):
    return [a + b for a, b in zip(st["p"], turn.rotate(turn.norm(st.get("q", [0, 0, 0, 1])),
                                                       [v * float(st.get("s", 1)) for v in offset]))]


def link_lights(level, e):
    """The edit with the change of the light that belongs to its lamp, when it names none and the level is still as before.
    A lamp is a forest item and, apart, a SpotLight. Returns the edit itself when there is nothing to add."""
    if e["type"] != "object" or "linked" in e:
        return e
    b, a = e.get("before"), e.get("after")
    spec = LAMP_LIGHT.get((b or a)["asset"])
    if spec is None:
        return e
    name, off = spec
    light = None
    if b is not None:
        light = _light_at(level, _light_place(b, off))
        if light is None:
            return e                                        # none there (47 lamps of ti_0_0), or the level has moved it already
        before = level.state(light)
        after = dict(before, p=_r(_light_place(a, off))) if a and a["asset"] in LAMP_LIGHT else None
        return dict(e, linked=[{"target": light.id, "before": before, "after": after}])
    model = _any_light(level, name, tuple(e["tile"]))
    if model is None:
        return e
    st = level.state(model)
    return dict(e, linked=[{"target": e["target"][:-1] + ("0" if e["target"][-1] != "0" else "1"), "before": None,
                            "after": dict(st, p=_r(_light_place(a, off)))}])


def _light_at(level, p):
    got = level.near({"asset": "SpotLight", "p": p}, LIGHT_M)
    return got[0][1] if got else None


def _any_light(level, name, tile, reach=3):
    """The street light nearest by, to copy its colour and strength."""
    for d in range(reach + 1):
        for i in range(-d, d + 1):
            for j in range(-d, d + 1):
                if max(abs(i), abs(j)) == d:
                    for th in level.things((tile[0] + i, tile[1] + j)):
                        if th.kind == "object" and th.ref.get("g") == name.rsplit("/", 1)[0] and th.ref["class"] == "SpotLight":
                            return th
    return None


def _r(p):
    return [round(v, 4) for v in p]


# ------------------------------------------------------------------ the plan
def plan(level, all_edits):
    """What the edits of the level's zones do to it. Nothing is changed."""
    out = Plan()
    live = []
    for e in all_edits:
        if e["type"] == "note":
            out.status[e["id"]] = "note"
        elif e["type"] == "data":
            out.status[e["id"]] = "deferred"
        elif e["zone"] in level.zones:
            live.append(e)
    recorded = {i: d for r in level.records.values() for i, d in r["edits"].items()}
    while True:
        bad, pos, actions = {}, {}, []
        _objects(level, live, bad, pos, actions)
        ground = _terrain(level, live, bad, pos)
        if not bad:
            break
        for e in live:
            if e["id"] in bad:
                out.status[e["id"]] = "conflict"
                out.conflicts.append(dict(bad[e["id"]], edit=e["id"], zone=e["zone"], tile=e["tile"]))
        live = [e for e in live if e["id"] not in bad]
    for e in live:
        done = pos.get(e["id"], True)
        out.status[e["id"]] = "pending" if not done else "applied" if e["id"] in recorded else "absorbed"
    out.actions, out.ground = actions, ground
    for e in live:
        if out.status[e["id"]] == "pending":
            out.tiles[e["zone"]] |= set(_tiles(level.grid, e))
    return out


def _tiles(grid, e):
    if e["type"] == "terrain":
        for a in ed.samples(e, grid).values():
            # a sample on a tile's west or south edge closes the tile beside it too
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for t in set(zip(((a[0] - dx) // grid.C).tolist(), ((a[1] - dy) // grid.C).tolist())):
                    yield t
        return
    for c in changes(e):
        for st in (c["before"], c["after"]):
            if st:
                yield grid.tile_of(*st["p"][:2])


def _objects(level, live, bad, pos, actions):
    chains = defaultdict(list)
    for e in live:
        if e["type"] == "object":
            for c in changes(e):
                chains[c["target"]].append((e, c["before"], c["after"]))
    taken = set(chains)
    for target, chain in chains.items():
        states = [chain[0][1]]
        for (e0, _, a0), (e1, b1, a1) in zip([(None, None, chain[0][1])] + chain, chain):
            if e0 is not None and distance(a0, b1) is None:
                for x in (e0, e1):
                    bad.setdefault(x["id"], {"target": target, "reason": "two edits change it from different states",
                                             "map": a0, "before": b1, "after": a1})
            states.append(a1)
        if any(e["id"] in bad for e, _, _ in chain):
            continue
        th, found, moved, at = level.by_id(target), None, False, None
        if th is not None:
            at = th.id
            found = level.state(th)
            j = _which(found, states)
        else:
            j = None
            for k in range(len(states) - 1, -1, -1):
                if states[k] is not None:
                    near = [n for _, n in level.near(states[k]) if n.id not in taken and distance(level.state(n), states[k]) is not None]
                    if near:
                        th, j = near[0], k
                        break
            if th is None:
                gone = [k for k, s in enumerate(states) if s is None]
                j = gone[-1] if gone else None
                if j is None:
                    hint = min(((d, n.id, n) for s in states if s for d, n in level.near(s, 5.0) if n.id not in taken), default=None)
                    found, at = (level.state(hint[2]), hint[2].id) if hint else (None, None)
                    moved = hint is not None and hint[0] <= FIND_M
        if j is None:
            why = "the map changed it meanwhile" if th is not None or moved else \
                "it is no longer in its place" + (" (the nearest like it is shown)" if found else "")
            for e, b, a in chain:
                bad.setdefault(e["id"], {"target": target, "reason": why, "map": found, "map_id": at if found else None,
                                         "before": b, "after": a})
            continue
        last = states[-1]
        if last is not None and j < len(states) - 1 and (states[j] is None or distance(states[j], last) is None):
            twin = [n for _, n in level.near(last) if n is not th and n.id not in taken]
            if twin:
                e, b, a = chain[-1]
                bad.setdefault(e["id"], {"target": target, "reason": "the map has the same thing in the new place already",
                                         "map": level.state(twin[0]), "before": b, "after": a})
                continue
        for k, (e, _, _) in enumerate(chain):
            pos[e["id"]] = pos.get(e["id"], True) and k < j
        if j < len(states) - 1:
            actions.append((target, th, last))


def _which(st, states):
    """The state of the chain the map is in: the nearest one, the later of two equal ones; None if none fits."""
    best = None
    for k, s in enumerate(states):
        d = distance(st, s) if s is not None else None
        if d is not None and (best is None or d <= best[0]):
            best = d, k
    return best[1] if best else None


def _terrain(level, live, bad, pos):
    """[(channel, gx, gy, values)] to write. A height may be one step off: the pipeline rounds again at every build."""
    out = []
    todo = [(e, ed.samples(e, level.grid)) for e in live if e["type"] == "terrain"]
    for ch, (name, tol) in enumerate((("height", 1), ("layer", 0))):
        parts = [(i, s[name]) for i, (_, s) in enumerate(todo) if name in s]
        if not parts:
            continue
        a = np.concatenate([s for _, s in parts], 1)
        who = np.concatenate([np.full(s.shape[1], i) for i, s in parts])
        o = np.lexsort((who, a[0], a[1]))                   # the samples of a chain together, in the order of the edits
        gx, gy, b, v, who = *a[:, o], who[o]
        first = np.r_[True, (np.diff(gx) != 0) | (np.diff(gy) != 0)]
        chain = np.cumsum(first) - 1
        start = np.flatnonzero(first)
        end = np.r_[start[1:], len(gx)] - 1
        now = level.samples(ch, gx, gy)
        cut = np.flatnonzero(~first[1:] & (np.abs(b[1:] - v[:-1]) > tol)) + 1
        for i in np.unique(np.r_[who[cut], who[cut - 1]]) if len(cut) else []:
            _ground_conflict(bad, todo[i][0], name, "two edits change the same ground from different states", gx, gy, b, v, now,
                             np.isin(np.arange(len(gx)), np.r_[cut, cut - 1]) & (who == i))
        # the last state of each chain the map is in: exact before one step off; -1 the first `before`, k after edit k
        rank = np.arange(len(gx)) - start[chain]
        score = np.full(len(start), -1.0)
        at = np.full(len(start), -2)
        for val, k in ((b, rank - 1), (v, rank)):
            use = np.ones(len(gx), bool) if val is v else first
            d = np.abs(now - val)
            s = np.where(use & (now >= 0) & (d <= tol), (tol - d) * 1e6 + k + 2, -1.0)
            m = np.maximum.reduceat(s, start)
            better = m > score
            hit = better[chain] & (s == m[chain]) & (s >= 0)
            at[chain[hit]] = k[hit]
            score = np.maximum(score, m)
        lost = at[chain] == -2
        for i in np.unique(who[lost]):
            _ground_conflict(bad, todo[i][0], name, "the map changed this ground meanwhile", gx, gy, b, v, now, lost & (who == i))
        for i in np.unique(who):
            k = todo[i][0]["id"]
            sel = who == i
            pos[k] = pos.get(k, True) and bool((rank[sel] <= at[chain[sel]]).all())
        write = at + start < end
        out.append((ch, gx[end][write], gy[end][write], v[end][write]))
    return out


def _ground_conflict(bad, e, name, why, gx, gy, b, v, now, sel):
    i = np.flatnonzero(sel)
    k = i[np.argmax(np.abs(now[i] - b[i]))]
    bad.setdefault(e["id"], {"target": f"terrain.{name}", "reason": why, "samples": len(i), "sample": [int(gx[k]), int(gy[k])],
                             "map": int(now[k]), "before": int(b[k]), "after": int(v[k])})


# ------------------------------------------------------------------ doing it
def execute(level, pl, all_edits, shared_dir, map_version):
    """Does the plan to the level in memory (level.write_overlay / write_in_place puts it on disk)."""
    models = {}
    for e in all_edits:
        for c in changes(e) if e["type"] == "object" else ():
            if c["after"] and c["after"]["asset"].startswith(MODEL):
                models[c["target"], c["after"]["sha256"]] = c["after"]
    for target, th, st in pl.actions:
        if st is not None and st["asset"].startswith(MODEL):
            full = models[target, st["sha256"]]
            data = glb.to_cdae(os.path.join(shared_dir, "models", st["asset"][len(MODEL):]), full.get("materials"))
            level.files[level.model_path(st)[len("/levels/ticino/"):]] = data
            st = dict(st, fields={"collisionType": "Visible Mesh Final", "annotation": "BUILDINGS", **(st.get("fields") or {})})
        if th is None:
            level.add(target, st)
        else:
            if st is not None and th.id != target:
                th.id = target
            level.set(th, st)
    for ch, gx, gy, v in pl.ground:
        if len(gx):
            level.set_samples(ch, gx, gy, v)
    done = {}
    for e in all_edits:
        if pl.status.get(e["id"]) in ("pending", "applied"):
            done.setdefault(e["zone"], {})[e["id"]] = digest(e)
    for z, d in done.items():
        if any(pl.status[i] == "pending" for i in d):
            level.record_edits(z, d, map_version)


def stale(level, all_edits, archived=()):
    """The edits a level holds that shared/edits does not have any more, or has in another form: such a level cannot be
    brought up to date by adding to it, the published one must be the start."""
    now = {e["id"]: digest(e) for e in all_edits}
    return sorted(i for r in level.records.values() for i, d in r["edits"].items() if now.get(i) != d and i not in archived)


def problems(level, pl):
    """What to know about the planned changes that is no error: things left in the air by moved ground, lamps by themselves."""
    out = []
    raised = {}
    for ch, gx, gy, _ in pl.ground:
        if ch == 0 and len(gx):
            g = level.grid
            for t in set(zip((gx // g.C).tolist(), (gy // g.C).tolist())):
                raised[t] = (set(zip(gx.tolist(), gy.tolist())))
    n = 0
    for t, s in raised.items():
        for th in level.things(t):
            p = th.ref[1:4] if th.kind == "tree" else th.ref["p"]
            k = (round((p[0] - level.grid.x0) / level.grid.sq), round((p[1] - level.grid.y0) / level.grid.sq))
            n += th.id.startswith("i:") and k in s
    if n:
        out.append(f"{n} trees or objects stand on ground that changes and keep their height: move them too if they should follow")
    return out
