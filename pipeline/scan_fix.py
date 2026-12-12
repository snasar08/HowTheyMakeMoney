"""Dec 11 (LIVE IT L25): the EXACT act-time scan of every hero cut, run on the final plan right before the gate renders (ci/run_gate.py) or by hand (`python -m pipeline.scan_fix props.json`).

Why: L24 cloud 48917296112 = 29 fails although every act was calibrated: the calibration (act_motion.py) measures a few TEMPLATE cameras per act / picture kind and ORs them, but a planned cut is filmed by ONE camera
(wide variant x mirror x the framing fit, mid, face, an act camera, an insert camera) and a hand that one camera sees is behind his head / torso / outside the frame from another (oprah 3: post_video from the wide a -0.9 camera,
both hands behind his big head for the whole act = idle at every start; messi 54 / jokic 9 the same). So each hero cut is rendered ONCE in its own camera with the probe `scan` (the gate's own idle measure + the insert's product rules at every 0.1 s of act time),
the exact rows are kept on the shot (`_row`, signed with the camera so a later camera change drops them) and the take is started where BOTH gate frames (and the cut's last window) are clean: idle (hands seen and working) and, for a hand insert, the product rules
(visible share >= 15%, box inside the frame, no plain face > 50%, >= 3 colours, sleeve <= 10%). A cut with no clean start in its camera takes another camera of the same picture kind (a variant no other cut of the reel uses, both mirror sides, an insert
camera) and is scanned again; a candidate that adds a plan-rule fail is dropped. Nothing is loosened: the gate thresholds are the gate's own."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
STEP = 0.1
MIN_PINS = 0.15
SHOWS_HERO = ("wide", "mid", "face")
CANDS_PER_ROUND = 6
ROUNDS = 2
SCAN_N = 300      # frames of a scan still (10 s)
SCAN_TO = 9.0      # last act time the exact row covers (the old 6.5 s was shorter than a late take: start 5.6 s + 45 frames)
SIG_V = 2      # row version: rows measured to 6.5 s are signed differently, so they are scanned again


def sig(shot: dict) -> str:
    """what the exact rows depend on: the camera and the act's own parameters (not t0 / off: the rows are over act time)"""
    a = {k: v for k, v in (shot.get("act") or {}).items() if k not in ("off", "color", "text", "text2")}
    return json.dumps([SIG_V, shot.get("pic"), shot.get("wr"), shot.get("fr"), shot.get("pk"), shot.get("alt"), shot.get("cam"), a, shot.get("set")], sort_keys=True, default=str)


def target(shot: dict) -> bool:
    a = shot.get("act") or {}
    if not shot.get("build") or not shot.get("chars") or not a.get("kind") or a.get("kind") == "open_door" or shot.get("cam"):
        return False
    return bool(a.get("pins")) or not shot.get("insert") or shot.get("pic") in SHOWS_HERO


def _bad_prod(r: dict) -> bool:
    if r.get("pv", -1) is None or float(r.get("pv", -1)) < 0:
        return False      # no product in this frame: nothing to judge
    bx = r.get("bx") or [0, 0, 0, 0]
    area = max(0.0, min(1.0, bx[2]) - max(-1.0, bx[0])) * max(0.0, min(1.0, bx[3]) - max(-1.0, bx[1])) / 4
    return (float(r["pv"]) < MIN_PINS or max(abs(v) for v in bx) > 0.97 or float(r.get("bl", 0)) > 0.5 or int(r.get("pc", 9)) < 3 or float(r.get("sl", 0)) > 0.10 or float(r.get("ar", 0)) > 0.45 or area < MIN_PINS)


def rows_of(scan: list) -> dict:
    """{ "0.7": {"i": 0|1 (the gate's exact idle in this camera), "p": 0|1 (an insert product rule fails)} }"""
    out = {}
    for r in scan:
        out[f"{float(r['t']):.1f}"] = {"i": 1 if int(r.get("ip", r.get("i", 0))) else 0, "p": 1 if _bad_prod(r) else 0, "w": 1 if int(r.get("w", 0)) else 0}
    return out


def _val(row: dict, t: float, key: str, margin: bool = True) -> bool:
    ks = sorted(float(k) for k in row)
    if not ks or t < ks[0] - 1e-6:
        return False
    t = min(t, ks[-1])

    def at(x: float) -> int:
        j = min(ks, key=lambda q: abs(q - x))
        return int(row[f"{j:.1f}"].get(key, 0))
    return any(at(t + d) for d in ((-STEP, 0.0, STEP) if margin else (0.0,)))


def frames(shot: dict, start: float) -> list:
    n = int(shot["n"])
    return [start + int(n * k) / FPS for k in (0.25, 0.6)] + [start + (n - 1) / FPS]


def start_of(shot: dict) -> float:
    return float((shot.get("act") or {}).get("off") or 0.0) + int(shot.get("t0") or 0) / FPS


