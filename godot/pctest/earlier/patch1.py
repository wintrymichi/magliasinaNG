def edit(p, pairs):
    s=open(p,newline='').read(); crlf='\r\n' in s; s=s.replace('\r\n','\n')
    for a,b in pairs:
        assert s.count(a)>=1,(p,a[:60]); s=s.replace(a,b)
    open(p,'w',newline='').write(s.replace('\n','\r\n') if crlf else s)
edit('shape.py',[("    arch = .365   ","    axles = (-AXLE, AXLE)\n    hub = HUB\n    arch = .365   "),
("for a, fl in ((-AXLE, self.flare[0]), (AXLE, self.flare[1])):\n            d = np.hypot(y - HUB -","for a, fl in zip(self.axles, self.flare):\n            d = np.hypot(y - self.hub -")])
edit('kit.py',[("        for a in (-AXLE, AXLE):\n            b.lines += [lambda P, a=a, e=e: np.hypot(P[:, 1] - HUB -","        for a in b.axles:\n            b.lines += [lambda P, a=a, e=e: np.hypot(P[:, 1] - b.hub -"),
("        for a in (-AXLE, AXLE):\n            self.cut(\"void\", lambda P, a=a: np.maximum(np.hypot(np.maximum(P[:, 1] - HUB - dy","        hub = self.f.hub\n        for a in self.f.axles:\n            self.cut(\"void\", lambda P, a=a: np.maximum(np.hypot(np.maximum(P[:, 1] - hub - dy"),
("y0 = HUB + self.f.arch_dy","y0 = self.f.hub + self.f.arch_dy"),("        for z in (-AXLE, AXLE):\n            pts","        for z in self.f.axles:\n            pts"),("from shape import AXLE, HUB, TRACK\n","")])
edit('carlib.py',[("rounds=110, seed=1):","rounds=110, seed=1, L=None):"),
("dents can bend the part.\"\"\"","dents can bend the part.\n    With L, a number for each triangle, the line between two numbers is kept like a border; returns (P, T, L).\"\"\""),
("        E, cnt = np.unique(np.sort(e, 1), axis=0, return_counts=True)\n        be = E[cnt == 1]\n","""        E, back, cnt = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
        isb = cnt == 1
        rim = np.zeros(n, bool)
        rim[E[isb]] = True
        if L is not None:
            lo, hi, l3 = np.full(len(E), 1 << 30), np.full(len(E), -1), np.tile(L, 3)
            np.minimum.at(lo, back.ravel(), l3)
            np.maximum.at(hi, back.ravel(), l3)
            isb |= lo != hi
        be = E[isb]
"""),
("        isb = np.zeros(len(E), bool)\n        isb[cnt == 1] = True\n        L = np.linalg","        far = np.linalg"),
("ok = (L < longest)","ok = (far < longest)"),("rank = (L[k] +","rank = (far[k] +"),("gone > np.where(onb > 0, 1, 2)","gone > np.where(rim, 1, 2)"),
("        T = to[T]\n        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]\n","""        T = to[T]
        whole = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])
        T = T[whole]
        L = None if L is None else L[whole]
"""),
("fails[u], line[u]\n    return P, T\n","fails[u], line[u]\n    return (P, T) if L is None else (P, T, L)\n")])
