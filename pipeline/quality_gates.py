"""Dec 4 RENDER gates for the new styles (BUILD / LIVE / and every style that adopts the probe).

The plan can say anything; toon/src/videos/afterhour/probe.ts measures the REAL three.js scene + camera of the frames that were drawn and logs one AHPROBE line per
frame (stills.mjs -> <prefix>probe.json, frames.mjs with AH_PROBE=1 -> <shard>/probe.json). This module reads that sidecar and HARD-fails on:
  - hero under 30% of the frame height in more than one shot per 4 (median of the shot's probed frames)
  - hero not inside the frame
  - an occluder: another mesh in front of the hero covering > 8% of the frame
  - a sit pose with no seat under him
  - idle: the hero's hands / root / head moved < 0.18 m over the last 0.6 s (a probed frame is idle)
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
from pathlib import Path

MIN_HERO = 30.0            # % of the frame height
MAX_SMALL_SHARE = 0.0      # no non-cutaway shot may be below MIN_HERO
MAX_HERO_BOX = 105.0       # % of the frame height (the whole box incl. a cropped part)
OCCLUDER_AREA = 0.08
MAX_FACE_ANGLE = 70.0       # degrees between where his face points and the camera; more = the back of his head (a walk-away is exempt)
IDLE_MOTION = 0.18         # metres over 0.6 s
MIN_CARD_TEXT = 0.06       # Dec 7 (Sam, Taylor: "149 SHOWS" was ~3% of the frame): the biggest text on a number card is >= 6% of the frame height
SUBJ_VISIBLE = 0.80         # Dec 7 (Sam, Taylor: the singer hidden behind fan heads): the line's subject AND his face are >= 80% visible (unoccluded, inside the frame): ray-cast in the probe
BYSTANDER_MAX = 0.20        # Dec 7: any bystander (fan, passer-by) over 20% of the frame area fails (a wall of giant heads)
HEAD_EDGE = 0.97            # Dec 7 (Sam, Taylor: the head cut off at the top of a close-up): the head box lies fully inside +-0.97 (headroom) or is not in the frame at all
CROWD_FAN_TOP = -0.5        # Dec 7: in a crowd POV / wide the fans in front of the singer are LOW silhouettes: their head tops are inside the bottom 25% of the frame (NDC y <= -0.5)
CROWD_HERO_MIN = 15.0       # ... and the singer stands in the upper middle, at least 15% of the frame height
CARD_ON_FACE = 0.04        # Dec 7 (Taylor: "149 SHOWS" over the singer's face): a 2D card / popup may cover at most 4% of the projected face rectangle

FACE_DARK_MIN = 42.0        # Dec 10 (Oprah: dark skin in navy zones, no gate flagged it): the median luma (0-255) of the face core in the still. Calibrated on the cloud run 48673008693 stills: every Oprah shot the eye called dark = 17-38,
                            # her lit shots 62-90, Jokic >= 69, Messi >= 74, Taylor >= 50 (a small wide on the tour bus): 42 sits between the worst good face (50) and the best bad one (38)
FACE_DARK_BG = 45.0         # ... and a face under FACE_DARK_LOSS on a background ring under this is dark-on-dark (the face is lost in the picture)
FACE_DARK_LOSS = 60.0
FACE_BOX_MIN = 0.035        # faces smaller than this share of the frame width are not judged (a speck in a wide)
# Dec 11 (LIVE round 4, cloud 48730028237, the coordinator's eye on the taylor sheet: the gate said 1 fail, Sam would reject 12 shots). The picture cuts (wide / mid / face, insert=True) skipped face_hidden, hero_small and every head rule:
BACK_ANG_MAX = 63.0         # back_view: the hero's facing is more than this far from the lens = no face in the picture (measured on HANDS tea23: faces show at 55-61 deg, hide at 65-67; jokic 54-57 reads fine). Every picture cut + act cut, a walk-away is exempt except the last shot (as face_hidden)
TINY_MIN = {"wide": 38.0, "mid": 55.0, "face": 55.0}      # hero_tiny: the hero's height in % of the frame per picture type, no frame under it. Measured on cloud 48730028237: good wides 40-50, tiny ones 27.5-31.6 (taylor 1, messi 1 / 9, jokic 5, oprah 14), good mids / faces 56-91, top-down ones 49-53 (taylor 8 / 10)
WORK_SHARE_MIN, WORK_FACE_MIN = 0.012, 0.3      # sit_idle: the act's work piece (the signing paper, probe.work) covers >= 1.2% of the frame and faces the lens (|normal . view| >= 0.3) while he sits
TOP_DOWN_EL = 40.0          # top_down: the lens is this many degrees above his head (probe face.el); a 30 deg wide / mid looks at him, 45 deg looks at the top of his head
TOP_DOWN_EFF = 34.0         # Dec 11 (L7, taylor 11 / messi 16: a count_cash wide from 24 deg above, his head bent 13+ deg down = the top of his head): lens elevation + his head pitch (probe face.pt, deg looking down) over this is top-down too (a standing wide at 20-24 deg with a level head reads fine)
GREY_SAT_MIN = 0.20         # head_grey: the median saturation of the head core (HSV 0-1): a white / grey ball has < 0.2, skin under the zone light 0.3-0.8
SKIN_HUE = (0.0, 65.0)      # ... and its median hue (deg) is warm skin: 0-65 (or 335-360 for a red-lit dark face). Measured: taylor / messi / jokic / oprah violet-grey heads 221-320, every normal head 15-52
FACE_ZONE_MIN = 52.0        # (Dec 11: 48 -> 52, a dark face measures +-20% around the model) the PLAN rule: a zone whose predicted face luma (toon.zone_face_luma) is under this is never chosen (gate minimum + 6 margin)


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


def _face_covered(p: dict, sh, f) -> list[dict]:
    out, fb = [], p.get("faceBox")
    if fb:      # Dec 7 (Taylor: the number cards sat on the singer's face in 8 shots): the real 2D card / popup rectangles against the projected face rectangle
        fa = max(1e-6, (fb[2] - fb[0]) * (fb[3] - fb[1]))
        for cr in p.get("cardRects") or []:
            b = cr["box"]; ov = max(0.0, min(fb[2], b[2]) - max(fb[0], b[0])) * max(0.0, min(fb[3], b[3]) - max(fb[1], b[1]))
            if ov / fa > CARD_ON_FACE:
                out.append({"rule": "face_covered", "shot": sh, "frame": f, "detail": f"a {cr.get('kind')} covers {ov / fa * 100:.0f}% of his face (card {b}, face {fb})"})
    return out


def _live_checks(p: dict, sh, f) -> list[dict]:
    """Dec 7 (Sam, Taylor, picture cycle): the subject is >= 80% visible with his face, no bystander over 20% of the frame, his head never cut by the frame edge, and the crowd POV keeps the fans low"""
    out = []
    sj, hd = p.get("subj"), p.get("head")
    if sj is not None:
        n_in = sj.get("vis", 0) + sj.get("occ", 0)
        if n_in and sj["vis"] / n_in < SUBJ_VISIBLE:
            out.append({"rule": "subject_occluded", "shot": sh, "frame": f, "detail": f"only {sj['vis'] / n_in * 100:.0f}% of the subject in the frame is visible (< {SUBJ_VISIBLE * 100:.0f}%): something stands in front of him"})
        hn = sj.get("hvis", 0) + sj.get("hocc", 0)
        if hn and sj["hvis"] / hn < SUBJ_VISIBLE:
            out.append({"rule": "subject_occluded", "shot": sh, "frame": f, "detail": f"only {sj['hvis'] / hn * 100:.0f}% of his face / head is visible (< {SUBJ_VISIBLE * 100:.0f}%)"})
        if p.get("pic") in ("wide", "crowd", "face") and n_in < 8:
            out.append({"rule": "subject_occluded", "shot": sh, "frame": f, "detail": f"the subject is not in this {p['pic']} picture ({n_in} of his pixels in the frame)"})
    if hd and hd.get("front", True):
        x0, y0, x1, y1 = hd["box"]; fr = hd.get("inFrac", 0)
        if 0.02 < fr < 0.985:
            out.append({"rule": "face_cut", "shot": sh, "frame": f, "detail": f"his head box {hd['box']} is only {fr * 100:.0f}% inside the frame: a head cut by the frame edge"})
        elif fr >= 0.985 and max(y1, -y0, -x0, x1) > HEAD_EDGE:
            out.append({"rule": "face_cut", "shot": sh, "frame": f, "detail": f"no headroom: his head box {hd['box']} touches the frame edge (> {HEAD_EDGE})"})
    for b in p.get("bystanders") or []:
        if b.get("a", 0) > BYSTANDER_MAX:
            out.append({"rule": "bystander_big", "shot": sh, "frame": f, "detail": f"a bystander covers {b['a'] * 100:.0f}% of the frame (> {BYSTANDER_MAX * 100:.0f}%)"})
    if p.get("crowd"):
        for b in p.get("bystanders") or []:
            if b.get("near") and b.get("t", -1) > CROWD_FAN_TOP:
                out.append({"rule": "crowd_pov", "shot": sh, "frame": f, "detail": f"a fan in front of the singer rises to {b['t']:.2f} (> {CROWD_FAN_TOP}): fans are low silhouettes in the bottom 25%"})
                break
        hh = (p.get("hero") or {}).get("hPct", 0)
        if hh < CROWD_HERO_MIN:
            out.append({"rule": "crowd_pov", "shot": sh, "frame": f, "detail": f"the singer is {hh}% of the frame height (< {CROWD_HERO_MIN:.0f}%)"})
        if hd:
            cx, cy = (hd["box"][0] + hd["box"][2]) / 2, (hd["box"][1] + hd["box"][3]) / 2
            if cy < -0.1 or abs(cx) > 0.6:
                out.append({"rule": "crowd_pov", "shot": sh, "frame": f, "detail": f"the singer's head is at {cx:.2f},{cy:.2f}: he stands in the upper middle of the picture"})
    return out


def idle_visible(p: dict) -> bool:
    """Dec 11 (L8): a cut that shows the hero (his box inside the frame, >= 20% of its height: a wide / mid / face picture, not a prop close-up whose hero is off the frame) is judged for idle"""
    h = p.get("hero") or {}
    return bool(h.get("inFrame")) and float(h.get("hPct") or 0) >= 20.0


def check(probes: list[dict]) -> dict:
    """{"ok", "fails": [{rule, shot, frame, detail}], "summary": {...}}"""
    fails, by_shot = [], {}
    for p in probes:
        by_shot.setdefault(p.get("shot"), []).append(p)
        h = p.get("hero")
        if not h:
            continue
        f, sh = p.get("f"), p.get("shot")
        fails += _live_checks(p, sh, f)
        for cr in p.get("cardRects") or []:
            if cr.get("kind") == "card" and cr.get("text") is not None and cr["text"] < MIN_CARD_TEXT:
                fails.append({"rule": "card_small", "shot": sh, "frame": f, "detail": f"card text is {cr['text'] * 100:.1f}% of the frame height (< {MIN_CARD_TEXT * 100:.0f}%)"})
        if p.get("insert") and p.get("faceBox"):      # a LIVE picture-cycle cut (wide / crowd POV): hero-size rules are off, but a card still never sits on the face
            fails += _face_covered(p, sh, f)
        if p.get("insert"):          # an explicit-camera cutaway on an object: only the text rule applies
            t = p.get("text") or {}
            if t.get("off"):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
            for sg in (p.get("signs") or {}).get("cut") or []:
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": {"in_world_sign_cut": sg}})
            if p.get("pins") and p.get("idle"):      # Dec 4: a product insert is still a real use move (the wrist travels), never a held still
                fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"motion {p.get('motion')} m / 0.6 s"})
            elif p.get("idle") and idle_visible(p):      # Dec 11 (L8, jokic 10 / 11: a picture-cycle cut showed him standing with his arms hanging, the gate skipped every insert): whenever he is IN the picture (wide / mid / face cut) his arms must work at BOTH gate frames, like in a plain shot
                fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"{p.get('pic') or 'insert'} cut: arms {p.get('armMove')} m / 0.6 s (body-relative), body {p.get('rootMove')} m, hands {p.get('handNear')} m from any prop: he is on screen doing nothing"})
            continue
        if h.get("fullH", 0) > MAX_HERO_BOX:      # Dec 4 (222 LEGO box shot: his huge back filled the frame): taller than the frame is wrong too, the camera goes BACK
            fails.append({"rule": "hero_huge", "shot": sh, "frame": f, "detail": f"hero box {h.get('fullH')}% of the frame height"})
        elif not h.get("inFrame"):
            fails.append({"rule": "hero_off_frame", "shot": sh, "frame": f, "detail": h.get("box")})
        for o in p.get("occluders") or []:
            if o.get("area", 0) > OCCLUDER_AREA:
                fails.append({"rule": "occlusion", "shot": sh, "frame": f, "detail": o})
        fa = (p.get("face") or {}).get("ang")
        last = max((q.get("shot") for q in probes if isinstance(q.get("shot"), int)), default=-1)
        if fa is not None and fa > MAX_FACE_ANGLE and (p.get("pose") != "walk" or sh == last):      # Dec 8 (Sam, Taylor 5: the ending showed him only from behind): a walk-away is exempt everywhere EXCEPT the last shot, which must show the face (a turn back, a wave, a look to the camera)
            fails.append({"rule": "face_hidden", "shot": sh, "frame": f, "detail": f"face {fa} deg off the camera"})
        s = p.get("sit") or {}
        if s.get("sitting") and not s.get("seat"):
            fails.append({"rule": "sit_no_seat", "shot": sh, "frame": f, "detail": "sitting with no seat mesh under him"})
        if p.get("idle"):
            fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"motion {p.get('motion')} m / 0.6 s, body {p.get('rootMove')} m, hands {p.get('handNear')} m from any prop"})
        t = p.get("text") or {}
        if t.get("off"):
            fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
        for sg in (p.get("signs") or {}).get("cut") or []:      # Dec 7 (Taylor: "ERAS T..." sign cut by the frame edge): an in-world sign is whole or absent, like a card
            fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": {"in_world_sign_cut": sg}})
        fails += _face_covered(p, sh, f)
        tw = p.get("town") or {}
        if tw.get("untinted"):
            fails.append({"rule": "town_untinted", "shot": sh, "frame": f, "detail": f"{tw.get('untinted')} of {tw.get('n')} mini-town building parts are white / grey: they take the brand colours"})
    for p in probes:       # wall text: fully in frame OR fully out; partial = fail (insert shots included)
        w = p.get("wall") or {}
        if w.get("partial"):
            fails.append({"rule": "wall_text_partial", "shot": p.get("shot"), "frame": p.get("f"), "detail": w})
    small = []
    for sh, ps in by_shot.items():
        hs = [p["hero"]["hPct"] for p in ps if p.get("hero") and not p.get("insert")]
        if hs and statistics.median(hs) < MIN_HERO:
            small.append(sh)
    if small:        # Dec 4 round 5: EVERY non-cutaway shot's hero median must be >= 30% (the one-in-four allowance let a tiny hero through)
        for sh in small:
            fails.append({"rule": "hero_small", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"median {statistics.median([p['hero']['hPct'] for p in by_shot[sh] if p.get('hero')]):.1f}% < {MIN_HERO}%"})
    for sh, ps in by_shot.items():      # Dec 10 (build-room e1821db idle_unjudged): a hero shot with no frame judged for motion is a hole in the idle rule (probe motion 9 = under 0.65 s into the act at every probed frame)
        hp = [p for p in ps if p.get("hero") and not p.get("insert")]
        if hp and all(float(p.get("motion", 9)) >= 9 for p in hp):
            fails.append({"rule": "idle_unjudged", "shot": sh, "frame": hp[0].get("f"), "detail": f"none of the {len(hp)} probed frame(s) is judged for motion (the act is under 0.65 s old at each): start the act later (t0) so its gate frames sit inside the action"})
    hs_all = [p["hero"]["hPct"] for p in probes if p.get("hero") and not p.get("insert")]
    summary = {"frames": len(probes), "shots": len(by_shot), "hero_pct_min": min(hs_all) if hs_all else None, "hero_pct_median": statistics.median(hs_all) if hs_all else None,
               "small_shots": small, "occlusions": sum(1 for x in fails if x["rule"] == "occlusion"), "sit_no_seat": sum(1 for x in fails if x["rule"] == "sit_no_seat"),
               "idle_frames": sum(1 for x in fails if x["rule"] == "idle"), "text_off": sum(1 for x in fails if x["rule"] == "text_off_screen"),
               "min_motion": min([p.get("motion", 9) for p in probes if p.get("hero") and p.get("motion", 9) < 9] or [None])}
    return {"ok": not fails, "fails": fails, "summary": summary}


def _head_core_hsv(im, hd: dict):
    """(median saturation, median hue in degrees, median value) of the head's face core in a still from the probe's head box [x0, y0, x1, y1] (NDC); None when the head is too small / out of frame"""
    import colorsys
    W, H = im.size
    x0, y0, x1, y1 = hd["box"]
    X0, X1, Y0, Y1 = (x0 + 1) / 2 * W, (x1 + 1) / 2 * W, (1 - y1) / 2 * H, (1 - y0) / 2 * H
    w, h = X1 - X0, Y1 - Y0
    if w <= 0 or h <= 0 or w < FACE_BOX_MIN * W or float(hd.get("inFrac", 1)) < 0.8:
        return None
    cx0, cx1, cy0, cy1 = int(max(0, X0 + 0.2 * w)), int(min(W, X1 - 0.2 * w)), int(max(0, Y0 + 0.3 * h)), int(min(H, Y1 - 0.12 * h))      # (the hair sits in the top 30%, the chin outline at the bottom)
    if cx1 - cx0 < 2 or cy1 - cy0 < 2:
        return None
    S, Hh, V = [], [], []
    for r, g, b in im.crop((cx0, cy0, cx1, cy1)).getdata():
        h_, s_, v_ = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        S.append(s_); Hh.append(h_ * 360); V.append(v_)
    S.sort(); V.sort()
    hs = sorted((x if x < 180 else x - 360) for x in Hh)      # (hue on a circle cut at the blue side: red-lit skin 345-360 reads -15..0)
    m = len(S) // 2
    return S[m], hs[m] % 360, V[m]


def check_head_grey(probes: list[dict], prefix: str, shots: list[dict] | None = None) -> list[dict]:
    """Dec 11 (taylor 1 / 4 / 10 on cloud 48730028237: the whole head read as a grey-lilac ball in the studio zone's light, messi 1 / 12 / 14, jokic 7 / 15, oprah press / edit zones): BLOCKING. The head core of the hero must read as SKIN:
    median saturation >= GREY_SAT_MIN and a warm hue (SKIN_HUE, or the red end). Every picture cut counts; a hand insert / prop picture has no head in frame."""
    try:
        from PIL import Image
    except Exception:
        return []
    fails = []
    for p in probes:
        sh, f, hd, h = p.get("shot"), p.get("f"), p.get("head"), p.get("hero")
        if not hd or not h or not hd.get("front", True) or p.get("pins") or p.get("pic") in ("prop", "crowd"):
            continue
        img = Path(f"{prefix}{f}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        if im.size[0] > 360:
            im = im.resize((360, round(im.size[1] * 360 / im.size[0])), Image.BILINEAR)
        st = _head_core_hsv(im, hd)
        if st is None:
            continue
        sat, hue, val = st
        warm = SKIN_HUE[0] <= hue <= SKIN_HUE[1] or hue >= 335
        if sat < GREY_SAT_MIN:
            fails.append({"rule": "head_grey", "shot": sh, "frame": f, "detail": f"his head reads grey / white (saturation {sat:.2f} < {GREY_SAT_MIN}, value {val:.2f}): skin colour is lost in this zone's light"})
        elif not warm:
            fails.append({"rule": "head_grey", "shot": sh, "frame": f, "detail": f"his head reads {'violet' if hue >= 250 else 'blue-grey'} (hue {hue:.0f} deg, saturation {sat:.2f}): skin is warm (hue {SKIN_HUE[0]:.0f}-{SKIN_HUE[1]:.0f}), the zone's light turned it"})
    return fails


def check_framing(probes: list[dict], shots: list[dict] | None = None) -> list[dict]:
    """Dec 11 (taylor sheet, cloud 48730028237): BLOCKING, every hero cut incl. the picture cuts (the gate skipped them):
    back_view = his facing is more than BACK_ANG_MAX deg off the lens (a walk-away is exempt except in the last shot) or the lens is TOP_DOWN_EL+ deg above his head (top_down);
    hero_tiny = a wide / mid / face picture shows him under TINY_MIN % of the frame height."""
    fails = []
    last = max((q.get("shot") for q in probes if isinstance(q.get("shot"), int)), default=-1)
    for p in probes:
        sh, f, h, hd = p.get("shot"), p.get("f"), p.get("hero"), p.get("head")
        if not h or p.get("pins") or p.get("pic") in ("prop", "crowd"):
            continue
        pic, fc = p.get("pic"), p.get("face") or {}
        if hd and hd.get("front", True) and float(hd.get("inFrac", 1)) >= 0.5 and h.get("inFrame", True):
            ang = fc.get("ang")
            if ang is not None and float(ang) > BACK_ANG_MAX and (p.get("pose") != "walk" or sh == last):
                fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"face {float(ang):.0f} deg off the camera (> {BACK_ANG_MAX:.0f}): filmed from behind, no face in the picture; the camera goes to the face side"})
            elif fc.get("el") is not None and float(fc["el"]) > TOP_DOWN_EL:
                fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"top-down: the lens is {float(fc['el']):.0f} deg above his head (> {TOP_DOWN_EL:.0f}): we see the top of his head, not his face"})
            elif fc.get("el") is not None and fc.get("pt") is not None and float(fc["el"]) + max(0.0, float(fc["pt"])) > TOP_DOWN_EFF:      # Dec 11 (L7): a head bent over the cash / the desk adds its pitch to the lens elevation
                fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"top-down: the lens is {float(fc['el']):.0f} deg above his head and his head is bent {float(fc['pt']):.0f} deg down (sum > {TOP_DOWN_EFF:.0f}): we see the top of his head, not his face"})
        wk = p.get("work")
        if wk and p.get("pose") == "sit" and (float(wk.get("share") or 0) < WORK_SHARE_MIN or float(wk.get("face") or 0) < WORK_FACE_MIN):      # sit_idle: he sits, the paper he signs is not readable
            fails.append({"rule": "sit_idle", "shot": sh, "frame": f, "detail": f"he sits at the desk but the work of the act is not visible: the paper covers {float(wk.get('share') or 0) * 100:.1f}% of the frame (< {WORK_SHARE_MIN * 100:.1f}%) and faces the lens at {float(wk.get('face') or 0):.2f} (< {WORK_FACE_MIN}): a seated hero with nothing seen being done is idle"})
        floor = TINY_MIN.get(str(pic))
        if floor and float(h.get("hPct") or 0) < floor:
            fails.append({"rule": "hero_tiny", "shot": sh, "frame": f, "detail": f"in this {pic} picture he is {float(h.get('hPct') or 0):.0f}% of the frame height (< {floor:.0f}%)"})
    return fails


PARTNER_ACTS = ("handshake_deal", "hire", "staff_in", "ring_bell")      # acts with a second person in the room
MIN_PRODUCT = 0.08       # Dec 4 (Chipotle: burritos were tiny table props): on an eat_bite shot the food piece in his hand covers >= 8% of the frame
MIN_PINS = 0.15         # a product insert shows the piece at least this big
UNNAMED_AREA = 0.05      # an unnamed primitive (sphere / cylinder ...) over 5% of the frame is "nothing" (the red ball): name the model or remove it


BLOB_AREA = 0.60          # Dec 9 (Messi: a giant gold sphere filled 5 of 18 frames, no gate flagged it): one flat-shaded object (its rim included) over 60% of the frame ...
BLOB_COLOURS = 3          # ... with fewer than 3 colours (each >= 5% of the object, 4 levels per channel) is no picture of anything
BLOB_FLAT = 16            # a pixel is "flat" when no neighbour differs by more than this (0-255) in any channel
BLOB_SIZE = (85, 151)


BLOB_MIN_LUMA = 45        # a flat region darker than this (mean luma 0-255) is a dim studio / night backdrop behind a visible singer, not an object in the lens (Taylor: 3 false hits)


def blob_stats(img) -> tuple[float, int, float]:
    """(share of the frame covered by the biggest flat-shaded region + its 3 px rim, colours of that region). A toon sphere / wall / one big prop filling the frame is ~0.6+ with 1-2 colours; a real picture (person, room, props) stays under ~0.45."""
    import numpy as np
    from collections import deque
    a = np.asarray(img.convert("RGB").resize(BLOB_SIZE)).astype(float)       # (h, w, 3)
    g = np.zeros(a.shape[:2])
    dy, dx = np.abs(np.diff(a, axis=0)).max(2), np.abs(np.diff(a, axis=1)).max(2)
    g[:-1] = np.maximum(g[:-1], dy); g[1:] = np.maximum(g[1:], dy); g[:, :-1] = np.maximum(g[:, :-1], dx); g[:, 1:] = np.maximum(g[:, 1:], dx)
    flat = g < BLOB_FLAT
    h, w = flat.shape
    seen = np.zeros_like(flat); best: list = []
    for y0 in range(h):
        for x0 in range(w):
            if not flat[y0, x0] or seen[y0, x0]:
                continue
            comp, q = [], deque([(y0, x0)]); seen[y0, x0] = True
            while q:
                y, x = q.popleft(); comp.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < h and 0 <= nx < w and flat[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True; q.append((ny, nx))
            if len(comp) > len(best):
                best = comp
    if not best:
        return 0.0, 9, 0.0
    m = np.zeros_like(flat)
    ys, xs = zip(*best); m[list(ys), list(xs)] = True
    d = m.copy()
    for _ in range(3):      # the dark outline round a toon object belongs to it
        e = d.copy(); e[1:] |= d[:-1]; e[:-1] |= d[1:]; e[:, 1:] |= d[:, :-1]; e[:, :-1] |= d[:, 1:]; d = e
    qn = (a[m] // 64).astype(int); key = qn[:, 0] * 16 + qn[:, 1] * 4 + qn[:, 2]
    cols = int((np.bincount(key, minlength=64) / max(1, m.sum()) >= 0.05).sum())
    return float(d.mean()), cols, float((a[m] @ np.array([0.3, 0.59, 0.11])).mean())


def check_blob_frame(probes: list[dict], prefix: str) -> list[dict]:
    """Dec 9: blob_frame = one flat-shaded object over 60% of the still with fewer than 3 colours (a camera inside / right on a prop); every probed frame, insert shots included"""
    try:
        from PIL import Image
    except Exception:
        return []
    fails = []
    for p in probes:
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if not img.exists():
            continue
        share, cols, lum = blob_stats(Image.open(img))
        if share > BLOB_AREA and cols < BLOB_COLOURS and lum >= BLOB_MIN_LUMA:
            fails.append({"rule": "blob_frame", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"one flat object covers {share * 100:.0f}% of the frame with {cols} colour(s): no readable picture"})
    return fails



def check_product_pixels(probes: list[dict], prefix: str) -> list[dict]:
    """Dec 7 (product_generic, blank face): in the still, the product's box must not be one flat colour: the dominant colour (8 levels per channel) covers <= 50% of its pixels"""
    try:
        from PIL import Image
        from collections import Counter
    except Exception:
        return []
    fails = []
    for p in probes:
        pq = p.get("product") or {}
        if not pq.get("box") or not p.get("pins"):
            continue
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        W, H = im.size
        x0, y0, x1, y1 = pq["box"]
        box = (max(0, int((x0 + 1) / 2 * W)), max(0, int((1 - y1) / 2 * H)), min(W, int((x1 + 1) / 2 * W)), min(H, int((1 - y0) / 2 * H)))
        if box[2] - box[0] < 4 or box[3] - box[1] < 4:
            continue
        qz = lambda im2: [tuple(v // 32 for v in q) for q in (im2.get_flattened_data() if hasattr(Image.Image, "get_flattened_data") else im2.getdata())]
        mx, my = max(4, (box[2] - box[0]) // 8), max(4, (box[3] - box[1]) // 8)
        big = (max(0, box[0] - mx), max(0, box[1] - my), min(W, box[2] + mx), min(H, box[3] + my))
        ring = qz(im.crop(big).resize((60, 60)))
        inner = {(int((x - big[0]) / max(1, big[2] - big[0]) * 60), int((y - big[1]) / max(1, big[3] - big[1]) * 60)) for x, y in [(box[0], box[1]), (box[2], box[3])]}
        (ix0, iy0), (ix1, iy1) = sorted(inner)[0], sorted(inner)[-1]
        ringpx = [c for k, c in enumerate(ring) if not (ix0 <= k % 60 < ix1 and iy0 <= k // 60 < iy1)]
        bg = {c for c, n in Counter(ringpx).items() if n / max(1, len(ringpx)) >= 0.08}      # the backdrop colours just outside the product
        px = [c for c in qz(im.crop(box).resize((40, 40))) if c not in bg] or [(0, 0, 0)]
        share = Counter(px).most_common(1)[0][1] / len(px)
        if share > 0.5:
            fails.append({"rule": "product_generic", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"one flat colour covers {share * 100:.0f}% of the product (> 50%): a blank face"})
    return fails


def check_build(probes: list[dict], shots: list[dict]) -> list[dict]:
    """per-shot rules that need the plan: a food shot shows the product big, a place_model shot shows the brand buildings, no big unnamed primitive"""
    fails = []
    for p in probes:
        sh, f = p.get("shot"), p.get("f")
        if isinstance(sh, int) and 0 <= sh < len(shots) and shots[sh].get("pw") == "trophy" and not shots[sh].get("award") and shots[sh].get("pic") == "prop":      # Dec 7 (Sam, Taylor: a trophy close-up on "It ends in Vancouver"): a trophy cut only on an award line
            fails.append({"rule": "trophy_off_line", "shot": sh, "frame": f, "detail": "a trophy close-up on a line that is not about an award: film the line's own prop"})
        if isinstance(sh, int) and 0 <= sh < len(shots) and not p.get("pins"):      # Dec 8 (Sam, Taylor 5: an empty mic stand with nobody in it): a shot that is not a product insert shows the person doing the line's action, unless the line names a place / object as its subject
            sj = p.get("subj")
            n_in = (sj.get("vis", 0) + sj.get("occ", 0)) if sj is not None else (8 if (p.get("hero") or {}).get("inFrame") else 0)
            if n_in < 8 and not shots[sh].get("obj_line"):
                fails.append({"rule": "no_person", "shot": sh, "frame": f, "detail": f"nobody is in this {p.get('pic') or 'shot'} ({n_in} of the subject's pixels in the frame) and the line does not name a place or object as its subject"})
        if (p.get("insert") and not p.get("pins")) or not isinstance(sh, int) or not (0 <= sh < len(shots)):
            continue
        if int(p.get("faceCut") or 0) > 0:      # Dec 7 (Nintendo shot 8: half a face at the right edge): a person's face is never cut by the frame edge
            fails.append({"rule": "face_cut", "shot": sh, "frame": f, "detail": f"{p['faceCut']} face(s) cut by the frame edge"})
        pq = p.get("product") or {}
        if pq and (int(pq.get("colours", 9)) < 3 or float(pq.get("blank", 0)) > 0.5) and (p.get("pins") or (shots[sh].get("act") or {}).get("kind") in ("show_product", "play_game")):      # Dec 7: a product is recognisable: 2+ colours, no blank face over half of its box
            fails.append({"rule": "product_generic", "shot": sh, "frame": f, "detail": f"{pq.get('colours')} colour(s), one plain face covers {float(pq.get('blank', 0)) * 100:.0f}% of the product"})
        if p.get("pins") and p.get("insertLeak"):      # Dec 7 (ported from BUILD 2d8755a): an insert draws only its stage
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
        pb = (p.get("product") or {}).get("box")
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
        if s.get("build") and (kind == "eat_bite" or pins):      # Dec 4: the size rule belongs to the product INSERT (act shots show his face, not a big piece)
            pq = p.get("product") or {}
            a, need = pq.get("area", 0), (MIN_PINS if pins else MIN_PRODUCT)
            if a < need:
                fails.append({"rule": "product_small", "shot": sh, "frame": f, "detail": f"product piece covers {a:.3f} of the frame (< {need})"})
            if pins and pq.get("vis") is not None and pq["vis"] < MIN_PINS:      # Dec 8 (Sam, Taylor 5: the guitar hidden behind a sleeve tube): the VISIBLE (ray-cast) area of the insert object is >= 15% of the frame, every insert kind
                fails.append({"rule": "product_small", "shot": sh, "frame": f, "detail": f"only {pq['vis'] * 100:.1f}% of the frame shows the insert object (< {MIN_PINS * 100:.0f}% visible area): hidden behind sleeves or too small"})
        if kind == "place_model" and any(q.get("name") == "mini_town" for q in (s.get("build") or {}).get("pieces", [])) and not (p.get("town") or {}).get("n"):
            fails.append({"rule": "town_missing", "shot": sh, "frame": f, "detail": "a counted-places shot shows no brand mini buildings"})
    return fails


def _hue(r, g, b):
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    return h * 360, s, v


def _hue_gap(h1: float, h2: float) -> float:
    return min(abs(h1 - h2), 360 - abs(h1 - h2))


KIT_SHARE = 0.30      # Dec 10: at least this share of the chest pixels in the kit's hue (+-45 deg, sat >= 0.12) passes even when the mean is pulled off by the number / outline pixels
CASH_ACTS = ("count_cash", "throw_cash")      # acts whose hands hold a green banknote fan in front of the chest


def _chest_exclusions(im, p: dict, ch: dict, shot: dict, kit_rgb: tuple):
    """Dec 10 (Jokic jersey_colour x5: the chest points sat on a green banknote fan over a green court, and on the gold number): returns skip(pixel) -> True for a pixel that is not the shirt:
    (1) FLOOR: within 45 (RGB) of the floor colour measured in the still (median of the bottom 12% outside the hero's box), unless the kit itself is that colour; (2) the NUMBER / TRIM: hue within 25 deg of look.trim at saturation > 0.3
    unless the kit is that hue; (3) bare SKIN (look.skin hue +-18 deg); (4) held CASH: green (hue 70-175, sat > 0.2) while the act is a cash act and the kit is not green; (5) a HELD thing (a cup / trophy at chest height): white / pale pixels when the kit is not white"""
    W, H = im.size
    hb = (p.get("hero") or {}).get("box") or [-1, -1, 1, 1]
    x0, x1 = int((hb[0] + 1) / 2 * W), int((hb[2] + 1) / 2 * W)
    strip = [c for xx in range(0, W, 3) if not (x0 <= xx <= x1) for c in [im.getpixel((xx, yy)) for yy in range(int(H * 0.88), H, 6)]]
    floor = tuple(sorted(c[i] for c in strip)[len(strip) // 2] for i in range(3)) if len(strip) >= 12 else None
    dist = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5      # noqa: E731
    kh, ks, _ = _hue(*kit_rgb)
    use_floor = floor is not None and dist(floor, kit_rgb) > 60
    def hex_rgb(v):
        v = str(v or "")
        return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) if v.startswith("#") and len(v) == 7 else None
    trim, skin = hex_rgb(ch.get("trim")), hex_rgb(ch.get("skin"))
    th_ = _hue(*trim)[0] if trim else None
    sh_ = _hue(*skin)[0] if skin else None
    cash = (shot.get("act") or {}).get("kind") in CASH_ACTS and not (70 <= kh <= 175 and ks > 0.2)
    held = any(isinstance(t.get("at"), (list, tuple)) and len(t["at"]) == 3 and abs(float(t["at"][0])) <= 1.0 and 0.4 <= float(t["at"][1]) <= 1.4 and abs(float(t["at"][2])) <= 1.0 for t in (shot.get("things") or [])) and ks >= 0.15      # (5) Dec 10 (Messi 14: pale pink kit, a held white MLS cup + the cash fan over the chest read hue 194 sat 0.09): a HELD thing at chest height hides the shirt, its white / pale pixels are not the shirt

    def skip(c) -> bool:
        if use_floor and dist(c, floor) < 45:
            return True
        h, sa, _ = _hue(*c)
        if th_ is not None and sa > 0.3 and _hue_gap(h, th_) < 25 and _hue_gap(kh, th_) > 40:
            return True
        if sh_ is not None and sa > 0.2 and _hue_gap(h, sh_) < 18 and _hue_gap(kh, sh_) > 40:
            return True
        if held and sa < 0.15 and 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] > 170:
            return True
        return cash and ((70 <= h <= 175 and sa > 0.2) or (40 <= h <= 175 and 0.04 < sa <= 0.2 and 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] > 120))      # (6) Dec 11 (L7, jokic 15: torso hue 65 sat 0.14): the lit, pale face of a banknote / its paper band is not the shirt either
    return skip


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
        tp = [t for t in (p.get("torso") or []) if len(t) == 3 and t[2] and abs(t[0]) < 0.95 and abs(t[1]) < 0.95]     # the probe's projected shoulder-joint points (no bbox guess)
        px = []
        if len(tp) >= 2 and ch.get("outfit") == "jersey":      # Dec 9 (Messi: torso hue 23-43 = his SKIN): a sleeveless jersey has bare shoulders, so the shoulder joints sample the arm; the chest (shoulder midpoint, a little lower) is the shirt
            mx_, my_ = sum(t[0] for t in tp[:2]) / 2, sum(t[1] for t in tp[:2]) / 2
            sp_, dy_ = abs(tp[0][0] - tp[1][0]), max(0.02, 0.3 * abs(tp[0][0] - tp[1][0]) * W / H)
            tp = [[mx_ + sg * 0.38 * sp_, my_ - dy_, 1] for sg in (-1, 1)]      # two chest points inside the arm holes (a held cup / trophy covers the middle)
        kit_rgb = tuple(int(want[i:i + 2], 16) for i in (1, 3, 5))
        wh, ws, _ = _hue(*kit_rgb)
        shirt = p.get("shirt")      # Dec 11 (L13, messi 14: torso hue 56 on a pale pink kit, the points sat on the lit cash fan): the probe ray-casts the SHIRT mesh itself; only points whose nearest surface is the body mesh are sampled (a held prop, an arm or the number is never in them). No visible shirt point = the shirt is not in the picture, nothing to judge
        if isinstance(shirt, list):
            tp = [[t[0], t[1], 1] for t in shirt if len(t) >= 2]
            if not tp:
                continue
            skip = _chest_exclusions(im, p, ch, shots[sh], kit_rgb)      # Dec 11 (L15, cloud 48784326267 jokic 15: torso hue 70 sat 0.34 - the 10 shirt points sat on the gold number (hue 41), the bare arm and the green fan: the jersey is ONE mesh with its number / trim painted on, and a held fan / arm / table edge was drawn over some points the ray test counted as the shirt): the number / trim / skin / cash / floor exclusions stay on the shirt points too
        else:
            skip = _chest_exclusions(im, p, ch, shots[sh], kit_rgb)      # Dec 10 (Jokic: 5 false fails): what is NOT the shirt but sits at the chest points: the floor showing through, the number / trim, bare skin, held cash
        for tx, ty, _ in tp:
            cx_, cy_ = (tx + 1) / 2 * W, (1 - ty) / 2 * H
            rr = 1 if isinstance(shirt, list) else max(2, int(0.02 * W))
            px += [c for c in im.crop((int(cx_ - rr), int(cy_ - rr), int(cx_ + rr), int(cy_ + rr))).getdata() if 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] > 70 and not skip(c)]
        if len(px) < 8:
            continue
        r, g, b = (sum(c[i] for c in px) / len(px) for i in range(3))
        hh, ss, _ = _hue(r, g, b)
        dh = min(abs(hh - wh), 360 - abs(hh - wh))
        like = sum(1 for c in px if (lambda h_, s_: s_ >= 0.12 and _hue_gap(h_, wh) <= 45)(*_hue(*c)[:2])) / len(px)      # share of the chest pixels in the kit's hue (the number, outline and shading pixels do not fail a shirt that is mostly the right colour)
        if ws > 0.15 and (ss < 0.12 or dh > 45) and like < KIT_SHARE:
            fails.append({"rule": "jersey_colour", "shot": sh, "frame": f, "detail": f"torso hue {hh:.0f} sat {ss:.2f} vs kit {want} hue {wh:.0f}"})
    return fails


def face_luma_stats(im, fb, ring: float = 0.5):
    """(median luma of the face core, median luma of a ring round the face, share of the face box inside the frame) from a still and the probe's projected face rectangle fb = [x0, y0, x1, y1] (NDC); None when the box is too small"""
    W, H = im.size
    x0, y0, x1, y1 = fb
    X0, X1, Y0, Y1 = (x0 + 1) / 2 * W, (x1 + 1) / 2 * W, (1 - y1) / 2 * H, (1 - y0) / 2 * H
    w, h = X1 - X0, Y1 - Y0
    if w <= 0 or h <= 0 or w < FACE_BOX_MIN * W:
        return None
    inside = max(0.0, min(X1, W) - max(X0, 0)) * max(0.0, min(Y1, H) - max(Y0, 0)) / (w * h)
    if inside < 0.6:
        return None
    gray = im.convert("L")
    cx0, cx1, cy0, cy1 = int(max(0, X0 + 0.15 * w)), int(min(W, X1 - 0.15 * w)), int(max(0, Y0 + 0.15 * h)), int(min(H, Y1 - 0.15 * h))
    if cx1 - cx0 < 2 or cy1 - cy0 < 2:
        return None
    core = sorted(gray.crop((cx0, cy0, cx1, cy1)).getdata())
    ox0, ox1, oy0, oy1 = int(max(0, X0 - ring * w)), int(min(W, X1 + ring * w)), int(max(0, Y0 - ring * h)), int(min(H, Y1 + ring * h))
    inner = (int(max(0, X0)), int(max(0, Y0)), int(min(W, X1)), int(min(H, Y1)))
    ringpx = []
    big = list(gray.crop((ox0, oy0, ox1, oy1)).getdata())
    bw = ox1 - ox0
    for idx, v in enumerate(big):
        x, y = ox0 + idx % bw, oy0 + idx // bw
        if not (inner[0] <= x < inner[2] and inner[1] <= y < inner[3]):
            ringpx.append(v)
    ringpx.sort()
    return core[len(core) // 2], (ringpx[len(ringpx) // 2] if ringpx else core[len(core) // 2]), inside


def check_face_dark(probes: list[dict], prefix: str, shots: list[dict] | None = None) -> list[dict]:
    """Dec 10 (Oprah: her face hard to read in the dark red / navy zones, shots looked alike, no gate flagged a dark face): BLOCKING. In every room shot where the hero's face points at the lens, the median luma of the face core must be >= FACE_DARK_MIN,
    and a face under FACE_DARK_LOSS may not sit on a background ring under FACE_DARK_BG (dark on dark). Thresholds calibrated on the good frames of Messi / Taylor / Jokic and the bad ones of Oprah (see the constants)."""
    try:
        from PIL import Image
    except Exception:
        return []
    fails = []
    for p in probes:
        sh, f, fb, h = p.get("shot"), p.get("f"), p.get("faceBox"), p.get("hero")
        if not fb or not h or not h.get("inFrame") or (p.get("pins") or (p.get("insert") and not p.get("pic"))):
            continue
        if float((p.get("face") or {}).get("ang", 0) or 0) > 65:      # the back of his head has no face to read (the back_only / face_hidden rules own that)
            continue
        if shots is not None and isinstance(sh, int) and 0 <= sh < len(shots) and not shots[sh].get("build"):
            continue
        img = Path(f"{prefix}{f}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        if im.size[0] > 360:      # (the thresholds were calibrated on 170 px tiles; a 360 px copy keeps the ring loop fast on the 1080 px stills)
            im = im.resize((360, round(im.size[1] * 360 / im.size[0])), Image.BILINEAR)
        st = face_luma_stats(im, fb)
        if st is None:
            continue
        fl, bl, _ = st
        if fl < FACE_DARK_MIN:
            fails.append({"rule": "face_dark", "shot": sh, "frame": f, "detail": f"his face reads luma {fl:.0f} (< {FACE_DARK_MIN:.0f}) on a background of {bl:.0f}: too dark to read in this zone's light"})
        elif fl < FACE_DARK_LOSS and bl < FACE_DARK_BG:
            fails.append({"rule": "face_dark", "shot": sh, "frame": f, "detail": f"his face (luma {fl:.0f}) is lost on a dark background ({bl:.0f} < {FACE_DARK_BG:.0f})"})
    return fails


def card_key(c: dict) -> tuple:
    return (str(c.get("text") or "").strip().lower(), str(c.get("sub") or "").strip().lower())


def wide_combo(s: dict) -> tuple | None:
    """(picture, camera side, size, background zone, hero position) of a wide / crowd picture, from its solved rig numbers (plan data `wr` = {a: azimuth rad, k: distance scale, h: height scale, sx: hero offset in the frame})"""
    wr = s.get("wr")
    if s.get("pic") not in ("wide", "crowd") or not isinstance(wr, dict):
        return None
    a, k, sx = float(wr.get("a", 0) or 0), float(wr.get("k", 1) or 1), float(wr.get("sx", 0) or 0)
    return (s["pic"], 1 if a >= 0 else -1, round(k / 0.15) * 0.15, round(a / 0.35), (sx > 0.2) - (sx < -0.2))


def check_plan(shots: list[dict], live: bool, zones: int = 0) -> list[dict]:
    """Dec 8 (Sam, Taylor 5: the "149 SHOWS" card twice, five wides of one stage): plan rules for a LIVE reel. (1) each figure card plays ONCE per reel; (2) every wide / crowd picture is a combination of
    (camera side, size, background zone, hero position) not used yet in the reel"""
    fails, seen_c, seen_w = [], {}, {}
    if not live:
        return fails
    if zones >= 2:      # Dec 9 (Sam, Taylor 6: the whole reel on one purple stage): the PLACE TRACK. A zone never has more than 2 non-insert shots in a row, and a reel with 3+ room lines visits at least 2 zones
        run, last, seen_z = 0, None, set()
        for i, s in enumerate(shots):
            if not s.get("build"):
                run, last = 0, None
                continue
            seen_z.add(str(((s.get("build") or {}).get("theme") or {}).get("zone") or ""))
            if (s.get("act") or {}).get("pins"):
                continue
            z = str(((s.get("build") or {}).get("theme") or {}).get("zone") or "") + ("~corner" if ((s.get("build") or {}).get("theme") or {}).get("corner") else "")      # (Dec 11: a corner of a room - another layout / side of it - is its own place in the run)
            run = run + 1 if z == last else 1
            last = z
            if run > 2:
                fails.append({"rule": "zone_run", "shot": i, "frame": s.get("a"), "detail": f"{run} non-insert shots in a row in zone {z or 'home'!r}: move the line to another zone of his world"})
        if len(seen_z) < 2 and sum(1 for s in shots if s.get("build")) >= 6:
            fails.append({"rule": "zone_track", "shot": 0, "frame": 0, "detail": "the whole reel stays in one place: the lines must move through the zones of his world"})
    fails += check_hero_acts(shots)
    from . import room_kits as _rk
    for i, s in enumerate(shots):      # Dec 10 (Oprah: dark skin in navy zones, face luma 17-38): a zone whose predicted face luma (skin luma x 0.8 x the zone's light strength) is under FACE_ZONE_MIN is never chosen
        zk = str(((s.get("build") or {}).get("theme") or {}).get("zone") or "")
        skin = (((s.get("chars") or [{}])[0] or {}).get("look") or {}).get("skin")
        if s.get("build") and zk and skin and not (s.get("act") or {}).get("pins") and _rk.zone_face_luma(skin, zk) < FACE_ZONE_MIN:
            fails.append({"rule": "zone_face_dark", "shot": i, "frame": s.get("a"), "detail": f"zone {zk!r} lights his face to about {_rk.zone_face_luma(skin, zk):.0f} (< {FACE_ZONE_MIN:.0f}): a lighter zone of his world"})
    from . import framing_rules
    from . import act_motion
    from . import act_judge as _aj
    fails += _aj.sit_errors(shots)      # Dec 11 (L7): sit_window - a gate frame of a seated act cut where the paper is not on the desk
    fails += _aj.turn_errors(shots)      # Dec 11 (L9): act_turn - a gate frame of a spinning act cut (mocap_suit) with his back to the lens
    fails += act_motion.errors(shots)      # Dec 10 round 2: act_idle_plan - both gate frames of a hero act cut sit where the act's measured motion is not idle
    fails += framing_rules.errors(shots)      # Dec 10: card_framing / pair_framing (the gate's card_hidden / face_cut / bystander_big, predicted from the plan)
    from . import toon as _toon
    for i in range(1, len(shots) if zones >= 2 else 0):      # (5) act_run_look: consecutive cuts of one act differ in zone colour or camera (planner: toon.live_run_look)
        s, p = shots[i], shots[i - 1]
        okc = lambda x: x.get("build") and not (x.get("act") or {}).get("pins") and not x.get("pic") and not x.get("cam") and isinstance(x.get("act"), dict) and x["act"].get("kind") and x["act"].get("kind") != "open_door"      # noqa: E731
        if okc(s) and okc(p) and s["act"]["kind"] == p["act"]["kind"] and _toon.run_cut_alike(p, s):
            fails.append({"rule": "act_run_look", "shot": i, "frame": s.get("a"), "detail": f"shot {i} repeats act {s['act']['kind']!r} right after shot {i - 1} in a zone of the same colour with a similar camera: another zone colour or the opposite camera side + another size"})
    if zones >= 2:      # Dec 11 (L18): act_adjacent - no act twice in a row across a line boundary, a two-person act at most 2 cuts in a row
        fails += _toon.act_adjacent_errors(shots)
        fails += _toon.act_cap_errors(shots)      # Dec 11 (L22): one act plays at most ACT_CAP cuts per reel
    if zones >= 2:      # Dec 11 (L6): act_type_repeat - consecutive cuts of one act differ in shot type AND camera side
        fails += _toon.act_type_errors(shots)
    if zones >= 2:      # Dec 11 (L3): look_repeat - a zone is never entered twice in the same colour tone / layout variant (the same place is what the gate's repeated_shot cannot tell apart)
        fails += _toon.look_repeat_errors(shots)
    for i, s in enumerate(shots):
        for c in s.get("cards") or []:
            k = card_key(c)
            if k[0] and k in seen_c and seen_c[k] != i:
                fails.append({"rule": "card_repeat", "shot": i, "frame": s.get("a"), "detail": f"the card {k[0]!r} already played in shot {seen_c[k]}: each card plays once per reel"})
            seen_c.setdefault(k, i)
        w = (wide_combo(s) or (None,))[1:] or None      # (side, size, zone, hero position): a crowd POV counts like a wide
        if w is not None:
            if w in seen_w:
                fails.append({"rule": "wide_repeat", "shot": i, "frame": s.get("a"), "detail": f"wide {w} already used in shot {seen_w[w]}: a wide must be a new (side, size, zone, hero position) combination"})
            seen_w.setdefault(w, i)
    return fails


FACE_KEYS_IGNORED = ("flat", "text")


LINE_GATED_ACTS = ("mocap_suit", "count_cash", "raise_trophy", "sign_at_desk", "watch_counter", "point_map", "slap_card", "handshake_deal", "stack_boxes", "laptop_chart", "paint_banner", "stamp_papers", "sort_records", "build_model")      # acts that need words in their line (toon.live_act_fits_line)
LIVE_TRIP_ACTS = ("clean_ocean", "pump_well", "plant_tree")      # trip acts (toon.LIVE_SOUVENIR)


def _toon_fits(kind: str, line: str) -> bool:
    from . import toon as _t
    return _t.live_act_fits_line(kind, line)


def check_hero_acts(shots: list[dict]) -> list[dict]:
    """Dec 10 (Sam, Messi sheet: shots standing and smiling, a desk on the pitch, a moustache-only face, Taylor's same pose on the same stage): plan rules for a LIVE reel.
    (1) hero_idle_act: every hero shot plays a real ACTION act (room_kits.LIVE_ACTION_ACTS): a stand / idle / talk pose, no act, or a passive one (a wind-up behind a wall screen, a counter stare) fails.
    (2) indoor_act_outdoors: an indoor-only act (desk, board, screen, counter) in an outdoor zone / outdoor set fails.
    (3) act_zone_repeat: two shots of DIFFERENT lines (a line = a run of cuts with the same act) within LIVE_REPEAT_WINDOW shots never share (act, zone): another act or another room, not just another camera.
    (4) face_variant: the hero's look (beard, hair, skin, hat, glasses ...) is the same in every shot."""
    from . import room_kits as rk
    fails: list[dict] = []
    for i, s in enumerate(shots):
        a = s.get("act") if isinstance(s.get("act"), dict) else {}
        kind = a.get("kind")
        if a.get("pins") or s.get("pic") == "prop" or not (s.get("build") or s.get("act") or s.get("chars")):      # a hand insert / an object picture / a bare plan stub: no person to judge
            continue
        if kind in rk.LIVE_EMOTE_ACTS and any(not x.get("build") and (x.get("act") or {}).get("kind") in LIVE_TRIP_ACTS for x in shots[:i]):      # (the closing shot back home after a trip is the one place home_cheer stands)
            continue
        if kind not in rk.LIVE_ACTION_ACTS:
            fails.append({"rule": "hero_idle_act", "shot": i, "frame": s.get("a"), "detail": f"the planned hero act {kind!r} is a stand / idle / talk pose or a passive act: nobody is ever idle, give him an action tied to the line (his sport, his work, a signing, a trophy ...)"})
        from . import act_judge
        if kind in rk.LIVE_ACTION_ACTS and act_judge.unjudged(s):      # plan rule (no render): both gate frames sit in the act's first 0.65 s, where the probe measures no motion
            fails.append({"rule": "hero_idle_act", "shot": i, "frame": s.get("a"), "detail": f"act {kind!r} is under 0.65 s old at both gate frames (n {s.get('n')}, t0 {s.get('t0', 0)}): no motion is ever measured, he may just stand there: start it later (t0)"})
        line = str(s.get("_txt") or s.get("line") or "")
        if kind in LINE_GATED_ACTS and line and not _toon_fits(kind, line):      # Dec 11 (L16, taylor 8 count_cash on "149 shows in 51 cities"): an act that needs its words (cash <- money, trophy <- award, desk <- deal / writing, map <- places, ranking board <- ranking) never plays another line
            fails.append({"rule": "hero_act_line", "shot": i, "frame": s.get("a"), "detail": f"act {kind!r} does not answer the line {line[:60]!r}: every shot shows what its line says (a place line -> the map, a money line -> cash, an award -> the trophy, a ranking -> the board, else his own work)"})
        zone = str(((s.get("build") or {}).get("theme") or {}).get("zone") or "")
        if kind in rk.INDOOR_ACTS and (zone in rk.OUTDOOR_ZONE_KINDS or (not s.get("build") and s.get("set") in rk.OUTDOOR_SETS)):
            fails.append({"rule": "indoor_act_outdoors", "shot": i, "frame": s.get("a"), "detail": f"{kind!r} needs a room (desk / board / screen / counter) but the shot is in the outdoor {zone or s.get('set')!r}"})
    runs, run_of = [], {}
    for i, s in enumerate(shots):
        k = (s.get("act") or {}).get("kind") if isinstance(s.get("act"), dict) else None
        if not s.get("build") or not k:
            continue
        if runs and runs[-1][-1] == i - 1 and (shots[i - 1].get("act") or {}).get("kind") == k:
            runs[-1].append(i)
        else:
            runs.append([i])
        run_of[i] = len(runs) - 1
    for i, r in sorted(run_of.items()):
        s = shots[i]
        a = s["act"]
        if a.get("pins") or s.get("zi") is None or a.get("kind") == "open_door":
            continue
        for j, rj in run_of.items():
            x = shots[j]
            if j < i and rj != r and not (x.get("act") or {}).get("pins") and x.get("zi") == s.get("zi") and x["act"].get("kind") == a.get("kind") and i - j <= rk.LIVE_REPEAT_WINDOW:
                fails.append({"rule": "act_zone_repeat", "shot": i, "frame": s.get("a"), "detail": f"act {a.get('kind')!r} in zone #{s.get('zi')} was already played by shot {j} (a different line): another act or another room, not just another camera"})
                break
    looks = [(i, {k: v for k, v in ((s.get("chars") or [{}])[0].get("look") or {}).items() if k not in FACE_KEYS_IGNORED}) for i, s in enumerate(shots) if s.get("chars")]
    if looks:
        ref = looks[0][1]
        for i, lk in looks[1:]:
            diff = sorted(k for k in set(ref) | set(lk) if ref.get(k) != lk.get(k))
            if diff:
                fails.append({"rule": "face_variant", "shot": i, "frame": shots[i].get("a"), "detail": f"the hero's look differs from shot {looks[0][0]} in {diff}: his face / kit must be the same in every shot"})
    return fails


def check_repeats(probes: list[dict], prefix: str, thr: float = 20.0) -> list[dict]:
    """Repeated-picture rule on the rendered stills: 18x32 grey thumbnails, two DIFFERENT shots with a mean abs difference < thr (of 255) are the same picture."""
    try:
        from PIL import Image
    except Exception:
        return []
    th = {}
    for p in probes:
        f = Path(f"{prefix}{p.get('f')}.jpg")
        if f.exists():
            th[(p["shot"], p["f"])] = list(Image.open(f).convert("L").resize((18, 32)).getdata())
    keys, fails = sorted(th), []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a[0] == b[0]:
                continue
            d = sum(abs(x - y) for x, y in zip(th[a], th[b])) / len(th[a])
            if d < thr:
                fails.append({"rule": "repeated_picture", "shot": b[0], "frame": b[1], "detail": f"shot {b[0]} looks like shot {a[0]} (diff {d:.1f} < {thr})"})
    return fails


REPEAT_MAD = 34.0         # Dec 7 (tuned on Taylor 3 / 4): mean abs RGB difference (of 255) of two shots' middle frames, each Gaussian-blurred and shrunk to 8x14, below this = the same picture
REPEAT_BLUR = 6           # (blur radius at 170x302): small shifts of the same composition must not count as "different"


def _repeat_thumb(path):
    """8x14 blurred RGB thumbnail of a still (shift-tolerant: the same picture nudged a few pixels still matches)"""
    from PIL import Image, ImageFilter
    im = Image.open(path).convert("RGB").resize((170, 302), Image.BILINEAR).filter(ImageFilter.GaussianBlur(REPEAT_BLUR)).resize((8, 14), Image.BILINEAR)
    return list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())


def repeat_score(a, b) -> float:
    """mean abs difference over the RGB channels of two thumbnails (0 = identical, ~100 = unrelated)"""
    return sum(abs(x[k] - y[k]) for x, y in zip(a, b) for k in range(3)) / (3 * len(a))


def middle_frames(probes: list[dict], shots: list[dict]) -> dict[int, int]:
    """shot index -> the probed frame closest to that shot's middle"""
    out: dict[int, int] = {}
    for i, s in enumerate(shots):
        mid = int(s["a"]) + int(s["n"]) // 2
        fs = [p["f"] for p in probes if p.get("shot") == i and p.get("f") is not None]
        if fs:
            out[i] = min(fs, key=lambda f: abs(f - mid))
    return out


def check_repeated_shots(probes: list[dict], prefix: str, shots: list[dict], mad: float = REPEAT_MAD) -> list[dict]:
    """Dec 8 (Sam, Taylor 5: shots 4 and 10 were the same mic close-up, 7 / 8 / 12 / 15 the same stage wide): each shot's middle frame is compared with ALL earlier shots (not only the previous two):
    a blurred-thumbnail difference below `mad` = repeated_shot (threshold tuned on real Taylor sheets: see REPEAT_MAD, unchanged). Plus the BUILD insert rule (repeat_check.repeated_inserts, SSIM 0.70):
    every product insert against EVERY earlier insert, compared on the PRODUCT crop (whole inserts share the floor and wall)."""
    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return []
    mids, th, fails = middle_frames(probes, shots), {}, []
    for i, f in mids.items():
        fp = Path(f"{prefix}{f}.jpg")
        if fp.exists():
            th[i] = _repeat_thumb(fp)
    for i in sorted(th):
        for j in sorted(k for k in th if k < i):
            d = repeat_score(th[i], th[j])
            if d < mad:
                fails.append({"rule": "repeated_shot", "shot": i, "frame": mids[i], "detail": f"shot {i} looks like shot {j}: blurred-picture difference {d:.1f} (< {mad})"})
                break
    ins = []
    for i, f in mids.items():
        pr = next((p for p in probes if p.get("shot") == i and p.get("f") == f), None)
        if pr and pr.get("pins") and (pr.get("product") or {}).get("box"):
            ins.append((i, f"{prefix}{f}.jpg", pr["product"]["box"]))
    from .repeat_check import repeated_inserts
    seen = {x["shot"] for x in fails}
    for x in repeated_inserts(ins):
        if x["shot"] not in seen:
            x["frame"] = mids[x["shot"]]
            fails.append(x)
    return fails


SIT_ACTS = ("sign_at_desk", "type_code")


def back_off_picture(s: dict) -> str | None:
    """Dec 12 (L31): a picture shot (face / mid / wide) whose head is cut by the frame backs its own camera off 25% (face: fr.dk, mid / wide: wr.k; the distance factor of Ah.tsx); None = nothing left to back off"""
    key, tab, top = ("fr", "dk", 2.0) if s.get("pic") == "face" else ("wr", "k", 1.8)
    cur = dict(s.get(key) or {})
    d0 = float(cur.get(tab, 1.0) or 1.0)
    if d0 >= top - 1e-6:
        return None
    cur[tab] = round(min(top, d0 * 1.25), 3)
    s[key] = cur
    return f"the {s['pic']} picture cut his head - camera backed off ({key}.{tab} {cur[tab]})"


SWAP_ACT = {"idle": "point_map"}


def autofix(shots: list[dict], verdict: dict, plan: dict | None = None) -> list[str]:
    """Edit the plan's shots in place for what the probe found; returns what it did. Camera first (dolly in / swing), then the act."""
    done = []
    by = {}
    for x in verdict["fails"]:
        by.setdefault(x["rule"], set()).add(x["shot"])
    for i in sorted(by.get("hero_off_frame", set()) - by.get("hero_small", set())):      # cropped by the frame: pull OUT, never in
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            a["k"] = min(1.5, round(a.get("k", 1.0) * 1.25, 3))
            shots[i]["alt"] = a
            shots[i]["minHero"] = max(0.25, round(float(shots[i].get("minHero") or 0.33) - 0.05, 2))
            done.append(f"shot {i}: pull out (k {a['k']}) - hero cropped by the frame")
    for i in sorted(by.get("hero_small", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            shots[i]["minHero"] = round(min(0.6, float(shots[i].get("minHero") or 0.33) + 0.06), 2)    # run-act tracking camera target (Ah.tsx)
            k = max(0.4, round((shots[i].get("alt") or {}).get("k", 1.0) * 0.75, 3))   # stepwise: each round dollies 25% closer
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: dolly in (k {k})")
    for i in sorted(by.get("hero_huge", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            k = min(2.2, round(a.get("k", 1.0) * 1.3, 3))
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: hero fills the frame, dolly out (k {k})")
    for i in sorted(by.get("face_cut", set())):      # Dec 12 (L31, cloud 48969033530 jokic 2: a FACE picture at dk 1.0 cut his big head, 77% inside the frame, and no autofix touched a picture shot): the picture's own camera backs off 25% a round
        if 0 <= i < len(shots) and shots[i].get("pic") in ("face", "mid", "wide") and not shots[i].get("cam") and not (shots[i].get("act") or {}).get("pins"):
            note = back_off_picture(shots[i])
            if note:
                done.append(f"shot {i}: {note}")
    for i in sorted(by.get("face_cut", set()) | by.get("bystander_big", set())):      # Dec 9 (Messi: the deal partner / a bystander cut by the edge or filling 22% of an act cut): the camera backs off, recentres, then swings to the other side
        if 0 <= i < len(shots) and not shots[i].get("cam") and not shots[i].get("pic") and not (shots[i].get("act") or {}).get("pins"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0, "dx": 0.0})
            n = int(a.get("bsFix", 0))
            if n >= 3 and (shots[i].get("act") or {}).get("kind") in PARTNER_ACTS:      # three camera tries and the partner is still cut / huge: a solo act of the room instead
                solo = _toon.live_solo_act(shots, i, plan, tuple(PARTNER_ACTS) + SIT_ACTS)      # Dec 11 (L16): an action act that answers the line, never the home_cheer emote
                if solo:
                    for q2 in _toon.live_swap_act(shots, i, solo):
                        shots[q2]["alt"] = {**(shots[q2].get("alt") or {}), "bsFix": 0, "k": 1.0, "dx": 0.0}
                    done.append(f"shot {i}: partner act swapped for the solo act {solo!r} (the partner stayed cut by the frame)")
                    continue
            if n >= 3 and shots[i].get("zi") is not None and len(zones) >= 2 and str(zones[shots[i]["zi"]].get("kind") or "") in _toon.ZONE_AUDIENCE and not int(shots[i].get("_audtried", 0)):      # Dec 10: the faces cut by the edge are the zone's crowd: the shot moves to a zone without an audience
                ok = [c for c in range(len(zones)) if c != shots[i]["zi"] and str(zones[c].get("kind") or "") not in _toon.ZONE_AUDIENCE and _toon.live_zone_allows((shots[i].get("act") or {}).get("kind"), zones[c])]
                if ok:
                    c = max(ok, key=lambda c: _toon.zone_distance(zones[c], zones[shots[i]["zi"]]))
                    _toon.live_set_zone(shots[i], zones[c], dict(zones[0].get("theme") or {}), 0); shots[i]["zi"] = c; shots[i]["_audtried"] = 1
                    a["bsFix"] = 0; a["k"] = min(1.0, float(a.get("k", 1.0))); shots[i]["alt"] = a
                    done.append(f"shot {i}: the cut faces are the zone's crowd - moved to the zone {zones[c]['id']!r}")
                    continue
            k0 = float(a.get("k", 1.0)); yaw0 = float(a.get("yaw") or 0.0)
            if n >= 0 and (shots[i].get("build") or {}).get("pieces"):      # Dec 10 (Messi shots 5 / 11: 3 rounds were not enough to reach this step): first hit; a desk worker / seated person of the room stays cut by the edge: the room's people-pieces are left out of THIS shot (the line's act and the hero stay)
                pcs = shots[i]["build"]["pieces"]; hid = [pc for pc in pcs if pc.get("name") in ("desk", "counter", "pcmonitor") and not pc.get("skip")]
                if hid:
                    shots[i]["build"]["pieces"] = [({**pc, "skip": True} if pc in hid else pc) for pc in pcs]
                    done.append(f"shot {i}: a seated person stays cut by the frame - desk pieces left out of this shot")
                    a["bsFix"] = n + 1; shots[i]["alt"] = a
                    continue
            step = [(0.0, yaw0, min(1.5, k0 * 1.2)), (0.0, -(yaw0 or 0.3), min(1.5, k0 * 1.3)), (0.0, 0.0, min(1.6, k0 * 1.45)), (-float(a.get("dx") or 0.2), 0.2, 1.5)][min(n, 3)]
            a.update({"dx": step[0], "yaw": step[1], "k": round(step[2], 3), "bsFix": n + 1})
            shots[i]["alt"] = a
            done.append(f"shot {i}: a person is cut / too big - camera recentred and backed off (k {a['k']}, yaw {a['yaw']})")
    from . import act_judge as _aj3
    for i in sorted(by.get("back_view", set()) | by.get("face_hidden", set()) | by.get("act_turn", set())):      # Dec 11 (L9, oprah 6 mocap_suit spin): the act itself turns his back at that act time - the take replays from a time he faces the lens (a camera swing cannot follow a full turn)
        if 0 <= i < len(shots) and _aj3.turn_bad(shots[i]):
            _aj3.fix_turn(shots[i])
            done.append(f"shot {i}: the act turns his back to the lens at that act time - the take starts at {_aj3.start_of(shots[i]):.2f} s")
            for r in ("back_view", "face_hidden", "act_turn"):
                by.get(r, set()).discard(i)      # (the take moved: no camera swing on top)
    fh_done: set = set()      # Dec 11 (L20): the face_hidden swing and the back_view swing both turned the SAME cut in one round (+0.45 then -0.45 = back where it began): one swing per cut per round
    for i in sorted(by.get("face_hidden", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            fh_done.add(i)
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0})
            n = int(a.get("faceFix", 0))
            ang = max([float(m) for x in verdict["fails"] if x["rule"] == "face_hidden" and x["shot"] == i for m in re.findall(r"face (\d+(?:\.\d+)?) deg", str(x["detail"]))] or [0.0])
            y0, prev = float(a.get("yaw") or 0.0), a.get("faceAng")
            sgn = float(a.get("faceSgn") or 1.0)
            if prev is not None and ang >= float(prev) - 2.0:
                sgn = -sgn          # Dec 10 (Messi shot 4): the last swing did not turn the face towards the lens: the other side (measured, not a fixed -0.45 / +0.45 cycle)
            yaw = 0.0 if (n == 0 and y0) else round(max(-0.9, min(0.9, y0 + sgn * 0.45)), 2)      # straight on first
            shots[i]["alt"] = {**a, "yaw": yaw, "faceFix": n + 1, "faceAng": ang, "faceSgn": sgn}
            done.append(f"shot {i}: face hidden, camera yaw {yaw}")
    for i in sorted(by.get("occlusion", set())):
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0}
            shots[i]["alt"] = {**a, "yaw": -0.4 if a.get("yaw", 0) >= 0 else 0.4, "k": min(0.85, a.get("k", 1.0)), "dy": 0.25}
            shots[i]["chars"] = [c for c in shots[i].get("chars", []) if not c.get("fg")]
            done.append(f"shot {i}: swing camera + drop foreground people")
    for i in sorted(by.get("wall_text_partial", set())):       # swing the camera first; if it is still half visible, hide that name for the shot
        if 0 <= i < len(shots):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            n = int(a.get("textFix", 0))
            if n == 0 and not shots[i].get("cam"):
                a.update({"yaw": -0.35 if a.get("yaw", 0) >= 0 else 0.35, "textFix": 1})
                shots[i]["alt"] = a
                done.append(f"shot {i}: wall text half visible, camera yaw {a['yaw']}")
            else:
                shots[i]["noWallText"] = True
                done.append(f"shot {i}: wall text half visible, hidden for this shot")
    for i in sorted(by.get("text_off_screen", set())):
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0}
            n = int(a.get("tpFix", 0))      # Dec 9 (Messi shot 0): a repeat of the SAME pull-back changed nothing, each round now backs off further and recentres
            shots[i]["alt"] = {**a, "k": round(min(1.8, max(1.15, a.get("k", 1.0)) * (1.0 + 0.15 * n)), 3), "dx": 0.0 if n else a.get("dx", 0.0), "tpFix": n + 1}
            done.append(f"shot {i}: pull back for the text panel (k {shots[i]['alt']['k']})")
    for i in sorted(by.get("sit_no_seat", set())):
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") in SIT_ACTS:
            shots[i]["act"] = {**shots[i]["act"], "kind": "point_map"}
            done.append(f"shot {i}: sit act swapped for point_map (no seat)")
    from . import toon as _toon
    from . import room_kits as _rk
    zones = (plan or {}).get("live_zones") or []
    field, sport = str((plan or {}).get("live_field") or ""), (plan or {}).get("live_sport")
    for i in sorted(by.get("back_view", set()) | by.get("hero_tiny", set())):      # Dec 11 (LIVE round 4): a wide / mid picture camera moves nearer, lower and straighter on his face (each round 15% closer, azimuth x 0.6, never steeper than 0.9 x); a face picture backs its distance factor in
        if not (0 <= i < len(shots)) or shots[i].get("cam") or (shots[i].get("act") or {}).get("pins") or (i in fh_done and not shots[i].get("pic")):
            continue
        sx = shots[i]
        if sx.get("pic") in ("wide", "mid") and sx.get("wr"):
            wr = dict(sx["wr"])
            td = any(x["shot"] == i and x["rule"] == "back_view" and "top-down" in str(x.get("detail")) for x in verdict["fails"])      # Dec 11 (L7): a top-down lens comes DOWN (h x 0.7: 40% lower each round), not just nearer
            wr.update({"k": round(max(0.4, float(wr.get("k", 1.0) or 1.0) * 0.85), 3), "a": round(float(wr.get("a", 0.0) or 0.0) * 0.6, 3), "h": round(max(0.2, float(wr.get("h", 1.0) or 1.0) * 0.7) if td else min(float(wr.get("h", 1.0) or 1.0), 0.9), 3), "picFix": int(wr.get("picFix", 0)) + 1})
            sx["wr"] = wr
            done.append(f"shot {i}: {sx['pic']} picture camera nearer / straighter (k {wr['k']}, a {wr['a']}) - tiny hero or filmed from behind")
        elif sx.get("pic") == "face" and sx.get("fr"):
            fr = dict(sx["fr"]); fr["dk"] = round(max(0.7, float(fr.get("dk", 1.0) or 1.0) * 0.85), 3); fr["an"] = round(float(fr.get("an", 0.0) or 0.0) * 0.6, 3); sx["fr"] = fr
            done.append(f"shot {i}: face picture nearer (dk {fr['dk']})")
        elif not sx.get("pic") and "back_view" in {x["rule"] for x in verdict["fails"] if x["shot"] == i}:
            a = dict(sx.get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0})
            n = int(a.get("faceFix", 0))
            a.update({"yaw": round(max(-0.9, min(0.9, (-0.45 if float(a.get("yaw") or 0) > 0 else 0.45) if n else 0.0)), 2), "faceFix": n + 1})
            if any(x["shot"] == i and x["rule"] == "back_view" and "top-down" in str(x.get("detail")) for x in verdict["fails"]):
                a["dy"] = round(min(float(a.get("dy", 0.0) or 0.0), 0.0) - 0.15, 3)      # Dec 11 (L7): top-down act cut: the lens comes down
            sx["alt"] = a
            done.append(f"shot {i}: back view, camera yaw {a['yaw']}")
    from . import act_judge as _aj2
    for i in sorted(by.get("sit_idle", set()) | by.get("sit_window", set())):      # Dec 11 (L7): the take replays from where both gate frames sign / stand (the paper is on the desk, or he is up)
        if 0 <= i < len(shots) and _aj2.sit_unseen(shots[i]):
            _aj2.fix_sit(shots[i])
            done.append(f"shot {i}: seated act replayed from act time {_aj2.start_of(shots[i]):.2f} s (gate frames sign or stand)")
    for i in sorted(by.get("sit_idle", set())):      # Dec 11 (taylor 16 / 17): a seated act whose work is not seen: the camera comes in and faces the paper; still unseen -> a standing act of the line
        if not (0 <= i < len(shots)) or shots[i].get("cam"):
            continue
        if shots[i].get("pic"):      # Dec 11 (L13, messi 1: a seated WIDE, the paper off the frame edge): no camera of a picture cut keeps the paper in the frame = the shot becomes the act's own cut, which does
            for _k in ("pic", "wr", "fr", "pk"):
                shots[i].pop(_k, None)
            shots[i]["alt"] = {"yaw": 0.0, "k": 0.85, "dy": 0.25}
            shots[i].pop("insert", None)
            done.append(f"shot {i}: seated picture cut without the paper in the frame -> the act's own camera")
            continue
        a = dict(shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0})
        n = int(a.get("sitFix", 0))
        if n < 2:
            a.update({"k": round(max(0.5, float(a.get("k", 1.0) or 1.0) * 0.8), 3), "yaw": 0.0, "dy": 0.25, "sitFix": n + 1})
            shots[i]["alt"] = a
            done.append(f"shot {i}: seated act, camera nearer and square on the paper (k {a['k']})")
        elif (shots[i].get("act") or {}).get("kind") in SIT_ACTS:
            from . import toon as _t2
            solo = _t2.live_solo_act(shots, i, plan, SIT_ACTS + tuple(PARTNER_ACTS))      # Dec 11 (L16): a standing action act that answers the line (never the home_cheer emote)
            for q in (_t2.live_swap_act(shots, i, solo) if solo else []):
                done.append(f"shot {q}: seated act with nothing seen swapped for the standing act {solo!r}")
    for i in sorted(by.get("head_grey", set()) | by.get("jersey_colour", set())):      # Dec 12 (L26, cloud 48927339625: messi 7 head violet at tone 6, jokic 9 kit green at tone 9, a saturated teal wall): a FAR tone (>= 4) tints the hero's skin / kit - the shot goes back to a base tone (1 daylight, 2 his colour, 3 opposite hue) of its own zone before any zone move
        if not (0 <= i < len(shots)) or (shots[i].get("act") or {}).get("pins") or shots[i].get("zi") is None or not (0 <= int(shots[i]["zi"]) < len(zones)):
            continue
        tn = int(((shots[i].get("build") or {}).get("theme") or {}).get("tone") or 0)
        if tn < 4 or shots[i].get("_tone_safe"):
            continue
        used = {int((((x.get("build") or {}).get("theme") or {}).get("tone")) or 0) for q, x in enumerate(shots) if q != i and x.get("zi") == shots[i]["zi"] and x.get("build")}
        nt = next((t for t in (1, 2, 3) if t not in used), 1)
        _toon.live_set_zone(shots[i], zones[int(shots[i]["zi"])], dict(zones[0].get("theme") or {}), 0, nt)
        shots[i]["_tone_safe"] = 1
        by.get("head_grey", set()).discard(i); by.get("jersey_colour", set()).discard(i)
        done.append(f"shot {i}: far tone {tn} tinted his head / kit - back to the base tone {nt} of its zone")
    for i in sorted(by.get("head_grey", set())):      # Dec 11: the zone's mood / light turned his skin grey or violet: the shot moves to the nearest zone that keeps skin warm (the home room has no mood)
        if not (0 <= i < len(shots)) or shots[i].get("zi") is None or len(zones) < 2 or (shots[i].get("act") or {}).get("pins"):
            continue
        ok = [c for c in range(len(zones)) if c != shots[i]["zi"] and _toon.live_zone_allows((shots[i].get("act") or {}).get("kind"), zones[c])]
        if ok:
            c = ok[0]
            _toon.live_set_zone(shots[i], zones[c], dict(zones[0].get("theme") or {}), 0); shots[i]["zi"] = c
            done.append(f"shot {i}: his head read grey / violet in this zone - moved to the zone {zones[c]['id']!r}")
    if by.get("look_repeat"):      # Dec 11 (L3): the look slot allocator: every shot of a zone on its own tone + layout, a full zone sends the shot to a free (spare) zone
        moved = _toon.live_look_slots(shots, zones)
        if moved:
            done.append(f"{moved} shot(s) moved to a free (zone, tone, layout) slot")
    if by.get("act_run_look"):      # Dec 10: consecutive cuts of one act in the same colour + camera: the planner's own fix (other zone colour, else opposite side + another size)
        moved = _toon.live_run_look(shots, zones)
        if moved:
            done.append(f"{moved} cut(s) of a repeated act moved to another zone colour / camera")
    from . import act_judge
    for i in sorted(by.get("idle_unjudged", set()) | {x for x in by.get("hero_idle_act", set()) if 0 <= x < len(shots) and act_judge.unjudged(shots[x])}):      # Dec 10: the same act, started where the later gate frame is judged
        if 0 <= i < len(shots) and act_judge.unjudged(shots[i]):
            act_judge.fix_unjudged(shots[i])
            done.append(f"shot {i}: act started at {act_judge.start_of(shots[i]):.1f} s so the later gate frame is judged for motion")
        elif 0 <= i < len(shots) and i in by.get("idle_unjudged", set()) and shots[i].get("act"):
            a = dict(shots[i]["act"]); off = float(a.pop("off", 0) or 0); shots[i]["act"] = a
            shots[i]["t0"] = int(shots[i].get("t0") or 0) + int(round(off * 30)) + 12      # (the plan thought it judged: 12 frames later still)
            done.append(f"shot {i}: act replayed 0.4 s later (probe judged no frame)")
    for i in sorted(by.get("hero_idle_act", set()) | by.get("hero_act_line", set())):      # Dec 10: nobody is ever idle: the line's act becomes an action act of his sport / work (Dec 11 L16: and one that answers the line)
        if 0 <= i < len(shots) and not (shots[i].get("act") or {}).get("pins") and ((shots[i].get("act") or {}).get("kind") not in _toon.LIVE_ACTION_ACTS or i in by.get("hero_act_line", set())):
            nxt = _toon.live_other_act(shots, i, field, sport, zones) or next((a for a in _toon.live_alt_pool(field, sport)), None)
            if nxt:
                live = _toon.live_swap_act(shots, i, nxt)
                done.append(f"shots {live}: idle / passive act replaced by the action act {nxt!r}")
    for i in sorted(by.get("indoor_act_outdoors", set())):      # Dec 10: a desk never stands on a pitch: the shot moves to an indoor zone of his world; none -> another act
        if 0 <= i < len(shots):
            k = (shots[i].get("act") or {}).get("kind")
            ok = [c for c in range(len(zones)) if _toon.live_zone_allows(k, zones[c])] if shots[i].get("zi") is not None and not _toon.live_zone_allows(k, zones[shots[i]["zi"]]) else []
            if ok:
                idx = [q for q, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not _toon.zone_insert(x)]
                seq, me = [shots[q]["zi"] for q in idx], (idx.index(i) if i in idx else -1)
                run_ok = lambda c: all(not (z[q] == z[q + 1] == z[q + 2]) for z in [[c if m == me else v for m, v in enumerate(seq)]] for q in range(len(z) - 2))      # noqa: E731
                good = [c for c in ok if run_ok(c)] or ok
                c = max(good, key=lambda c: min([_toon.zone_distance(zones[c], zones[shots[q]["zi"]]) for q in idx if q != i and abs(q - i) <= 2] or [1.0]))
                _toon.live_set_zone(shots[i], zones[c], dict(zones[0].get("theme") or {}), 0); shots[i]["zi"] = c
                done.append(f"shot {i}: {k!r} needs a room - moved to the indoor zone {zones[c]['id']!r}")
            else:
                nxt = _toon.live_other_act(shots, i, field, sport, zones)
                if nxt:
                    done.append(f"shots {_toon.live_swap_act(shots, i, nxt)}: {k!r} cannot play outdoors - {nxt!r} instead")
    for i in sorted(by.get("act_zone_repeat", set()) | by.get("repeated_shot", set())):      # Dec 10 (Taylor 3x repeated_shot: the same singer pose on the same pink stage): a shot that repeats another one's act in the same zone changes the ACT first (another performance / behind-the-scenes act), then the room
        if 0 <= i < len(shots) and shots[i].get("build") and not _toon.zone_insert(shots[i]) and (shots[i].get("act") or {}).get("kind") not in (None, "open_door"):
            like = {int(m) for x in verdict["fails"] if x["rule"] in ("repeated_shot", "act_zone_repeat") and x["shot"] == i for m in re.findall(r"(?:like shot|by shot) (\d+)", str(x["detail"]))}
            k = shots[i]["act"]["kind"]
            same = [j for j in like if 0 <= j < len(shots) and (shots[j].get("act") or {}).get("kind") == k] or ([j for j in range(i) if (shots[j].get("act") or {}).get("kind") == k and shots[j].get("zi") == shots[i].get("zi") and j not in next((r for r in _toon.act_runs(shots) if i in r), [])] if i in by.get("act_zone_repeat", set()) else [])
            if same and int(shots[i].get("_atried", 0)) < 2:
                nxt = _toon.live_other_act(shots, i, field, sport, zones)
                if nxt:
                    for q in _toon.live_swap_act(shots, i, nxt):
                        shots[q]["_atried"] = int(shots[q].get("_atried", 0)) + 1
                    done.append(f"shot {i}: repeats shot {same[0]}'s act in the same zone - the line plays {nxt!r} instead of {k!r}")
                    by.get("repeated_shot", set()).discard(i)
    for i in sorted(by.get("unnamed_big_object", set())):      # Dec 10: the act draws an unnamed primitive (plates, discs): the line plays another action act
        if 0 <= i < len(shots) and shots[i].get("build") and not (shots[i].get("act") or {}).get("pins") and (shots[i].get("act") or {}).get("kind") not in (None, "open_door"):
            nxt = _toon.live_other_act(shots, i, field, sport, zones)
            if nxt:
                done.append(f"shots {_toon.live_swap_act(shots, i, nxt)}: act draws an unnamed object - {nxt!r} instead")
    for i in sorted(by.get("object_cut", set())):      # Dec 10: a hand insert whose object touches the frame edge takes the next insert camera; after the 3 cameras it becomes an ordinary acted cut
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("pins"):
            if int(shots[i].get("_octried", 0)) < (0 if shots[i]["act"].get("obj") == "cash" else 2):      # Dec 10 (Messi shot 15: the banknote fan is wider than the frame in all 3 insert cameras): cash goes straight to the ordinary acted cut
                shots[i]["act"] = {**shots[i]["act"], "pins": int(shots[i]["act"]["pins"]) % 3 + 1}; shots[i]["_octried"] = int(shots[i].get("_octried", 0)) + 1
                done.append(f"shot {i}: insert object cut by the frame - camera variant {shots[i]['act']['pins']}")
            else:
                shots[i]["act"] = {k: v for k, v in shots[i]["act"].items() if k not in ("pins", "obj")}
                for k in ("insert", "pic", "pk", "wr", "pw"):
                    shots[i].pop(k, None)
                shots[i]["alt"] = {"k": 0.85, "yaw": 0.2, "dy": 0.1, "dx": 0.0}
                done.append(f"shot {i}: the insert object stays cut - an ordinary acted cut instead")
    for i in sorted(by.get("face_variant", set())):      # Dec 10: the hero's look is the one of shot 0 in every shot
        if 0 < i < len(shots) and shots[0].get("chars") and shots[i].get("chars"):
            shots[i]["chars"][0]["look"] = dict(shots[0]["chars"][0].get("look") or {})
            done.append(f"shot {i}: hero look reset to the look of shot 0")
    if len(zones) >= 2:      # Dec 9: a repeated shot of the LIVE place track moves to ANOTHER ZONE of his world (not the zone of the shot it repeats, and never a 3rd shot in a row in one zone)
        for i in sorted(by.get("repeated_shot", set()) | by.get("act_zone_repeat", set())):
            s = shots[i] if 0 <= i < len(shots) else {}
            if not s.get("build") or s.get("zi") is None or _toon.zone_insert(s):
                continue
            like = {int(m) for x in verdict["fails"] if x["rule"] in ("repeated_shot", "act_zone_repeat") and x["shot"] == i for m in re.findall(r"(?:like|by) shot (\d+)", str(x["detail"]))}
            avoid = {s["zi"]} | {shots[j].get("zi") for j in like if 0 <= j < len(shots)}
            tried = int(s.get("_ztried", 0)) | (1 << s["zi"])
            seq = [(k, x.get("zi")) for k, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not _toon.zone_insert(x)]
            def run_ok(c):
                zs = [c if k == i else z for k, z in seq]
                return all(not (zs[q] == zs[q + 1] == zs[q + 2]) for q in range(len(zs) - 2))
            akind = (s.get("act") or {}).get("kind")
            cand = [c for c in range(len(zones)) if c not in avoid and not tried & (1 << c) and run_ok(c) and _toon.live_zone_allows(akind, zones[c])]
            nxt = max(cand, key=lambda c: min([_toon.zone_distance(zones[c], zones[a]) for a in avoid if a is not None] or [1.0]), default=None)      # Dec 9: the zone whose colour is FARTHEST from the zones of the shots it repeats (two dark zones look alike)
            if nxt is None:
                nxt = next((c for c in range(len(zones)) if c != s["zi"] and not tried & (1 << c) and run_ok(c) and _toon.live_zone_allows(akind, zones[c])), None)
            if nxt is None:      # Dec 10: every zone was tried once: start again with the zone farthest in colour from the shots it repeats (the ledger of tries restarts)
                tried = 1 << s["zi"]
                cand = [c for c in range(len(zones)) if c not in avoid and run_ok(c) and _toon.live_zone_allows(akind, zones[c])]
                nxt = max(cand, key=lambda c: min([_toon.zone_distance(zones[c], zones[a]) for a in avoid if a is not None] or [1.0]), default=None)
            if nxt is not None:
                s["_ztried"] = tried | (1 << nxt)
                before = [(k, x) for k, x in enumerate(shots[:i]) if x.get("build") and x.get("zi") is not None and not _toon.zone_insert(x)]
                visit, last = 0, None
                for k, x in before:      # a RE-ENTRY of a zone (it already had shots before, and not directly before this one) is another layout variant AND the camera on the other side
                    if x["zi"] == nxt and (last is None or last != nxt):
                        visit += 1
                    last = x["zi"]
                _toon.live_set_zone(s, zones[nxt], dict(zones[0].get("theme") or {}), visit)
                prior = [x for _, x in before if x["zi"] == nxt and (x.get("alt") or {}).get("yaw")]
                if prior and not s.get("cam") and not s.get("pic"):
                    a2 = dict(s.get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0}); a2["yaw"] = -abs(a2.get("yaw") or 0.35) * (1 if prior[-1]["alt"]["yaw"] > 0 else -1)
                    s["alt"] = a2
                s["zi"] = nxt
                done.append(f"shot {i}: repeated picture - moved to the zone {zones[nxt]['id']!r} of his world")
                by.get("repeated_shot", set()).discard(i); by.get("act_zone_repeat", set()).discard(i)
    for i in sorted(by.get("face_dark", set()) | by.get("zone_face_dark", set())):      # Dec 10 (Oprah): his face is too dark in this zone's light: the shot moves to the zone that lights his skin best (never a 3rd shot in a row in one zone, the act's indoor rule kept)
        s = shots[i] if 0 <= i < len(shots) else {}
        if len(zones) < 2 or not s.get("build") or s.get("zi") is None:
            continue
        skin = (((s.get("chars") or [{}])[0] or {}).get("look") or {}).get("skin")
        seq = [(k, x.get("zi")) for k, x in enumerate(shots) if x.get("build") and x.get("zi") is not None and not _toon.zone_insert(x)]

        def run_ok_f(c, i=i, seq=seq):
            zs = [c if k == i else z for k, z in seq]
            return all(not (zs[q] == zs[q + 1] == zs[q + 2]) for q in range(len(zs) - 2))
        akind = (s.get("act") or {}).get("kind")
        cand = [c for c in range(len(zones)) if c != s["zi"] and run_ok_f(c) and _toon.live_zone_allows(akind, zones[c]) and _rk.zone_face_luma(skin, zones[c].get("kind")) >= _toon.zone_face_luma(skin, zones[s["zi"]].get("kind"))]
        if cand:
            nb = [shots[q].get("zi") for q in (i - 1, i + 1) if 0 <= q < len(shots) and shots[q].get("zi") is not None]
            nxt = max(cand, key=lambda c: (round(_rk.zone_face_luma(skin, zones[c].get("kind")) / 8), min([_toon.zone_distance(zones[c], zones[z]) for z in nb] or [1.0])))
            _toon.live_set_zone(s, zones[nxt], dict(zones[0].get("theme") or {}), 0); s["zi"] = nxt
            done.append(f"shot {i}: face too dark in the zone light - moved to the zone {zones[nxt]['id']!r}")
    for i in sorted(by.get("jersey_colour", set())):      # Dec 9 (Messi shot 5): the kit reads lavender / grey in a dark blue zone: the shot moves to the brightest zone of his world (its light does not tint the kit)
        zs = (plan or {}).get("live_zones") or []
        held = [t for t in (shots[i].get("things") or []) if isinstance(t.get("at"), (list, tuple)) and len(t["at"]) == 3 and 0.4 <= t["at"][1] <= 1.5 and abs(t["at"][0]) < 0.8] if 0 <= i < len(shots) else []
        if held and not shots[i].get("_jthing"):      # a held cup / box in front of his chest hides the shirt: it moves out of the picture (the room's own trophy stays)
            shots[i]["things"] = [t for t in shots[i]["things"] if t not in held]; shots[i]["_jthing"] = 1
            done.append(f"shot {i}: held {[t.get('name') for t in held]} covers the kit - dropped from this shot")
            continue
        if 0 <= i < len(shots) and int(shots[i].get("_jtried", 0)) and (shots[i].get("act") or {}).get("kind") in PARTNER_ACTS:      # moved already and the act still holds a cup / paper over his chest: a solo act shows the kit
            solo = _toon.live_solo_act(shots, i, plan, tuple(PARTNER_ACTS))      # Dec 11 (L16): an action act that answers the line, never the home_cheer emote
            shots[i]["_jtried"] = 2
            if solo:
                _toon.live_swap_act(shots, i, solo)
                done.append(f"shot {i}: kit hidden behind the act's held object - solo act {solo!r} instead")
            continue
        if 0 <= i < len(shots) and len(zs) >= 2 and shots[i].get("build") and shots[i].get("zi") is not None and not int(shots[i].get("_jtried", 0)):
            lum = lambda z: sum(_toon.zone_colour(z))      # noqa: E731
            best = max((c for c in range(len(zs)) if c != shots[i]["zi"] and _toon.live_zone_allows((shots[i].get("act") or {}).get("kind"), zs[c])), key=lambda c: lum(zs[c]), default=shots[i]["zi"])
            _toon.live_set_zone(shots[i], zs[best], dict(zs[0].get("theme") or {}), 0); shots[i]["zi"] = best; shots[i]["_jtried"] = 1
            done.append(f"shot {i}: kit colour lost in the zone light - moved to the zone {zs[best]['id']!r}")
    for i in sorted(by.get("card_repeat", set())):      # Dec 8: a card plays once per reel: the repeat is dropped
        if 0 <= i < len(shots):
            shots[i]["cards"] = []; done.append(f"shot {i}: card already played, dropped")
    for i in sorted(set().union(*(by.get(r, set()) for r in ("text_off_screen", "wall_text_partial", "bystander_big", "blob_frame", "repeated_shot", "subject_occluded")))):      # Dec 9: a prop picture steps to the next clean viewpoint round the piece (the renderer lists the viewpoints with a clear line of sight and no person over 10% of the frame)
        if 0 <= i < len(shots) and shots[i].get("pic") == "prop" and int(shots[i].get("_pvtried", 0)) < 8:
            shots[i]["pv"] = int(shots[i].get("pv", 0)) + 1; shots[i]["_pvtried"] = int(shots[i].get("_pvtried", 0)) + 1
            done.append(f"shot {i}: prop picture - the next clean viewpoint")
    for i in sorted(by.get("no_person", set())):      # Dec 8: a prop picture with nobody in it becomes a face picture of the singer
        if 0 <= i < len(shots) and shots[i].get("pic") == "prop":
            used_f = {tuple(sorted((x.get("fr") or {}).items())) for x in shots if x.get("fr")}
            shots[i].update({"pic": "face", "fr": next((dict(v) for v in _toon.FACE_VARIANTS if tuple(sorted(v.items())) not in used_f), dict(_toon.FACE_VARIANTS[0]))}); shots[i].pop("pw", None); shots[i].pop("obj_line", None)
            done.append(f"shot {i}: nobody in the prop picture, a face picture instead")
    for i in sorted(set().union(*(by.get(r, set()) for r in ("text_off_screen", "wall_text_partial", "subject_occluded", "crowd_pov", "bystander_big", "face_covered"))) | {k for k in by.get("repeated_shot", set()) if 0 <= k < len(shots) and shots[k].get("pic") == "mid"}):      # Dec 8: a picture variant that hides a sign / the singer / puts fans too high is swapped for the next unused camera variant
        if 0 <= i < len(shots) and shots[i].get("pic") in ("wide", "crowd", "mid") and shots[i].get("wr"):
            tab = {"wide": _toon.WIDE_VARIANTS, "crowd": _toon.CROWD_VARIANTS, "mid": _toon.MID_VARIANTS}[shots[i]["pic"]]
            usedv = [x.get("wr") for j, x in enumerate(shots) if j != i and x.get("wr")]
            tried = int(shots[i].get("_wtried", 0)) | (1 << next((k for k, v in enumerate(tab) if v == shots[i]["wr"]), 0))
            nxt = next((k for k, v in enumerate(tab) if v not in usedv and not tried & (1 << k) and (shots[i]["pic"] == "mid" or wide_combo({"pic": shots[i]["pic"], "wr": v})[1:] not in {wide_combo(x)[1:] for j, x in enumerate(shots) if j != i and wide_combo(x)})), None)
            if nxt is not None:
                shots[i]["_wtried"] = tried | (1 << nxt); shots[i]["wr"] = dict(tab[nxt]); done.append(f"shot {i}: picture variant hides something - the next unused camera variant")
    from . import framing_rules as _fr9
    for i in sorted(by.get("wide_repeat", set()) | by.get("repeated_shot", set()) | by.get("repeated_picture", set()) | {k for k in by.get("subject_occluded", set()) if 0 <= k < len(shots) and shots[k].get("pic") == "face"}):      # Dec 8: a wide / crowd / face picture takes the next UNUSED camera variant of the ledger tables
        if 0 <= i < len(shots) and shots[i].get("pic") in ("wide", "crowd") and shots[i].get("wr"):
            tab = _toon.WIDE_VARIANTS if shots[i]["pic"] == "wide" else _toon.CROWD_VARIANTS
            used = {wide_combo(x)[1:] for j, x in enumerate(shots) if j != i and wide_combo(x)}
            nxt = next((dict(v) for v in tab if wide_combo({"pic": shots[i]["pic"], "wr": v})[1:] not in used and v != shots[i]["wr"] and not shots[i].get("_wtried", 0) & (1 << tab.index(v))), None)
            if nxt:
                shots[i]["_wtried"] = int(shots[i].get("_wtried", 0)) | (1 << tab.index(nxt)); shots[i]["wr"] = nxt
                done.append(f"shot {i}: repeated wide - the next unused camera variant {nxt}"); by.get("repeated_shot", set()).discard(i); by.get("repeated_picture", set()).discard(i)
        elif 0 <= i < len(shots) and shots[i].get("pic") == "face" and shots[i].get("fr") and (i in by.get("repeated_shot", set()) or i in by.get("subject_occluded", set())):
            tried = int(shots[i].get("_ftried", 0)); cur = shots[i]["fr"]
            nxt = next((dict(v) for k, v in enumerate(_toon.FACE_VARIANTS) if v != cur and not tried & (1 << k) and all(x.get("fr") != v for x in shots) and _fr9.face_ok((shots[i].get("act") or {}).get("kind"), v)), None)      # (L9: never a camera on the side of the act's phone / partner)
            if nxt:
                shots[i]["_ftried"] = tried | (1 << _toon.FACE_VARIANTS.index(nxt)); shots[i]["fr"] = nxt
                done.append(f"shot {i}: repeated face - the next unused face camera {nxt}"); by["repeated_shot"].discard(i); by.get("repeated_picture", set()).discard(i)
    for i in sorted(by.get("repeated_picture", set()) | by.get("repeated_shot", set())):       # a different picture of the same moment: swing the camera to the other side and change height
        if 0 <= i < len(shots) and shots[i].get("pic") in ("wide", "crowd", "face"):      # a PICTURE shot is solved from the real positions (the swing `alt` does not apply): the other side of the stage = the other mirror
            if shots[i].get("pic") in ("wide", "crowd") and shots[i].get("_mirrored"):      # already mirrored and still the same picture: a different TYPE of picture (the face)
                shots[i]["pic"] = "face"; shots[i].pop("crowd", None); shots[i]["pk"] = 0
                done.append(f"shot {i}: repeated picture - a face picture instead")
                continue
            shots[i]["_mirrored"] = True
            shots[i]["pk"] = int(shots[i].get("pk") or 0) + 1
            done.append(f"shot {i}: repeated picture - the picture is filmed from the other side")
            continue
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            a["yaw"] = -0.3 if a.get("yaw", 0) >= 0 else 0.3; a["dy"] = a.get("dy", 0.0) + 0.3      # (Dec 11 L20: +-0.5 turned messi 4 to 66 deg off the lens = back_view; the swing stays inside the 17 deg margin)
            shots[i]["alt"] = a
            done.append(f"shot {i}: repeated picture - swing camera to the other side")
    from . import framing_rules
    done += framing_rules.widen(shots, verdict_fails=verdict["fails"])      # Dec 10: card_hidden / face_cut / face_covered / bystander_big on an acted cut or a pair-act wide: the camera goes back / centres on the pair
    for i in sorted(by.get("idle", set())):
        from . import act_motion
        if 0 <= i < len(shots) and act_motion.applies(shots[i]):      # Dec 10 round 2: the measured table says where the act moves: replay the take from there (never an act swap). Dec 11 (L19): the table has a bit per picture kind, so a face / mid picture keeps its picture when the act moves at the tracked measure somewhere
            if act_motion.bad(shots[i]) and act_motion.fix(shots[i]):
                done.append(f"shot {i}: IDLE - the take starts at {act_motion.start_of(shots[i]):.1f} s (act_motion table: both gate frames move)")
                continue
        if 0 <= i < len(shots) and shots[i].get("pic") in ("face", "mid") and not (shots[i].get("act") or {}).get("pins"):      # Dec 11 (L18, oprah 4 / 9 / 16: the probe counts a hand only while it is IN the picture): a chest-up face / mid picture hides the working hands - the cut goes back to the act's own camera (arms in frame); the next round re-measures it. (L19: autofix_guarded undoes it when that adds a plan-rule fail, e.g. act_type_repeat, and cures by the ACT instead)
            for q in ("pic", "fr", "wr", "pk", "insert"):
                shots[i].pop(q, None)
            shots[i]["alt"] = {"k": 0.85, "yaw": 0.0, "dy": 0.25, "dx": 0.0}
            done.append(f"shot {i}: IDLE on a face / mid picture - the hands are out of the picture: the act's own camera")
            continue
        if 0 <= i < len(shots) and act_motion.applies(shots[i]) and not act_motion.bad(shots[i]):
            a = dict(shots[i]["act"]); st = act_motion.start_of(shots[i]) + 0.45; a.pop("off", None); shots[i]["act"] = a; shots[i]["t0"] = int(round(st * 30))      # the table did not see it: the next part of the take
            done.append(f"shot {i}: IDLE - not in the act_motion table: the take moved on to {st:.1f} s")
            continue
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") not in ("point_map",):
            done.append(f"shot {i}: IDLE - no generic swap (a box fallback was the MrBeast bug); the act itself needs a real continuous action: left as a hard fail")
    return done


def stills_par(tooldir: Path, env: dict, prefix: str, frames: str, scale: str, props_path: str, slots: int | None = None) -> int:
    """node scripts/stills.mjs AhShort <prefix> <frames> <scale> <props> (writes <prefix><frame>.jpg + <prefix>probe.json). Dec 11 (cloud job time, one process rendered all 38 gate stills at 10-14 s each = 6-9 min): with RENDER_SLOTS > 1 the frames are
    split over that many processes at once (interleaved: every chunk holds early and late frames; each pays its own ~4 s bundle, each still costs the same, so it is ~slots x faster); stills + probes are merged back to the single-process layout.
    Same frames, same renderer, same scale: the verdict does not change. -> the worst exit code"""
    slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    fl = [int(x) for x in str(frames).replace(",", " ").split()]
    par = max(1, min(slots, len(fl) // 3))
    if par <= 1:
        return subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, frames, scale, props_path], cwd=tooldir, env=env, check=False).returncode
    from concurrent.futures import ThreadPoolExecutor
    chunks = [fl[i::par] for i in range(par)]

    def one(ic):
        i, ch = ic
        return subprocess.run(["node", "scripts/stills.mjs", "AhShort", f"{prefix}part{i}_", ",".join(str(f) for f in ch), scale, props_path], cwd=tooldir, env=env, check=False).returncode

    with ThreadPoolExecutor(max_workers=par) as ex:
        rcs = list(ex.map(one, enumerate(chunks)))
    probes: list = []
    for i, ch in enumerate(chunks):
        for f in ch:
            src = Path(f"{prefix}part{i}_{f}.jpg")
            if src.exists():
                src.replace(Path(f"{prefix}{f}.jpg"))
        pj = Path(f"{prefix}part{i}_probe.json")
        try:
            probes += json.loads(pj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        pj.unlink(missing_ok=True)
    Path(f"{prefix}probe.json").write_text(json.dumps(sorted(probes, key=lambda p: p.get("f", 0)), indent=1), encoding="utf-8")
    return max(rcs)


from . import room_kits as _rk_mod  # noqa: E402


def plan_keys(shots: list[dict], plan: dict | None) -> set:
    """the (rule, shot) plan-rule fails of a LIVE plan (shot_search.PLAN_RULES): what a fix may never ADD"""
    from .shot_search import PLAN_RULES
    nz = len((plan or {}).get("live_zones") or [])
    return {(f["rule"], f["shot"]) for f in check_plan(shots, True, nz) if f["rule"] in PLAN_RULES}


def _restore(shots: list[dict], before: list[dict], q: int) -> None:
    import copy
    shots[q].clear()
    shots[q].update(copy.deepcopy(before[q]))


def idle_cure_by_act(shots: list[dict], i: int, plan: dict | None, base: set) -> str | None:
    """Dec 11 (L19): the camera / the start could not cure an idle cut without breaking another rule, so the ACT changes: another action act that answers the line, moves at the cut's windows
    (act_motion table, this cut's picture kind) and adds no plan-rule fail (judged on the whole plan). Returns the act kind, None = left as it was"""
    import copy
    from . import act_motion
    from . import toon as _t
    p = plan or {}
    zones = p.get("live_zones") or []
    tried: tuple = tuple(_t.LIVE_PARTNER_ACTS) + SIT_ACTS
    own = [k for k in dict.fromkeys((shots[q].get("act") or {}).get("kind") for q in (i - 1, i + 1) if 0 <= q < len(shots) and _t.line_id(shots[q]) == _t.line_id(shots[i]) and shots[q].get("build") and not (shots[q].get("act") or {}).get("pins"))
           if k and k != (shots[i].get("act") or {}).get("kind") and k not in tried]      # Dec 11 (L20, messi 9): the line's OWN other act (its neighbour cut plays it) is a candidate for this one cut when no act of the pool is left
    for _ in range(4 + len(own)):
        kind = _t.live_other_act(shots, i, str(p.get("live_field") or ""), p.get("live_sport"), zones, tried, loose=True, line_only=True)
        single = False
        if not kind:
            kind = next((k for k in own if k not in tried), None)
            single = True
        if not kind:
            return None
        tried += (kind,)
        before = copy.deepcopy(shots)
        ch = _t.live_swap_act(shots, i, kind, single=single, line_only=True)
        for q in ch:
            act_motion.fix(shots[q])
        new = plan_keys(shots, plan) - base
        if ch and not any(act_motion.bad(shots[q]) for q in ch) and new and {r for r, _ in new} <= {"act_type_repeat"}:      # Dec 11 (L20, messi 9): the new act sits beside the same act of the next cut: the shot-type pass (live_type_vary) re-types one of them - kept only when that leaves no plan fail and no idle cut
            bad0 = {q for q in range(len(shots)) if act_motion.bad(shots[q])}
            _t.live_type_vary(shots, zones)
            if not (plan_keys(shots, plan) - base) and not ({q for q in range(len(shots)) if act_motion.bad(shots[q])} - bad0):
                return kind
            shots[:] = [copy.deepcopy(x) for x in before]
            continue
        if not ch or any(act_motion.bad(shots[q]) for q in ch) or new:
            for q in ch:
                _restore(shots, before, q)
            continue
        return kind
    return None


def autofix_guarded(shots: list[dict], verdict: dict, plan: dict | None = None) -> list[str]:
    """Dec 11 (L19, cloud 48837707892: the round-1 autofix CREATED act_type_repeat / look_repeat / back_view / act_zone_repeat while it cured idle, 76 fails): the whole shot is judged like BUILD B9's plan repair.
    A fix that adds a plan-rule fail anywhere (shot_search.PLAN_RULES) is undone (the shot and the cuts of its act run go back); an idle cut left uncured then changes its ACT (idle_cure_by_act). Dec 11 (L20): never its camera side (a yaw swing made back_view / face_hidden / unnamed scenery in 8 cuts of the L19 run)."""
    import copy
    from . import toon as _t
    if not (plan or {}).get("live"):
        return autofix(shots, verdict, plan)
    before = copy.deepcopy(shots)
    base = plan_keys(shots, plan)
    done = autofix(shots, verdict, plan)
    for _ in range(len(shots) * 3):
        new = plan_keys(shots, plan) - base
        ch = [q for q in range(len(shots)) if shots[q] != before[q]]
        if not new or not ch:
            break
        rule, j = sorted(new, key=lambda x: (x[1], x[0]))[0]
        near = sorted([q for q in ch if abs(q - j) <= 3], key=lambda q: (abs(q - j), q))
        q = j if j in ch else (near[0] if near else ch[0])
        run = next((r for r in _t.act_runs(before) if q in r), [q])
        for x in [r for r in run if r in ch] or [q]:
            _restore(shots, before, x)
        done.append(f"shot {q}: the fix is undone - it would break plan rule {rule!r} at shot {j}")
    for i in sorted({x["shot"] for x in verdict["fails"] if x["rule"] == "idle"}):
        if 0 <= i < len(shots) and shots[i] == before[i] and shots[i].get("act") and not (shots[i]["act"] or {}).get("pins"):      # nothing cured it (or the cure was undone)
            kind = idle_cure_by_act(shots, i, plan, plan_keys(shots, plan) | base)
            if kind:
                done.append(f"shot {i}: IDLE - the act changes to {kind!r} (the start could not cure it without breaking a plan rule)")
    return done


def fail_score(verdict: dict) -> tuple:
    """Dec 11 (L20): how bad a round is = (distinct (rule, shot) fails, raw fail entries); lower is better"""
    f = verdict.get("fails") or []
    return (len({(x["rule"], x["shot"]) for x in f}), len(f))


def _stash_round(prefix: str, r: int) -> Path:
    """keep round r's stills + probe in <prefix>round<r>/ so a worse later round can be rolled back to a verified picture set"""
    import shutil
    d = Path(f"{prefix}round{r}")
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    pre = Path(prefix)
    for f in pre.parent.glob(pre.name + "*"):
        if f.is_file() and (f.suffix == ".jpg" or f.name == pre.name + "probe.json") and not f.name.startswith(pre.name + "sheet"):
            shutil.copy2(f, d / f.name)
    return d


def _unstash_round(prefix: str, d: Path) -> None:
    import shutil
    for f in d.iterdir():
        shutil.copy2(f, Path(prefix).parent / f.name)


VERIFY_K = 3                  # Dec 12 (L26, ported from HANDS H18 verify_repeat_fixes): candidates a repeated shot tries after the autofix's own change
VERIFY_ACTS = 3               # Dec 12 (L30, BUILD B20 port): and this many candidates that play ANOTHER ACT (toon.live_act_candidates) - the far levers are one picture for two shots on the same pitch / the same map
VERIFY_POOL = 9               # Dec 12 (L31): far levers pooled per shot (framing-diverse order, rendered in batches of RENDER_SLOTS; the first batch holds the 3 that L26-L30 tried)
VERIFY_RULES = ("repeated_shot",)      # the rules verify re-solves on a real render
FRAMING_RULES = frozenset({"face_cut", "back_view", "face_hidden", "hero_tiny", "hero_small", "hero_huge", "hero_off_frame", "act_turn", "subject_occluded", "occlusion", "bystander_big", "head_edge"})      # Dec 12 (L31): a candidate that fails one of these fails it with its FRAMING (the zone / tone does not move it): the same framing is not rendered again
_GOOD: dict = {}              # shot -> the probes of the candidate verified clean (run_loop writes them into probe.json; its frames are copied under the gate's own frame numbers: the sheet shows the shot that ships)
VERIFY_SEC = 420.0            # one round's budget for these renders (cloud job: the autofix of the LAST round is never re-rendered by the loop, this is its only real check)
CONFIRM_SEC = 240.0           # Dec 12 (L31): the confirm step (the last fixes of the shots that fail something else than a repeat) never takes more than this
_HOLD = False                 # a batch of candidates renders at once: a clean candidate keeps its frames until the batch picked the winner (_commit_held)
_HELD: dict = {}


def deadline_left() -> float | None:
    """Dec 12 (L31, cloud 48969033530: jokic ran 3111 s of a 3600 s job, the scan was skipped for time and verify ran out of time on 3 shots): seconds left to the job's hard deadline (ci/run_gate.py sets GATE_DEADLINE); None = no deadline (local run)"""
    import time
    d = os.environ.get("GATE_DEADLINE")
    try:
        return float(d) - time.time() if d else None
    except ValueError:
        return None


def _shot_rules(allp: list, tp: str, shots: list, i: int) -> set:
    """Dec 12 (L30, BUILD B20 _probe_rules_of): EVERY per-shot rule run_loop runs (occlusion, face_hidden, idle, jersey_colour, face_dark, head_grey, framing, build, product, blob ...) that shot i fails on the probes `allp` (pictures under `tp`)"""
    out: set = set()
    last = [dict(p) for p in allp]
    for fn in (lambda: check(last)["fails"], lambda: check_colour(allp, tp, shots), lambda: check_face_dark(allp, tp, shots), lambda: check_head_grey(allp, tp, shots), lambda: check_framing(allp, shots), lambda: check_build(allp, shots),
               lambda: check_product_pixels(allp, tp), lambda: check_blob_frame(allp, tp)):
        try:
            out |= {f["rule"] for f in fn() if f.get("shot") == i}
        except Exception:  # noqa: BLE001  (a rule that cannot read the candidate judges nothing)
            continue
    return out


def _verify_judge(props: dict, shots: list, i: int, probes: list, prefix: str, tag: str, scale: str, base_bad: set, tooldir: Path, env: dict, allow: frozenset = frozenset()) -> tuple:
    """Dec 12 (L26; HANDS H18 _judge_candidate for LIVE): render shot i's gate frames of the candidate plan `shots` and judge them with the gate's OWN repeat check (check_repeated_shots) against the stills of every other shot
    (their stills / probes of the round just rendered). -> (ok, [rules of shot i], seconds): ok = shot i repeats nothing and no other shot repeats now that did not before (base_bad)"""
    import shutil
    import time
    t0 = time.time()
    fr = sorted({int(p["f"]) for p in probes if p.get("shot") == i and p.get("f") is not None})
    tp = f"{prefix}{tag}_"
    cand = json.loads(json.dumps(props))
    cand["ah"]["shots"] = shots
    pp = f"{tp}props.json"
    Path(pp).write_text(json.dumps(cand), encoding="utf-8")
    held = False
    try:
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", tp, ",".join(str(f) for f in fr), scale, pp], cwd=tooldir, env=env, check=False)
        got = [p for p in load(f"{tp}probe.json") if p.get("shot") == i]
        if not fr or len(got) != len(fr):
            return False, ["not_rendered"], time.time() - t0
        keep = [p for p in probes if p.get("shot") != i]
        for p in keep:
            src = Path(f"{prefix}{p.get('f')}.jpg")
            if src.exists() and not Path(f"{tp}{p.get('f')}.jpg").exists():
                shutil.copy2(src, f"{tp}{p.get('f')}.jpg")
        allp = sorted(keep + got, key=lambda q: q.get("f", 0))
        fails = check_repeated_shots(allp, tp, shots)
        bad = {x["shot"] for x in fails}
        mine = [x["rule"] for x in fails if x["shot"] == i]
        other = sorted(_shot_rules(allp, tp, shots, i) - set(allow))      # (Dec 12 L30: every per-shot rule of the gate on the candidate's frames - a repeat cured by a head cut off by the frame / a hidden face / an idle hero is no cure - except what shot i failed before for another reason)
        ok = i not in bad and not (bad - base_bad) and not other
        if ok and _HOLD:      # (a batch renders several candidates at once: the winner is committed after the batch, the others dropped)
            _HELD[tag] = (tp, got)
            held = True
        elif ok:      # the clean candidate's frames REPLACE the old ones under the gate's own frame numbers: the next shots are judged against what ships, and the sheet / probe.json show it
            for p in got:
                src = Path(f"{tp}{p.get('f')}.jpg")
                if src.exists():
                    shutil.copy2(src, f"{prefix}{p.get('f')}.jpg")
            _GOOD[i] = got
        return ok, mine + other, time.time() - t0
    finally:
        if not held:
            _drop_files(tp)


def _drop_files(tp: str) -> None:
    for f in Path(tp).parent.glob(Path(tp).name + "*"):
        try:
            f.unlink()
        except OSError:
            pass


def _commit_held(tag: str, i: int, prefix: str) -> None:
    """the batch's winner: its frames replace the old ones under the gate's own frame numbers (as _verify_judge does for a single candidate)"""
    import shutil
    tp, got = _HELD.pop(tag)
    for p in got:
        src = Path(f"{tp}{p.get('f')}.jpg")
        if src.exists():
            shutil.copy2(src, f"{prefix}{p.get('f')}.jpg")
    _GOOD[i] = got
    _drop_files(tp)


def _drop_held() -> None:
    for tag in list(_HELD):
        tp, _got = _HELD.pop(tag)
        _drop_files(tp)


def _frame_sig(c: dict) -> str:
    """Dec 12 (L31): what frames a candidate (not its zone / tone): picture type + variant, camera, act and its time"""
    return json.dumps([c.get("pic"), c.get("fr"), c.get("wr"), c.get("alt"), c.get("pk"), c.get("cam"), (c.get("act") or {}).get("kind"), c.get("t0")], sort_keys=True, default=str)


def _diverse(cands: list) -> list:
    """Dec 12 (L31, jokic 2: six candidates = one face variant in six zones, all the same head cut): every framing once first, then the repeats of a framing; the order inside is kept"""
    seen: dict = {}
    rank = []
    for c in cands:
        s = _frame_sig(c)
        rank.append(seen.get(s, 0))
        seen[s] = seen.get(s, 0) + 1
    return [c for _r, _q, c in sorted(((rank[q], q, c) for q, c in enumerate(cands)), key=lambda x: (x[0], x[1]))]


def _batch_size() -> int:
    try:
        return max(1, min(4, int(os.environ.get("RENDER_SLOTS", "1") or 1)))
    except ValueError:
        return 1


def _judge_batch(jobs: list, props: dict, i: int, probes: list, prefix: str, scale: str, base_bad: set, tooldir: Path, env: dict, allow: frozenset) -> list:
    """render + judge len(jobs) candidates (k, shots-list) of shot i at once (one stills process each, the render lock gives them the RENDER_SLOTS); -> [(ok, why, sec)] in job order"""
    global _HOLD
    if len(jobs) == 1:
        k, ss = jobs[0]
        return [_verify_judge(props, ss, i, probes, prefix, f"vfy{i}_{k}", scale, base_bad, tooldir, env, allow)]
    from concurrent.futures import ThreadPoolExecutor
    _HOLD = True
    try:
        with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
            futs = [ex.submit(_verify_judge, props, ss, i, probes, prefix, f"vfy{i}_{k}", scale, base_bad, tooldir, env, allow) for k, ss in jobs]
            return [f.result() for f in futs]
    finally:
        _HOLD = False


def verify_repeat_fixes(props: dict, pre: list, probes: list, prefix: str, scale: str, verdict: dict, tooldir: Path, env: dict, budget: float | None = None) -> list:
    """Dec 12 (L26, ported from HANDS H18, cloud 48927339625: 8 repeated_shot fails stayed after the autofix, whose camera / zone swap had been chosen BLIND): after the autofix, every shot that failed repeated_shot is checked on a REAL render
    of its gate frames (the gate's own check_repeated_shots against the other shots' stills of this round) before the round ends: the autofix's own change first, then the planner's far levers
    (zone x tone x framing, toon.live_far_levers: ranked by the calibrated look prediction) and other acts; a candidate that adds a plan-rule fail is refused WITHOUT a render. The first candidate that repeats nothing and fails no per-shot rule is kept,
    else the one with the FEWEST fails (a repeated shot never ends worse than the autofix left it). Edits props["ah"]["shots"]; -> notes for verdict["autofix"]. QG_VERIFY=0 switches it off.
    Dec 12 (L31): candidates render in BATCHES of RENDER_SLOTS (the cloud has 3: ~2x the candidates in the same time), every FRAMING once before any framing twice (a framing that failed a camera rule is never rendered again, a head cut by a picture backs off),
    a candidate that brings a NEW fail is worse than the one that keeps the old, and the round's time is shared between the shots and stops at the job's hard deadline (`budget` seconds)."""
    import copy
    import time
    from . import toon as _t
    shots = props["ah"]["shots"]
    plan = props.get("plan") or {}
    zones = plan.get("live_zones") or []
    notes: list = []
    rules_of: dict = {}
    for x in verdict["fails"]:
        if isinstance(x.get("shot"), int):
            rules_of.setdefault(x["shot"], set()).add(x["rule"])
    ids = sorted(i for i, rs in rules_of.items() if 0 <= i < len(shots) and rs & set(VERIFY_RULES))
    if not ids or os.environ.get("QG_VERIFY", "1") == "0" or not plan.get("live"):
        return notes
    base_bad = {x["shot"] for x in check_repeated_shots(probes, prefix, pre)}
    base_plan = plan_keys(pre, plan)
    t_end = time.time() + (float(budget) if budget is not None else float(os.environ.get("QG_VERIFY_SEC", VERIFY_SEC)))
    bs = _batch_size()
    spent: list = []      # wall seconds of a batch
    fixed: list = []
    tried: list = []
    _GOOD.clear()
    _drop_held()
    todo = [i for i in ids if not (shots[i].get("cam") or (shots[i].get("act") or {}).get("pins"))]      # (a hand insert has its own repeat repair)
    for pos, i in enumerate(todo):
        est = (sum(spent) / len(spent)) if spent else 45.0
        left = t_end - time.time()
        if left < est:
            notes.append(f"shot {i}: no time to verify")
            continue
        shot_end = time.time() + max(est, left / (len(todo) - pos))      # (this shot's share of what is left: a shot that finishes early leaves its time to the next ones)
        allow = frozenset(r for r in rules_of.get(i, set()) if r not in VERIFY_RULES)      # (what shot i fails for other reasons stays the autofix's business: a candidate is not refused for it)
        own = copy.deepcopy(shots[i])
        changed = own != pre[i]
        cands = [copy.deepcopy(own)] if changed else []      # the autofix's own change first (a shot it could not move is verified too: Dec 12 L30, BUILD B20)
        partners = sorted({int(m) for x in verdict["fails"] if x.get("shot") == i for m in re.findall(r"shot (\d+)", str(x.get("detail") or ""))})
        partner_acts = tuple({(pre[j].get("act") or {}).get("kind") for j in partners if 0 <= j < len(pre)} - {None})
        ok_plan = lambda c, i=i: not (plan_keys(shots[:i] + [c] + shots[i + 1:], plan) - base_plan)      # noqa: E731
        try:
            extra = _t.live_far_levers(shots, i, zones, VERIFY_POOL, 0, None, ok_plan)
        except Exception as e:  # noqa: BLE001
            extra = []
            notes.append(f"shot {i}: far levers stopped ({type(e).__name__})")
        try:
            acts = _t.live_act_candidates(shots, i, zones, str(plan.get("live_field") or ""), plan.get("live_sport"), VERIFY_ACTS, partner_acts, ok_plan)
        except Exception as e:  # noqa: BLE001
            acts = []
            notes.append(f"shot {i}: act candidates stopped ({type(e).__name__})")
        same_act = (own.get("act") or {}).get("kind") in partner_acts      # (it plays the act of the shot it looks like: another act first; else the lenses first)
        cands += (acts + extra) if same_act else (extra[:VERIFY_K] + acts + extra[VERIFY_K:])
        queue = list(enumerate(_diverse(cands) if not changed else [cands[0]] + _diverse(cands[1:])))
        bad_sigs: set = set()
        nk = [len(cands) + 10]      # labels of the candidates made on the way (a picture backed off)
        best = None
        n_done = 0
        refused = 0
        tried.append(i)
        while queue and time.time() < shot_end:
            jobs: list = []
            while queue and len(jobs) < bs:
                k, c = queue.pop(0)
                shots[i] = copy.deepcopy(c)
                if plan_keys(shots, plan) - base_plan:
                    refused += 1
                    continue
                if _frame_sig(c) in bad_sigs:
                    continue
                jobs.append((k, copy.deepcopy(c)))
            if not jobs:
                break
            if time.time() + est > t_end and n_done:
                notes.append(f"shot {i}: no time to verify more candidates")
                break
            tb = time.time()
            res = _judge_batch([(k, shots[:i] + [c] + shots[i + 1:]) for k, c in jobs], props, i, probes, prefix, scale, base_bad, tooldir, env, allow)
            spent.append(time.time() - tb)
            est = sum(spent) / len(spent)
            win = None
            for (k, c), (ok, why, sec) in zip(jobs, res):
                n_done += 1
                print(f"[verify] shot {i} candidate {k}: {'clean' if ok else 'repeats / fails ' + str(why)} ({sec:.0f} s)", flush=True)
                new_rules = len(set(why) - rules_of.get(i, set()) - {"not_rendered"})
                score = (0 if ok else 1, new_rules, len(why), k)      # (a candidate that brings a NEW rule is worse than the one that keeps the old fail: the autofix can still work on a repeat, not on a head cut it never saw)
                if "not_rendered" not in why and (best is None or score < best[0]):
                    best = (score, copy.deepcopy(c), k)
                if ok and win is None:
                    win = (k, c)
                if not ok and set(why) & FRAMING_RULES:
                    bad_sigs.add(_frame_sig(c))
                    if "face_cut" in why and c.get("pic") in ("face", "mid", "wide"):      # a picture that cut his head: the same picture further back goes next
                        r = copy.deepcopy(c)
                        if back_off_picture(r) and _frame_sig(r) not in bad_sigs:
                            nk[0] += 1
                            queue.insert(0, (nk[0], r))
            if win is not None and f"vfy{i}_{win[0]}" in _HELD:      # the lowest clean candidate wins, its frames are the shot's now
                _commit_held(f"vfy{i}_{win[0]}", i, prefix)
            _drop_held()
            if win is not None:
                break
        if best is not None:
            shots[i] = best[1]
            if best[0][0] == 0:
                fixed.append(i)
            notes.append(f"shot {i}: verified on a real render, candidate {best[2]} kept ({'repeats nothing' if best[0][0] == 0 else 'still repeats / fails: the best of ' + str(n_done)})")
        else:
            shots[i] = own if changed else copy.deepcopy(pre[i])
        if refused:
            notes.append(f"shot {i}: {refused} candidate(s) refused (break a plan rule)")
    verdict["verified_fixed"] = fixed
    verdict["verified_tried"] = tried
    return notes


def confirm_fixes(props: dict, pre: list, probes: list, prefix: str, scale: str, verdict: dict, tooldir: Path, env: dict, budget: float | None = None) -> list:
    """Dec 12 (L31, cloud 48969033530: jokic ended with face_cut / idle x2 / sit_idle: the last round's autofix is never rendered, and the plan-rule guard UNDID the cures of idle / sit_idle because they predicted a look_repeat the real
    picture does not have): every shot that fails a rule other than a repeat gets its cure RENDERED and judged with the gate's own checks before the verdict. The cure = the autofix's change of the shot, else the autofix run
    WITHOUT the plan-rule guard on that shot alone (the only plan fail it may add is look_repeat: a PREDICTION the real repeat check on the render replaces). A cure that leaves the shot with no fail and no repeat is kept and the shot's
    fails leave the verdict (verdict["confirmed_fixed"]); any other result leaves the shot as the guarded autofix made it. QG_CONFIRM=0 switches it off. -> notes"""
    import copy
    import time
    shots = props["ah"]["shots"]
    plan = props.get("plan") or {}
    notes: list = []
    if os.environ.get("QG_CONFIRM", "1") == "0" or not plan.get("live") or not probes:
        return notes
    rules_of: dict = {}
    for x in verdict["fails"]:
        if isinstance(x.get("shot"), int):
            rules_of.setdefault(x["shot"], set()).add(x["rule"])
    done_by_verify = set(verdict.get("verified_tried") or [])
    ids = sorted(i for i, rs in rules_of.items() if 0 <= i < len(shots) and rs - set(VERIFY_RULES) and i not in done_by_verify and not shots[i].get("cam") and not (shots[i].get("act") or {}).get("pins"))
    t_end = time.time() + (float(budget) if budget is not None else CONFIRM_SEC)
    base_bad = {x["shot"] for x in check_repeated_shots(probes, prefix, pre)}
    base_plan = plan_keys(pre, plan)
    confirmed: list = []
    spent: list = []
    for i in ids:
        est = (sum(spent) / len(spent)) if spent else 45.0
        if time.time() + est > t_end:
            notes.append(f"shot {i}: no time to confirm the fix")
            continue
        cand = copy.deepcopy(shots[i])
        how = "the autofix's change"
        if cand == pre[i]:      # nothing changed it (or the guard undid it): the autofix WITHOUT the guard, on this shot alone
            tmp = copy.deepcopy(pre)
            v = {"fails": [x for x in verdict["fails"] if x.get("shot") == i and x["rule"] not in VERIFY_RULES], "summary": verdict.get("summary", {})}
            try:
                autofix(tmp, v, plan)
            except Exception as e:  # noqa: BLE001
                notes.append(f"shot {i}: unguarded fix stopped ({type(e).__name__})")
                continue
            if any(tmp[q] != pre[q] for q in range(len(pre)) if q != i) or tmp[i] == pre[i]:
                continue      # (it moved another cut too, or nothing: only a one-shot cure is judged on one shot's render)
            if {r for r, _q in (plan_keys(tmp, plan) - base_plan)} - {"look_repeat"}:
                continue
            cand, how = copy.deepcopy(tmp[i]), "the autofix without the plan-rule guard"
        ss = shots[:i] + [cand] + shots[i + 1:]
        tb = time.time()
        ok, why, sec = _verify_judge(props, ss, i, probes, prefix, f"cfm{i}", scale, base_bad, tooldir, env, frozenset())
        spent.append(time.time() - tb)
        print(f"[confirm] shot {i} ({how}): {'clean' if ok else 'fails ' + str(why)} ({sec:.0f} s)", flush=True)
        if ok:
            shots[i] = cand
            confirmed.append(i)
            notes.append(f"shot {i}: {how} verified on a real render - {sorted(rules_of[i])} cured")
        else:
            notes.append(f"shot {i}: {how} still fails on a real render {why}")
    verdict["confirmed_fixed"] = confirmed
    return notes


def _rejudge_verified(verdict: dict, probes: list, prefix: str) -> None:
    """Dec 12 (L30, BUILD B20 _rejudge_verified; cloud 48961989574: the verdict is written BEFORE the autofix + verify of a round, and the last round of a cloud job is never rendered again, so a repair verify proved on a real render
    ("shot 12 candidate 0: clean") stayed in gates.json as a fail while the props shipped the clean shot). The shots verify found a clean candidate for leave the verdict's repeat fails (judged by the gate's own checks, no other shot got a new
    repeat); the list before stays in "fails_before_verify", the shots in "verified_fixed", and probe.json gets the clean candidate's probes (its frames already replaced the old ones, so the sheet shows what ships).
    Dec 12 (L31): the shots confirm_fixes cured on a real render (verdict["confirmed_fixed"]) leave the verdict with ALL their fails."""
    fixed = [i for i in (verdict.get("verified_fixed") or []) if i in _GOOD]
    conf = [i for i in (verdict.get("confirmed_fixed") or []) if i in _GOOD]
    if not fixed and not conf:
        return
    verdict["fails_before_verify"] = list(verdict["fails"])
    verdict["fails"] = [x for x in verdict["fails"] if not ((x.get("shot") in fixed and x.get("rule") in VERIFY_RULES) or x.get("shot") in conf)]
    verdict["ok"] = not verdict["fails"]
    verdict["verified_fixed"] = fixed
    verdict["confirmed_fixed"] = conf
    try:
        pj = Path(f"{prefix}probe.json")
        both = sorted(set(fixed) | set(conf))
        cur = [p for p in json.loads(pj.read_text(encoding="utf-8")) if p.get("shot") not in both]
        for i in both:
            cur += _GOOD[i]
        pj.write_text(json.dumps(sorted(cur, key=lambda q: q.get("f", 0))), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"[gates] probe.json not updated: {type(e).__name__}: {e}", flush=True)
    Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
    print(f"[gates] verify re-judged the verdict: shots {fixed} verified clean, {conf} confirmed clean on a real render; {len(verdict['fails'])} fails left", flush=True)


def run_loop(props_path: str, prefix: str, frames: str, rounds: int = 4, scale: str = "0.4") -> dict:
    """render stills with the probe, check, autofix the props file, re-render; returns the last verdict (also written to <prefix>gates.json)"""
    import time
    tooldir = Path(__file__).resolve().parent.parent / "toon"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    verdict: dict = {}
    hist: list = []
    fl = parse_frames(frames)
    quick = quick_on()
    if quick:
        scale = f"{float(scale) * QUICK_SCALE_FACTOR:g}"
        fl = quick_frames(fl, json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"])
        print(f"[quality_gates] QUICK MODE: scale {scale}, {len(fl)} frame(s): a fix-loop check, NOT the confirmation (run without QG_QUICK)", flush=True)
    frames = ",".join(str(x) for x in fl)
    best: dict | None = None      # Dec 11 (L20, L19 cloud: round 1 was WORSE than round 0 on 3 of 4 reels): the result is never worse than the best round - its props, verdict and stills come back
    for r in range(rounds):
        props_text = Path(props_path).read_text(encoding="utf-8")
        cur = json.loads(props_text)["ah"]["shots"]

        assert_shot_frames(cur)
        Path(f"{prefix}gates.json").unlink(missing_ok=True)
        t_render = time.time()
        rc = stills_par(tooldir, env, prefix, frames, scale, props_path)
        render_sec = time.time() - t_render
        try:
            probes = load(f"{prefix}probe.json")
        except Exception:
            probes = []
        verdict = check(probes)
        verdict["fails"] += integrity_fails(probes, cur, fl, rc)
        plan_live = bool((json.loads(Path(props_path).read_text(encoding="utf-8")).get("plan") or {}).get("live"))
        verdict["fails"] += check_plan(cur, plan_live, len(((json.loads(Path(props_path).read_text(encoding="utf-8")).get("plan") or {}).get("live_zones")) or []))
        if probes:
            verdict["fails"] += check_colour(probes, prefix, cur) + check_face_dark(probes, prefix, cur) + check_head_grey(probes, prefix, cur) + check_framing(probes, cur) + check_build(probes, cur) + check_repeated_shots(probes, prefix, cur) + check_product_pixels(probes, prefix) + check_blob_frame(probes, prefix)
        verdict["ok"] = not verdict["fails"]
        verdict["summary"]["jersey_colour_fails"] = sum(1 for x in verdict["fails"] if x["rule"] == "jersey_colour")
        verdict["round"] = r
        verdict["history"] = hist + [{"round": r, "fails": {k: sorted({x["shot"] for x in verdict["fails"] if x["rule"] == k}) for k in sorted({x["rule"] for x in verdict["fails"]})}}]
        verdict["quick"] = quick
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if rounds > 1 and (best is None or fail_score(verdict) < best["score"]):
            best = {"score": fail_score(verdict), "round": r, "props": props_text, "verdict": json.loads(json.dumps(verdict, default=str)), "dir": _stash_round(prefix, r)}
        if verdict["ok"]:
            break
        props = json.loads(Path(props_path).read_text(encoding="utf-8"))
        _rk_mod.refresh_zone_faces(props.get("plan"), props["ah"]["shots"])
        pre_fix = json.loads(json.dumps(props["ah"]["shots"]))
        verdict["autofix"] = autofix_guarded(props["ah"]["shots"], verdict, props.get("plan"))
        last = r == rounds - 1
        left = deadline_left()
        if not last and left is not None and left < render_sec + 210:      # Dec 12 (L31): no time for another full render before the job's hard deadline: this round is the last (its fixes are verified / confirmed below, then re-judged)
            last = True
            print(f"[gates] {left:.0f} s left, a render takes {render_sec:.0f} s: round {r} is the last", flush=True)
        vb = cb = None
        if left is not None:
            avail = max(0.0, left - (0.0 if last else (rounds - 1 - r) * (render_sec + 60)) - 75)
            tot = min(avail, VERIFY_SEC + 180 if last else VERIFY_SEC)
            n_conf = len({x["shot"] for x in verdict["fails"] if x["rule"] not in VERIFY_RULES and isinstance(x.get("shot"), int)})
            reserve = min(CONFIRM_SEC, 70.0 * n_conf)
            vb, cb = max(0.0, tot - reserve), tot
        t_v = time.time()
        _GOOD.clear()
        if plan_live and probes and any(x["rule"] == "repeated_shot" for x in verdict["fails"]):      # Dec 12 (L26): the repeated shots' fixes are checked on real renders before the round ends (HANDS H18)
            try:
                verdict["autofix"] += verify_repeat_fixes(props, pre_fix, probes, prefix, scale, verdict, tooldir, env, vb)
            except Exception as e:  # noqa: BLE001
                print(f"[gates] verify_repeat_fixes skipped: {type(e).__name__}: {e}", flush=True)
        if plan_live and probes:      # Dec 12 (L31): the cures of the shots that fail something else than a repeat are rendered and judged too (the last round's autofix used to ship unseen)
            try:
                probes = sorted([p for p in probes if p.get("shot") not in _GOOD] + [q for g in _GOOD.values() for q in g], key=lambda q: q.get("f", 0))
                verdict["autofix"] += confirm_fixes(props, pre_fix, probes, prefix, scale, verdict, tooldir, env, None if cb is None else max(0.0, cb - (time.time() - t_v)))
            except Exception as e:  # noqa: BLE001
                print(f"[gates] confirm_fixes skipped: {type(e).__name__}: {e}", flush=True)
        hist.append({"round": r, "fails": {k: sorted({x["shot"] for x in verdict["fails"] if x["rule"] == k}) for k in sorted({x["rule"] for x in verdict["fails"]})}, "autofix": verdict["autofix"]})      # Dec 11 (L19): what each round found and what the autofix did (the final verdict used to hide the round-0 fails the autofix then changed)
        Path(props_path).write_text(json.dumps(props), encoding="utf-8")
        if last:      # the LAST round is never rendered again: the repairs verify / confirm proved on a real render are the verdict's (Dec 12 L30)
            _rejudge_verified(verdict, probes, prefix)
            break
    if best is not None and best["round"] != verdict.get("round") and best["score"] < fail_score(verdict):      # the last round is worse than an earlier one: keep the earlier one (props, verdict, stills)
        worse = fail_score(verdict)
        Path(props_path).write_text(best["props"], encoding="utf-8")
        _unstash_round(prefix, best["dir"])
        verdict = {**best["verdict"], "history": verdict.get("history", []), "kept_round": best["round"], "guard": f"round {verdict.get('round')} was worse ({worse[0]} fails) than round {best['round']} ({best['score'][0]}): the props, verdict and stills of round {best['round']} are kept"}
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
    if best is not None:
        import shutil
        for d in Path(prefix).parent.glob(Path(prefix).name + "round*"):
            shutil.rmtree(d, ignore_errors=True)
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
