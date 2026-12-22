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
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(REPO_DIR, "swarm_status", "state.json")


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
    }
    return {"schema": 1, "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sessions": sessions, "tasks": sorted(tasks.values(), key=lambda t: t.get("started", "")),
            "agents": sorted(agents.values(), key=lambda a: a.get("seen", ""), reverse=True),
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
