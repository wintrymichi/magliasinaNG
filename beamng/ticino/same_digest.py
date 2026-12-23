"""TEST, not for a merge: a line "file digest" for each file of a level, without its random ids, times and texture hashes."""
import hashlib, os, re, sys
U = re.compile(rb'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
S = re.compile(rb'"(seconds|date|at|time|created)": ?("[^"]*"|[\d.]+)')
lv = sys.argv[1]
for d, _, fs in sorted(os.walk(lv)):
    for f in sorted(fs):
        b = open(os.path.join(d, f), "rb").read()
        if f.endswith((".json", ".txt")):
            b = S.sub(b"", U.sub(b"", b))
        print(os.path.relpath(os.path.join(d, f), lv), hashlib.sha256(b).hexdigest()[:20])
