"""Dec 10 plan-time LOOK of a HANDS insert (tea16: 4 repeated_shot fails between inserts within 4 shots, every autofix guessed at the surface / backdrop).

The gate (repeat_check.repeated_insert_setups) compares the colour histogram of the whole insert frame: two inserts fewer than SETUP_WINDOW shots apart above SETUP_MAX are the same picture. Cream surfaces + a green palette dominate every insert, so swapping a surface
or a backdrop between two brand-coloured ones barely moves the histogram, and a planner that cannot SEE the result can only guess. So the real renderer measures the look once (like BUILD's pipeline/insert_fit.json):

    python -m pipeline.hands_look calibrate <props.json> [--max-seconds 540]      (resumable; one still per cell, cached in <tmp>/hands_look/<theme key>/)

one still per (representative camera: angle band x side of the room) x (place) x (work surface) with the default backdrop, plus one per (place) x (backdrop) x (side) on the default surface; the same cheap insert (a cup lifted by hand) in every cell, the frame the gate samples (60% of the shot).
Stored per theme (the brand colours decide the look): the gate's own colour histogram (repeat_check._hist, sparse) and a 16x16 grey signature of the picture's centre (the object-crop side of the gate). The planner (hands.pick_ins_look, hands_gate.swap) then
predicts the gate's histogram intersection for any (camera, place, surface, backdrop) and picks the look with the largest distance to every insert inside the repeat window, with the gate's own metric: the plan predicts the gate.
A backdrop other than the calibrated ones is predicted as the default-surface histogram + the measured backdrop delta (first order); a camera other than the representative one uses the representative of its band and side.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("hands_look.json")
SRC = ROOT / "toon/src/videos/afterhour/acts/hands.ts"
CAM_SRC = ROOT / "toon/src/videos/afterhour/Ah.tsx"
REPS = {("three-quarter", 1): "acthIf", ("three-quarter", -1): "acthIz", ("low", 1): "acthLa", ("low", -1): "acthLb"}
PLACES = ("table", "window", "shelf", "counter")
BG_PLACES = ("table", "window", "shelf")            # the counter spot has no stage wall: a backdrop colour changes nothing there
CONTRAST_BG = ("#2b2f3a", "#8a3b2e", "#c9962f")     # backdrops that are not brand colours: charcoal / brick / mustard
FRAC = 0.6                                          # where in the shot the gate samples (the second of its two frames: the middle probe)


def theme_key(th: dict) -> str:
    """the brand look that decides the histogram: its colours + style + seed (pattern kinds)"""
    sig = [str(th.get(k) or "") for k in ("mat", "accent", "accent2", "table", "top", "style", "seed")]
    return hashlib.sha256("|".join(sig).encode()).hexdigest()[:12]


def source_hash() -> str:
    """hash of the stage (table / surface / wall) code of acts/hands.ts: a change to what the table, the surface or the wall look like makes the table stale"""
    t = SRC.read_text(encoding="utf-8").replace("\r\n", "\n")
    a, b = t.index("function stage("), t.index("const sgn =")
    # Dec 10 (tea18: repeated_shot / same_framing came back): the real camera of an insert is Ah.tsx zoomV (dolly + pan); a change there (a dolly under 1 now renders) makes every measured look stale
    c = CAM_SRC.read_text(encoding="utf-8").replace("\r\n", "\n")
    cam = c[c.index("const zoomV ="):c.index("type FitItem")]
    return hashlib.sha256((t[a:b] + "\n" + cam).encode()).hexdigest()[:16]


def load() -> dict:
    try:
        return json.loads(TABLE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _dense(sparse) -> "object":
    import numpy as np
    h = np.zeros(512)
    for b, c in sparse:
        h[b] = c
    return h / max(1.0, h.sum())


def _sparse(h) -> list:
    import numpy as np
    n = np.asarray(h)
    return [[int(b), round(float(n[b]), 5)] for b in np.nonzero(n)[0]]


def _sig(path) -> str:
    """16x16 grey signature of the picture's centre (x 20-80%, y 25-75%): the object-crop side of the gate, as a hex string"""
    from PIL import Image
    im = Image.open(path).convert("L")
    W, H = im.size
    c = im.crop((int(W * 0.2), int(H * 0.25), int(W * 0.8), int(H * 0.75))).resize((16, 16), Image.BILINEAR)
    return bytes(c.getdata()).hex()


def band_side(view: str) -> tuple:
    from . import hands
    return hands.angle_band(view), hands.cam_side(view)


def rep_of(view: str) -> str:
    b, sd = band_side(view)
    return REPS[("low" if b == "low" else "three-quarter", sd)]      # (a steep fallback camera is predicted with the three-quarter one of its side)


def cells(th: dict) -> list:
    """(rep view, place, surf, bg) cells to render: the surface grid (default backdrop) then the backdrop grid (default surface, the three-quarter reps)"""
    from . import hands
    out = [(v, sp, sf, None) for v in REPS.values() for sp in PLACES for sf in hands.SURFS]
    pal = []
    for q in (th.get("mat"), th.get("accent"), th.get("accent2"), th.get("table"), th.get("top")) + CONTRAST_BG:
        if q and q not in pal:
            pal.append(q)
    out += [(REPS[("three-quarter", sd)], sp, "mat", bg) for sd in (1, -1) for sp in BG_PLACES for bg in pal]
    return out


def cname(c) -> str:
    return "|".join(str(x) for x in c)


