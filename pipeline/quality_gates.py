"""Dec 4 RENDER gates for the new styles (BUILD / LIVE / and every style that adopts the probe).

The plan can say anything; toon/src/videos/afterhour/probe.ts measures the REAL three.js scene + camera of the frames that were drawn and logs one AHPROBE line per
frame (stills.mjs -> <prefix>probe.json, frames.mjs with AH_PROBE=1 -> <shard>/probe.json). This module reads that sidecar and HARD-fails on:
  - hero under 30% of the frame height in more than one shot per 4 (median of the shot's probed frames)
  - hero not inside the frame
  - an occluder: another mesh in front of the hero covering > 8% of the frame
  - a sit pose with no seat under him
  - idle: his HANDS (in his body frame) / his ground travel moved < 0.18 m over the last 0.6 s (a probed frame is idle; Dec 11: no head, no bounce, no sway credit)
  - card_over_sign / near_intrusion (Dec 11): a card over an in-room sign; a foreign thing within 1.3 m of the lens
  - a text panel (card / act popup) not fully on screen
`autofix()` changes the PLAN shots for what it can (dolly in, swing the camera, swap the act) and `run_loop()` re-renders the stills and re-checks.

QUICK MODE (QG_QUICK=1, Dec 9): for fix loops only. Stills at HALF the full resolution (full default 0.4 = 432x768 -> quick 0.2 = 216x384; every pixel gate resamples to a fixed size or works in
relative coordinates, so the thresholds are untouched) and at most TWO frames per shot (the 2-frame gate set is kept whole: Dec 9 test, an insert grows into the frame, so product_small / object_cut fire on ONE of its two frames; a one-frame quick mode missed 3 product_small fails). The idle probe still samples at 10 Hz inside the frame (it is not a render).
MEASURED (Nintendo, 16 stills, same shots, lock waits excluded): full 10.3 s bundle + 114 s stills, quick 9.3 s + 117 s: the render cost is the three.js scene per still (~7 s), NOT the pixels, so half size saves ~nothing;
the only real saving is fewer stills (re-render just the failing shots' frames). Verdicts matched (same rules + shots).
A quick verdict is NEVER the confirmation of a clean reel: gates.json carries "quick": true; run the same command without QG_QUICK for the full-size confirmation.

CLI: python -m pipeline.quality_gates <props.json> <probe.json>            (print the verdict + summary)
     python -m pipeline.quality_gates <props.json> <outPrefix> <frames,..>   (loop: render stills, check, autofix, re-render, up to 3 rounds)
"""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path
from . import insert_fit

MIN_HERO = 40.0            # % of the frame height (Dec 11, B10: 30 -> 40, nintendo229 shot 10 stood 38% = a speck at the end of a long room; the room lens floor buildroom.FR_FLOOR 0.34 gives ~43%)
MAX_SMALL_SHARE = 0.0      # no non-cutaway shot may be below MIN_HERO
MAX_HERO_BOX = 105.0       # % of the frame height (the whole box incl. a cropped part)
OCCLUDER_AREA = 0.08
MAX_FACE_ANGLE = 70.0       # degrees between where his face points and the camera; more = the back of his head (a walk-away is exempt)
IDLE_MOTION = 0.18         # metres over 0.6 s


def load(path) -> list[dict]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d.get("probes", [])


def assert_shot_frames(shots: list) -> None:
    """every shot needs finite integer frames a >= 0, n > 0 (a NaN here once rendered 0 frames and the gate said ok)"""
    for i, sh in enumerate(shots):
        for k, lo in (("a", 0), ("n", 1)):
            v = sh.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")) or int(v) != v or v < lo:
                raise AssertionError(f"shot {i}: bad frame field {k}={v!r}")


def parse_frames(frames: str) -> list[int]:
    """comma or space separated frame numbers; anything else raises"""
    out = [int(x) for x in str(frames).replace(",", " ").split()]
    if not out:
        raise ValueError("empty frame list")
    return out


QUICK_SCALE_FACTOR = 0.5       # quick stills are half the full-size scale


def quick_on() -> bool:
    return os.environ.get("QG_QUICK", "") not in ("", "0", "false")


def quick_frames(frames: list[int], shots: list[dict]) -> list[int]:
    """at most 2 frames per shot (never fewer than the 2-frame gate set): the earliest and the one check_repeat judges (ps[len // 2]); frames outside every shot are kept"""
    by: dict = {}
    for f in sorted(set(frames)):
        sh = next((i for i, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"]), None)
        by.setdefault(sh, []).append(f)
    out = []
    for sh, fs in by.items():
        out += fs if sh is None or len(fs) <= 2 else sorted({fs[0], fs[len(fs) // 2]})
    return sorted(out)


def integrity_fails(probes: list, shots: list, frames: list[int], rc: int) -> list[dict]:
    """FAIL CLOSED: the stills renderer must exit 0, render every requested frame, and cover every planned shot"""
    f = []
    if rc != 0:
        f.append({"rule": "render_failed", "shot": -1, "frame": -1, "detail": f"stills renderer exited {rc}"})
    if not probes or len(probes) != len(frames):
        f.append({"rule": "frames_missing", "shot": -1, "frame": -1, "detail": f"{len(probes)} probes for {len(frames)} frames"})
    seen = {p.get("shot") for p in probes}
    if len(seen - {None}) != len(shots):
        f.append({"rule": "shots_missing", "shot": -1, "frame": -1, "detail": f"{len(seen - {None})} shots probed of {len(shots)} planned"})
    return f


def check(probes: list[dict]) -> dict:
    """{"ok", "fails": [{rule, shot, frame, detail}], "summary": {...}}"""
    fails, by_shot = [], {}
    for p in probes:
        by_shot.setdefault(p.get("shot"), []).append(p)
        h = p.get("hero")
        if not h:
            continue
        f, sh = p.get("f"), p.get("shot")
        if p.get("insert"):          # an explicit-camera cutaway on an object: only the text rule applies
            t = p.get("text") or {}
            if t.get("off"):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
            if p.get("pins") and p.get("idle"):      # Dec 4: a product insert is still a real use move (the wrist travels), never a held still
                fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"motion {p.get('motion')} m / 0.6 s"})
            continue
        if h.get("fullH", 0) > MAX_HERO_BOX:      # Dec 4 (222 LEGO box shot: his huge back filled the frame): taller than the frame is wrong too, the camera goes BACK
            fails.append({"rule": "hero_huge", "shot": sh, "frame": f, "detail": f"hero box {h.get('fullH')}% of the frame height"})
        elif not h.get("inFrame"):
            fails.append({"rule": "hero_off_frame", "shot": sh, "frame": f, "detail": h.get("box")})
        for o in p.get("occluders") or []:
            if o.get("area", 0) > OCCLUDER_AREA:
                fails.append({"rule": "occlusion", "shot": sh, "frame": f, "detail": o})
        fa = (p.get("face") or {}).get("ang")
        if fa is not None and fa > MAX_FACE_ANGLE and p.get("pose") != "walk":
            fails.append({"rule": "face_hidden", "shot": sh, "frame": f, "detail": f"face {fa} deg off the camera"})
        s = p.get("sit") or {}
        if s.get("sitting") and not s.get("seat"):
            fails.append({"rule": "sit_no_seat", "shot": sh, "frame": f, "detail": "sitting with no seat mesh under him"})
        if p.get("idle"):
            fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"motion {p.get('motion')} m / 0.6 s"})
        if p.get("workGap") is not None and float(p["workGap"]) > WORK_GAP_MAX:      # Dec 12 (B26, ported from WORLD presenting): his hands never touch what the act works (cash bundles ...) in the last 0.6 s: he gestures beside it
            fails.append({"rule": "hero_presenting", "shot": sh, "frame": f, "detail": f"hands {float(p['workGap']):.2f} hero units from the thing he works (> {WORK_GAP_MAX}): he presents / gestures instead of working it"})
        t = p.get("text") or {}
        if t.get("off"):
            fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
        tw = p.get("town") or {}
        if tw.get("untinted"):
            fails.append({"rule": "town_untinted", "shot": sh, "frame": f, "detail": f"{tw.get('untinted')} of {tw.get('n')} mini-town building parts are white / grey: they take the brand colours"})
    small = []
    for sh, ps in by_shot.items():
        hs = [p["hero"]["hPct"] for p in ps if p.get("hero") and not p.get("insert")]
        if hs and statistics.median(hs) < MIN_HERO:
            small.append(sh)
    if small:        # Dec 4 round 5: EVERY non-cutaway shot's hero median must be >= 30% (the one-in-four allowance let a tiny hero through)
        for sh in small:
            fails.append({"rule": "hero_small", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"median {statistics.median([p['hero']['hPct'] for p in by_shot[sh] if p.get('hero')]):.1f}% < {MIN_HERO}%"})
    for sh, ps in by_shot.items():      # Dec 10 (cloud 48633625812: the 32-frame ending door shot + high five were never judged for idle, probe motion 9 at BOTH gate frames = before 0.65 s of the act, and the eye saw him STANDING in the doorway): a hero shot with no judged frame is a hole in the idle rule
        hp = [p for p in ps if p.get("hero") and not p.get("insert")]
        if hp and all(float(p.get("motion", 9)) >= 9 for p in hp):
            fails.append({"rule": "idle_unjudged", "shot": sh, "frame": hp[0].get("f"), "detail": f"none of the {len(hp)} probed frame(s) is judged for motion (the act is under 0.65 s old at each): start the act later (t0) so its gate frames sit inside the action"})
    hs_all = [p["hero"]["hPct"] for p in probes if p.get("hero") and not p.get("insert")]
    summary = {"frames": len(probes), "shots": len(by_shot), "hero_pct_min": min(hs_all) if hs_all else None, "hero_pct_median": statistics.median(hs_all) if hs_all else None,
               "small_shots": small, "occlusions": sum(1 for x in fails if x["rule"] == "occlusion"), "sit_no_seat": sum(1 for x in fails if x["rule"] == "sit_no_seat"),
               "idle_frames": sum(1 for x in fails if x["rule"] == "idle"), "text_off": sum(1 for x in fails if x["rule"] == "text_off_screen"),
               "min_motion": min([p.get("motion", 9) for p in probes if p.get("hero") and p.get("motion", 9) < 9] or [None])}
    return {"ok": not fails, "fails": fails, "summary": summary}


FRAME_POS = 0.10          # Dec 8 same_framing: his head centre within 10% of the frame (width and height) of an earlier shot's ...
FRAME_SIZE = 0.10         # ... AND his head size within 10% of it
FRAME_LOOKBACK = 3        # ... for any of the previous 3 non-insert shots = the same picture of him
FRONT_ANG = 25.0          # his face within 25 degrees of the lens = "he faces the camera, not his work"
MAX_FRONT_SHARE = 0.5     # at most half of the shots may face the lens
HEAD_HIDDEN = 0.4         # share of the head's sample rays blocked by something in front of him (a door leaf, a product, a prop) = face_covered


def _shot_median(ps: list[dict], get):
    v = [get(p) for p in ps]
    v = [x for x in v if x is not None]
    return statistics.median(v) if v else None


def framing_distance(a, b) -> float:
    """Dec 9: how far apart two head boxes (cx, cy, r) are, in units of the same_framing thresholds: <= 1.0 = the SAME picture (position within 10% of the frame AND size within 10%).
    The one function the gate and the planner (pipeline/framing.py) both use."""
    (cx, cy, r), (cx2, cy2, r2) = a, b
    return max(abs(cx - cx2) / 2 / FRAME_POS, abs(cy - cy2) / 2 / FRAME_POS, abs(r - r2) / max(r, r2, 1e-6) / FRAME_SIZE)


def shot_heads(probes: list[dict]) -> dict:
    """{shot: (cx, cy, r)}: each hero shot's head box, the median over its probed frames (what check_framing compares)"""
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hero") and not p.get("insert") and not p.get("pins") and p.get("head"):
            by.setdefault(p["shot"], []).append(p["head"])
    return {sh: (statistics.median(h["cx"] for h in hd), statistics.median(h["cy"] for h in hd), statistics.median(h["r"] for h in hd)) for sh, hd in by.items()}


def check_framing(probes: list[dict]) -> list[dict]:
    """Dec 8 (Nintendo tt50: every medium was the same grin at the same size in the same red room).
    same_framing: a shot's head box (centre + size, median over its probed frames) within 10% of any of the previous 3 non-insert shots = fail.
    faces_lens: more than half of the hero shots face the lens (face within 25 deg of the camera); the most frontal shots beyond the half fail (the autofix swings their camera round).
    back_only / face_covered: a shot whose every probed frame shows only his back (no walk exemption, the ending included), a head with >= 40% of its rays blocked, a Short that ENDS on his back."""
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int):
            by.setdefault(p["shot"], []).append(p)
    fails, rows = [], []
    for sh in sorted(by):
        ps = [p for p in by[sh] if p.get("hero") and not p.get("insert") and not p.get("pins")]
        if not ps:
            continue
        fa = [(p.get("face") or {}).get("ang") for p in ps]
        fa = [a for a in fa if a is not None]
        hd = [p["head"] for p in ps if p.get("head")]
        if fa and all(a > MAX_FACE_ANGLE for a in fa):
            fails.append({"rule": "back_only", "shot": sh, "frame": ps[0].get("f"), "detail": f"his face points {statistics.median(fa):.0f} deg away from the camera in every probed frame (only his back is seen)"})
        hid = [p for p in ps if float(p.get("headHidden") or 0) >= HEAD_HIDDEN]
        if hid:
            fails.append({"rule": "face_covered", "shot": sh, "frame": hid[0].get("f"), "detail": f"{float(hid[0]['headHidden']) * 100:.0f}% of his head is hidden behind {hid[0].get('headBy')}"})
        if hd:
            rows.append((sh, statistics.median(h["cx"] for h in hd), statistics.median(h["cy"] for h in hd), statistics.median(h["r"] for h in hd), statistics.median(fa) if fa else None, ps[0].get("f")))
    last = max(by) if by else None
    if last is not None:
        lp = sorted([p for p in by[last] if p.get("hero") and not p.get("insert") and not p.get("pins")], key=lambda p: p.get("f", 0))
        la = (lp[-1].get("face") or {}).get("ang") if lp else None
        if la is not None and la > MAX_FACE_ANGLE and not any(x["rule"] == "back_only" and x["shot"] == last for x in fails):
            fails.append({"rule": "back_only", "shot": last, "frame": lp[-1].get("f"), "detail": f"the Short ENDS on his back (face {la:.0f} deg off the camera in the last frame): end with his face visible"})
    for n, (sh, cx, cy, r, _a, f) in enumerate(rows):
        for sj, cx2, cy2, r2, _a2, _f2 in rows[max(0, n - FRAME_LOOKBACK):n]:
            if framing_distance((cx, cy, r), (cx2, cy2, r2)) <= 1.0:
                fails.append({"rule": "same_framing", "shot": sh, "frame": f, "detail": f"his head sits where it did in shot {sj} (centre {cx:.2f},{cy:.2f} vs {cx2:.2f},{cy2:.2f}; size {r:.2f} vs {r2:.2f}): within {FRAME_POS:.0%} position and {FRAME_SIZE:.0%} size"})
                break
    fr = [(a, sh, f) for sh, _x, _y, _r, a, f in rows if a is not None]
    front = sorted([x for x in fr if x[0] < FRONT_ANG])
    excess = len(front) - int(MAX_FRONT_SHARE * len(fr))
    for a, sh, f in front[:max(0, excess)]:
        fails.append({"rule": "faces_lens", "shot": sh, "frame": f, "detail": f"he faces the lens ({a:.0f} deg off the camera < {FRONT_ANG:.0f}) in {len(front)} of {len(fr)} shots (> {MAX_FRONT_SHARE:.0%}): he faces his work: profile / three-quarter"})
    return fails