def clean(shot: dict, row: dict, start: float) -> bool:
    pins = bool((shot.get("act") or {}).get("pins"))
    for k, t in enumerate(frames(shot, start)):
        if _val(row, t, "i"):
            return False
        if pins and k < 2 and _val(row, t, "p"):
            return False
        if k < 2 and _val(row, t, "w", False):      # Dec 12 (L30): the seated work (the paper he signs) is not seen / does not face the lens = the gate's sit_idle (no margin: the gate frame is exact)
            return False
    return True


def best_start(shot: dict, row: dict, avoid: tuple = ()) -> float | None:
    around = start_of(shot)
    top = max(float(k) for k in row)
    for st in sorted({round(x * STEP, 1) for x in range(0, int(top / STEP) + 1)}, key=lambda x: (abs(x - around), x)):
        if any(abs(st - v) < 0.45 for v in avoid):
            continue
        if clean(shot, row, st):
            return st
    return None


def _scan(pj: dict, shots_in: list, work: Path, scale: str = "0.2") -> list:
    """render one scan still per shot of `shots_in` (index-aligned list of shot dicts); returns the rows per shot (None when the scan failed)"""
    from . import act_motion, quality_gates as qg
    shots, fr = [], []
    for k, s in enumerate(shots_in):
        c = copy.deepcopy(s)
        c["a"], c["n"], c["t0"], c["cards"], c["scan"], c["scan_to"] = k * SCAN_N, SCAN_N, 0, [], True, SCAN_TO      # Dec 12 (L30): the act is scanned to 9 s (jokic 9: a start at 5.6 s ended beyond the old 6.5 s row)
        c["act"] = {x: y for x, y in (c.get("act") or {}).items() if x != "off"}
        for q in ("_row", "_row_sig"):
            c.pop(q, None)
        shots.append(c)
        fr.append(k * SCAN_N + act_motion.CAL_AT_KIND.get((s.get("act") or {}).get("kind"), act_motion.CAL_AT))
    pp = copy.deepcopy(pj)
    pp["ah"]["shots"] = shots
    pp["plan"]["total"] = len(shots) * SCAN_N
    work.mkdir(parents=True, exist_ok=True)
    props, prefix = work / "scan_props.json", (work / "s_").as_posix()
    props.write_text(json.dumps(pp), encoding="utf-8")
    Path(f"{prefix}probe.json").unlink(missing_ok=True)
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    qg.stills_par(ROOT / "toon", env, prefix, ",".join(map(str, fr)), scale, props.as_posix())
    try:
        pr = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pr = []
    pr = pr if isinstance(pr, list) else pr.get("probes", [])
    out: list = [None] * len(shots)
    for p in pr:
        if p.get("scan") and isinstance(p.get("shot"), int) and 0 <= p["shot"] < len(out):
            out[p["shot"]] = rows_of(p["scan"])
    return out


def plan_keys(shots: list, plan: dict | None) -> set:
    """the plan-rule fails a camera change may never ADD (act_idle_plan is what this module resolves: it reads the exact row once the shot has one)"""
    from . import quality_gates as qg
    return {k for k in qg.plan_keys(shots, plan) if k[0] != "act_idle_plan"}


def candidates(shots: list, i: int, skip: int = 0, plan: dict | None = None, base_plan: set | None = None) -> list:
    """other cameras of the same picture kind for cut i: an insert's next camera, a wide / mid / face variant no other cut of the reel uses (both mirror sides), else a swung act camera; each fitted by framing_rules"""
    from . import framing_rules as fr, toon
    s = shots[i]
    a = s.get("act") or {}
    out: list = []

    def add(c: dict) -> None:
        fr.fix_shot(c)
        if sig(c) == sig(s) or any(sig(c) == sig(o) for o in out):
            return
        if base_plan is not None:      # a camera that breaks a plan rule (the shot-type / side rule, look repeats ...) is never rendered
            old = shots[i]
            shots[i] = c
            try:
                if plan_keys(shots, plan) - base_plan:
                    return
            finally:
                shots[i] = old
        out.append(c)

    if a.get("pins"):
        for v in (1, 2, 3):
            if v != int(a["pins"]):
                c = copy.deepcopy(s)
                c["act"] = {**a, "pins": v}
                add(c)
        return out[skip:skip + CANDS_PER_ROUND]
    pic = s.get("pic")
    if pic in SHOWS_HERO:
        tab = {"wide": toon.WIDE_VARIANTS, "mid": toon.MID_VARIANTS, "face": toon.FACE_VARIANTS}[pic]
        key = "fr" if pic == "face" else "wr"
        used = [x.get(key) for j, x in enumerate(shots) if j != i and x.get("pic") == pic and x.get(key)]
        cur = s.get(key) or {}
        for v in tab:
            if v in used or v == cur or (pic == "face" and not fr.face_ok(a.get("kind"), v)):
                continue
            for pk in ((s.get("pk") or 0) % 2, 1 - (s.get("pk") or 0) % 2):
                c = copy.deepcopy(s)
                c[key], c["pk"] = dict(v), pk
                add(c)
    elif not s.get("insert"):
        al = dict(s.get("alt") or {"k": 0.85, "yaw": 0.0, "dy": 0.1, "dx": 0.0})
        k0, y0 = float(al.get("k", 0.85) or 0.85), float(al.get("yaw") or 0.0)
        # Dec 12 (L31, jokic 9: the shoot act raises his hands out of a close frame (k 0.6): both hands unseen = idle for 0.5 s of every 2.1 s loop, and no yaw of that camera ever showed them): a camera that BACKS OFF 35 / 70% shows the whole arm work, so it goes first
        for kk, yaw in ((k0 * 1.35, y0), (k0 * 1.35, 0.25), (k0 * 1.35, -0.25), (k0 * 1.7, y0), (k0, 0.25), (k0, -0.25), (k0 * 1.7, 0.25), (k0 * 1.7, -0.25), (k0, 0.45), (k0, -0.45), (k0, 0.1), (k0, -0.1)):
            c = copy.deepcopy(s)
            c["alt"] = {**al, "k": round(min(1.5, kk), 3), "yaw": yaw}
            add(c)
    return out[skip:skip + CANDS_PER_ROUND]


