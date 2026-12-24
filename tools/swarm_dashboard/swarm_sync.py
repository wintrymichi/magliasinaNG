#!/usr/bin/env python3
"""Gather the swarm events into swarm_status/state.json and push it (run by the dashboard thread).

  python3 swarm_sync.py --sessions sessions.json [--push]

sessions.json: list of sessions as read with get_session/list_events by the dashboard thread:
  [{"name", "session_id", "status", "checklist", "task_summary", "context_used", "context_max",
    "rate_5h", "rate_7d", "rate_5h_resets", "rate_7d_resets", "read_at"}]
"""
import argparse, glob, json, os, subprocess
from datetime import datetime, timezone

EVENTS = "/mnt/project-files/swarm_status/events"
USAGE = "/mnt/project-files/swarm_status/usage*.json"  # usage.json = Ticino, usage_<key>.json = other sessions
MAIN_NAMES = {"": "Ticino", "terreno": "scatti del terreno", "scarpate": "scarpate"}
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(REPO_DIR, "swarm_status", "state.json")


def _sec(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").timestamp()
    except Exception:
        return 0


def _iso(sec):
    return datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if sec else None


def load_usage():
    """All the sessions in one: agent and task ids are unique, only "main" needs the session's key."""
    out = {"agents": {}, "tasks": {}, "rate": None, "first_ts": None, "last_ts": None}
    for f in sorted(glob.glob(USAGE)):
        key = os.path.basename(f)[len("usage"):-len(".json")].lstrip("_")
        u = json.load(open(f))
        for aid, a in u["agents"].items():
            if aid == "main":
                a["id"] = aid = "main:" + key
                a["desc"] = "principale: " + MAIN_NAMES.get(key, key)
            out["agents"][aid] = a
        out["tasks"].update(u["tasks"])
        if u.get("rate") and (not out["rate"] or u["rate"]["ts"] > out["rate"]["ts"]):
            out["rate"] = u["rate"]
        for k, fn in (("first_ts", min), ("last_ts", max)):
            out[k] = fn(x for x in (out[k], u.get(k)) if x) if (out[k] or u.get(k)) else None
    return out


def build(sessions):
    events = []
    for f in sorted(glob.glob(os.path.join(EVENTS, "*.json"))):
        try:
            events.append(json.load(open(f)))
        except Exception:
            pass
    events.sort(key=lambda e: e.get("ts", ""))
    tasks, agents = {}, {}
    for e in events:
        if e["cmd"] == "task":
            t = tasks.setdefault(e["id"], {"id": e["id"], "title": e["id"], "started": e["ts"]})
            for k in ("title", "agent", "tokens", "tool_uses", "duration_ms", "note"):
                if k in e:
                    t[k] = e[k]
            t["state"] = e["state"]
            if e["state"] == "started":
                t.setdefault("started", e["ts"])
            if e["state"] in ("done", "failed"):
                t["ended"] = e["ts"]
            if "agent" in e:
                a = agents.setdefault(e["agent"], {"name": e["agent"]})
                a.update(task=e["id"], task_title=t["title"], state=e["state"], seen=e["ts"])
        elif e["cmd"] == "activity":
            a = agents.setdefault(e["agent"], {"name": e["agent"]})
            a.update(doing=e["text"], seen=e["ts"])
    # transcript totals (swarm_events.py): real API usage of every message, per agent
    usage = load_usage()
    by_parent = {a.get("parent_tool_use_id"): a for a in usage["agents"].values() if a.get("parent_tool_use_id")}
    for a in usage["agents"].values():
        a["total"] = a["input"] + a["cache_write"] + a["cache_read"]  # input side only: output counts are not in the log
        name = a.get("desc") or a["id"]
        g = agents.setdefault(a["id"], {"name": name})
        g.update(name=name, tokens=a["total"], cache_read=a["cache_read"], output=a["output"], fresh=a["input"] + a["cache_write"],
                 tool_uses=a["tool_uses"], messages=a["messages"], model=a.get("model"))
        if a.get("last", "") >= g.get("seen", ""):
            g.update(doing=a.get("doing", ""), seen=a["last"])
    for tid, ut in usage["tasks"].items():
        t = tasks.setdefault(tid, {"id": tid})
        for k in ("title", "state", "started", "ended"):
            if k in ut and (k not in t or k in ("state", "ended")):
                t[k] = ut[k]
        a = by_parent.get(tid)
        if a:
            t.update(tokens=a["input"] + a["cache_write"] + a["cache_read"], tool_uses=a["tool_uses"],
                     agent=a.get("desc") or a["id"])
            g = agents.get(a["id"])
            if g is not None and t.get("state") in ("done", "failed"):
                g["state"] = t["state"]
            elif g is not None:
                g.setdefault("state", "started")
    for t in usage["tasks"].values():
        events.append({"ts": t["started"], "cmd": "task", "state": "started", "title": t.get("title"), "agent": "swarm"})
        if t.get("ended"):
            events.append({"ts": t["ended"], "cmd": "task", "state": t["state"], "title": t.get("title"), "agent": "swarm"})
    events.sort(key=lambda e: e.get("ts", ""))
    # tasks the swarm reported by hand (swarm_report.py) describe the same sub-agents: fold their note into the
    # transcript task (keyword in the title first, then the one still running / ended closest in time)
    rep = [t for t in tasks.values() if t["id"] not in usage["tasks"]]
    pool = [tasks[i] for i in usage["tasks"] if tasks[i].get("state") != "failed"]
    def take(r, cands):
        if not cands:
            return False
        ts = r.get("ended") or r.get("started", "")
        best = min(cands, key=lambda t: (t.get("state") not in ("started", "waiting"), abs(_sec(t.get("ended") or ts) - _sec(ts))))
        for k in ("note", "duration_ms"):
            if k in r:
                best[k] = r[k]
        if r.get("state") in ("done", "failed") and best.get("state") in ("started", "waiting"):
            best["state"] = r["state"]; best["ended"] = r.get("ended")
        pool.remove(best); del tasks[r["id"]]
        return True
    later = []
    for r in rep:
        key = (r.get("title") or r["id"]).lower()
        if not take(r, [t for t in pool if key in t.get("title", "").lower() or t.get("title", "").lower() in key]):
            later.append(r)
    for r in later:
        # no matching title: only a task that ended within 5 minutes; otherwise the report stays in the timeline
        if not take(r, [t for t in pool if t.get("ended") and abs(_sec(t["ended"]) - _sec(r.get("ended") or "")) < 300]) \
                and usage["tasks"]:
            del tasks[r["id"]]
    for tid, a in by_parent.items():
        if tid in tasks and a["id"] in agents:
            agents[a["id"]]["state"] = tasks[tid].get("state", "started")
    if usage["agents"]:  # hand-reported aliases of agents that the transcript already shows
        agents = {k: v for k, v in agents.items() if k in usage["agents"]}
    for aid in agents:
        if aid.startswith("main:"):
            agents[aid]["state"] = next((x["status"] for x in sessions if x.get("key", "") == aid[5:]), "other")
    done = [t for t in tasks.values() if t.get("state") == "done"]
    with_tokens = [t for t in tasks.values() if t.get("state") in ("done", "failed") and "tokens" in t]
    totals = {
        "tasks_total": len(tasks),
        "tasks_done": len(done),
        "tasks_failed": sum(t.get("state") == "failed" for t in tasks.values()),
        "tasks_running": sum(t.get("state") in ("started", "waiting") for t in tasks.values()),
        "tokens_finished_agents": sum(t["tokens"] for t in with_tokens),
        "finished_with_tokens": len(with_tokens),
        "finished_without_tokens": sum(t.get("state") in ("done", "failed") and "tokens" not in t
                                       for t in tasks.values()),
        "tool_uses_finished_agents": sum(t.get("tool_uses", 0) for t in with_tokens),
        "tokens_all": sum(a["total"] for a in usage["agents"].values()),
        "tokens_cache_read": sum(a["cache_read"] for a in usage["agents"].values()),
        "tokens_fresh_input": sum(a["input"] + a["cache_write"] for a in usage["agents"].values()),
        "tokens_output": sum(a["output"] for a in usage["agents"].values()),
        "tool_uses_all": sum(a["tool_uses"] for a in usage["agents"].values()),
        "transcript_span": [usage.get("first_ts"), usage.get("last_ts")],
    }
    rate = usage.get("rate")
    if rate:
        for s in sessions:
            s.update(rate_5h=rate["5h"].get("utilization"), rate_7d=rate["7d"].get("utilization"),
                     rate_5h_resets=_iso(rate["5h"].get("resetsAt")), rate_7d_resets=_iso(rate["7d"].get("resetsAt")),
                     rate_read_at=rate["ts"])
    return {"schema": 1, "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sessions": sessions, "tasks": sorted(tasks.values(), key=lambda t: t.get("started", "")),
            "agents": sorted(sorted(agents.values(), key=lambda a: a.get("seen", ""), reverse=True),
                             key=lambda a: not a.get("name", "").startswith("principale: ")),
            "totals": totals, "events": events[-300:]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sessions")
    p.add_argument("--push", action="store_true")
    a = p.parse_args()
    sessions = json.load(open(a.sessions)) if a.sessions else []
    state = build(sessions)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(state, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(state["totals"]))
    if a.push:
        g = lambda *c: subprocess.run(["git", "-C", REPO_DIR] + list(c), check=False, capture_output=True, text=True)
        g("add", OUT)
        g("commit", "-m", "swarm status " + state["updated"])
        for _ in range(4):
            r = g("push", "-q", "origin", "HEAD:claude/project-thread-ujgm6c")
            if r.returncode == 0:
                print("pushed"); return
            g("pull", "-q", "--rebase", "origin", "claude/project-thread-ujgm6c")
        print("push failed", r.stderr)


if __name__ == "__main__":
    main()