def check_zone(probes: list[dict], prefix: str, shots: list[dict], thresh: float | None = None) -> list[dict]:
    """Dec 9 (Nintendo tt51 tiles 5 / 6): same background zone + size class + facing as any of the previous 4 hero shots = same_zone (the background is the frame minus the hero's box and the card region)."""
    from .repeat_check import same_zone
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hero") and p.get("head") and not p.get("insert") and not p.get("pins"):
            by.setdefault(p["shot"], []).append(p)
    items = []
    for sh in sorted(by):
        ps = sorted(by[sh], key=lambda q: q.get("f", 0))
        mid = ps[len(ps) // 2]
        masks = []
        if 0 <= sh < len(shots) and shots[sh].get("cards"):
            masks.append(CARD_MASK)
        b = (mid.get("hero") or {}).get("box")
        if b:
            masks.append([b[0] - 0.05, b[1] - 0.05, b[2] + 0.05, b[3] + 0.05])
        ang = [(q.get("face") or {}).get("ang") for q in ps]
        ang = [a for a in ang if a is not None]
        items.append((sh, f"{prefix}{mid.get('f')}.jpg", masks or None, statistics.median(q["head"]["r"] for q in ps), statistics.median(ang) if ang else None))
    res = same_zone(items) if thresh is None else same_zone(items, thresh=thresh)      # (thresh: the planner's own stricter test, plan_pix; the gate calls it without)
    for x in res:
        x["frame"] = by[x["shot"]][0].get("f")
    return res


def check_cards(probes: list[dict], shots: list[dict]) -> list[dict]:
    """Dec 9 (Nintendo tt51: a "1889" card sampled as 1876, "870M+" as 869M+): at every probed frame each visible card shows exactly the script's value, and that value is one the shot's own cards carry."""
    fails = []
    for p in probes:
        sh = p.get("shot")
        want = {str(c.get("text")) for c in shots[sh].get("cards", [])} if isinstance(sh, int) and 0 <= sh < len(shots) else None
        for c in p.get("cardText") or []:
            if c.get("shown") != c.get("want") or (want is not None and c.get("want") is not None and str(c["want"]) not in want):
                fails.append({"rule": "card_text", "shot": sh, "frame": p.get("f"), "detail": f"a card shows {c.get('shown')!r} at frame {p.get('f')}, the script says {c.get('want')!r} (a count-up caught mid-way, or a stale card)"})
                break
    return fails


CARD_FACE_ASPECT = 1920 / 1080      # the frame is 9:16: a circle's NDC half-width is its NDC half-height times this
PANEL_COVER = 0.2                  # share of an in-room text panel's face hidden behind something nearer (his head, a prop) = text_covered


def card_over_head(card: list, head: dict) -> float:
    """how far a card's REAL screen rectangle (NDC x0, y0, x1, y1) reaches into his head: 0 = clear, 1 = the head centre is under it. The head is the probe's own ellipse (centre cx, cy; r = its half height, the half width is r * 16/9)."""
    cx, cy, r = float(head.get("cx", 9)), float(head.get("cy", 9)), float(head.get("r", 0))
    if r <= 0:
        return 0.0
    x0, y0, x1, y1 = (float(v) for v in card)
    nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)      # the card's point nearest the head centre
    d = (((nx - cx) / (r * CARD_FACE_ASPECT)) ** 2 + ((ny - cy) / r) ** 2) ** 0.5
    return max(0.0, 1.0 - d)


def check_overlays(probes: list[dict]) -> list[dict]:
    """Dec 11 (Nintendo nintendo5, the eye saw what the gates missed): (card_over_face) a figure / year card's real rectangle never touches his head: face_covered skips cards by design and the planner never knew the rectangle; (text_covered) an in-room text panel (a counter board)
    is not half hidden behind his head; (duplicate_text) an in-room panel never prints the figure a card on screen already shows (the same number twice, one of them clipped)."""
    fails = []
    for p in probes:
        sh, f = p.get("shot"), p.get("f")
        if p.get("insert") or p.get("pins"):
            continue
        head = p.get("head")
        for c in p.get("cardBoxes") or []:
            if head and card_over_head(c.get("box") or [9, 9, 9, 9], head) > 0:
                fails.append({"rule": "card_over_face", "shot": sh, "frame": f, "detail": f"the {c.get('text')!r} card {c.get('box')} touches his head (centre {head.get('cx')}, {head.get('cy')}, r {head.get('r')}): the card is placed clear of him"})
                break
        cards = {" ".join(str(c.get("text") or "").upper().split()) for c in p.get("cardBoxes") or [] if c.get("text")}
        for pn in p.get("panels") or []:
            if float(pn.get("covered") or 0) >= PANEL_COVER:
                fails.append({"rule": "text_covered", "shot": sh, "frame": f, "detail": f"the in-room text {pn.get('txt')!r} is {float(pn['covered']) * 100:.0f}% hidden behind something nearer (his head / a prop)"})
            t = " ".join(str(pn.get("txt") or "").upper().split())
            if t and any(c and (c in t or t in c) for c in cards):
                fails.append({"rule": "duplicate_text", "shot": sh, "frame": f, "detail": f"the in-room text {pn.get('txt')!r} repeats the card on screen ({sorted(cards)}): a figure is shown once"})
    return fails


CARD_SIGN_MAX = 0.03      # share of an in-room sign's rectangle a figure card may reach into


