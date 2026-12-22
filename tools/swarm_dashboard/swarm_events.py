#!/usr/bin/env python3
"""Fold transcript events of a session (pages of list_events saved as files) into a running total.

  python3 swarm_events.py PAGE.json [PAGE.json ...]

Store: /mnt/project-files/swarm_status/usage.json. Every assistant message carries its real API usage
(input, cache write, cache read, output); a message split into several events is counted once (by id).
Events with an agent_id belong to that sub-agent, the others to the main session. An Agent tool_use in
the main session starts a task; its tool_result ends it.
"""
import json, os, sys

STORE = os.environ.get("SWARM_USAGE", "/mnt/project-files/swarm_status/usage.json")


def page(path):
    t = open(path).read()
    try:
        j = json.loads(t)
        if isinstance(j, list):
            t = j[0]["text"]
            raise ValueError
    except ValueError:
        j = json.JSONDecoder().raw_decode(t[t.index('{"ccr"'):])[0]
    return j.get("ccr", j)


def short(inp):
    for k in ("description", "command", "file_path", "pattern", "query", "prompt", "text", "url"):
        if isinstance(inp, dict) and isinstance(inp.get(k), str):
            s = inp[k].strip().splitlines()[0] if inp[k].strip() else ""
            return s[:160]
    return ""


def main():
    st = json.load(open(STORE)) if os.path.exists(STORE) else {
        "msgs": {}, "uuids": [], "agents": {}, "tasks": {}, "rate": None, "first_ts": None, "last_ts": None}
    msgs, uuids = st["msgs"], set(st["uuids"])
    for f in sys.argv[1:]:
        for ev in page(f)["data"]:
            kind = next((k for k in ev if k != "created_at"), None)
            body = ev.get(kind) or {}
            uid = body.get("uuid") or f"{kind}:{ev.get('created_at')}"
            if uid in uuids:
                continue
            uuids.add(uid)
            ts = ev.get("created_at", "")[:19] + "Z"
            st["first_ts"] = min(filter(None, [st["first_ts"], ts]))
            st["last_ts"] = max(filter(None, [st["last_ts"], ts]))
            c = body.get("internal_anthropic_catchall") or body
            if kind == "rate_limit_event":
                w = (c.get("rate_limit_info") or {}).get("unifiedWindows") or {}
                if w and (st["rate"] is None or ts >= st["rate"]["ts"]):
                    st["rate"] = {"ts": ts, "5h": w.get("five_hour", {}), "7d": w.get("seven_day", {})}
                continue
            msg = c.get("message") if isinstance(c.get("message"), dict) else {}
            aid = c.get("agent_id") or "main"
            a = st["agents"].setdefault(aid, {"id": aid, "input": 0, "cache_write": 0, "cache_read": 0,
                                              "output": 0, "messages": 0, "tool_uses": 0, "first": ts})
            if aid != "main":
                a["desc"] = c.get("task_description") or a.get("desc")
                a["type"] = c.get("subagent_type") or a.get("type")
                a["parent_tool_use_id"] = c.get("parent_tool_use_id") or a.get("parent_tool_use_id")
            a["last"] = max(a.get("last", ts), ts)
            a["first"] = min(a.get("first", ts), ts)
            content = msg.get("content") if isinstance(msg.get("content"), list) else []
            if kind == "assistant":
                mid = msg.get("id")
                u = msg.get("usage") or {}
                if mid and u:
                    # one message comes as several events; the usage grows, keep the largest of each field
                    new = [u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                      "cache_read_input_tokens", "output_tokens")]
                    old = msgs.get(mid, [aid, 0, 0, 0, 0])
                    msgs[mid] = [aid] + [max(x, y) for x, y in zip(old[1:], new)]
                    a["model"] = msg.get("model") or a.get("model")
                for b in content:
                    if b.get("type") == "tool_use":
                        a["tool_uses"] += 1
                        if ts >= a.get("doing_ts", ""):  # pages may come newest first
                            a["doing"] = (b.get("name", "") + ": " + short(b.get("input"))).strip()
                            a["doing_ts"] = ts
                        if aid == "main" and b.get("name") in ("Agent", "Task"):
                            inp = b.get("input") or {}
                            st["tasks"][b["id"]] = {"id": b["id"], "title": inp.get("description") or "sub-agente",
                                                    "type": inp.get("subagent_type"), "state": "started", "started": ts}
            elif kind == "user" and aid == "main":
                for b in content:
                    if b.get("type") == "tool_result" and b.get("tool_use_id") in st["tasks"]:
                        t = st["tasks"][b["tool_use_id"]]
                        t["state"] = "failed" if b.get("is_error") else "done"
                        t["ended"] = ts
    for a in st["agents"].values():
        a.update(input=0, cache_write=0, cache_read=0, output=0, messages=0)
    for aid, i, cw, cr, o in msgs.values():
        a = st["agents"][aid]
        a["input"] += i; a["cache_write"] += cw; a["cache_read"] += cr; a["output"] += o; a["messages"] += 1
    st["msgs"], st["uuids"] = msgs, sorted(uuids)
    tmp = STORE + ".tmp"
    json.dump(st, open(tmp, "w"))
    os.replace(tmp, STORE)
    tot = sum(a["input"] + a["cache_write"] + a["cache_read"] + a["output"] for a in st["agents"].values())
    print(f"events {len(uuids)} msgs {len(msgs)} agents {len(st['agents'])} tasks {len(st['tasks'])} tokens {tot} "
          f"span {st['first_ts']}..{st['last_ts']}")


if __name__ == "__main__":
    main()
