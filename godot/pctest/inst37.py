# set2 -> TD_GAME_nuova_37\zones, one file after the other; hash of what is read and of what lies on G: both against the list
import ctypes, hashlib, os, shutil, time
ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
S = r"TD_ROOT\prova\z16\set2"; G = r"TD_GAME\zones"; N = r"TD_GAME_nuova_37"; T = N + r"\zones"
L = {}
for l in open(r"TD_ROOT\work\list16.txt"):
    a = l.split()
    if len(a) >= 2: L[a[1]] = a[0]
fs = sorted(x for x in os.listdir(S) if x.endswith(".pck"))
assert len(fs) == 94 and all(f in L for f in fs), [f for f in fs if f not in L]
need = sum(os.path.getsize(os.path.join(S, f)) for f in fs)
free = shutil.disk_usage("G:\\").free
print("need", need / 1e9, "free", free / 1e9, flush=True)
assert free - need > 15e9
os.makedirs(T)
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 23): h.update(b)
    return h.hexdigest()
t0 = time.time(); bad = []; done = 0
for f in fs:
    s, d = os.path.join(S, f), os.path.join(T, f); h = hashlib.sha256()
    with open(s, "rb") as a, open(d + ".part", "xb") as b:
        while c := a.read(1 << 23): h.update(c); b.write(c)
        b.flush(); os.fsync(b.fileno())
    if h.hexdigest() == L[f] == sha(d + ".part"): os.rename(d + ".part", d); done += os.path.getsize(d); print("ok", f, f"{done / 1e9:.1f} GB {time.time() - t0:.0f} s", flush=True)
    else: bad.append(f); print("BAD", f, flush=True)
print("END", len([x for x in os.listdir(T) if x.endswith(".pck")]), "files, bad:", bad, f"{time.time() - t0:.0f} s, free {shutil.disk_usage('G:/').free / 1e9:.1f} GB", flush=True)