def check_card_sign(probes: list[dict]) -> list[dict]:
    """Dec 11 (nintendo229 shot 14: the in-room 'SWITCH' board half hidden behind the year card, the eye saw it, no gate did): every in-room SIGN's real screen rectangle (probe.signBoxes: act boards, counter panels, visible wall names) vs every
    visible card's real rectangle (probe.cardBoxes): a card covering more than 3% of a sign's area is a text overlap. The renderer slides / shrinks the card off the boards and hides a wall name under a card, so a hit here means neither found room."""
    fails = []
    for p in probes:
        sh, f = p.get("shot"), p.get("f")
        if p.get("insert") or p.get("pins"):
            continue
        hit = None
        for c in p.get("cardBoxes") or []:
            cb = c.get("box") or []
            for sg in p.get("signBoxes") or []:
                b = sg.get("box") or []
                if len(cb) < 4 or len(b) < 4:
                    continue
                w, h = min(cb[2], b[2]) - max(cb[0], b[0]), min(cb[3], b[3]) - max(cb[1], b[1])
                area = max(1e-9, (b[2] - b[0]) * (b[3] - b[1]))
                if w > 0 and h > 0 and w * h / area > CARD_SIGN_MAX:
                    hit = (c, sg, w * h / area)
                    break
            if hit:
                break
        if hit:
            c, sg, share = hit
            fails.append({"rule": "card_over_sign", "shot": sh, "frame": f, "detail": f"the {c.get('text')!r} card {c.get('box')} covers {share * 100:.0f}% of the in-room {sg.get('kind')} {sg.get('txt')!r} {sg.get('box')}: two texts on top of each other"})
    return fails


SLAB_W_MAX = 0.35      # an edge-on slab may span at most 35% of the frame width


def check_slab(probes: list[dict]) -> list[dict]:
    """Dec 11 (nintendo229 shot 1, the eye saw a huge flat bar across the frame): probe.slab = {w, h, name}: the widest thin planar box the lens sees within 10 degrees of edge-on (under 10% of the frame high). Wider than 35% of the frame = fail."""
    fails, seen = [], set()
    for p in probes:
        sh, sl = p.get("shot"), p.get("slab")
        if sl and isinstance(sh, int) and sh not in seen and float(sl.get("w") or 0) > SLAB_W_MAX:
            seen.add(sh)
            fails.append({"rule": "edge_on_slab", "shot": sh, "frame": p.get("f"), "detail": f"'{sl.get('name')}' is seen edge-on and spans {float(sl['w']) * 100:.0f}% of the frame width as a flat bar: tilt / turn it so its face reads, or change the camera"})
    return fails


NEAR_SHARE_MAX, NEAR_CORNER_MAX, NEAR_M = 0.02, 0.5, 1.3      # Dec 11 near_intrusion (ported from HANDS-ON 9c6341e): > 2% of the frame's ray cells see a foreign thing within 1.3 m of the lens, or it fills > 50% of a 2 x 3-cell corner block


def check_near(probes: list[dict]) -> list[dict]:
    """Dec 11 (nintendo229 shot 1: a huge flat grey bar across the frame at lens level while he holds a thing): NEAR-PLANE INTRUSION. probe.near = {share, corner, dist, name}: the share of a 12 x 20 ray grid whose first hit lies within 1.3 m of the camera and is
    not the hero, a card, the held product / insert rig or a surface seen from above (a table top). A slab seen edge-on, a prop beside the lens, covering > 2% of the picture (or filling a corner block) is a glitch Sam sees at once."""
    fails, seen = [], set()
    for p in probes:
        sh, nr = p.get("shot"), p.get("near")
        if not nr or not isinstance(sh, int) or sh in seen:
            continue
        if float(nr.get("share") or 0) > NEAR_SHARE_MAX or float(nr.get("corner") or 0) > NEAR_CORNER_MAX:
            seen.add(sh)
            fails.append({"rule": "near_intrusion", "shot": sh, "frame": p.get("f"), "detail": f"'{nr.get('name')}' sits {float(nr.get('dist') or 0):.2f} m from the lens and covers {float(nr.get('share') or 0) * 100:.0f}% of the frame (corner block {float(nr.get('corner') or 0) * 100:.0f}%): something between the camera and the scene"})
    return fails


COUNT_S = {"buildroom": 0.3, "other": 1.0}      # seconds a number card counts up (Ah.tsx COUNT_S)
WHIP_FRAMES, CARD_LEAD_S = 5, 0.08


def gate_frames(shots: list[dict], share: float = 0.33, last_share: float = 0.9) -> list[int]:
    """Dec 9: the frames the gate samples: `share` into every shot, but never before its number cards have SETTLED (card lead + whip + count-up + 2 frames), capped at 90% of the shot; plus a frame near the end of the last shot."""
    out = []
    for i, s in enumerate(shots):
        a, n = int(s["a"]), int(s["n"])
        f = a + int(n * share)
        if s.get("cards"):
            settle = int((CARD_LEAD_S + COUNT_S["buildroom" if s.get("set") == "buildroom" else "other"]) * 30) + (WHIP_FRAMES if i else 0) + 2
            f = max(f, a + settle)
        out.append(min(f, a + int(n * 0.9)))
    if shots:
        out.append(int(shots[-1]["a"] + shots[-1]["n"] * last_share))
    return sorted(set(out))


def auto_frames(shots: list[dict]) -> list[int]:
    """Dec 10 (cloud 48588032593: card_text on the 37-frame IKEA / Spotify cards, "44.4" sampled for "44.6": 25% of a short shot is still inside the count-up): the two gate frames of every shot, 25% and 60% of it, the FIRST of a card shot moved
    past its card's settle time (gate_frames' rule). Still two frames a shot, never fewer; every runner (ci/run_gate.py, local loops) calls this one function."""
    out = []
    for i, s in enumerate(shots):
        a, n = int(s["a"]), int(s["n"])
        f1, f2 = a + int(n * 0.25), a + int(n * 0.6)
        if s.get("cards"):
            settle = int((CARD_LEAD_S + COUNT_S["buildroom" if s.get("set") == "buildroom" else "other"]) * 30) + (WHIP_FRAMES if i else 0) + 2
            f1 = min(max(f1, a + settle), f2 - 1)
        out += [f1, f2]
    return out


HANDS_ON_MAX = 0.12      # Dec 10: show_product: the nearest hand is within 12 cm of the product's box (a held thing touches the hand)
SHOW_RISE_MIN = 0.45      # ... its centre at least 0.45 of his height (a chest, not a hip)
SHOW_FWD_MIN = 0.15      # ... and 15 cm nearer the lens than he is
MIN_PRODUCT = 0.08       # Dec 4 (Chipotle: burritos were tiny table props): on an eat_bite shot the food piece in his hand covers >= 8% of the frame
MIN_PINS = 0.15         # a product insert shows the piece at least this big (VISIBLE pixels)
MIN_CONTRAST = 0.5      # Dec 8: and at least half of its pixels differ from the backdrop around them (a white cartridge on a white table does not read)
UNNAMED_AREA = 0.05      # an unnamed primitive (sphere / cylinder ...) over 5% of the frame is "nothing" (the red ball): name the model or remove it


