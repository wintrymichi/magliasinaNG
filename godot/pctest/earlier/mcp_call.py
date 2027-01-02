"""Sends Python code to the Blender MCP add-on (localhost:9876), with the add-on's own protocol: JSON ended by a zero byte.
python mcp_call.py <file.py> [timeout s]   or   python mcp_call.py -c "<code>" """
import json
import socket
import sys


def call(code, timeout=110.0, port=9876):
    s = socket.create_connection(("localhost", port), timeout=5)
    s.settimeout(timeout)
    s.sendall(json.dumps({"type": "execute", "code": code, "strict_json": False}).encode() + b"\0")
    buf = bytearray()
    while not buf.endswith(b"\0"):
        c = s.recv(65536)
        if not c:
            break
        buf += c
    return json.loads(bytes(buf).rstrip(b"\0"))


if __name__ == "__main__":
    code = sys.argv[2] if sys.argv[1] == "-c" else open(sys.argv[1], encoding="utf-8").read()
    t = float(sys.argv[2]) if sys.argv[1] != "-c" and len(sys.argv) > 2 else 110.0
    r = call(code, t)
    for k in ("stdout", "stderr", "message"):
        if r.get(k):
            print(r[k])
    print(r.get("status"), json.dumps(r.get("result"))[:2000])
    sys.exit(0 if r.get("status") == "ok" else 1)
