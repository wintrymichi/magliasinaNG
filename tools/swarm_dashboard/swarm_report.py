#!/usr/bin/env python3
"""Tell the swarm dashboard what you are doing (tools/swarm_dashboard).

Each call writes one small JSON event to the project's shared folder
/mnt/project-files/swarm_status/events/ (no git, no locks, safe from parallel agents).
The dashboard thread gathers them (swarm_sync.py) into swarm_status/state.json on GitHub,
which the self-hosted page on michi's PC reads.

Only real numbers: --tokens/--tool-uses/--duration-ms come from the <usage> block that the
Agent tool returns when a subagent finishes. Leave them out when you do not have them.

  python3 swarm_report.py task --id perf --title "Ticino streaming perf fixes" --state started --agent perf
  python3 swarm_report.py activity --agent perf --text "misura gli slow frame nei log r4"
  python3 swarm_report.py task --id perf --state done --tokens 812345 --tool-uses 140 --duration-ms 3600000 --note "..."
  python3 swarm_report.py note --text "misura r0 partita sul PC"
"""
import argparse, json, os, random, string
from datetime import datetime, timezone

DIR = os.environ.get("SWARM_EVENTS_DIR", "/mnt/project-files/swarm_status/events")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("task", help="a task started / finished")
    t.add_argument("--id", required=True)
    t.add_argument("--title")
    t.add_argument("--state", required=True, choices=["started", "waiting", "done", "failed"])
    t.add_argument("--agent")
    t.add_argument("--tokens", type=int)
    t.add_argument("--tool-uses", dest="tool_uses", type=int)
    t.add_argument("--duration-ms", dest="duration_ms", type=int)
    t.add_argument("--note")
    a = sub.add_parser("activity", help="what an agent is doing right now")
    a.add_argument("--agent", required=True)
    a.add_argument("--text", required=True)
    n = sub.add_parser("note", help="a line for the timeline")
    n.add_argument("--text", required=True)
    n.add_argument("--agent")
    args = vars(p.parse_args())
    ts = datetime.now(timezone.utc)
    ev = {k: v for k, v in args.items() if v is not None}
    ev["ts"] = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(DIR, exist_ok=True)
    name = ts.strftime("%Y%m%dT%H%M%S%f") + "_" + "".join(random.choices(string.ascii_lowercase, k=6))
    tmp = os.path.join(DIR, "." + name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(ev, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(DIR, name + ".json"))
    print("ok", name)


if __name__ == "__main__":
    main()