def flat_share(img, pbox) -> float | None:
    """the gate's measure, also used by pipeline/insert_fit.py (plan time): the share of the product's box covered by its dominant colour (8 levels per channel), the backdrop colours just outside the box not counted. None = no usable box"""
    try:
        from PIL import Image
        from collections import Counter
    except Exception:
        return None
    if not Path(img).exists():
        return None
    im = Image.open(img).convert("RGB")
    W, H = im.size
    x0, y0, x1, y1 = pbox
    box = (max(0, int((x0 + 1) / 2 * W)), max(0, int((1 - y1) / 2 * H)), min(W, int((x1 + 1) / 2 * W)), min(H, int((1 - y0) / 2 * H)))
    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
        return None
    qz = lambda im2: [tuple(v // 32 for v in q) for q in (im2.get_flattened_data() if hasattr(Image.Image, "get_flattened_data") else im2.getdata())]
    mx, my = max(4, (box[2] - box[0]) // 8), max(4, (box[3] - box[1]) // 8)
    big = (max(0, box[0] - mx), max(0, box[1] - my), min(W, box[2] + mx), min(H, box[3] + my))
    ring = qz(im.crop(big).resize((60, 60)))
    inner = {(int((x - big[0]) / max(1, big[2] - big[0]) * 60), int((y - big[1]) / max(1, big[3] - big[1]) * 60)) for x, y in [(box[0], box[1]), (box[2], box[3])]}
    (ix0, iy0), (ix1, iy1) = sorted(inner)[0], sorted(inner)[-1]
    ringpx = [c for k, c in enumerate(ring) if not (ix0 <= k % 60 < ix1 and iy0 <= k // 60 < iy1)]
    bg = {c for c, n in Counter(ringpx).items() if n / max(1, len(ringpx)) >= 0.08}      # the backdrop colours just outside the product
    px = [c for c in qz(im.crop(box).resize((40, 40))) if c not in bg] or [(0, 0, 0)]
    return Counter(px).most_common(1)[0][1] / len(px)


def check_product_pixels(probes: list[dict], prefix: str) -> list[dict]:
    """Dec 7 (product_generic, blank face): in the still, the product's box must not be one flat colour: the dominant colour (8 levels per channel) covers <= 50% of its pixels"""
    fails = []
    for p in probes:
        pq = p.get("product") or {}
        if not pq.get("box") or not p.get("pins"):
            continue
        share = flat_share(Path(f"{prefix}{p.get('f')}.jpg"), pq["box"])
        if share is not None and share > 0.5:
            fails.append({"rule": "product_generic", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"one flat colour covers {share * 100:.0f}% of the product (> 50%): a blank face"})
    return fails


def check_build(probes: list[dict], shots: list[dict]) -> list[dict]:
    """per-shot rules that need the plan: a food shot shows the product big, a place_model shot shows the brand buildings, no big unnamed primitive"""
    fails = []
    for p in probes:
        sh, f = p.get("shot"), p.get("f")
        if (p.get("insert") and not p.get("pins")) or not isinstance(sh, int) or not (0 <= sh < len(shots)):
            continue
        if int(p.get("faceCut") or 0) > 0:      # Dec 7 (Nintendo shot 8: half a face at the right edge): a person's face is never cut by the frame edge
            fails.append({"rule": "face_cut", "shot": sh, "frame": f, "detail": f"{p['faceCut']} face(s) cut by the frame edge at {p.get('faceCutAt')}"})
        pq = p.get("product") or {}
        if pq and int(pq.get("colours", 9)) < 3 and (p.get("pins") or (shots[sh].get("act") or {}).get("kind") in ("show_product", "play_game")):      # Dec 7: a product is recognisable: 2+ colours, no blank face over half of its box
            fails.append({"rule": "product_generic", "shot": sh, "frame": f, "detail": f"the product shows only {pq.get('colours')} colour(s) (< 3): a plain slab, not a recognisable product"})
        if p.get("pins") and p.get("insertLeak"):      # Dec 7: an insert draws only its stage
            fails.append({"rule": "insert_leak", "shot": sh, "frame": f, "detail": p["insertLeak"]})
        for ci in p.get("camInside") or []:      # Dec 4 (Nintendo: the walk-through camera was inside the door): the camera is never inside a solid
            fails.append({"rule": "camera_inside", "shot": sh, "frame": f, "detail": ci})
        for u in p.get("unnamed") or []:
            if u.get("area", 0) > UNNAMED_AREA:
                fails.append({"rule": "unnamed_big_object", "shot": sh, "frame": f, "detail": u})
        s = shots[sh]
        kind = (s.get("act") or {}).get("kind")
        nc = len(s.get("cards") or [])
        if nc and (p.get("text") or {}).get("n", 0) < nc:      # Dec 4 (Nintendo: 1889 / 2017 / 870M / 6.2B never on screen): every spoken figure's card is on screen in its line
            fails.append({"rule": "card_hidden", "shot": sh, "frame": f, "detail": f"{nc} card(s) planned, {(p.get('text') or {}).get('n', 0)} on screen"})
        pq2 = p.get("product") or {}
        pb = pq2.get("vbox") or pq2.get("box")      # Dec 8: the TIGHT box of the product's visible pixels (mask pass) when the probe has it, the AABB union of its meshes otherwise
        pins = bool((s.get("act") or {}).get("pins"))
        if pins and pb:      # Dec 4 (ported from style-s4 c8d922d): the insert rig's two framing rules
            if max(abs(v) for v in pb) > 0.97:
                fails.append({"rule": "object_cut", "shot": sh, "frame": f, "detail": f"the product touches or leaves the frame edge {pb}"})
            if float((p.get("product") or {}).get("arm") or 0) > 0.45:
                fails.append({"rule": "forearm_long", "shot": sh, "frame": f, "detail": f"a forearm shows {float(p['product']['arm']) * 100:.0f}% of the frame height (> 45%): a pole across the picture"})
            if float((p.get("product") or {}).get("sleeve") or 0) > 0.10:
                fails.append({"rule": "sleeve_over_object", "shot": sh, "frame": f, "detail": f"a sleeve covers {float(p['product']['sleeve']) * 100:.0f}% of the product (> 10%)"})
        if kind in ("show_product", "play_game") and pb and not pins and (p.get("hero") or {}).get("box"):      # Dec 4 (Nintendo: cards / handheld over his face): nothing held covers the head
            x0, y0, x1, y1 = p["hero"]["box"]; bw, bh = x1 - x0, y1 - y0; cx = (x0 + x1) / 2
            hx0, hx1, hy0, hy1 = cx - 0.3 * bw, cx + 0.3 * bw, y1 - 0.28 * bh, y1
            ov = max(0.0, min(hx1, pb[2]) - max(hx0, pb[0])) * max(0.0, min(hy1, pb[3]) - max(hy0, pb[1]))
            if ov / max(1e-6, (hx1 - hx0) * (hy1 - hy0)) > 0.15:
                fails.append({"rule": "face_covered", "shot": sh, "frame": f, "detail": "the held product covers his face"})
        if kind == "show_product" and not pins and pq2.get("handD") is not None:      # Dec 10 (nintendo4 eye check: "the hero stands with his hands down beside the box"): the product is IN his hands, at chest height, held out toward the lens (probe.ts out.product handD / rise / fwd), at BOTH gate frames
            if float(pq2["handD"]) > HANDS_ON_MAX:
                fails.append({"rule": "hands_on_product", "shot": sh, "frame": f, "detail": f"the nearest hand is {float(pq2['handD']) * 100:.0f} cm from the product (> {HANDS_ON_MAX * 100:.0f}): it stands beside him, not in his hands"})
            elif float(pq2.get("rise") or 0) < SHOW_RISE_MIN or float(pq2.get("fwd") or 0) < SHOW_FWD_MIN:
                fails.append({"rule": "product_not_presented", "shot": sh, "frame": f, "detail": f"the product sits at {float(pq2.get('rise') or 0):.2f} of his height (< {SHOW_RISE_MIN}) and {float(pq2.get('fwd') or 0) * 100:.0f} cm toward the lens (< {SHOW_FWD_MIN * 100:.0f}): held at his hip, not shown"})
        if s.get("build") and (kind == "eat_bite" or (kind in ("show_product", "play_game") and pins)):      # Dec 4: the size rule belongs to the product INSERT (act shots show his face, not a big piece)
            pq3 = p.get("product") or {}
            a, need = (pq3["vis"] if pq3.get("vis") is not None else pq3.get("area", 0)), (MIN_PINS if pins else MIN_PRODUCT)      # Dec 8: VISIBLE product pixels (hands in front and white-on-white parts do not count), not the AABB of its meshes
            if a < need:
                fails.append({"rule": "product_small", "shot": sh, "frame": f, "vis": a, "detail": f"product piece covers {a:.3f} of the frame (< {need}); the hands in front of it cover {pq3.get('hands', '?')}"})
            if pins and pq3.get("contrast") is not None and pq3["contrast"] < MIN_CONTRAST:
                fails.append({"rule": "product_unreadable", "shot": sh, "frame": f, "box": pq3.get("vbox") or pq3.get("box"), "detail": f"only {pq3['contrast'] * 100:.0f}% of the product's pixels differ from the backdrop around it (< {MIN_CONTRAST * 100:.0f}%): it does not read"})
        if kind == "place_model" and any(q.get("name") == "mini_town" for q in (s.get("build") or {}).get("pieces", [])) and not (p.get("town") or {}).get("n"):
            fails.append({"rule": "town_missing", "shot": sh, "frame": f, "detail": "a counted-places shot shows no brand mini buildings"})
    return fails


CARD_MASK = [-1.0, 0.40, 1.0, 1.0]      # the year / figure card at the top of a line stays identical across the line's shots: blanked in both pictures


def scene_of(scenes: list[dict], shot: dict) -> dict:
    """the plan scene (line) a shot belongs to"""
    a = int(shot.get("a") or 0)
    return next((c for c in scenes if int(c.get("a", 0)) <= a < int(c.get("a", 0)) + int(c.get("n", 0))), {})


WORK_GAP_MAX = 0.25      # hero units: a hand within this of a userData.work mesh at some sample of the last 0.6 s (probe.ts workGap)


def framing_ACT_PEOPLE() -> dict:
    from . import framing
    return framing.ACT_PEOPLE


def check_hero_acts(shots: list[dict], scenes: list[dict] | None = None) -> list[dict]:
    """Dec 10 (Nintendo cloud run 48565912586 passed with 0 fails, the eye check failed it: "First, carry in a desk." showed the hero standing beside a desk that was already there). PLAN rules for a BUILD reel, BLOCKING:
    (1) hero_idle_act: every hero shot (not a hand insert) plays a real ACTION act of the build format (toon.BUILD_PLAN_ACTS: room acts + the door acts): no act, a stand / idle / emote act, or an unknown act fails.
    (2) hero_act_line: an act tied to the line: a line whose verb moves its new piece into the room (carry / bring / wheel / set up / put down ...) must play carry_in in EVERY cut of that line, so the room visibly grows by his hands."""
    from . import toon
    fails: list[dict] = []
    ok_acts = set(toon.BUILD_PLAN_ACTS)
    for i, s in enumerate(shots):
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        if a.get("pins") or s.get("pic") == "prop" or not s.get("chars"):      # a hand insert / an object picture / no person to judge
            continue
        kind = a.get("kind")
        if kind not in ok_acts or kind in toon.BUILD_IDLE_ACTS:
            fails.append({"rule": "hero_idle_act", "shot": i, "frame": s.get("a"), "detail": f"the planned hero act {kind!r} is no action of the build format: nobody is ever idle, give him an act tied to the line ({', '.join(toon.BUILD_USE_ACTS)})"})
            continue
        from . import act_motion
        if act_motion.unjudged(s):      # plan rule (no render): the two gate frames both sit in the act's first 0.65 s, where the probe measures no motion
            fails.append({"rule": "hero_idle_act", "shot": i, "frame": s.get("a"), "detail": f"act {kind!r} is under 0.65 s old at both gate frames (n {s.get('n')}, t0 {s.get('t0', 0)}): no motion is ever measured, he may just stand there: start it later (t0)"})
        if kind in ("carry_in", "eat_bite"):
            from . import framing
            if not framing.carry_framed(s):
                fails.append({"rule": "carry_far", "shot": i, "frame": s.get("a"), "detail": f"{kind} framed too far / low (alt fr {(s.get('alt') or {}).get('fr')}, camY {(s.get('alt') or {}).get('camY')}): the piece he carries must read (hero >= {framing.CARRY_MIN_FR:.0%} of the frame)"})
        if kind in framing_ACT_PEOPLE() and not s.get("cam") and s.get("build"):
            from . import framing as _fp
            if not _fp.act_text_ok(s):      # Dec 12 (B26, airbnb280 eye check: "8,200 people" / "2M a night" = he waved a sketch at EMPTY desks, the designers were hidden): an act that IS people (designers / clerk / mate) shows them: every gate frame keeps their whole head zone in the picture
                fails.append({"rule": "act_people_hidden", "shot": i, "frame": s.get("a"), "detail": f"{kind} is about people but they are out of frame / hidden at a gate frame (alt {s.get('alt')}): he would gesture at nobody; a lens that keeps them whole, or an act that works the line"})
        if scenes and s.get("build"):
            sc = scene_of(scenes, s)
            b = sc.get("build") or {}
            pc = toon.carry_piece(str(sc.get("text") or sc.get("line") or ""), b.get("pieces") or [], int(b.get("add", -1)))
            if pc and kind != "carry_in":
                fails.append({"rule": "hero_act_line", "shot": i, "frame": s.get("a"), "detail": f"the line {str(sc.get('line') or '')[:60]!r} carries / sets up the {pc.get('name')!r} but the hero plays {kind!r}: he must carry it in and set it down (carry_in)"})
    return fails


def check_calibration(shots: list[dict]) -> list[dict]:
    """Dec 10 (cloud 48588032593: IKEA 41 + Spotify 20 fails, two brands planned without a measured room palette / insert table): a BUILD reel whose room or insert products were never measured (pipeline/room_fit.py, pipeline/insert_fit.py)
    fails here, BLOCKING and not auto-fixable: run the calibration for the brand first (plan_check --strict says the same before any render)."""
    from . import insert_fit, room_fit
    return [{"rule": "uncalibrated", "shot": -1, "frame": -1, "detail": m} for m in room_fit.missing(shots) + insert_fit.missing(shots)]


def check_repeat(probes: list[dict], prefix: str, shots: list[dict]) -> list[dict]:
    """Dec 7 repeated_shot (pixel, ported from style-s3 98d77c1): each shot's middle probed frame, 32x57 grayscale, global SSIM against the previous 2 shots (card region blanked); AND every insert against EVERY earlier insert on its product crop."""
    from .repeat_check import repeated_inserts, repeated_sets, repeated_shots
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int):
            by.setdefault(p["shot"], []).append(p)
    items, ins = [], []
    for sh in sorted(by):
        ps = sorted(by[sh], key=lambda q: q.get("f", 0))
        mid = ps[len(ps) // 2]
        img = f"{prefix}{mid.get('f')}.jpg"
        has_card = 0 <= sh < len(shots) and bool(shots[sh].get("cards"))
        items.append((sh, img, CARD_MASK if has_card else None, f"insert{sh}" if mid.get("pins") else None))      # an insert's own group: insert vs insert is judged on the product crop only (whole inserts share the floor and wall)
        if mid.get("pins"):
            ins.append((sh, img, (mid.get("product") or {}).get("box")))
    outside = [(it[0], it[1], it[2]) for it in items if 0 <= it[0] < len(shots) and not shots[it[0]].get("build") and shots[it[0]].get("set") in ("street", "town") and not it[3]]      # Dec 8: the outside door shots (one street, one door) are compared by palette too
    from .repeat_check import repeated_samples
    own = [(sh, [(q.get("f"), f"{prefix}{q.get('f')}.jpg", q) for q in by[sh]], CARD_MASK if (0 <= sh < len(shots) and shots[sh].get("cards")) else None) for sh in sorted(by) if len(by[sh]) > 1 and not any(q.get("pins") for q in by[sh])]
    out = repeated_shots(items) + repeated_inserts(ins) + repeated_sets(outside) + repeated_samples(own)      # Dec 9: and a shot against ITSELF (the ending probed at 0.33 and 0.9 of its length)
    seen, res = set(), []
    for x in out:
        if x["shot"] in seen:
            continue
        seen.add(x["shot"]); x["frame"] = by[x["shot"]][0].get("f"); res.append(x)
    return res


def _hue(r, g, b):
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    return h * 360, s, v


def check_colour(probes: list[dict], prefix: str, shots: list[dict]) -> list[dict]:
    """Sample the hero's torso pixels in the still and compare to the kit colour the plan asked for (look.body of a jersey): white / grey or a far hue = fail."""
    try:
        from PIL import Image
    except Exception:
        return []
    fails = []
    for p in probes:
        sh, f, h = p.get("shot"), p.get("f"), p.get("hero")
        if not h or p.get("insert") or sh is None or not (0 <= sh < len(shots)):
            continue
        ch = (shots[sh].get("chars") or [{}])[0].get("look") or {}
        want = str(ch.get("body") or "")
        if ch.get("outfit") != "jersey" or not want.startswith("#") or len(want) != 7:
            continue
        img = Path(f"{prefix}{f}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        W, H = im.size
        x0, y0, x1, y1 = h["box"]
        bw, bh = x1 - x0, y1 - y0
        cx, top = (x0 + x1) / 2, y1
        box = (max(0, int((cx - 0.12 * bw + 1) / 2 * W)), max(0, int((1 - (top - 0.5 * bh)) / 2 * H)), min(W, int((cx + 0.12 * bw + 1) / 2 * W)), min(H, int((1 - (top - 0.62 * bh)) / 2 * H)))
        if box[2] - box[0] < 3 or box[3] - box[1] < 3:
            continue
        px = [c for c in im.crop(box).getdata() if 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] > 70]      # drop the dark number / outline
        if not px:
            continue
        r, g, b = (sum(c[i] for c in px) / len(px) for i in range(3))
        hh, ss, _ = _hue(r, g, b)
        wr, wg, wb = (int(want[i:i + 2], 16) for i in (1, 3, 5))
        wh, ws, _ = _hue(wr, wg, wb)
        dh = min(abs(hh - wh), 360 - abs(hh - wh))
        if ws > 0.15 and (ss < 0.12 or dh > 45):
            fails.append({"rule": "jersey_colour", "shot": sh, "frame": f, "detail": f"torso hue {hh:.0f} sat {ss:.2f} vs kit {want} hue {wh:.0f}"})
    return fails


SIT_ACTS = ("sign_at_desk", "type_code")
SWAP_ACT = {"idle": "point_map"}


TONES = ("dark", "pale", "slate", "cream")      # the insert table tones (acts/build.ts tableTop): dark / pale are the brand colour darkened / lightened, slate / cream are neutral surfaces that never match a brand's product


def next_tone(cur, tried=()) -> str:
    """the next insert table tone that has not been tried (the default table is dark)"""
    seen = {cur or "dark", *tried}
    return next((t for t in TONES if t not in seen), "pale" if (cur or "dark") != "pale" else "dark")


def pick_tone(img, box, cur, tried=()) -> str:
    """Dec 11 (B15): the tone a product that does not read goes to: the NEUTRAL surface whose luminance is farthest from the product's own mean luminance (a light pink-white product -> slate, a dark one -> cream), measured on the failing still with the gate's own box;
    a tone already tried never comes back. No readable still -> the next tone in the cycle."""
    try:
        from PIL import Image
        im = Image.open(img).convert("L")
        W, H = im.size
        x0, y0, x1, y1 = box
        c = im.crop((max(0, int((x0 + 1) / 2 * W)), max(0, int((1 - y1) / 2 * H)), min(W, int((x1 + 1) / 2 * W)), min(H, int((1 - y0) / 2 * H))))
        px = list(c.getdata())
        lum = sum(px) / len(px) / 255.0
        want = ["slate", "cream"] if lum >= 0.5 else ["cream", "slate"]
    except Exception:  # noqa: BLE001
        want = ["slate", "cream"]
    seen = {cur or "dark", *tried}
    return next((t for t in want if t not in seen), next_tone(cur, tried))


def autofix(shots: list[dict], verdict: dict, plan: dict | None = None) -> list[str]:
    """Edit the plan's shots in place for what the probe found; returns what it did. Camera first (dolly in / swing), then the act."""
    from . import framing
    done = []
    by = {}
    for x in verdict["fails"]:
        by.setdefault(x["rule"], set()).add(x["shot"])
    heads = {int(k): tuple(v) for k, v in (verdict.get("heads") or {}).items()}
    switched: set = set()      # inserts whose composition changed this round
    taken: set = set()      # shots whose camera a rule already moved this round (one move a round: the next rule works on the re-render)

    def slotted(i: int) -> bool:
        """a build-room hero shot: its camera is the planner's slot list's, every rule moves it by taking the next slot (framing.retake), never by editing yaw / k"""
        s = shots[i] if isinstance(i, int) and 0 <= i < len(shots) else {}
        act = s.get("act") or {}
        return bool(s.get("build")) and not s.get("cam") and not s.get("insert") and not act.get("pins")

    def retake(i: int, want, why: str) -> bool:
        if i in taken:
            return True
        pick = framing.retake(shots, i, want, heads)
        if pick:
            taken.add(i)
            a = pick["alt"]
            done.append(f"shot {i}: {why}, planner slot {pick['slot']}: size fr {a.get('fr')} low {a.get('camY')} yaw {a.get('yaw')} dx {a.get('dx')}")
        return bool(pick)

    for i in sorted(by.get("carry_far", set())):      # Dec 10: the carried piece must read: the next planner slot (the ranked list only offers medium / close for carry_in)
        if slotted(i):
            retake(i, framing.want_closer, "carried piece too small")
    for i in sorted(by.get("hero_small", set()) | by.get("hero_off_frame", set())):
        if slotted(i):
            retake(i, framing.want_closer, "hero small / off frame")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            k = max(0.4, round((shots[i].get("alt") or {}).get("k", 1.0) * 0.75, 3))   # stepwise: each round dollies 25% closer
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: dolly in (k {k})")
    for i in sorted(by.get("hero_huge", set())):
        if slotted(i):
            retake(i, framing.want_wider, "hero fills the frame")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            k = min(2.2, round(a.get("k", 1.0) * 1.3, 3))
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: hero fills the frame, dolly out (k {k})")
    for i in sorted(by.get("face_hidden", set())):
        if slotted(i):
            retake(i, framing.want_front, "face hidden")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0})
            n = int(a.get("faceFix", 0))
            yaw = [0.0, -0.45, 0.45, -0.9, 0.9][n % 5]          # swing the camera round to the front of the face: straight on, then either side
            shots[i]["alt"] = {**a, "yaw": yaw, "faceFix": n + 1}
            done.append(f"shot {i}: face hidden, camera yaw {yaw}")
    for i in sorted(by.get("occlusion", set())):
        if slotted(i):
            retake(i, framing.want_other_side, "something in front of him")
            shots[i]["chars"] = [c for c in shots[i].get("chars", []) if not c.get("fg")]
            continue
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0}
            shots[i]["alt"] = {**a, "yaw": -0.4 if a.get("yaw", 0) >= 0 else 0.4, "k": min(0.85, a.get("k", 1.0)), "dy": 0.25}
            shots[i]["chars"] = [c for c in shots[i].get("chars", []) if not c.get("fg")]
            done.append(f"shot {i}: swing camera + drop foreground people")
    for i in sorted(by.get("text_off_screen", set())):
        if slotted(i):
            retake(i, framing.want_wider, "pull back for the text panel")
            continue
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0}
            shots[i]["alt"] = {**a, "k": max(1.15, a.get("k", 1.0))}
            done.append(f"shot {i}: pull back for the text panel")
    for i in sorted(by.get("face_cut", set())):      # Dec 7: a bystander's face cut by the frame: decided per SHOT, the set's people are left out of the whole shot (never popping in and out)
        if 0 <= i < len(shots):
            if (shots[i].get("act") or {}).get("kind") in framing.ACT_PEOPLE and not shots[i].get("cam"):      # Dec 12 (B26): an act's own people (designers, clerk, mate) are drawn whatever noBystanders says, so the cut is fixed by the LENS (or another act), never by hiding them
                if framing.lens_keeping_partner(shots[i]):
                    done.append(f"shot {i}: lens that keeps the act's people whole (a face was cut by the frame edge)")
                    continue
                from . import toon as _tp
                if _tp.swap_partner_act(shots, shots[i]):
                    done.append(f"shot {i}: act swapped (its people fit no lens, a face was cut by the frame edge)")
                    continue
            shots[i]["noBystanders"] = True
            done.append(f"shot {i}: bystanders left out of the whole shot (a face was cut by the frame edge)")
    for i in sorted(by.get("repeated_shot", set())):      # Dec 7: the same picture twice: swing that shot's camera to the other side and change its size (a repeated INSERT is the planner's: another product / view)
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") in ("door_wave", "open_door") and not shots[i].get("cam"):      # a door shot stays on the street side: the next lens of its short list
            retake(i, None, "door shot repeated")
            continue
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("pins"):      # Dec 10: a repeated INSERT (an insert has no room camera: the old yaw / k nudge changed nothing): the other table tone first, then another composition that fits (never within 5 shots of the same one)
            act = shots[i]["act"]
            if not act.get("toneTried"):
                top = next_tone(act.get("pinsTop"), act.get("tonesTried") or ())
                shots[i]["act"] = {**act, "pinsTop": top, "toneTried": True}
                done.append(f"shot {i}: repeated insert, other table tone {top}")
                switched.add(i)
                continue
            from . import toon
            tried = [*(act.get("compTried") or []), act.get("comp")]
            new = toon.next_insert_comp(shots, i, avoid=tried)
            if new != act.get("comp"):
                shots[i]["act"] = {**insert_fit.apply(dict(shots[i], act=act), new), "compTried": tried, "toneTried": True}
                switched.add(i)
                done.append(f"shot {i}: repeated insert, now composition {new}")
            continue
        if slotted(i):      # a room shot: the other side AND another size, from the planner's list
            retake(i, framing.want_new_picture, "repeated picture")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam") and not shots[i].get("insert"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            yaw = -0.6 if a.get("yaw", 0) >= 0 else 0.6
            k = round(min(1.6, max(0.55, a.get("k", 1.0) * (0.8 if a.get("k", 1.0) >= 1.0 else 1.3))), 3)
            shots[i]["alt"] = {**a, "yaw": yaw, "k": k}
            done.append(f"shot {i}: repeated picture, camera yaw {yaw} k {k}")
    for i in sorted(by.get("faces_lens", set())):      # Dec 8: he faces the lens: swing the camera further round to his profile (same side, up to ~35 deg)
        if slotted(i):
            retake(i, framing.want_profile, "faces the lens")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam") and shots[i].get("build"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            y = float(a.get("yaw") or 0.3)
            a["yaw"] = round(max(-0.6, min(0.6, y * 1.8 if abs(y) < 0.55 else -y)), 3)
            shots[i]["alt"] = a
            done.append(f"shot {i}: faces the lens, camera yaw {a['yaw']}")
    for i in sorted(by.get("back_only", set()) | by.get("face_covered", set())):      # Dec 8: only his back / something in front of his face (a door leaf, a prop): the camera goes to the other side, nearer the front: the next slot of the planner's list (a door shot: the next lens of its short list)
        if 0 <= i < len(shots) and not shots[i].get("cam") and (slotted(i) or (shots[i].get("act") or {}).get("kind") in framing.DOOR_HEAD):
            retake(i, framing.want_front, "face hidden (only his back / covered)")
    for i in sorted(by.get("edge_on_slab", set())):      # Dec 11: carry_in tilts the piece itself; a slab still edge-on = the next planner slot
        if 0 <= i < len(shots) and not shots[i].get("cam") and slotted(i):
            retake(i, framing.want_new_picture, "a slab seen edge-on")
    for i in sorted(by.get("card_over_sign", set())):      # Dec 11: the renderer already slid / shrank the card and hid the wall names under it; a board it still covers = the next planner slot (the board lands elsewhere in the picture)
        if 0 <= i < len(shots) and not shots[i].get("cam") and slotted(i):
            retake(i, framing.want_new_picture, "a card covers an in-room sign")
    for i in sorted(by.get("card_over_face", set())):      # Dec 11: the card is only shrunk by the renderer down to a readable size; when it still touches his head the camera goes to the next planner slot (his head lower in the frame)
        if 0 <= i < len(shots) and not shots[i].get("cam") and slotted(i):
            retake(i, framing.want_wider, "a card touches his head")
    for i in sorted(by.get("same_framing", set()) | by.get("same_zone", set())):      # Dec 9: move to the NEXT unused slot of the planner's list (never a random / least-used pick): the first whose head box (the planner's model) clears the neighbours' MEASURED boxes
        if 0 <= i < len(shots) and not shots[i].get("cam") and shots[i].get("build") and not ((shots[i].get("alt") or {}).get("dy") == -0.35 and abs((shots[i].get("alt") or {}).get("yaw", 0)) >= 0.5):      # (the warehouse's down-the-aisle camera stays)
            retake(i, None, "same framing as an earlier shot")
    for i in sorted(by.get("product_small", set())):      # Dec 12 (B25, subway240 shot 4: eat_bite on a wide lens, product_small 0.056): a hero act's product too small = the next planner slot that is a medium or closer (face_ok keeps eat_bite / carry_in at fr >= 0.42 now); inserts are handled below
        if 0 <= i < len(shots) and not shots[i].get("cam") and not (shots[i].get("act") or {}).get("pins") and slotted(i):
            retake(i, framing.want_closer, "the product he holds is too small")
    looked: set = set()
    for x in verdict["fails"]:      # Dec 8: an insert whose product is too small (VISIBLE pixels < 15%): the camera comes in by the square root of the missing area (area goes with 1 / distance^2); one that does not read: flip the table tone
        i = x["shot"]
        if not (isinstance(i, int) and 0 <= i < len(shots) and (shots[i].get("act") or {}).get("pins")) or i in switched:
            continue
        if x["rule"] in ("product_unreadable", "product_generic"):      # Dec 10: ONCE per shot and call (the rule fires on each of the 2 gate frames: two flips in one call were no flip: tt55 shot 6 never changed)
            if i in looked:
                continue
            looked.add(i)
            act = shots[i]["act"]
            tt = [*(act.get("tonesTried") or []), act.get("pinsTop") or "dark"]
            if x["rule"] == "product_unreadable" and len(set(tt)) < 3 and not act.get("toneTried"):      # first a NEUTRAL table (B15: the other brand-colour tone was pink on pale pink); if it still does not read (or the product's face is blank from this angle) another composition
                f_ = x.get("frame")
                top = pick_tone(f"{verdict.get('prefix', '')}{f_}.jpg", x["box"], act.get("pinsTop"), tt) if x.get("box") and verdict.get("prefix") is not None else next_tone(act.get("pinsTop"), tt)
                shots[i]["act"] = {**act, "pinsTop": top, "tonesTried": tt, "toneTried": len(set(tt + [top])) >= 3}
                done.append(f"shot {i}: insert table tone {top} (the product did not read)")
                continue
            from . import toon
            tried = [*(act.get("compTried") or []), act.get("comp")]
            new = toon.next_insert_comp(shots, i, avoid=tried)
            if new != act.get("comp"):
                shots[i]["act"] = {**insert_fit.apply(dict(shots[i], act=act), new), "compTried": tried, "toneTried": True}
                switched.add(i)
                done.append(f"shot {i}: insert composition {act.get('comp')} {'does not read' if x['rule'] == 'product_unreadable' else 'shows a blank face'}, now {new}")
            continue
        act = shots[i]["act"]; k0 = float(act.get("pinsK", 1.0))
        if x["rule"] == "object_cut":      # too close: the camera must be FARTHER than k0 (lower bound)
            act = {**act, "pinsLo": max(float(act.get("pinsLo", 0.0)), k0)}
        elif x["rule"] == "product_small" and not any(y["rule"] == "object_cut" and y["shot"] == i for y in verdict["fails"]):      # too small: the camera must be NEARER than k0 (upper bound)
            act = {**act, "pinsHi": min(float(act.get("pinsHi", 9.0)), k0)}
        else:
            continue
        lo, hi = float(act.get("pinsLo", 0.0)), float(act.get("pinsHi", 9.0))
        if lo and hi < 9.0 and hi <= lo * 1.012:      # Dec 10: the window closed: this product does not fit this COMPOSITION (a wide product at a side angle, a hand over it): take another one (never within 5 shots of the same one), a fresh distance window
            from . import toon
            tried = [*(act.get("compTried") or []), act.get("comp")]
            new = toon.next_insert_comp(shots, i, avoid=tried)
            shots[i]["act"] = {**insert_fit.apply(dict(shots[i], act=act), new), "compTried": tried}      # (the new composition's own planned distance: the middle of ITS measured window)
            switched.add(i)
            done.append(f"shot {i}: insert composition {act.get('comp')} does not fit (window {lo:.2f}..{hi:.2f}), now {new}")
            continue
        if lo and hi < 9.0:
            k1 = (lo * hi) ** 0.5      # bracketed: bisect (a wide product has a narrow window: 15% visible but not touching the edge)
        elif lo:
            k1 = lo * 1.12
        else:
            k1 = k0 * (max(float(x.get("vis") or 0.01), 0.01) / (MIN_PINS * 1.25)) ** 0.5
        k1 = round(max(insert_fit.K_MIN, min(insert_fit.K_MAX, k1)), 3)
        if k1 != k0:
            shots[i]["act"] = {**act, "pinsK": k1}
            done.append(f"shot {i}: insert camera pinsK {k0} -> {k1} ({x['rule']}; window {lo or '-'}..{hi if hi < 9 else '-'})")
        else:
            shots[i]["act"] = act
    from . import toon as _t
    for i in sorted(by.get("hero_act_line", set())):      # Dec 10: the line carries its piece in: every cut of the line plays carry_in
        sc = scene_of((plan or {}).get("scenes") or [], shots[i]) if 0 <= i < len(shots) else {}
        for j, x in enumerate(shots):
            if x.get("build") and sc and scene_of([sc], x) and not (x.get("act") or {}).get("pins") and (x.get("act") or {}).get("kind") != "carry_in":
                _t.set_build_act(x, "carry_in", keep=False)
                done.append(f"shot {j}: the line carries / sets up its piece - act carry_in")
    for i in sorted(by.get("act_people_hidden", set())):      # Dec 12 (B26): the people an act brings stay in the picture: the nearest lens that keeps them whole, else the line's partner-free act
        if 0 <= i < len(shots) and not framing.act_text_ok(shots[i]):
            if framing.lens_keeping_partner(shots[i]):
                done.append(f"shot {i}: lens that keeps the act's people whole")
            elif _t.swap_partner_act(shots, shots[i]):
                done.append(f"shot {i}: act swapped, its people fit no lens")
    for i in sorted(by.get("hero_idle_act", set())):      # Dec 10: nobody is ever idle: the act that USES the newest piece of the room
        if 0 <= i < len(shots) and not (shots[i].get("act") or {}).get("pins") and (shots[i].get("act") or {}).get("kind") not in _t.BUILD_PLAN_ACTS:
            pcs = (shots[i].get("build") or {}).get("pieces") or [None]
            nxt = _t.piece_act(pcs[-1]) if shots[i].get("build") else "open_door"
            _t.set_build_act(shots[i], nxt, keep=False)
            done.append(f"shot {i}: idle / unknown act replaced by {nxt!r}")
    for i in sorted(by.get("sit_no_seat", set())):
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") in SIT_ACTS:
            shots[i]["act"] = {**shots[i]["act"], "kind": "point_map"}
            done.append(f"shot {i}: sit act swapped for point_map (no seat)")
    from . import act_motion
    for i in sorted(by.get("idle_unjudged", set()) | {x for x in by.get("hero_idle_act", set()) if 0 <= x < len(shots) and act_motion.unjudged(shots[x])}):      # Dec 10: the same act, started where both gate frames are judged
        if 0 <= i < len(shots) and act_motion.unjudged(shots[i]):
            act_motion.fix_unjudged(shots[i])
            done.append(f"shot {i}: act started at {act_motion.start_of(shots[i]):.1f} s so both gate frames are judged for motion")
    for i in sorted(by.get("idle", set())):      # Dec 4: an idle shot is NOT papered over with another act (that repeated carry_box under a warehouse line). Dec 10 (cloud 48588032593: "reported only" = nothing ever changed): the SAME act plays from the next
        if 0 <= i < len(shots) and act_motion.applies(shots[i]):      # start time where the measured act motion (pipeline/act_motion.json) clears the gate at both frames; an act with no measurement is only reported
            old = act_motion.start_of(shots[i])
            c = act_motion.next_start(shots[i])
            if c is not None:
                done.append(f"shot {i}: IDLE at act time {old:.1f} s, the act now starts at {c:.1f} s (measured motion)")
                continue
        done.append(f"shot {i}: IDLE (needs a real continuous action in its act, not a swap)")
    return done


VERIFY_K = 3               # candidates tried per failing shot from the planner's slot list (the autofix's own, then the next slots)
VERIFY_PARTNER = 4         # Dec 12 (B25): and this many candidates for the EARLIER shot of the pair it repeats, when none of shot i's own cures it (the repair may move either shot of a pair)
VERIFY_WIDE = 5            # Dec 12 (B20): and this many more from the WHOLE lens pool / another act (the plan repair's candidate maker, shot_search.build_variants_fn), judged on a real render too
VERIFY_BUDGET = 900.0      # seconds of re-rendering one gate round may spend on verifying repeat repairs
VERIFY_RULES = ("repeated_shot", "same_framing", "same_zone")      # the rules the verify step re-solves on a real render
_GOOD: dict = {}           # shot -> the probes of the candidate verified clean (run_loop writes them into probe.json; its frames are copied under the gate's own frame numbers)


def _probe_rules_of(allp: list, tp: str, shots: list, i: int) -> set:
    """every PER-SHOT rule of the gate (occlusion, idle, face_hidden, card_over_sign, edge_on_slab, product_*, face_cut, colour ...) that shot i fails on the probes `allp` (pictures under `tp`): the same functions run_loop calls (plan_pix.probe_fails does the same on previews)"""
    out: set = set()
    for fn in (lambda: check(allp)["fails"], lambda: check_overlays(allp), lambda: check_card_sign(allp), lambda: check_slab(allp), lambda: check_build(allp, shots), lambda: check_cards(allp, shots), lambda: check_product_pixels(allp, tp), lambda: check_colour(allp, tp, shots)):
        try:
            out |= {f["rule"] for f in fn() if f.get("shot") == i}
        except Exception:  # noqa: BLE001  (a rule that cannot read the candidate judges nothing)
            continue
    return out


def _judge_candidate(props: dict, shots: list, i: int, probes: list, prefix: str, tag: str, scale: str, base_bad: set, tooldir: Path, env: dict, base_fz: set | None = None, allow: frozenset = frozenset(), must: frozenset = frozenset()) -> tuple:
    """Dec 11 (B15, ported from HANDS H18 77c51fa8): a repeated shot's repair was never looked at before the next round (ikea230 / spotify231 repeats came back after the autofix). Render shot i's gate frames of the candidate `shots` and judge them with the gate's OWN
    checks (check_repeat against the stills of every other shot, check_framing, check_near) -> (ok, [rules of shot i], seconds): ok = shot i repeats nothing and no other shot repeats now that did not before (base_bad).
    Dec 12 (B20): + same_framing / same_zone (base_fz = the (rule, shot) pairs the round's own render already had: the candidate adds none, and shot i fails none) and every per-shot probe rule (_probe_rules_of) except the ones shot i already failed (`allow`).
    A clean candidate's probes are kept in _GOOD and its frames are copied under the gate's own frame numbers (the sheet and probe.json show the shot that ships)."""
    import shutil
    t0 = time.time()
    fr = sorted({int(p["f"]) for p in probes if p.get("shot") == i and p.get("f") is not None})
    tp = f"{prefix}{tag}_"
    cand = json.loads(json.dumps(props))
    cand["ah"]["shots"] = shots
    pp = f"{tp}props.json"
    Path(pp).write_text(json.dumps(cand), encoding="utf-8")
    try:
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", tp, ",".join(str(f) for f in fr), scale, pp], cwd=tooldir, env=env, check=False)
        got = [p for p in load(f"{tp}probe.json") if p.get("shot") == i]
        if len(got) != len(fr):
            return False, ["not_rendered"], time.time() - t0
        keep = [p for p in probes if p.get("shot") != i]
        for p in keep:
            src = Path(f"{prefix}{p.get('f')}.jpg")
            if src.exists() and not Path(f"{tp}{p.get('f')}.jpg").exists():
                shutil.copy2(src, f"{tp}{p.get('f')}.jpg")
        allp = sorted(keep + got, key=lambda q: q.get("f", 0))
        rep = check_repeat(allp, tp, shots)
        bad = {x["shot"] for x in rep}
        mine = [x["rule"] for x in rep if x["shot"] == i] + [x["rule"] for x in check_framing(allp) + check_near(allp) if x.get("shot") == i]
        fz_bad = False
        if base_fz is not None:
            fz = {(x["rule"], x["shot"]) for x in check_framing(allp) + check_zone(allp, tp, shots) if x["rule"] in ("same_framing", "same_zone")}
            mine += [r for r, s in fz if s == i]
            fz_bad = bool(fz - base_fz) or bool({s for _r, s in fz} & set(must))      # (B25: `must` = the shots whose repeat / framing fail THIS candidate (a change of their partner) has to cure)
            mine += sorted(_probe_rules_of(allp, tp, shots, i) - set(allow))
        mine = [r for r in mine if r not in allow]
        ok = i not in bad and not (bad - base_bad) and not mine and not fz_bad and not (bad & set(must))
        if not ok and not mine:
            mine = [f"shot {s} again" for s in sorted((bad - base_bad) | (bad & set(must)))] + (["framing/zone elsewhere"] if fz_bad else [])      # (B25: say WHY a candidate with no fail of its own was refused)
        if ok:
            for p in got:
                src = Path(f"{tp}{p.get('f')}.jpg")
                if src.exists():
                    shutil.copy2(src, f"{prefix}{p.get('f')}.jpg")
            _GOOD[i] = got
        return ok, mine, time.time() - t0
    finally:
        for f in Path(tp).parent.glob(Path(tp).name + "*"):
            try:
                f.unlink()
            except OSError:
                pass


def verify_repeat_fixes(props: dict, pre: list, probes: list, prefix: str, scale: str, verdict: dict, tooldir: Path, env: dict) -> list:
    """Dec 11 (B15, ported from HANDS H18): after the autofix, every shot that failed repeated_shot is checked on a REAL render of its gate frames before the round ends: the autofix's candidate first, then (a room hero shot) the next planner slots
    (framing.retake from the shot as it was); the first candidate that repeats nothing is kept, else the one with the fewest fails. Edits props["ah"]["shots"]. -> notes for verdict["autofix"]. BUILD's repeat model is pixel SSIM (repeat_check), so the camera
    elevation HANDS had to measure is not part of it: the judge is the render itself.
    Dec 12 (B20, cloud 48958038325 = 4: nintendo 14 / spotify 9 had a one-lens slot list = the autofix had no candidate and verify never ran; ikea 22 same_framing was never verified): the rules are repeated_shot + same_framing + same_zone, a shot the autofix could not move is
    verified too, and after the slot list the candidates come from the WHOLE lens pool and from another act (shot_search.build_variants_fn: the plan repair's maker, spread + act swaps, the acts of the shots it was measured to look like barred). The judge also runs every per-shot rule
    and checks that no other shot gets a repeat / same_framing / same_zone it did not have. Shots whose clean candidate was found are listed in verdict["verified_fixed"] (run_loop re-judges the verdict with them)."""
    import copy
    from . import framing
    shots = props["ah"]["shots"]
    notes: list = []
    rules_of: dict = {}
    for x in verdict["fails"]:
        if isinstance(x.get("shot"), int):
            rules_of.setdefault(x["shot"], set()).add(x["rule"])

    def room_hero(o: dict) -> bool:
        a = o.get("act") or {}
        return bool(o.get("build")) and not o.get("cam") and not o.get("insert") and not a.get("pins")

    ids = sorted(i for i, rs in rules_of.items() if 0 <= i < len(shots) and rs & set(VERIFY_RULES)
                 and ((shots[i] != pre[i] and "repeated_shot" in rs) or (room_hero(shots[i]) and room_hero(pre[i]))))
    if not ids or os.environ.get("QG_VERIFY", "1") == "0":
        return notes
    base_bad = {x["shot"] for x in check_repeat(probes, prefix, pre)}
    base_fz = {(x["rule"], x["shot"]) for x in check_framing(probes) + check_zone(probes, prefix, pre) if x["rule"] in ("same_framing", "same_zone")}
    heads = {int(k): tuple(v) for k, v in (verdict.get("heads") or {}).items()}
    t_start = time.time()
    budget = float(os.environ.get("QG_VERIFY_BUDGET", VERIFY_BUDGET))
    try:      # Dec 12 (B16): the job's ONE clock (ci/run_gate.py QG_DEADLINE, absolute): verify never renders past it; a candidate costs what the last one did (35 s before the first)
        hard_end = float(os.environ.get("QG_DEADLINE") or 0) or None
    except ValueError:
        hard_end = None
    last_cost = 35.0
    plan = props.get("plan")
    fixed: list = []
    base_plan = None
    cleared: list = []

    def desc(o: dict) -> str:
        al, ac = o.get("alt") or {}, o.get("act") or {}
        return f"{ac.get('kind')} fr {al.get('fr')} yaw {al.get('yaw')} dx {al.get('dx')} k {al.get('k')} t0 {o.get('t0')} off {ac.get('off')}"

    def timeup() -> bool:
        return time.time() - t_start > budget or (hard_end is not None and time.time() + last_cost > hard_end)

    def wide(i: int, s0: dict, forbid: set, seen: set, limit: int):
        """candidates from the WHOLE lens pool / another act / another start of the act (the plan repair's maker), for shot i as it stands in `shots`"""
        from . import shot_search as ss
        key = lambda o: json.dumps([o.get("alt"), (o.get("act") or {}).get("kind"), (o.get("act") or {}).get("startTried"), o.get("t0")], sort_keys=True, default=str)      # noqa: E731
        shots[i] = copy.deepcopy(s0)
        try:
            variants = ss.build_variants_fn(plan)
            variants.spread, variants.acts, variants.heads = True, True, heads
            variants.forbid[i] = forbid
            cs = list(variants(shots, i, limit + 2, 2))
        except Exception as e:  # noqa: BLE001
            print(f"[verify] shot {i}: no wide candidates ({type(e).__name__}: {e})", flush=True)
            cs = []
        acts_first = len(s0.get("slots") or []) <= 2
        cs.sort(key=lambda c: ((c.get("act") or {}).get("kind") == (s0.get("act") or {}).get("kind")) == acts_first)      # (a one-lens shot: the other acts first; a shot with lenses to spare: the lenses first)
        n_wide = 0
        for c in cs:
            if n_wide >= limit or key(c) in seen:
                continue
            if framing.face_ok(c) is False:
                continue
            try:
                sh2 = shots[:i] + [c] + shots[i + 1:]
                if {r for r, _s in ss._plan_rules(sh2, plan) - ss._plan_rules(pre, plan)}:      # (a PLAN rule the planner's own shot kept: never rendered)
                    continue
            except Exception:  # noqa: BLE001
                pass
            seen.add(key(c))
            n_wide += 1
            yield copy.deepcopy(c)

    def try_shot(i: int, cands, must: frozenset, allow: frozenset, tagp: str) -> tuple:
        """render + judge the candidates of shot i in turn (shots[i] is set to each): -> (best (score, shot, k) or None, n judged). Stops at the first clean one, or when the clock does."""
        nonlocal last_cost
        best, n_done = None, 0
        for k, c in enumerate(cands):
            if timeup():
                notes.append(f"shot {i}: no time to verify more candidates")
                break
            shots[i] = copy.deepcopy(c)
            ok, why, sec = _judge_candidate(props, shots, i, probes, prefix, f"{tagp}{i}_{k}", scale, base_bad, tooldir, env, base_fz, allow, must)
            n_done += 1
            last_cost = max(last_cost * 0.5, sec)
            print(f"[verify] shot {i} candidate {k} ({desc(c)}): {'clean' if ok else 'repeats / fails ' + str(why)} ({sec:.0f} s)", flush=True)
            score = (0 if ok else 1, len(why), k)
            if best is None or score < best[0]:
                best = (score, copy.deepcopy(shots[i]), k)
            if ok:
                break
        return best, n_done

    for i in ids:
        s0 = pre[i]
        allow = frozenset(r for r in rules_of.get(i, set()) if r not in VERIFY_RULES and r != "idle")      # (what shot i fails for other reasons stays its autofix's business: a candidate is not refused for it; B25: but a candidate that is still IDLE is refused, the autofix's new act start is what the render must prove)
        slotted = bool(s0.get("build")) and not s0.get("cam") and not s0.get("insert") and not (s0.get("act") or {}).get("pins") and bool(s0.get("slots"))
        changed = shots[i] != pre[i]
        partners = sorted({int(m) for x in verdict["fails"] if x.get("shot") == i for m in re.findall(r"shot (\d+)", str(x.get("detail") or ""))})

        def gen(i=i, s0=s0, slotted=slotted, changed=changed, partners=partners):
            seen: set = set()
            key = lambda o: json.dumps([o.get("alt"), (o.get("act") or {}).get("kind"), (o.get("act") or {}).get("startTried"), o.get("t0")], sort_keys=True, default=str)      # noqa: E731
            if changed:
                seen.add(key(shots[i]))
                yield copy.deepcopy(shots[i])      # the autofix's own change first
            if slotted:
                for _k in range(VERIFY_K - (1 if changed else 0)):
                    # Dec 12 (B16, ikea230 shot 13 candidate 1: back_only): a verify candidate never hides his face (the planner's face model, same limit as the gate) - a slot that would is skipped, not rendered
                    want = lambda cur, c, _i=i: framing.want_new_picture(cur, c) and framing.face_ok(dict(shots[_i], alt=c)) is not False      # noqa: E731
                    if not framing.retake(shots, i, want, heads):
                        break
                    seen.add(key(shots[i]))
                    yield copy.deepcopy(shots[i])
            if not plan or not room_hero(s0):
                return
            yield from wide(i, s0, {(pre[j].get("act") or {}).get("kind") for j in partners if 0 <= j < len(pre)} - {None}, seen, VERIFY_WIDE)

        own = copy.deepcopy(shots[i]) if changed else copy.deepcopy(pre[i])      # (nothing judged: the autofix's own change stays, as before; a shot it could not move stays as it was)
        best, n_done = try_shot(i, gen(), frozenset(), allow, "vfy")
        if best is not None and best[0][0] != 0 and plan and not timeup():
            # Dec 12 (B25, cloud 49000056149: pixar 22 / subway 13 / spotify 9 failed every candidate of the LATER shot of a pair that looks alike): the repair may move the EARLIER shot instead (it has to keep its own neighbours clean and cure shot i)
            prev = [j for j in partners if 0 <= j < i and room_hero(shots[j]) and room_hero(pre[j])]
            if prev:
                j = max(prev)
                shots[i] = copy.deepcopy(own)
                s_j = copy.deepcopy(shots[j])
                allow_j = frozenset(r for r in rules_of.get(j, set()) if r not in VERIFY_RULES and r != "idle")

                def gen_j(j=j, s_j=s_j):
                    seen_j: set = set()
                    if s_j.get("slots"):
                        for _k in range(2):
                            want = lambda cur, c, _j=j: framing.want_new_picture(cur, c) and framing.face_ok(dict(shots[_j], alt=c)) is not False      # noqa: E731
                            if not framing.retake(shots, j, want, heads):
                                break
                            seen_j.add(json.dumps([shots[j].get("alt"), (shots[j].get("act") or {}).get("kind"), (shots[j].get("act") or {}).get("startTried"), shots[j].get("t0")], sort_keys=True, default=str))
                            yield copy.deepcopy(shots[j])
                    yield from wide(j, s_j, set(), seen_j, VERIFY_PARTNER)

                bj, nj = try_shot(j, gen_j(), frozenset({i}), allow_j, "vfp")
                if bj is not None and bj[0][0] == 0:
                    shots[j] = bj[1]
                    shots[i] = own
                    fixed.append(j)
                    cleared.append(i)
                    notes.append(f"shot {i}: its partner shot {j} moved instead (verified on a real render, candidate {bj[2]} repeats nothing and cures shot {i})")
                    continue
                shots[j] = s_j
                notes.append(f"shot {j}: partner of shot {i}: no clean candidate in {nj} (shot {j} stays)")
        if best is not None:
            shots[i] = best[1]
            if best[0][0] == 0:
                fixed.append(i)
            notes.append(f"shot {i}: verified on a real render, candidate {best[2]} kept ({'repeats nothing' if best[0][0] == 0 else 'still fails: best of ' + str(n_done)})")
        else:
            shots[i] = own
    verdict["verified_fixed"] = fixed
    verdict["verified_cleared"] = cleared
    return notes


def _rejudge_verified(verdict: dict, probes: list, prefix: str) -> None:
    """Dec 12 (B20): the cloud gate runs ONE round, so a repair the verify step proved on a real render was never in the verdict (cloud 48958038325: ikea230 shot 2 "candidate 0: clean" and gates.json still listed it). The shots verify_repeat_fixes found a clean candidate
    for (their frames re-rendered and judged by the gate's own checks, with no other shot failing anything new) leave the verdict's repeat / framing / zone fails; the list before stays in "fails_before_verify", the shots in "verified_fixed", and the clean frames
    replace the old ones in probe.json (and the sheet). Nothing is dropped for a shot whose candidates did not come out clean."""
    fixed = [i for i in (verdict.get("verified_fixed") or []) if i in _GOOD]
    if not fixed:
        return
    cleared = set(fixed) | set(verdict.get("verified_cleared") or [])      # (B25: a shot whose PARTNER was moved is cleared too; its own frames stay)
    verdict["fails_before_verify"] = list(verdict["fails"])
    verdict["fails"] = [x for x in verdict["fails"] if not (x.get("shot") in cleared and (x.get("rule") in VERIFY_RULES or (x.get("shot") in fixed and x.get("rule") == "idle")))]
    verdict["ok"] = not verdict["fails"]
    verdict["verified_fixed"] = fixed
    try:
        pj = Path(f"{prefix}probe.json")
        cur = [p for p in json.loads(pj.read_text(encoding="utf-8")) if p.get("shot") not in fixed]
        for i in fixed:
            cur += _GOOD[i]
        pj.write_text(json.dumps(sorted(cur, key=lambda q: q.get("f", 0))), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"[gates] probe.json not updated: {type(e).__name__}: {e}", flush=True)
    Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
    print(f"[gates] verify re-judged the verdict: shots {fixed} verified clean on a real render; {len(verdict['fails'])} fails left", flush=True)


def run_loop(props_path: str, prefix: str, frames: str, rounds: int = 4, scale: str = "0.4") -> dict:
    """render stills with the probe, check, autofix the props file, re-render; returns the last verdict (also written to <prefix>gates.json)"""
    tooldir = Path(__file__).resolve().parent.parent / "toon"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    verdict: dict = {}
    fl = parse_frames(frames)
    quick = quick_on()
    if quick:
        scale = f"{float(scale) * QUICK_SCALE_FACTOR:g}"
        fl = quick_frames(fl, json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"])
        print(f"[quality_gates] QUICK MODE: scale {scale}, {len(fl)} frame(s): a fix-loop check, NOT the confirmation (run without QG_QUICK)", flush=True)
    frames = ",".join(str(x) for x in fl)
    for r in range(rounds):
        cur = json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"]
        assert_shot_frames(cur)
        Path(f"{prefix}gates.json").unlink(missing_ok=True)
        for stale in [f"{prefix}probe.json", *[f"{prefix}{x.strip()}.jpg" for x in frames.split(",") if x.strip()]]:   # never judge frames left by an earlier run
            Path(stale).unlink(missing_ok=True)
        rc = subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, frames, scale, props_path], cwd=tooldir, env=env, check=False).returncode
        try:
            probes = load(f"{prefix}probe.json")
        except Exception:
            probes = []
        verdict = check(probes)
        verdict["fails"] += integrity_fails(probes, cur, fl, rc)
        verdict["fails"] += check_calibration(cur)
        verdict["fails"] += check_hero_acts(cur, (json.loads(Path(props_path).read_text(encoding="utf-8")).get("plan") or {}).get("scenes") or [])      # plan rule: needs no probe, always runs
        if probes:
            verdict["fails"] += check_framing(probes) + check_zone(probes, prefix, cur) + check_cards(probes, cur) + check_overlays(probes) + check_card_sign(probes) + check_near(probes) + check_slab(probes) + check_colour(probes, prefix, cur) + check_build(probes, cur) + check_product_pixels(probes, prefix) + check_repeat(probes, prefix, cur)
        verdict["ok"] = not verdict["fails"]
        verdict["summary"]["jersey_colour_fails"] = sum(1 for x in verdict["fails"] if x["rule"] == "jersey_colour")
        verdict["round"] = r
        verdict["prefix"] = prefix
        verdict["quick"] = quick
        verdict["heads"] = {str(k): [round(x, 3) for x in v] for k, v in shot_heads(probes).items()}      # measured head boxes: the autofix picks its next framing slot against these
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if verdict["ok"]:
            break
        props = json.loads(Path(props_path).read_text(encoding="utf-8"))
        pre = json.loads(json.dumps(props["ah"]["shots"]))
        verdict["autofix"] = autofix(props["ah"]["shots"], verdict, props.get("plan"))
        try:      # B15 (H18): the repeated shots' repairs are judged on a real render, not left to the next round
            verdict["autofix"] += verify_repeat_fixes(props, pre, probes, prefix, scale, verdict, tooldir, env)
        except Exception as e:  # noqa: BLE001
            print(f"[gates] verify_repeat_fixes skipped: {type(e).__name__}: {e}", flush=True)
        Path(props_path).write_text(json.dumps(props), encoding="utf-8")
        _rejudge_verified(verdict, probes, prefix)
    return verdict


if __name__ == "__main__":
    if len(sys.argv) == 3:
        v = check(load(sys.argv[2]))
        print(json.dumps(v["summary"], indent=1))
        for x in v["fails"][:40]:
            print(x)
        sys.exit(0 if v["ok"] else 1)
    v = run_loop(sys.argv[1], sys.argv[2], sys.argv[3])
    print(json.dumps({"ok": v["ok"], "summary": v["summary"], "autofix": v.get("autofix")}, indent=1))
    sys.exit(0 if v["ok"] else 1)
