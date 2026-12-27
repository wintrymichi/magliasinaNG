"""What the hand-made pieces of Bosco Gurin share (2026-12-27, michi: "vai falli tutti", number 14 of the second list; step "gurin"): the
frame of the Walser village and its sunburnt beams. The other stones and boards are those of Mogno (mogno_kit.py).

Every picture is drawn by code; the photos looked at are named in docs/gurin_foto.md.
"""
import airolo_kit as ak
import mogno_kit as mk
import numpy as np
from PIL import Image

GROUP = "gurin"
GURIN = ak.Paese((-29650.0, 35700.0), "gurin_case.json")


def travi(rng, n=1024, k=9):
    """2 m of a Walser wall: k squared beams of larch, burnt brown by the sun, thin dark joints, cracks along the grain."""
    e = np.round(np.linspace(0, n, k + 1) + np.r_[0, rng.normal(0, 9, k - 1), 0]).astype(int)
    row = np.searchsorted(e, np.arange(n), side="right") - 1
    edge = np.minimum(np.arange(n) - e[row], e[row + 1] - 1 - np.arange(n))
    j = np.clip(edge / 9.0, 0, 1)[:, None]
    grain = mk.cloud(rng, n, (1.3, 70), 1.0) + 0.7 * mk.cloud(rng, n, (6, 160), 1.0)
    crack = np.clip(mk.cloud(rng, n, (1.2, 60), 1.0) - 1.9, 0, 1)
    v = (150 + 12 * rng.normal(0, 1, k)[row][:, None] + 14 * grain + 7 * mk.cloud(rng, n, 90, 1.0)) * (0.3 + 0.7 * j) * (1 - 0.55 * crack)
    im = np.stack([v * 1.16, v * 0.9, v * 0.68], -1)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), mk.normal(np.repeat(j * 7, n, 1) + grain * 0.9 - crack * 3, 0.9)


def files_of(A, rng):
    out = mk.files_of(A, rng)
    for k in ("corsi", "rigato", "strisce", "scuro"):             # Botta's church only
        out.pop(k), out.pop(k + "_nm.normal")
    out["tronchi"], out["tronchi_nm.normal"] = travi(rng)
    return out


def materials(group, rel):
    return [m for m in mk.materials(group, rel) if not m["name"].endswith(("_corsi", "_rigato", "_strisce", "_scuro"))]
