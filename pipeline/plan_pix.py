"""Dec 11 (L12) LIVE plan-time PIXEL PREVIEW: the gate's repeated_shot on pictures, before the full render.

WHY. repeated_shot is LIVE IT's biggest fail (cloud 48765830295: messi 3, taylor 2, jokic 5, oprah 2). L10 showed the plan's features cannot predict the gate (correlation ~0.5) but the gate's distance is reproduced within 0.1 (tiles of
the cloud sheets) by the same blur / 8x14 shrink on the shot's middle frame, and within 0.6 from a 54x96 source. And the search's own renders were NOT the pictures of the reel: a candidate rendered in a chunk of the search has another
slot index k (crowd seed, act seed), another start frame a (camera move push / pull / crane, card side) than in its slot of the plan.
HOW. Every shot's gate-middle frame (the later of the two gate frames, 60 % of the cut = what quality_gates.middle_frames picks) is drawn TINY (scale 0.1 = 108x192) by toon/scripts/planpix.mjs IN ITS OWN SLOT of the plan (Ah.tsx planPix:
the real frame f of slot k with the candidate swapped in), ALL of them in ONE browser page (models, shaders, clock paid once; a stills.mjs call pays them per still). The distance is quality_gates.repeat_score(_repeat_thumb(a), _repeat_thumb(b)),
the gate's own function, against EVERY earlier shot (the gate looks back over all earlier shots; so does this).

    from pipeline import plan_pix
    pics = plan_pix.render(plan, shots, [(slot, candidate_shot), ...])          # -> {index in the list: path of the 108x192 jpg or None}
    rep = plan_pix.check(plan, shots)                                           # the whole plan: {"px_pairs": [...], "fails": [...], "confusion": ...}
VALIDATED (cloud run 48765830295, the reels as the gate rendered them: g_props_searched.json drawn locally at scale 0.1, compared with the gate's own distance on the sheet tiles): 648 pairs (messi, taylor, jokic, oprah), gate verdict = distance < 34.
preview < 34: TP 19, FN 0, FP 7, TN 622 (preview < 36: FP 26; < 38: FP 45; never a miss); all 12 failing pairs of the run drew < 34 (29.4 - 33.8); preview vs gate distance mean error 0.85, max 5.6.
COST: ~17 s a page (browser, models, shaders) + 1.6 s a frame on this busy PC; a stills.mjs still is ~7 s here and 27-39 s per candidate (2 stills) on the cloud's software GL.
Env: PLAN_PIX=0 turns the preview off (tests/conftest.py sets it with SHOT_SEARCH=0), PLAN_PIX_SCALE (0.1), PLAN_PIX_CHUNK (candidates a page, 36), PLAN_PIX_MARGIN (picture difference 36 = the gate's 34 + 2, same margin as the search).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "toon"
SCALE = os.environ.get("PLAN_PIX_SCALE", "0.1")
CHUNK = int(os.environ.get("PLAN_PIX_CHUNK", "36"))
FRAC = 0.6                  # the gate's middle frame: shot_search.FRACS[-1] (ci/run_gate.py "auto" frames 25 % / 60 %; middle_frames takes the one closest to the middle = the 60 % one)
STATS = {"frames": 0, "sec": 0.0, "pages": 0, "cached": 0}      # measured cost of this process (the log prints it)


def enabled() -> bool:
    return os.environ.get("PLAN_PIX", "1") not in ("0", "false", "")


def mid_frame(shot: dict, frac: float = FRAC) -> int:
    return int(shot["a"]) + int(int(shot["n"]) * frac)


def per_frame() -> float:
    """seconds one preview frame costs (measured over this process; 3 s before the first one)"""
    return STATS["sec"] / STATS["frames"] if STATS["frames"] else 3.0


def _key(plan_h: str, slot: int, shot: dict, scale: str) -> str:
    s = {k: v for k, v in shot.items() if k != "sent"}
    return hashlib.sha1((plan_h + json.dumps(s, sort_keys=True, default=str) + f"|{slot}|{scale}").encode()).hexdigest()[:16]


def _cache_dir(plan: dict) -> Path:
    from . import shot_search as ss
    d = Path(tempfile.gettempdir()) / "plan_pix" / ss.plan_hash(plan)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run_page(plan: dict, shots: list, chunk: list, scale: str) -> tuple:
    """one planpix.mjs call (one browser page): chunk = [(key, slot, shot)] -> (work dir, [jpg path or None] in the same order)"""
    work = Path(tempfile.mkdtemp(prefix="planpix_"))
    pix = [{"f": mid_frame(sh), "k": int(slot), "id": key, "shot": sh} for key, slot, sh in chunk]
    pp = work / "props.json"
    pp.write_text(json.dumps({"plan": plan, "ah": {"shots": shots, "planPix": pix}}), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    t0, page = time.time(), None
    try:
        r = subprocess.run(["node", "scripts/planpix.mjs", "AhShort", str(work / "p_"), scale, str(pp)], cwd=TOON, env=env, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        m = re.search(r"page\+frames ([\d.]+)s", r.stdout or "")
        page = float(m.group(1)) if m else None      # (the page's own time: waiting for the render lock and the bundle are not a frame's cost)
        for ln in (r.stdout or "").splitlines():
            if ln.startswith(("planpix", "FAILED", "[error]")):
                print(ln, flush=True)
    except OSError:
        pass
    STATS["sec"] += page if page is not None else time.time() - t0
    STATS["frames"] += len(chunk)
    STATS["pages"] += 1
    return work, [(work / f"p_{j}.jpg") if (work / f"p_{j}.jpg").exists() else None for j in range(len(chunk))]


def render(plan: dict, shots: list, items: list, scale: str = SCALE, slots: int | None = None, deadline: float | None = None, reserve: float = 0.0) -> dict:
    """items: [(slot, candidate shot dict)] -> {position in items: Path of the tiny middle-frame picture, or None when it could not be drawn (no node / the clock)}.
    `shots` is the plan as it stands (its neighbours are the candidate's context). Cached by (plan, candidate, slot, scale); a chunk that would end after deadline - reserve is not drawn."""
    out: dict = {}
    if not enabled() or not items:
        return {j: None for j in range(len(items))}
    cdir = _cache_dir(plan)
    from . import shot_search as ss
    ph = ss.plan_hash(plan)
    todo = []
    for j, (slot, sh) in enumerate(items):
        key = _key(ph, slot, sh, scale)
        p = cdir / f"{key}.jpg"
        if p.exists():
            out[j] = p
            STATS["cached"] += 1
        else:
            todo.append((j, key, slot, sh))
    slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    size = max(8, min(CHUNK, -(-len(todo) // slots))) if todo else CHUNK      # (a page costs ~17 s before its first frame: no pages of 2)
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]

    def one(ch):
        if deadline is not None and time.time() + 12.0 + per_frame() * len(ch) + reserve > deadline:
            return [None] * len(ch)
        work, got = _run_page(plan, shots, [(k, s, sh) for _j, k, s, sh in ch], scale)
        res = []
        for (_j, key, _s, _sh), g in zip(ch, got):
            if g is not None:
                dst = cdir / f"{key}.jpg"
                Path(g).replace(dst)
                res.append(dst)
            else:
                res.append(None)
        shutil.rmtree(work, ignore_errors=True)
        return res

    if chunks:
        with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
            for ch, res in zip(chunks, ex.map(one, chunks)):
                for (j, *_r), p in zip(ch, res):
                    out[j] = p
    return {j: out.get(j) for j in range(len(items))}


# ---------------------------------------------------------------- the gate's own distance on the previews

_TH: dict = {}


def thumb(path):
    """the gate's 8x14 blurred thumbnail (quality_gates._repeat_thumb) of a preview, memoised"""
    from . import quality_gates as qg
    k = str(path)
    if k not in _TH:
        _TH[k] = qg._repeat_thumb(path)
    return _TH[k]


def dist(a, b) -> float:
    from . import quality_gates as qg
    return qg.repeat_score(thumb(a), thumb(b))


def pairs(pics: dict, upto: float = 60.0) -> list:
    """pics: {slot: path}. Every earlier-shot pair (the gate compares a shot with ALL earlier shots) with its distance, closest first: [{"i", "j", "d"}] for d < upto"""
    out = []
    for i in sorted(pics):
        if not pics[i]:
            continue
        for j in sorted(k for k in pics if k < i and pics[k]):
            d = dist(pics[i], pics[j])
            if d < upto:
                out.append({"i": i, "j": j, "d": round(d, 2)})
    return sorted(out, key=lambda x: x["d"])


def fails_of(table: list, mad: float | None = None) -> list:
    """the gate's repeated_shot fails (one a shot, the first earlier shot it looks like, as quality_gates.check_repeated_shots reports it) from a pairs() table"""
    from . import quality_gates as qg
    mad = qg.REPEAT_MAD if mad is None else mad
    first: dict = {}
    for p in sorted(table, key=lambda x: (x["i"], x["j"])):
        if p["d"] < mad and p["i"] not in first:
            first[p["i"]] = p
    return [{"rule": "repeated_shot", "shot": i, "frame": None, "detail": f"shot {i} looks like shot {p['j']}: preview picture difference {p['d']:.1f} (< {mad})"} for i, p in sorted(first.items())]


def check(plan: dict, shots: list, scale: str = SCALE, **kw) -> dict:
    """the PLAN CHECK: draw the middle frame of every shot in its slot (one page) and measure the gate's repeated_shot on them.
    -> {"px_pairs": [pairs closer than 50], "fails": [repeated_shot fails at the gate's threshold], "near": [pairs within the search margin], "seconds", "frames", "per_frame"}; "skipped" when no pictures could be drawn"""
    from . import quality_gates as qg
    from . import shot_search as ss
    t0 = time.time()
    pics = render(plan, shots, [(i, sh) for i, sh in enumerate(shots)], scale, **kw)
    got = {i: p for i, p in pics.items() if p}
    rep: dict = {"frames": len(got), "of": len(shots), "seconds": round(time.time() - t0, 1), "per_frame": round(per_frame(), 2), "scale": scale}
    if len(got) < 2:
        rep["skipped"] = "no previews"
        rep.update(px_pairs=[], fails=[], near=[])
        return rep
    tab = pairs(got, 50.0)
    rep["px_pairs"] = tab
    rep["fails"] = fails_of(tab)
    margin = float(os.environ.get("SHOT_SEARCH_MAD", ss.MAD_TARGET))
    rep["near"] = [p for p in tab if qg.REPEAT_MAD <= p["d"] < margin]
    return rep
