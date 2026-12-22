"""A stand-in for BeamMP-Server in the tests: answers the "I" query like the real server.

Usage: python fake_beammp.py <server_dir> <port>
Reads players.txt in server_dir (a number, or "empty" for an empty reply as with InformationPacket = false);
modlist from the zips in Resources/Client ("/name.zip;" like BeamMP); version from "<server_dir>/BeamMP-Server --version".
Exits at once (a crash) when Resources/Client holds a zip with "BAD" in its name. Writes fake.pid.
"""

import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys

d, port = sys.argv[1], int(sys.argv[2])
client = os.path.join(d, "Resources", "Client")
zips = sorted(n for n in os.listdir(client) if n.endswith(".zip"))
if any("BAD" in n for n in zips):
    sys.exit(3)
try:
    out = subprocess.run([os.path.join(d, "BeamMP-Server"), "--version"], stdout=subprocess.PIPE,
                         timeout=10, check=False).stdout.decode()
    version = re.search(r"(\d+\.\d+\.\d+)", out).group(1)
except (OSError, AttributeError):
    version = "3.9.3"
with open(os.path.join(d, "fake.pid"), "w") as f:
    f.write(str(os.getpid()))
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("127.0.0.1", port))
s.listen(5)
while True:
    c, _ = s.accept()
    try:
        if c.recv(1) == b"I":
            with open(os.path.join(d, "players.txt")) as f:
                p = f.read().strip()
            if p == "empty":
                body = b""
            else:
                body = json.dumps({"players": p, "version": version, "map": "/levels/magliaso_pura/info.json",
                                   "modlist": "".join("/%s;" % n for n in zips)}).encode()
            c.sendall(struct.pack("<i", len(body)) + body)
    finally:
        c.close()
