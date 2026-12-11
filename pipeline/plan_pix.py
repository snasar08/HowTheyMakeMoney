"""Dec 11 (H5) HANDS-ON plan-time PIXEL + PROBE preview (ported from LIVE IT L12, add5e8e2; BUILD B5 ports the same).

WHY. Cloud 48777331734 (tea228 / lemonade229 / cocoa230): the budgeted render search (~1000-1300 s of the 1920 s job, ~30 s a candidate on software GL) left no time for the gate's autofix rounds, and 11 of the 22 fails were still there.
HOW. Every shot's two gate frames (25 % / 60 %) are drawn TINY (scale 0.1 = 108x192) by toon/scripts/planpix.mjs IN THEIR OWN SLOT of the plan (Ah.tsx planPix: the real frame f of slot k, the candidate swapped in), ALL in ONE browser page
(models, shaders and the clock are paid once: ~17 s + ~2 s a frame), and the render PROBE of each frame comes with it (probe.ts out.pj). The verdict is the gate's own functions on those: the probe rules (HandsGate.shot_fails minus the pixel gate:
forearm_long, near_intrusion, hands_unlevel, wall text, person_cut_edge, obj_occluded ...) and the repeats (repeat_check SSIM on the 32x57 middle frame for mids, the object crop for inserts: the box comes from the probe).
    from pipeline import plan_pix
    rep = plan_pix.check(plan, shots)                                  # {"fails": [...], "px_pairs": [...], "frames", "seconds"}
    pics = plan_pix.render(plan, shots, [(slot, candidate_shot), ...])  # -> {position: [(jpg, probe) per frame] or None}
Env: PLAN_PIX=0 turns it off (tests/conftest.py), PLAN_PIX_SCALE (0.1), PLAN_PIX_CHUNK (candidates a page, 18).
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
CHUNK = int(os.environ.get("PLAN_PIX_CHUNK", "18"))
FRACS = (0.25, 0.6)          # the gate's auto frames (quality_gates.auto_frames); the LAST one is the picture the repeat rules compare
STATS = {"frames": 0, "sec": 0.0, "pages": 0, "cached": 0}


def enabled() -> bool:
    return os.environ.get("PLAN_PIX", "1") not in ("0", "false", "")


def frames_of(shot: dict) -> list:
    return [int(shot["a"]) + int(int(shot["n"]) * f) for f in FRACS]


def per_frame() -> float:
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
    """one planpix.mjs call: chunk = [(key, slot, shot)] -> (work dir, {j: probe}, n frames)"""
    work = Path(tempfile.mkdtemp(prefix="planpix_"))
    pix = [{"f": f, "k": int(slot), "id": key, "shot": sh} for key, slot, sh in chunk for f in frames_of(sh)]
    pp = work / "props.json"
    pp.write_text(json.dumps({"plan": plan, "ah": {"shots": shots, "planPix": pix}}), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    t0, page, probes = time.time(), None, {}
    try:
        r = subprocess.run(["node", "scripts/planpix.mjs", "AhShort", str(work / "p_"), scale, str(pp)], cwd=TOON, env=env, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        m = re.search(r"page\+frames ([\d.]+)s", r.stdout or "")
        page = float(m.group(1)) if m else None
        for ln in (r.stdout or "").splitlines():
            if ln.startswith(("planpix", "FAILED", "[error]")):
                print(ln, flush=True)
        probes = {p.get("pj"): p for p in json.loads((work / "p_probe.json").read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        pass
    STATS["sec"] += page if page is not None else time.time() - t0
    STATS["frames"] += len(pix)
    STATS["pages"] += 1
    return work, probes, len(pix)


def render(plan: dict, shots: list, items: list, scale: str = SCALE, slots: int | None = None, deadline: float | None = None, reserve: float = 0.0) -> dict:
    """items [(slot, candidate shot)] -> {position: {"imgs": [Path per gate frame], "probes": [probe per gate frame]} or None (could not be drawn)}. Cached by (plan, candidate, slot, scale)."""
    if not enabled() or not items:
        return {j: None for j in range(len(items))}
    from . import shot_search as ss
    cdir, ph, out, todo = _cache_dir(plan), ss.plan_hash(plan), {}, []
    for j, (slot, sh) in enumerate(items):
        key = _key(ph, slot, sh, scale)
        if (cdir / f"{key}.json").exists():
            out[j] = {"imgs": [cdir / f"{key}_{q}.jpg" for q in range(len(FRACS))], "probes": json.loads((cdir / f"{key}.json").read_text(encoding="utf-8"))}
            STATS["cached"] += 1
        else:
            todo.append((j, key, slot, sh))
    slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    size = max(6, min(CHUNK, -(-len(todo) // slots))) if todo else CHUNK
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]

    def one(ch):
        if deadline is not None and time.time() + 12.0 + per_frame() * len(ch) * len(FRACS) + reserve > deadline:
            return [None] * len(ch)
        work, probes, _n = _run_page(plan, shots, [(k, s, sh) for _j, k, s, sh in ch], scale)
        res = []
        for ci, (_j, key, _s, _sh) in enumerate(ch):
            ims, prs = [work / f"p_{ci * len(FRACS) + q}.jpg" for q in range(len(FRACS))], [probes.get(ci * len(FRACS) + q) for q in range(len(FRACS))]
            if all(i.exists() for i in ims) and all(prs):
                for q, i in enumerate(ims):
                    i.replace(cdir / f"{key}_{q}.jpg")
                (cdir / f"{key}.json").write_text(json.dumps(prs), encoding="utf-8")
                res.append({"imgs": [cdir / f"{key}_{q}.jpg" for q in range(len(FRACS))], "probes": prs})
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


def record(i: int, shot: dict, pv: dict) -> dict:
    """the search's candidate record (HandsGate.repeat / shot_fails input) of a preview"""
    from .shot_search import HandsGate
    probes = [dict(p, f=round(fr * 100)) for p, fr in zip(pv["probes"], FRACS)]
    rec = {"i": i, "shot": shot, "probes": probes, "img": str(pv["imgs"][-1]), "imgs": [str(x) for x in pv["imgs"]]}
    rec["kind"] = HandsGate().kind(shot, probes)
    return rec