def repair(pj: dict, work: Path | str | None = None, only: list | None = None, log=print) -> dict:
    """scan every hero cut of the plan in `pj` (edited in place), start each take where it is clean, change the camera of a cut that has no clean start; returns a report"""
    from . import quality_gates as qg
    shots = pj["ah"]["shots"]
    plan = pj.get("plan") or {}
    work = Path(work or (ROOT / "scan_fix_work"))
    idx = [i for i, s in enumerate(shots) if target(s) and (not only or i in only)]
    rep = {"scanned": 0, "moved": [], "camera": [], "unresolved": [], "renders": 0}
    if not idx:
        return rep
    rows = _scan(pj, [shots[i] for i in idx], work)
    rep["scanned"], rep["renders"] = len(idx), len(idx)
    row_of: dict = {}
    for i, r in zip(idx, rows):
        if r:
            row_of[i] = r
            shots[i]["_row"], shots[i]["_row_sig"] = r, sig(shots[i])
    base_plan = plan_keys(shots, plan)

    def starts(i: int) -> tuple:
        k = (shots[i].get("act") or {}).get("kind")
        return tuple(start_of(shots[j]) for j in idx if j != i and (shots[j].get("act") or {}).get("kind") == k and j in row_of)

    def place(i: int) -> bool:
        s, r = shots[i], row_of.get(i)
        if not r:
            return False
        if clean(s, r, start_of(s)):
            return True
        st = best_start(s, r, starts(i))
        if st is None:
            st = best_start(s, r)
        if st is None:
            return False
        a = dict(s["act"])
        a.pop("off", None)
        s["act"], s["t0"] = a, max(0, int(round(st * FPS)))
        rep["moved"].append(i)
        return True

    todo = [i for i in idx if i in row_of and not place(i)]
    for rnd in range(ROUNDS):
        if not todo:
            break
        cands: list = []
        for i in todo:
            for c in candidates(shots, i, rnd * CANDS_PER_ROUND, plan, base_plan):
                cands.append((i, c))
        if not cands:
            break
        crow = _scan(pj, [c for _i, c in cands], work)
        rep["renders"] += len(cands)
        best: dict = {}
        for (i, c), r in zip(cands, crow):
            if not r:
                continue
            if best_start(c, r) is not None:
                best.setdefault(i, []).append((c, r))
            else:
                log(f"[scan_fix] shot {i}: candidate {c.get('pic')} {c.get('wr') or c.get('fr') or c.get('alt') or (c.get('act') or {}).get('pins')} has no clean start")
        for i, lst in best.items():      # every clean candidate in order, the first that breaks no plan rule is taken
            for c, r in lst:
                old = copy.deepcopy(shots[i])
                shots[i].clear()
                shots[i].update(copy.deepcopy(c))
                shots[i]["_row"], shots[i]["_row_sig"] = r, sig(shots[i])
                row_of[i] = r
                newp = plan_keys(shots, plan) - base_plan
                if newp or not place(i):
                    log(f"[scan_fix] shot {i}: camera candidate dropped ({sorted(newp)[:3] if newp else 'no clean start'})")
                    shots[i].clear()
                    shots[i].update(old)
                    row_of[i] = old.get("_row") or row_of[i]
                else:
                    rep["camera"].append(i)
                    break
        todo = [i for i in todo if i not in rep["camera"]]
    rep["unresolved"] = todo
    log(f"[scan_fix] {json.dumps({k: v for k, v in rep.items()})}")
    return rep


def main(argv: list) -> int:
    if not argv:
        print(__doc__)
        return 2
    pf = Path(argv[0])
    pj = json.loads(pf.read_text(encoding="utf-8"))
    only = [int(x) for x in argv[argv.index("--idx") + 1].split(",")] if "--idx" in argv else None
    rep = repair(pj, only=only)
    pf.write_text(json.dumps(pj), encoding="utf-8")
    return 0 if not rep["unresolved"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