def _shot(base: dict, i: int, c, th: dict) -> dict:
    """one calibration shot: the cheap insert (a cup lifted by hand) at camera c[0], place c[1], surface c[2], backdrop c[3]"""
    import copy
    from . import facemap, hands
    s = copy.deepcopy(base)
    s["a"], s["n"] = i * 30, 30
    v, sp, sf, bg = c
    a = s["act"]
    a["kind"] = "hand_serve"
    a["off"] = 0
    a["at"] = list(hands.SPOT_AT[sp])
    ks, _d, _ok = hands.insert_setup(v, "serve")
    arg = a["arg"]
    arg.update(view=v, cam=[list(p) for p in facemap.VIEWS[v]], spot=sp, surf=sf, lay=hands.LAYS[sp][0], ks=ks, sub="lift", obj="cup of tea", step="serve", dur=1.0, t0=0.0, yaw=0.0, var=0)
    arg.pop("bg", None)
    if bg:
        arg["bg"] = bg
    s["view"] = v
    s["sent"] = i
    return s


def calibrate(props_path: str, max_seconds: float = 540.0) -> int:
    """render the missing cells (resumable), then store the table. Returns the number of cells still missing."""
    import os
    import subprocess
    import tempfile
    props = json.loads(Path(props_path).read_text(encoding="utf-8"))
    th = props["plan"].get("hands") or {}
    key = theme_key(th)
    shots = props["ah"]["shots"]
    base = next(s for s in shots if str(s["act"]["kind"]) == "hand_serve" and (s["act"].get("arg") or {}).get("surf"))
    work = Path(tempfile.gettempdir()) / "hands_look" / key
    work.mkdir(parents=True, exist_ok=True)
    allc = cells(th)
    todo = [c for c in allc if not (work / f"{cname(c).replace('#', '').replace('|', '_')}.jpg").exists()]
    t0 = time.time()
    tooldir = ROOT / "toon"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    while todo and time.time() - t0 < max_seconds:
        chunk, todo = todo[:24], todo[24:]
        cs = [_shot(base, i, c, th) for i, c in enumerate(chunk)]
        pp = work / "props.json"
        pp.write_text(json.dumps({"plan": props["plan"], "ah": {"shots": cs}}), encoding="utf-8")
        frames = [x["a"] + int(x["n"] * FRAC) for x in cs]
        pre = str(work / "r_")
        cmd = ["node", "scripts/stills.mjs", "AhShort", pre, ",".join(map(str, frames)), "0.4", str(pp)]
        if cmd[0] == "node" and os.environ.get("HL_DENO", "1") == "1":
            cmd = ["deno", "run", "-A"] + cmd[1:]
        subprocess.run(cmd, cwd=tooldir, env=env, check=False)
        for c, f in zip(chunk, frames):
            src = Path(f"{pre}{f}.jpg")
            if src.exists():
                src.replace(work / f"{cname(c).replace('#', '').replace('|', '_')}.jpg")
    miss = [c for c in allc if not (work / f"{cname(c).replace('#', '').replace('|', '_')}.jpg").exists()]
    if not miss:
        from .repeat_check import _hist
        tab = load()
        ent = {}
        for c in allc:
            p = work / f"{cname(c).replace('#', '').replace('|', '_')}.jpg"
            ent[cname(c)] = {"h": _sparse(_hist(p)), "sig": _sig(p)}
        tab[key] = {"src": source_hash(), "theme": {k: th.get(k) for k in ("mat", "accent", "accent2", "table", "top", "style", "seed")}, "cells": ent}
        TABLE.write_text(json.dumps(tab, separators=(",", ":")), encoding="utf-8")
    print(f"[hands_look] theme {key}: {len(allc) - len(miss)}/{len(allc)} cells", flush=True)
    return len(miss)


class Look:
    """the planner's view of the table for one theme: look(view, place, surf, bg) -> the predicted gate histogram (512 floats) or None when this theme was never calibrated / the stage code changed"""

    def __init__(self, th: dict):
        t = load().get(theme_key(th))
        self.ok = bool(t) and t.get("src") == source_hash()
        self.cells = (t or {}).get("cells", {}) if self.ok else {}
        self._h: dict = {}

    def _get(self, rep: str, sp: str, sf: str, bg) -> "object":
        k = cname((rep, sp, sf, bg))
        if k not in self._h:
            c = self.cells.get(k)
            self._h[k] = _dense(c["h"]) if c else None
        return self._h[k]

    def look(self, view: str, spot: str, surf: str, bg: str | None):
        import numpy as np
        if not self.ok:
            return None
        rep = rep_of(view)
        h = self._get(rep, spot, surf, None)
        if h is None:
            return None
        if bg and spot in BG_PLACES:
            q = REPS[("three-quarter", band_side(view)[1])]
            hb, h0 = self._get(q, spot, "mat", bg), self._get(q, spot, "mat", None)
            if hb is not None and h0 is not None:
                h = np.clip(h + (hb - h0), 0, None)
                h = h / max(1e-9, h.sum())
        return h

    def sig(self, view: str, spot: str, surf: str):
        import numpy as np
        c = self.cells.get(cname((rep_of(view), spot, surf, None)))
        return np.frombuffer(bytes.fromhex(c["sig"]), dtype=np.uint8).astype(float).reshape(16, 16) if c else None


def similarity(a, b) -> float:
    from .repeat_check import setup_similarity
    return setup_similarity(a, b)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "calibrate":
        ms = float(sys.argv[sys.argv.index("--max-seconds") + 1]) if "--max-seconds" in sys.argv else 540.0
        sys.exit(1 if calibrate(sys.argv[2], ms) else 0)
    print(__doc__)