def probe_fails(rec: dict) -> list:
    """the gate's probe rules on a preview (no pixel gate: the picture is 108x192)"""
    from . import quality_gates as qg
    pr = [dict(p, shot=0) for p in rec["probes"]]
    sh = [rec["shot"]]
    return qg.check_hands(pr, sh) + qg.check_held(pr, sh) + qg.check_props(pr, sh) + qg.check_face_cut(pr) + qg.check_person_cut(pr) + qg.check_near(pr) + qg.check_hands_level(pr)


def verdicts(plan: dict, shots: list, pics: dict, gate=None) -> dict:
    """{slot: [rule, ...]} for every drawn shot: its probe rules + the repeat rules against EVERY other drawn shot of its kind (earlier ones as the gate does)"""
    from .shot_search import HandsGate
    gate = gate or HandsGate()
    recs = {i: record(i, shots[i], pv) for i, pv in pics.items() if pv}
    out: dict = {}
    for i in sorted(recs):
        rules = [f["rule"] for f in probe_fails(recs[i])]
        try:
            rules += gate.repeat(i, recs[i], [recs[j] for j in sorted(recs) if j < i])[0]
        except Exception:  # noqa: BLE001
            pass
        out[i] = sorted(set(rules))
    return out


def check(plan: dict, shots: list, scale: str = SCALE, **kw) -> dict:
    """the PLAN CHECK: both gate frames of every shot, one page (a few chunks) -> {"fails": [{"rule", "shot"}], "by_shot", "frames", "of", "seconds"}"""
    t0 = time.time()
    got = render(plan, shots, [(i, sh) for i, sh in enumerate(shots)], scale, **kw)
    pics = {i: p for i, p in got.items() if p}
    rep: dict = {"frames": len(pics), "of": len(shots), "per_frame": round(per_frame(), 2), "scale": scale}
    if len(pics) < 2:
        rep.update(skipped="no previews", fails=[], by_shot={})
    else:
        by = verdicts(plan, shots, pics)
        rep["by_shot"] = {str(i): r for i, r in by.items() if r}
        rep["fails"] = [{"rule": r, "shot": i, "frame": None, "detail": "plan-time preview"} for i, rs in sorted(by.items()) for r in rs]
    rep["seconds"] = round(time.time() - t0, 1)
    return rep


def repair(shots: list, plan: dict, rep: dict, k: int = 8, passes: int = 2, deadline: float | None = None, slots: int | None = None, log=print) -> list:
    """a failing shot gets candidates (the search's levers: shot_search.hands_variants_fn), all drawn in its slot in one go; the first whose own verdict is clean AND does not repeat any other shot's picture replaces it (edits `shots`)."""
    from . import shot_search as ss
    from .shot_search import HandsGate
    done: list = []
    gate, variants = HandsGate(), ss.hands_variants_fn(plan)
    for ps in range(passes):
        bad = sorted({f["shot"] for f in rep.get("fails", [])})
        if not bad or (deadline is not None and time.time() + 20 + per_frame() * len(FRACS) * (k * len(bad) + len(shots)) > deadline):
            break
        cands = {i: list(variants(shots, i, k, 1 + ps)) for i in bad}
        items = [(j, shots[j]) for j in range(len(shots))] + [(i, c) for i in bad for c in cands[i]]
        got = render(plan, shots, items, slots=slots, deadline=deadline)
        base = {j: got[j] for j in range(len(shots)) if got.get(j)}
        pos = len(shots)
        for i in bad:
            for c in cands[i]:
                pv, pos = got.get(pos), pos + 1
                if not pv:
                    continue
                rec = record(i, c, pv)
                trial = dict(base)
                trial[i] = pv
                sh2 = list(shots)
                sh2[i] = c
                if not verdicts(plan, sh2, trial, gate).get(i) and all(not verdicts(plan, sh2, trial, gate).get(j) for j in range(i + 1, min(len(shots), i + 4)) if j in trial):
                    done.append({"shot": i, "view": [shots[i].get("view"), c.get("view")]})
                    shots[i].clear()
                    shots[i].update(copy.deepcopy(c))
                    base[i] = pv
                    break
        rep = check(plan, shots, slots=slots, deadline=deadline)
        log(f"[plan_pix] pass {ps}: repaired {[d['shot'] for d in done]}; plan fails now {sorted({(f['shot'], f['rule']) for f in rep.get('fails', [])})}")
    return done
