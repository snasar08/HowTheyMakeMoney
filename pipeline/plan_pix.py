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


PAGE_S = float(os.environ.get("PLAN_PIX_PAGE_S", "130"))      # Dec 11 (H9, from BUILD B7): what a page costs BEFORE its first picture (bundle ~30 s + models / shaders ~100 s; cloud 48815307483: 10-14 frames = 86-190 s with the bundle)
FRAME_S = float(os.environ.get("PLAN_PIX_FRAME_S", "3"))      # ... and a frame after it (per_frame() = page seconds / frames, the start-up in it, said 14 s: x frames x candidates x failing shots = 2000 s, the repair loop never drew one candidate, px_repaired [] in all 3 reels)

CONTEND = float(os.environ.get("PLAN_PIX_CONTEND", "1.5"))      # Dec 11 (H10, cloud 48823853707: 3 pages at once took 414-427 s for 36 frames, the same page alone 232 s; est_seconds said 476 s for pass 0, it took ~650 s and pass 1 had no time left): pages that share the runner's cores run ~1.5-1.8 x slower


def est_seconds(n_cands: int, slots: int = 1) -> float:
    """wall seconds to draw n_cands candidates (2 frames each) the way render() chunks them: pages of >= 6 over `slots` parallel pages"""
    if n_cands <= 0:
        return 0.0
    slots = max(1, slots)
    size = max(6, min(CHUNK, -(-n_cands // slots)))
    pages = -(-n_cands // size)
    return -(-pages // slots) * (PAGE_S + FRAME_S * len(FRACS) * min(size, n_cands)) * (CONTEND if slots > 1 else 1.0)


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
        if deadline is not None and time.time() + PAGE_S + FRAME_S * len(ch) * len(FRACS) + reserve > deadline:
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


def verdicts(plan: dict, shots: list, pics: dict, gate=None, only=None) -> dict:
    """{slot: [rule, ...]} for every drawn shot: its probe rules + the repeat rules against EVERY other drawn shot of its kind (earlier ones as the gate does)"""
    from .shot_search import HandsGate
    gate = gate or HandsGate()
    recs = {i: record(i, shots[i], pv) for i, pv in pics.items() if pv}
    out: dict = {}
    for i in sorted(recs):
        if only is not None and i not in only:
            continue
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


OBJ_RULES = ("repeated_shot", "same_framing", "repeated_object", "repeated_composition", "repeated_setup", "forearm_long", "hand_giant", "near_intrusion", "hand_intersects", "peek_head", "work_hidden", "person_cut_edge", "object_buried")      # what the repair works on: the rules the real gate failed in the cloud runs (the preview's idle_hands / object_cut are tiny-picture noise: 108x192; H18: repeated_setup is NOT, the gate's histogram is taken on a 34x60 picture too: lemonade229 insert 15 was flagged at plan time and never repaired)
WINDOW = 8      # shots after a changed shot whose verdict can move (repeats compare with every earlier shot of the kind; the neighbours in the 3 / 4 shot windows)


def fail_set(plan: dict, shots: list, pics: dict, i: int | None = None, gate=None, extra=()) -> set:
    """{(rule, shot)} of the OBJ_RULES on the previews; with i only the shots i .. i + WINDOW (the ones a change at i can move) and `extra` (H14: the shots that fail now: a change of an EARLIER partner at i cures a repeat further than WINDOW shots on)"""
    only = None if i is None else set(range(i, i + WINDOW + 1)) | {int(x) for x in extra}
    by = verdicts(plan, shots, pics, gate, only)
    return {(r, j) for j, rs in by.items() for r in rs if r in OBJ_RULES}


def repair(shots: list, plan: dict, rep: dict, k: int = 8, passes: int = 2, deadline: float | None = None, slots: int | None = None, log=print) -> list:
    """Dec 11 (H9, the fixes BUILD B7 / LIVE L14 found). The H8 cloud run (48815307483) drew 38 previews in 228 s and then repaired NOTHING: (a) the clock priced a frame at 14 s (page start-up in it) x every candidate x 2 frames, so no candidate was ever drawn;
    (b) the verdict wanted the candidate's own shot clean of EVERY rule, but the 108x192 previews say idle_hands / object_cut on nearly every shot, so none could pass; (c) only the failing shot changed.
    NOW: est_seconds (page + frames) sizes the candidates to the time left (3..k); the targets are the failing shots AND the earlier shots of their kind they fail against (either one may change); the candidates come from hands_variants_fn (several levers together: head slot x camera x place x layout x surface x backdrop / hand step);
    a candidate is judged by the gate's own rules (OBJ_RULES) on the previews of the whole window after it: it must leave FEWER failing (rule, shot) pairs than the plan has now; the best cure is taken, the rest re-judged against the new plan, until nothing improves; a PLAN rule the planner's own shots did not break reverts it.
    -> [{"shot", "view", "fails_before", "fails_after"}] (edits `shots`)"""
    from . import hands
    from . import shot_search as ss
    from .shot_search import HandsGate
    done: list = []
    gate, variants = HandsGate(), ss.hands_variants_fn(plan)
    base_rules = hands.plan_rule_fails(shots)
    asked = 0
    for ps in range(passes):
        bad = sorted({f["shot"] for f in rep.get("fails", []) if f.get("rule") in OBJ_RULES and isinstance(f.get("shot"), int) and 0 <= f["shot"] < len(shots)})
        if not bad:
            break
        if ps and len({d["shot"] for d in done}) * 4 < asked:      # H19 (cocoa230, cloud 48927472942: pass 0 fixed 1 of 8 failing shots in 714 s, pass 1 another 267 s and nothing, the render search then had 15 of its 19 candidates paid): a pass that cured under a quarter of what it was asked leaves the rest to the real render search
            log(f"[plan_pix] repair pass {ps}: skipped, pass {ps - 1} fixed {len({d['shot'] for d in done})} of {asked} failing shots; the render search takes the time")
            break
        asked = len(bad)
        base = render(plan, shots, [(j, shots[j]) for j in range(len(shots))], slots=slots)      # (cached: the check drew them)
        pvs = {j: p for j, p in base.items() if p}
        kind = {j: record(j, shots[j], p)["kind"] for j, p in pvs.items()}
        partners: list = []
        recs = {j: record(j, shots[j], p) for j, p in pvs.items()}
        for b in bad:      # the earlier shots of its own kind (an insert is compared with inserts, a mid with mids) the preview really looks like (H14: the repeated one, wherever it stands), then the 2 nearest
            like = []
            if b in recs:
                try:
                    like = gate.partners(b, recs[b], [recs[j] for j in sorted(recs) if j < b])
                except Exception:  # noqa: BLE001
                    like = []
            got = [j for j in like if j in kind and b in kind and kind[j] == kind[b] and j not in bad and j not in partners][:2]
            got += [j for j in range(b - 1, -1, -1) if j in kind and b in kind and kind[j] == kind[b] and j not in bad and j not in partners and j not in got][:max(0, 2 - len(got))]
            partners += got
        left = None if deadline is None else deadline - time.time() - 5.0
        targets, kk = bad + partners[:6], k
        if left is not None:
            while kk > 3 and est_seconds(len(targets) * kk, slots or 1) > left:
                kk -= 1
            if est_seconds(len(targets) * 3, slots or 1) > left:
                targets = bad
            if est_seconds(len(targets) * 3, slots or 1) > left:
                log(f"[plan_pix] repair pass {ps}: no time ({left:.0f} s left, {len(targets)} shots x 3 candidates need {est_seconds(len(targets) * 3, slots or 1):.0f} s)")
                break
        rules_of: dict = {}
        for f in rep.get("fails", []):
            rules_of.setdefault(f.get("shot"), []).append(f.get("rule"))
        cands = {}
        for i in targets:
            cs = list(variants(shots, i, kk, 1 + ps))
            fx = gate.repaired(shots[i], [r for r in rules_of.get(i, []) if r in gate.REPAIR])      # the cheap cure first (H9, tea228 shots 9 + 15: a bystander's floating head in a mid): the shot's bystanders / sign go, the picture stays
            cands[i] = ([fx] + cs[:max(0, kk - 1)]) if fx else cs
        items = [(i, c) for i in targets for c in cands[i]]
        got = render(plan, shots, items, slots=slots, deadline=deadline)
        pv_of = {id(c): got.get(n) for n, (_i, c) in enumerate(items)}
        drawn = sum(1 for v in pv_of.values() if v)
        cur = fail_set(plan, shots, pvs, None, gate)
        log(f"[plan_pix] repair pass {ps}: targets {targets} ({len(bad)} failing), {len(items)} candidates asked, {drawn} drawn, plan fails {len(cur)} ({kk} a shot, est {est_seconds(len(items), slots or 1):.0f} s of {left if left is None else round(left)} s)")
        judged: dict = {}
        while cur:
            best = None
            for i in targets:
                for c in cands[i]:
                    pv = pv_of.get(id(c))
                    if not pv:
                        continue
                    if (i, id(c)) not in judged:
                        sh2 = shots[:i] + [c] + shots[i + 1:]
                        ex = {x[1] for x in cur}
                        new = fail_set(plan, sh2, {**pvs, i: pv}, i, gate, ex)
                        old = {x for x in cur if i <= x[1] <= i + WINDOW or x[1] in ex}
                        judged[(i, id(c))] = (len(new) - len(old), len(new))
                    d, n_after = judged[(i, id(c))]
                    if d < 0 and (best is None or (d, n_after) < best[0]):
                        best = ((d, n_after), i, c, pv)
            if best is None:
                break
            (d, n_after), i, c, pv = best
            keep = copy.deepcopy(shots[i])
            shots[i].clear()
            shots[i].update(copy.deepcopy(c))
            if hands.plan_rule_fails(shots) - base_rules:      # a plan rule the planner's own shots kept and this one breaks: out, the next best is looked for
                shots[i].clear()
                shots[i].update(keep)
                cands[i] = [x for x in cands[i] if x is not c]
                continue
            done.append({"shot": i, "view": [keep.get("view"), c.get("view")], "delta": d})
            pvs[i] = pv
            cur = fail_set(plan, shots, pvs, None, gate)
            cands[i] = []
            judged = {}
        if left is None or deadline - time.time() > est_seconds(1, slots or 1):
            rep = check(plan, shots, slots=slots, deadline=deadline)
        else:      # (no time to draw the changed shots again: the plan's fails as the judging left them)
            rep = {"fails": [{"rule": r, "shot": j, "frame": None, "detail": "plan-time preview"} for r, j in sorted(cur, key=lambda x: (x[1], x[0]))]}
        log(f"[plan_pix] pass {ps}: repaired {sorted({d['shot'] for d in done})}; plan fails now {sorted({(f['shot'], f['rule']) for f in rep.get('fails', []) if f['rule'] in OBJ_RULES})}")
    return done
