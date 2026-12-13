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
import time
from pathlib import Path

MIN_HERO = 30.0            # % of the frame height
MAX_SMALL_SHARE = 0.0      # no non-cutaway shot may be below MIN_HERO
OCCLUDER_AREA = 0.08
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


def auto_frames(shots: list[dict]) -> list[int]:
    """Dec 11 (ported from BUILD): the two gate frames of every shot, 25% and 60% of it. Every runner (ci/run_gate.py, local loops) calls this one function (HANDS has no card shots: no settle rule)."""
    return [int(s["a"]) + int(int(s["n"]) * k) for s in shots for k in (0.25, 0.6)]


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
        if p.get("hands"):        # HANDS format: the hero is NOT the subject (check_hands judges the step object and the arms); only text + idle apply
            t = p.get("text") or {}
            if t.get("off"):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
            continue
        if p.get("insert"):          # an explicit-camera cutaway on an object: only the text rule applies
            t = p.get("text") or {}
            if t.get("off"):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
            continue
        if not h.get("inFrame"):
            fails.append({"rule": "hero_off_frame", "shot": sh, "frame": f, "detail": h.get("box")})
        for o in p.get("occluders") or []:
            if o.get("area", 0) > OCCLUDER_AREA:
                fails.append({"rule": "occlusion", "shot": sh, "frame": f, "detail": o})
        s = p.get("sit") or {}
        if s.get("sitting") and not s.get("seat"):
            fails.append({"rule": "sit_no_seat", "shot": sh, "frame": f, "detail": "sitting with no seat mesh under him"})
        if p.get("idle"):
            fails.append({"rule": "idle", "shot": sh, "frame": f, "detail": f"motion {p.get('motion')} m / 0.6 s"})
        t = p.get("text") or {}
        if t.get("off"):
            fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
    small = []
    for sh, ps in by_shot.items():
        hs = [p["hero"]["hPct"] for p in ps if p.get("hero") and not p.get("insert") and not p.get("hands")]
        if hs and statistics.median(hs) < MIN_HERO:
            small.append(sh)
    if small:        # Dec 4 round 5: EVERY non-cutaway shot's hero median must be >= 30% (the one-in-four allowance let a tiny hero through)
        for sh in small:
            fails.append({"rule": "hero_small", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"median {statistics.median([p['hero']['hPct'] for p in by_shot[sh] if p.get('hero')]):.1f}% < {MIN_HERO}%"})
    hs_all = [p["hero"]["hPct"] for p in probes if p.get("hero") and not p.get("insert") and not p.get("hands")]
    summary = {"frames": len(probes), "shots": len(by_shot), "hero_pct_min": min(hs_all) if hs_all else None, "hero_pct_median": statistics.median(hs_all) if hs_all else None,
               "small_shots": small, "occlusions": sum(1 for x in fails if x["rule"] == "occlusion"), "sit_no_seat": sum(1 for x in fails if x["rule"] == "sit_no_seat"),
               "idle_frames": sum(1 for x in fails if x["rule"] == "idle"), "text_off": sum(1 for x in fails if x["rule"] == "text_off_screen"),
               "min_motion": min([p.get("motion", 9) for p in probes if p.get("hero") and p.get("motion", 9) < 9] or [None])}
    return {"ok": not fails, "fails": fails, "summary": summary}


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
        tp = [t for t in (p.get("torso") or []) if len(t) == 3 and t[2] and abs(t[0]) < 0.95 and abs(t[1]) < 0.95]     # the probe's projected shoulder-joint points (no bbox guess)
        px = []
        for tx, ty, _ in tp:
            cx_, cy_ = (tx + 1) / 2 * W, (1 - ty) / 2 * H
            rr = max(2, int(0.012 * W))
            px += [c for c in im.crop((int(cx_ - rr), int(cy_ - rr), int(cx_ + rr), int(cy_ + rr))).getdata() if 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] > 70]
        if len(px) < 8:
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


_TRIED: dict = {}          # hands camera swaps already tried per shot (a swap never returns to a camera that failed)
IDLE_REACH = 0.06          # Dec 10 idle_hands: a hand / thumb sphere is within 6 cm of one of the key object's parts in every probed frame (tea17 shot 18: two hands hovered at the edges of an empty table, the timer 30 cm away)
PEN_MOVE_MIN = 0.01        # Dec 10 pen_still: the pen tip travels at least 1 cm between the shot's probed frames
OBJ_MIN_SHARE = 0.15       # HANDS insert (close-up): the step object covers >= 15% of the frame (planner aims at ~30%)
BURIED_MAX = 0.5          # Dec 11 (H12): at most half of the step object's screen area may be sunk under the work surface it stands on
HAND_PEN_MAX = 0.01        # a hand sphere may sit at most 1 cm inside the object box
HERO_WIDE_MIN = 0.15      # a wide frame shows the hero at >= 15% of its area (his box)
HAND_OVERLAP_MIN = 0.002   # Dec 9 hand_contact: a hand / thumb sphere sits at least 2 mm INSIDE one of the object's part boxes at the shot's midpoint (not merely near it)
FACE_MID_MAX, HEAD_TOP_EL, TEXT_UP_MAX, TEXT_MIN_SHARE = 50.0, 26.0, 110.0, 0.004      # Dec 11 (tea228 / lemonade229 / cocoa230, the coordinator's eye: the gate said 1 fail, the sheets showed the side / top of his head and no eyes): a HANDS mid shows his face = the lens is at most 50 deg off his facing (measured: eyes + nose read to 52, one eye at the edge from 57, none from 62) and at most 26 deg above his middle (31-36 = the top of a bald head); a flat text plate reads upright: its letters' top within 110 deg of screen-up (a receipt upside down = 180)
FACE_VIS_MAX, BACK_HEAD_MAX, BACK_OVER_MAX = 63.0, 0.06, 0.03     # Dec 10 (tea22: back of a bald head 17%; tea23 shots 8 + 12: 10% and 17% back-of-head in front of the shelf, passed at 65 / 15% / 5%): measured on tea23, faces show at 55-61 deg (eye + nose seen) and hide at 65-67; a mid whose lens is more than 63 deg off his facing shows no face = a back view, allowed only as a tiny shoulder shot: head outline <= 6% of the frame and <= 3% overlap with the work box
HEAD_SHARE_MAX, HEAD_OVER_MAX, HEAD_CLIP_MIN = 0.20, 0.10, 0.93   # Dec 10 (tea12 shots 9 + 12): a mid shows his head (outline incl. hair) at most 20% of the frame, and never in front of more than 10% of the work object; and it is never cut by the frame edge (>= 93% of its outline inside)
HAND_GIANT_MAX = 0.30        # H15 hand_giant (tea228 shot 6: a near insert camera put a hand at the lens, a fist across 40% of the width): a rig hand's diameter is at most 30% of the frame height (the fit keeps 26%)
FOREARM_MAX = 1.6          # Dec 9 forearm_long: the visible forearm (hand centre to the frame edge / its end) is at most 1.6 x the hand's diameter on screen
THUMB_SAME = 7.0           # mean abs grey difference (0-255) of two 24x42 thumbnails below which two shots are the same picture


def check_hands(probes: list[dict], shots: list[dict]) -> list[dict]:
    """HANDS format (the hero is not the subject): in every CLOSE-UP the step object covers >= 8% of the frame, is fully visible and not hidden; in every shot both arms are
    joined to a visible shoulder (no disembodied arm from the top edge); the result shots (_mid / wide) must show the object at all."""
    fails, seen = [], set()
    for p in probes:
        sh = p.get("shot")
        if not p.get("hands") or sh is None or not 0 <= sh < len(shots) or p.get("insert"):
            continue
        kind = str((shots[sh].get("act") or {}).get("kind") or "")
        close = not kind.endswith("_mid")
        o, f = p.get("obj") or {}, p.get("f")
        def add(rule, detail):
            if (rule, sh) not in seen:
                seen.add((rule, sh))
                fails.append({"rule": rule, "shot": sh, "frame": f, "detail": detail})
        from . import hands as _hands
        why_v = _hands.vessel_problem(kind, (shots[sh].get("act") or {}).get("arg") or {}, _hands.reel_drink(shots))      # Dec 10 (hands2g): a teacup on a saucer served lemonade
        if why_v:
            add("wrong_vessel", why_v)
        if close and o.get("share", 0) < OBJ_MIN_SHARE:
            add("obj_small", f"step object covers {o.get('share', 0) * 100:.1f}% of the frame (< 15%)")
        bx_ = o.get("box") or [0, 0, 0, 0]
        if close and (not o.get("full") or (p.get("rig") and max(abs(v) for v in bx_) > 0.97)):    # the object's box must not touch the frame edge
            add("object_cut", f"step object touches or leaves the frame edge {o.get('box')}")
        if close and p.get("rig") and float(o.get("sleeve") or 0) > 0.10:
            add("sleeve_over_object", f"a sleeve covers {float(o.get('sleeve')) * 100:.0f}% of the object (> 10%)")
        if close and o.get("colours") is not None and int(o["colours"]) < 3:      # Dec 8 (BUILD product_generic, ported): the object shows 3+ colours: a plain slab / blank box is not a recognisable object
            add("product_generic", f"the object shows only {o['colours']} colour(s) (< 3): a plain slab, not a recognisable object")
        if close and p.get("rig") and "handsIn" in o and int(o["handsIn"]) < 1:      # Dec 8 (Sam: hands missing from the inserts): a rig insert shows at least one hand in the frame
            add("hands_empty", "no hand is in the frame of this insert (both forearms left the picture)")
        if close and p.get("rig") and float(o.get("handPen") or 0) > HAND_PEN_MAX:      # Dec 8 (Sam, tea6: hands drawn through the box): a hand never sits inside the object box deeper than 1 cm
            add("hand_intersects", f"a hand is {float(o['handPen']) * 100:.1f} cm inside the object box (> 1 cm)")
        if "handGap" in o and not kind.startswith("hand_throw") and float(o.get("handGap") or 0) > IDLE_REACH:      # Dec 10 (tea17 shot 18): hands that touch nothing are idle hands, whatever else the frame holds
            add("idle_hands", f"no hand is within reach of the key object: nearest hand {float(o['handGap']) * 100:.0f} cm away (> {IDLE_REACH * 100:.0f} cm)")
        if close and p.get("rig") and o.get("handBoxes") is not None and bx_ and len(bx_) == 4:      # Dec 9 (tea9 tiles 1 + 5: hands BESIDE the saucer / cup, 4 cm "near" passed): at the shot's midpoint a hand's screen box overlaps the object's box AND a hand / thumb sphere really overlaps one of the object's part boxes by >= 2 mm (hand_intersects keeps it under 1 cm)
            ov = any(min(h[2], bx_[2]) > max(h[0], bx_[0]) and min(h[3], bx_[3]) > max(h[1], bx_[1]) for h in o["handBoxes"])
            pen = float(o.get("handPen") or 0)
            if not ov or pen < HAND_OVERLAP_MIN:
                add("hand_contact", f"no hand grips the object: hand boxes {'overlap' if ov else 'do not overlap'} its box, deepest hand overlap {pen * 1000:.1f} mm (< {HAND_OVERLAP_MIN * 1000:.0f} mm), nearest hand {float(o.get('handGap', 9)) * 100:.0f} cm away")
        if close and p.get("rig") and o.get("fore") is not None and float(o["fore"]) > FOREARM_MAX:      # Dec 9 (tea9 tiles 3 + 15: a tube forearm across half the picture): a forearm has a fixed length; the part that shows is at most 1.6 x the hand's own size (the hand sits near the edge its arm comes from)
            add("forearm_long", f"a forearm shows {float(o['fore']):.1f} x the hand's size on screen ({float(o.get('foreLen', 0)) * 100:.0f}% of the frame height; > {FOREARM_MAX})")
        if close and p.get("rig") and o.get("handSz") is not None and float(o["handSz"]) > HAND_GIANT_MAX:      # H15: both hands stay a sane size on screen (the near insert camera must not put the free hand at the lens)
            add("hand_giant", f"a hand is {float(o['handSz']) * 100:.0f}% of the frame height on screen (> {HAND_GIANT_MAX * 100:.0f}%): the hand sits at the lens")
        if o.get("unsup"):      # Dec 9 (tea8 shot 15: a jug stacked over a cup in mid-air): every part of the step object rests on the table / on another part, or is held by a hand
            add("unsupported", "floating in mid-air, neither held nor resting: " + "; ".join(o["unsup"][:3]))
        if o.get("buried") is not None and float(o["buried"]) > BURIED_MAX:      # Dec 11 (H12, tea228 shot 16: a note under a tray's slab: an empty table and a pen): the work object must be IN every picture, not sunk into the surface it stands on
            add("object_buried", f"{float(o['buried']) * 100:.0f}% of the step object (by screen area) is sunk under its work surface (> {BURIED_MAX * 100:.0f}%): the table shows empty")
        if o.get("occ"):
            add("obj_occluded", o["occ"])
        for a in ([] if p.get("rig") else p.get("arms") or []):     # an insert rig's sleeves run out through the frame edge (hands.close_ok proves it): only the real body needs a visible shoulder
            if a.get("hand") and not a.get("shoulder"):
                add("arm_floating", "a hand is in frame but its shoulder is not (disembodied arm)")
        if not close and float(o.get("face") or 0) > 0.25:
            add("face_covered", f"the step object covers {float(o.get('face')) * 100:.0f}% of his face box")
        if not close and float(o.get("headShare") or 0) > HEAD_SHARE_MAX:      # Dec 10 (tea12 shots 9 + 12: the back of his huge head filled a third of the picture)
            add("head_big", f"his head covers {float(o.get('headShare')) * 100:.0f}% of the frame (> {HEAD_SHARE_MAX * 100:.0f}%): a shoulder shot keeps the head small and the work in view")
        if not close and o.get("headClip") is not None and float(o["headClip"]) < HEAD_CLIP_MIN:
            add("head_cut", f"his head is cut by the frame edge ({float(o['headClip']) * 100:.0f}% of its outline inside the picture)")
        ang = (p.get("face") or {}).get("ang")
        if not close and ang is not None and float(ang) > FACE_VIS_MAX and p.get("head"):      # back_view: no face in the picture, so the head must be small and clear of the work
            hd = p["head"]
            ry = float(hd["r"]) * 1.3
            rx = ry / FRAME_ASPECT
            ov = 0.0
            if len(bx_) == 4 and o.get("box"):
                n_in = n_all = 0
                for i_ in range(12):
                    for j_ in range(12):
                        x_, y_ = bx_[0] + (bx_[2] - bx_[0]) * (i_ + 0.5) / 12, bx_[1] + (bx_[3] - bx_[1]) * (j_ + 0.5) / 12
                        n_all += 1
                        n_in += ((x_ - hd["cx"]) / rx) ** 2 + ((y_ - hd["cy"]) / ry) ** 2 <= 1
                ov = n_in / max(1, n_all)
            hsh = float(o.get("headShare") or 0)
            if hsh > BACK_HEAD_MAX or max(ov, float(o.get("headOver") or 0)) > BACK_OVER_MAX:
                add("back_view", f"filmed from behind ({float(ang):.0f} deg off his face, no face visible): his head covers {hsh * 100:.0f}% of the frame (> {BACK_HEAD_MAX * 100:.0f}%) and {max(ov, float(o.get('headOver') or 0)) * 100:.0f}% of the work box (> {BACK_OVER_MAX * 100:.0f}%): a mid shows his face, or a small head clear of the work")
        if not close and float(o.get("headOver") or 0) > HEAD_OVER_MAX:
            add("work_hidden", f"his head (nearer the camera) covers {float(o.get('headOver')) * 100:.0f}% of the step object (> {HEAD_OVER_MAX * 100:.0f}%)")
        mid_view = str(shots[sh].get("view") or "").startswith("actmid")
        if not close and mid_view and ang is not None and float(ang) > FACE_MID_MAX:      # Dec 11: his face must READ in a mid (three-quarter, eyes + nose), not the side of his head
            add("face_turned", f"his face points {float(ang):.0f} deg off the lens (> {FACE_MID_MAX:.0f}): the picture shows the side of his head, no face")
        if not close and mid_view and p.get("camEl") is not None and float(p["camEl"]) > HEAD_TOP_EL:
            add("head_top", f"the camera looks down on him from {float(p['camEl']):.0f} deg (> {HEAD_TOP_EL:.0f}): the picture shows the top of his head, no face")
        for pk_ in (p.get("peek") or []) if not close else []:      # Dec 11: a bystander's head shows over a booth back / partition and the body is hidden = a floating head
            add("peek_head", f"a bystander's head shows over the furniture (head {float(pk_.get('head', 0)) * 100:.0f}% seen, body {float(pk_.get('body', 0)) * 100:.0f}% seen): a floating head; seat him in view or keep him out of the shot")
            break
        for td_ in p.get("tdir") or []:      # Dec 11 (tea228 shot 16: the LEAF & CO card upside down): a flat text plate facing the lens reads upright
            if td_.get("front") and float(td_.get("ang", 0)) > TEXT_UP_MAX and float(td_.get("share", 0)) >= TEXT_MIN_SHARE:
                add("text_upside_down", f"a text plate ({float(td_['share']) * 100:.1f}% of the frame) reads upside down: its letters' top is {float(td_['ang']):.0f} deg off screen-up (> {TEXT_UP_MAX:.0f})")
                break
        if not close and o.get("share", 0) < 0.003:
            add("result_invisible", "the result shot does not show the step object")
        hb = (p.get("hero") or {}).get("box")
        if not close and str(shots[sh].get("view") or "").startswith("actwide") and not kind.startswith("hand_throw") and hb:      # Dec 8 (tea6 shot 6: a tiny hero in a whole cafe): a wide shows the hero at >= 15% of the frame
            ar = max(0.0, min(1.0, hb[2]) - max(-1.0, hb[0])) * max(0.0, min(1.0, hb[3]) - max(-1.0, hb[1])) / 4
            if ar < HERO_WIDE_MIN:
                add("wide_hero_small", f"the hero covers {ar * 100:.1f}% of the wide frame (< 15%)")
    return fails


def check_props(probes: list[dict], shots: list[dict]) -> list[dict]:
    """Dec 10 (tea17 shots 4 + 17): floating_prop = a piece of the room's dressing (probe.ts userData.dress) hangs in the air: it neither stands on the floor nor on another piece below it;
    no_pen / pen_off_paper / pen_hidden / pen_still = a write act (a pen is the thing that writes): the pen must exist, its tip rests on the paper (<= 1.2 cm), the tip is not under a hand in an insert, and the tip moves between the shot's frames."""
    fails, seen, tips = [], set(), {}
    for p in probes:
        sh = p.get("shot")
        if not p.get("hands") or not isinstance(sh, int) or not 0 <= sh < len(shots):
            continue
        f = p.get("f")
        def add(rule, detail):
            if (rule, sh) not in seen:
                seen.add((rule, sh))
                fails.append({"rule": rule, "shot": sh, "frame": f, "detail": detail})
        for q in (p.get("floating") or [])[:1]:
            add("floating_prop", f"'{q.get('name')}' hangs {float(q.get('y', 0)):.2f} m above the floor with nothing under it ({float(q.get('share', 0)) * 100:.1f}% of the frame)")
        arg = (shots[sh].get("act") or {}).get("arg") or {}
        kind = str((shots[sh].get("act") or {}).get("kind") or "")
        if kind.startswith("hand_write") and arg.get("sub") != "time":
            pen = p.get("pen")
            if not pen:
                add("no_pen", "a write step with no pen in the picture")
                continue
            if not pen.get("onPaper"):
                add("pen_off_paper", f"the pen tip is {float(pen.get('gap', 0)) * 100:.1f} cm off the paper (or beside it)")
            if not pen.get("inFrame") or pen.get("covered"):
                add("pen_hidden", "the pen tip is outside the frame or under a hand")
            tips.setdefault(sh, []).append((f, pen.get("tip")))
    for sh, ts in tips.items():
        if len(ts) >= 2 and ("pen_still", sh) not in seen:
            mv = max(sum((a - b) ** 2 for a, b in zip(x[1], y[1])) ** 0.5 for x in ts for y in ts)
            if mv < PEN_MOVE_MIN:
                fails.append({"rule": "pen_still", "shot": sh, "frame": ts[0][0], "detail": f"the pen tip moved {mv * 100:.1f} cm between this shot's frames (< 1 cm): nobody is writing"})
    return fails


HELD_UP_MAX, SIGN_PARTIAL, SPOUT_AWAY_MIN = 100.0, (0.03, 0.97), 40.0      # Dec 10 (tea13 shot 11 / shot 1): a held vessel's up-axis stays within 100 degrees of vertical; wall text is fully visible (>= 97% of its surface in the frame and not behind him) or fully hidden (< 3%)


def check_held(probes: list[dict], shots: list[dict] | None = None) -> list[dict]:
    """Dec 10 (tea13 shot 11: a kettle upside down / sideways over no cup; shot 1: his head over half of the LEAF & CO sign). Probe-based, one fail per rule and shot:
    held_tilt = a held vessel's up-axis past 100 degrees from vertical; spout_off_target = while it pours its spout tip is not over the cup's rim circle and above its rim;
    pour_not_shown = a pour insert frame with no stream; spout_away = while it pours its spout points within 40 degrees of straight away from the lens; spout_hidden / cup_hidden = while it pours the spout tip / the cup's rim is behind the vessel's own body; wall_text_partial = a wall sign that is neither fully visible nor fully hidden."""
    fails, seen = [], set()
    for p in probes:
        sh, f = p.get("shot"), p.get("f")
        if not isinstance(sh, int):
            continue
        def add(rule, detail):
            if (rule, sh) not in seen:
                seen.add((rule, sh))
                fails.append({"rule": rule, "shot": sh, "frame": f, "detail": detail})
        h = p.get("held")
        if h:
            if float(h.get("up", 0)) > HELD_UP_MAX:
                add("held_tilt", f"the held vessel's up-axis is {h.get('up')} degrees from vertical (> {HELD_UP_MAX:.0f}): it is upside down / sideways")
            if not h.get("pouring") and p.get("rig") and shots is not None and 0 <= sh < len(shots) and (shots[sh].get("act") or {}).get("kind") == "hand_pour":
                add("pour_not_shown", "a pour insert whose vessel is not pouring in this frame (no stream: it is lifting away / not yet tipped)")      # tea13 shot 11: the kettle already lifting away over no stream
            if h.get("pouring"):
                if not h.get("over"):
                    add("spout_off_target", "the pouring spout is not above the cup (its rim circle)")
                if float(h.get("away", 180)) < SPOUT_AWAY_MIN:
                    add("spout_away", f"the spout points away from the lens ({h.get('away')} degrees off straight away < {SPOUT_AWAY_MIN:.0f}): the camera looks from the kettle's handle side, the pour is behind its body")
                if h.get("spoutHidden") and h.get("tipIn"):
                    add("spout_hidden", "the spout tip is behind the vessel's own body (the camera looks from the handle side)")
                if h.get("cupHidden") and h.get("cupIn"):
                    add("cup_hidden", "the cup the vessel pours into is hidden behind the vessel")
        for k, v in enumerate(p.get("signs") or []):
            if SIGN_PARTIAL[0] < float(v) < SIGN_PARTIAL[1]:
                add("wall_text_partial", f"wall text {k} is only {float(v) * 100:.0f}% visible (cut by the frame edge or behind his head): fully visible or fully hidden")
    return fails


FRAME_POS, FRAME_SIZE, FRAME_LOOKBACK = 0.10, 0.10, 3      # Dec 9 same_framing (ported from BUILD quality_gates.check_framing, Dec 8): his head centre within 10% of the frame AND its size within 10% of any of the previous 3 mids = the same picture of him
FRONT_ANG, MAX_FRONT_SHARE = 25.0, 0.5                    # his face within 25 deg of the lens = "faces the camera, not his work"; at most half of the mids may


def check_framing(probes: list[dict]) -> list[dict]:
    """HANDS mids (hero in the picture, not an insert rig): same_framing = a mid's head box (centre + size) within 10% of any of the previous 3 mids'; faces_lens = more than half of the mids have his face within 25 degrees of the camera."""
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hands") and not p.get("rig") and not p.get("insert") and p.get("head") and (p.get("hero") or {}).get("box", [None])[0] is not None:
            by.setdefault(p["shot"], []).append(p)
    rows = []
    for sh in sorted(by):
        ps = by[sh]
        fa = [(p.get("face") or {}).get("ang") for p in ps if (p.get("face") or {}).get("ang") is not None]
        rows.append((sh, statistics.median(p["head"]["cx"] for p in ps), statistics.median(p["head"]["cy"] for p in ps), statistics.median(p["head"]["r"] for p in ps), statistics.median(fa) if fa else None, ps[0].get("f")))
    fails = []
    for n, (sh, cx, cy, r, _a, f) in enumerate(rows):
        for sj, cx2, cy2, r2, _a2, _f2 in rows[max(0, n - FRAME_LOOKBACK):n]:
            if abs(cx - cx2) / 2 <= FRAME_POS and abs(cy - cy2) / 2 <= FRAME_POS and abs(r - r2) / max(r, r2, 1e-6) <= FRAME_SIZE:
                fails.append({"rule": "same_framing", "shot": sh, "frame": f, "detail": f"his head sits where it did in shot {sj} (centre {cx:.2f},{cy:.2f} vs {cx2:.2f},{cy2:.2f}; size {r:.2f} vs {r2:.2f}): within {FRAME_POS:.0%} position and {FRAME_SIZE:.0%} size"})
                break
    fr = [(a, sh, f) for sh, _x, _y, _r, a, f in rows if a is not None]
    front = sorted([x for x in fr if x[0] < FRONT_ANG])
    for a, sh, f in front[:max(0, len(front) - int(MAX_FRONT_SHARE * len(fr)))]:
        fails.append({"rule": "faces_lens", "shot": sh, "frame": f, "detail": f"he faces the lens ({a:.0f} deg off the camera < {FRONT_ANG:.0f}) in {len(front)} of {len(fr)} mids (> {MAX_FRONT_SHARE:.0%}): he faces his work, in profile / three-quarter"})
    return fails


FACE_EDGE, FRAME_ASPECT, HERO_UP_MIN = 0.97, 1080 / 1920, 0.25      # Dec 9 face_cut: his head box (probe: centre + y radius, x radius = r / aspect) lies inside +-0.97 of the frame; hero_far: head top down to the table top >= 25% of the frame height


def check_face_cut(probes: list[dict]) -> list[dict]:
    """Dec 9 (tea9: faces half out of the frame in the mids; BUILD's face_cut only judges bystanders, never the hero, and runs only in check_build): in EVERY shot that is not an insert rig
    the hero's whole head box stays inside the frame with a margin; and in a mid he is big enough (head top to table top >= 25% of the frame height)."""
    fails = []
    for p in probes:
        sh, hd = p.get("shot"), p.get("head")
        if not isinstance(sh, int) or not hd or not p.get("hands") or p.get("rig") or p.get("insert"):
            continue
        if (p.get("hero") or {}).get("box", [None])[0] is None:      # he is not drawn in this shot
            continue
        rx = hd["r"] / FRAME_ASPECT
        if abs(hd["cx"]) + rx > FACE_EDGE or abs(hd["cy"]) + hd["r"] > FACE_EDGE:
            fails.append({"rule": "face_cut", "shot": sh, "frame": p.get("f"), "detail": f"his head box (centre {hd['cx']:.2f},{hd['cy']:.2f}, radius {rx:.2f} x / {hd['r']:.2f} y) reaches the frame edge (> {FACE_EDGE}): a face cut by the frame"})
        if p.get("heroUp") is not None and float(p["heroUp"]) < HERO_UP_MIN:
            fails.append({"rule": "hero_far", "shot": sh, "frame": p.get("f"), "detail": f"he covers {float(p['heroUp']) * 100:.0f}% of the frame height (head top to table top, < {HERO_UP_MIN * 100:.0f}%): too far away"})
    return fails


PERSON_EDGE = 0.97


def check_person_cut(probes: list[dict]) -> list[dict]:
    """Dec 10 (tea14 shot 11: a bystander's purple legs hung cut off at the top edge of a pour insert): in an INSERT (rig / insert shot) no person other than the hero shows only partly at the frame edge
    (probe.people: the screen boxes of the visible background people that overlap the frame; one that reaches past +-0.97 is cut by the frame). The insert rig hides the room's people; this is the net under it."""
    fails = []
    for p in probes:
        sh = p.get("shot")
        if not isinstance(sh, int) or not p.get("hands") or not (p.get("rig") or p.get("insert")):
            continue
        for b in p.get("people") or []:
            if b[0] < -PERSON_EDGE or b[2] > PERSON_EDGE or b[1] < -PERSON_EDGE or b[3] > PERSON_EDGE:
                fails.append({"rule": "person_cut_edge", "shot": sh, "frame": p.get("f"), "detail": f"a bystander shows only partly at the frame edge (box {b[0]:.2f},{b[1]:.2f} .. {b[2]:.2f},{b[3]:.2f}): a person cut by the frame in an insert"})
                break
    return fails


NEAR_SHARE_MAX, NEAR_CORNER_MAX, NEAR_M = 0.02, 0.5, 1.3      # Dec 11 near_intrusion: > 2% of the frame's ray cells see a foreign thing within 1.3 m of the lens, or it fills > 50% of a 2 x 3-cell corner block


def check_near(probes: list[dict]) -> list[dict]:
    """Dec 11 (tea24 shot 9: a big dark curved shape filled the top right of the picture, a bystander's head beside the lens): NEAR-PLANE INTRUSION. probe.near = {share, corner, dist, name}: the share of a 12 x 20 ray grid whose first hit lies within
    1.3 m of the camera and is not the hero, a card, the hand rig, the step object or a surface seen from above (a table top). Any frame where that foreign thing covers > 2% of the picture, or fills a corner block, is a glitch Sam sees at once."""
    fails, seen = [], set()
    for p in probes:
        sh, nr = p.get("shot"), p.get("near")
        if not nr or not isinstance(sh, int) or sh in seen:
            continue
        if float(nr.get("share") or 0) > NEAR_SHARE_MAX or float(nr.get("corner") or 0) > NEAR_CORNER_MAX:
            seen.add(sh)
            fails.append({"rule": "near_intrusion", "shot": sh, "frame": p.get("f"), "detail": f"'{nr.get('name')}' sits {float(nr.get('dist') or 0):.2f} m from the lens and covers {float(nr.get('share') or 0) * 100:.0f}% of the frame (corner block {float(nr.get('corner') or 0) * 100:.0f}%): something between the camera and the scene"})
    return fails


LOW_PITCH, HAND_DY_MAX = -22.0, 0.8      # Dec 11 hands_unlevel: a camera pitched shallower than -22 deg sees real height differences: the two hands stay within 0.8 hand diameters (frame heights) of each other on screen


def check_hands_level(probes: list[dict]) -> list[dict]:
    """Dec 11 (tea24 shot 2: a table-height insert, the tea bag hand lifted above the cup, its sleeve across the top, the other fist low in the corner: not two hands working the cup): in an insert shot from a SHALLOW camera
    (pitch above -22 deg) the two hands' screen centres differ in height by at most 0.8 hand diameters (both in frame heights). A steeper camera turns depth into screen height, so a legit pour from above is not judged. (old tea24 frames: shot 2 = 1.1, the flanking hold shot 4 = 0.0-0.05)"""
    import math
    fails, seen = [], set()
    for p in probes:
        sh, o = p.get("shot"), p.get("obj") or {}
        hb, q = o.get("handBoxes"), p.get("camq")
        if not p.get("rig") or not isinstance(sh, int) or sh in seen or not hb or len(hb) < 2 or not q:
            continue
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, float(q[1])))))
        if pitch < LOW_PITCH:
            continue
        hd = ((hb[0][3] - hb[0][1]) + (hb[1][3] - hb[1][1])) / 4          # mean hand diameter in frame heights
        dy = abs((hb[0][1] + hb[0][3]) - (hb[1][1] + hb[1][3])) / 4
        if hd > 1e-6 and dy / hd > HAND_DY_MAX:
            seen.add(sh)
            fails.append({"rule": "hands_unlevel", "shot": sh, "frame": p.get("f"), "detail": f"one hand sits {dy / hd:.1f} hand diameters above the other in a table-height insert (camera pitch {pitch:.0f} deg; > {HAND_DY_MAX}): the sleeve runs across the picture, not two hands at work"})
    return fails


def thumb_repeats(prefix: str, shots: list[dict], frames: list[int]) -> list[dict]:
    """Repeated-picture rule on the real renders: two shots whose 24x42 grey thumbnails differ by < THUMB_SAME are the same picture (frames[i] is shot i's still)."""
    from PIL import Image
    th = []
    for f in frames:
        try:
            im = Image.open(f"{prefix}{f}.jpg").convert("L").resize((24, 42))
            th.append(list(im.getdata()))
        except OSError:
            th.append(None)
    out = []
    for j in range(len(th)):
        for i in range(j):
            if th[i] and th[j] and sum(abs(a - b) for a, b in zip(th[i], th[j])) / len(th[i]) < THUMB_SAME:
                out.append({"rule": "repeated_picture", "shot": j, "frame": frames[j], "detail": f"same picture as shot {i}"})
                break
    return out


def check_object_pixels(probes: list[dict], prefix: str) -> list[dict]:
    """Dec 8 (BUILD product_generic pixel rule, ported 2d8755a): in the still, the step object's box must not be one flat colour: the dominant colour (8 levels per channel, the backdrop's own colours left out) covers <= 50% of its pixels."""
    try:
        from PIL import Image
        from collections import Counter
    except Exception:
        return []
    fails = []
    for p in probes:
        o = p.get("obj") or {}
        if not p.get("hands") or not p.get("rig") or not o.get("box"):
            continue
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        W, H = im.size
        x0, y0, x1, y1 = o["box"]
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
        bg = {c for c, n in Counter(ringpx).items() if n / max(1, len(ringpx)) >= 0.08}      # the backdrop colours just outside the object
        px = [c for c in qz(im.crop(box).resize((40, 40))) if c not in bg] or [(0, 0, 0)]
        share = Counter(px).most_common(1)[0][1] / len(px)
        if share > 0.5:
            fails.append({"rule": "product_generic", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"one flat colour covers {share * 100:.0f}% of the object (> 50%): a blank face"})
    return fails


TABLE_CLASS = {0: "rect", 1: "round", 2: "L", 3: "rect"}      # = hands.LAY_CLASS (a counter-style brand draws layouts 0 and 3 alike)


def hero_compositions(probes: list[dict], shots: list[dict]) -> list:
    """[(shot, (head cx, cy, r, camera elevation, table class))] of every shot that shows him (not an insert rig), in playing order: the median of the shot's probed frames."""
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hands") and not p.get("rig") and not p.get("insert") and p.get("head") and (p.get("hero") or {}).get("box", [None])[0] is not None and p.get("camEl") is not None:
            by.setdefault(p["shot"], []).append(p)
    rows = []
    for sh in sorted(by):
        ps = by[sh]
        arg = ((shots[sh].get("act") or {}).get("arg") or {}) if 0 <= sh < len(shots) else {}
        cls = TABLE_CLASS.get(arg.get("lay"), "rect")
        rows.append((sh, tuple(statistics.median(v) for v in ([p["head"][k] for p in ps] for k in ("cx", "cy", "r"))) + (statistics.median(p["camEl"] for p in ps), cls)))
    return rows


def check_repeat_hands(probes: list[dict], prefix: str, shots: list[dict]) -> list[dict]:
    """Dec 8 repeated_shot (pixel, s3 repeat_check.py, threshold 0.45): every shot's probed frame (32x57 grayscale, global SSIM) against EVERY earlier non-insert shot, and every INSERT against EVERY earlier insert on the object's own crop (BUILD rule, ported)."""
    from .repeat_check import repeated_compositions, repeated_insert_setups, repeated_inserts, repeated_objects, repeated_shots
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hands"):
            by.setdefault(p["shot"], []).append(p)
    items, ins, ins_sz = [], [], []
    for sh in sorted(by):
        ps = sorted(by[sh], key=lambda q: q.get("f", 0))
        mid = ps[len(ps) // 2]
        img = f"{prefix}{mid.get('f')}.jpg"
        if mid.get("rig"):
            ins.append((sh, img, (mid.get("obj") or {}).get("box")))
            ins_sz.append((sh, str((shots[sh].get("act") or {}).get("kind") or "") if 0 <= sh < len(shots) else "", (mid.get("obj") or {}).get("wsize")))
        else:
            items.append((sh, img))
    out = repeated_shots(items) + repeated_inserts(ins) + repeated_objects(ins_sz) + repeated_insert_setups([(sh, img) for sh, img, _b in ins])
    out += repeated_compositions(hero_compositions(probes, shots))      # Dec 11 (tea24): every hero shot against EVERY earlier one, mirror-folded head box + camera height + table class
    seen, res = set(), []
    for x in out:
        if x["shot"] in seen:
            continue
        seen.add(x["shot"]); x["frame"] = by[x["shot"]][0].get("f"); res.append(x)
    return res


def autofix(shots: list[dict], verdict: dict) -> list[str]:
    """Edit the plan's shots in place for what the probe found; returns what it did. Camera first (dolly in / swing), then the act."""
    done = []
    by = {}
    for x in verdict["fails"]:
        by.setdefault(x["rule"], set()).add(x["shot"])
    for i in sorted(by.get("wall_text_partial", set())):      # Dec 10: wall text is fully visible or fully hidden: a sign neither is hidden for this shot (the room keeps its other walls)
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("arg") is not None:
            shots[i]["act"]["arg"]["nosign"] = 1
            done.append(f"shot {i}: wall signs hidden (partly cut by the frame / his head)")
    by.pop("wall_text_partial", None)
    hand_rules = ("held_tilt", "pour_not_shown", "spout_off_target", "spout_away", "spout_hidden", "cup_hidden", "same_framing", "faces_lens", "obj_small", "person_cut_edge", "object_cut", "sleeve_over_object", "face_covered", "obj_occluded", "arm_floating", "near_intrusion", "hands_unlevel", "repeated_picture", "repeated_shot", "result_invisible", "wide_hero_small", "hand_intersects", "hands_empty", "face_cut", "hero_far", "hand_contact", "forearm_long", "hand_giant", "head_big", "back_view", "face_turned", "head_top", "peek_head", "text_upside_down", "work_hidden", "object_buried", "head_cut", "floating_prop", "idle_hands", "no_pen", "pen_off_paper", "pen_hidden", "pen_still")
    if any(r in by for r in hand_rules):                      # HANDS shots: swap the camera (then the kit / mirror) of every shot that failed a hands rule
        from . import hands_gate
        tried = _TRIED
        for i in sorted(set().union(*[by[r] for r in hand_rules if r in by])):
            if 0 <= i < len(shots):
                rules = {r for r in hand_rules if i in by.get(r, set())}
                if "repeated_shot" in rules:
                    rules.add("repeated_picture")      # the pixel rule uses the same swap as the thumbnail one
                    why = " ".join(str(x.get("detail")) for x in verdict["fails"] if x["rule"] == "repeated_shot" and x["shot"] == i)
                    if "same object" in why:
                        rules.add("repeated_object")      # H33: the insert shows the same OBJECT as an earlier insert: another hand step first, the surround cannot cure it
                    rules.add("repeated_crop" if "object-crop" in why else ("repeated_setup" if "surface + backdrop" in why else "repeated_other"))      # Dec 10 (tea16): WHAT repeated decides the repair: the object's pose (camera + mirror) or the surround (surface, backdrop, place)
                done.append(f"shot {i}: {hands_gate.swap(shots, i, tried, rules)}")
        for r in hand_rules:
            by.pop(r, None)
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
    for i in sorted(by.get("occlusion", set())):
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0}
            shots[i]["alt"] = {**a, "yaw": -0.4 if a.get("yaw", 0) >= 0 else 0.4, "k": min(0.85, a.get("k", 1.0)), "dy": 0.25}
            shots[i]["chars"] = [c for c in shots[i].get("chars", []) if not c.get("fg")]
            done.append(f"shot {i}: swing camera + drop foreground people")
    for i in sorted(by.get("text_off_screen", set())):
        if 0 <= i < len(shots):
            a = shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0}
            shots[i]["alt"] = {**a, "k": max(1.15, a.get("k", 1.0))}
            done.append(f"shot {i}: pull back for the text panel")
    for i in sorted(by.get("sit_no_seat", set())):
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") in SIT_ACTS:
            shots[i]["act"] = {**shots[i]["act"], "kind": "point_map"}
            done.append(f"shot {i}: sit act swapped for point_map (no seat)")
    for i in sorted(by.get("idle", set())):
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") not in ("point_map",):
            shots[i]["act"] = {**(shots[i].get("act") or {}), "kind": "carry_box"}
            done.append(f"shot {i}: idle act swapped for carry_box")
    return done


def _repeat_rules(verdict: dict, i: int) -> set:
    """the rule set hands_gate.swap gets for shot i (autofix builds the same: a repeated_shot also asks for the repeated_picture swap, and WHAT repeated picks the repair)"""
    rules = {x["rule"] for x in verdict["fails"] if x.get("shot") == i}
    if "repeated_shot" in rules:
        rules.add("repeated_picture")
        why = " ".join(str(x.get("detail")) for x in verdict["fails"] if x["rule"] == "repeated_shot" and x["shot"] == i)
        if "same object" in why:
            rules.add("repeated_object")      # H33: the insert shows the same OBJECT as an earlier insert: another hand step first, the surround cannot cure it
        rules.add("repeated_crop" if "object-crop" in why else ("repeated_setup" if "surface + backdrop" in why else "repeated_other"))
    return rules


_LAST_PAIRS: list = []      # H42: the (shot, shot) pairs the last judged render measured as one picture


def _judge_candidate(props: dict, shots: list, i: int, probes: list, prefix: str, tag: str, scale: str, base_bad: set, tooldir: Path, env: dict, moved: set | None = None) -> tuple:
    """H41 (card264 shot 8, cloud 49099739051: the re-slot moved neighbour mids, one of them repeated, the log said 'fails []'): `moved` = every other shot whose act the candidate changed; they are rendered and judged like shot i, and a moved shot that newly fails keeps the old placement; the reasons always name them.
    Dec 11 (H18, cloud 48921495710: lemonade229 ins 15 / cocoa230 mids 15 + 16 were repaired BLIND by the autofix and the repair made / kept the repeat: the autofix's table-layout change gave cocoa 15 the same round table as shot 7,
    its look prediction said 0.20 where the gate measured 0.62). Render shot i's gate frames of the candidate `shots` and judge them with the gate's OWN repeat checks (check_repeat_hands) against the stills of every other shot.
    -> (ok, [rules of shot i], seconds): ok = shot i repeats nothing and no other shot repeats now that did not before (base_bad)."""
    t0 = time.time()
    chk = {i} | set(moved or ())
    fr = sorted({int(p["f"]) for p in probes if p.get("shot") in chk and p.get("f") is not None})
    tp = f"{prefix}{tag}_"
    cand = json.loads(json.dumps(props))
    cand["ah"]["shots"] = shots
    pp = f"{tp}props.json"
    Path(pp).write_text(json.dumps(cand), encoding="utf-8")
    try:
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", tp, ",".join(str(f) for f in fr), scale, pp], cwd=tooldir, env=env, check=False)
        got = [p for p in load(f"{tp}probe.json") if p.get("shot") in chk]
        if len(got) != len(fr):
            return False, ["not_rendered"], time.time() - t0
        import shutil
        keep = [p for p in probes if p.get("shot") not in chk]
        for p in keep:
            src = Path(f"{prefix}{p.get('f')}.jpg")
            if src.exists() and not Path(f"{tp}{p.get('f')}.jpg").exists():
                shutil.copy2(src, f"{tp}{p.get('f')}.jpg")
        allp = sorted(keep + got, key=lambda q: q.get("f", 0))
        fails = check_repeat_hands(allp, tp, shots)
        bad = {x["shot"] for x in fails}
        _LAST_PAIRS[:] = [(int(x["shot"]), int(m_)) for x in fails if x["rule"] == "repeated_shot" and isinstance(x.get("shot"), int) for m_ in re.findall(r"shot (\d+)", str(x.get("detail")))[:1]]
        mine = [x["rule"] for x in fails if x["shot"] == i]
        other = []
        for c_ in sorted(chk):
            sh = [shots[c_]]
            pr = [dict(p, shot=0) for p in got if p.get("shot") == c_]
            o_ = [x["rule"] for x in check_hands(pr, sh) + check_held(pr, sh) + check_props(pr, sh) + check_face_cut(pr) + check_person_cut(pr) + check_near(pr) + check_hands_level(pr)]
            other += o_ if c_ == i else [f"shot {c_}:{r_}" for r_ in o_]
        mine += [f"shot {x['shot']}:{x['rule']}" for x in fails if x["shot"] != i and x["shot"] in chk | (bad - base_bad)]
        sf_new = {x["shot"] for x in check_framing(allp) if x["rule"] == "same_framing"}      # H38 (card264 shot 4: verify logged candidate 5 clean, the final gate failed same_framing vs shot 2): same_framing compares the candidate's head with the mids around it, so it is judged on the stills too
        sf_base = {x["shot"] for x in check_framing(probes) if x["rule"] == "same_framing"}
        if i in sf_new:
            mine.append("same_framing")
        mine += [f"shot {s_}:same_framing" for s_ in sorted(sf_new - sf_base - {i})]
        sf_bad = (i in sf_new) or bool(sf_new - sf_base)
        return (i not in bad and not (bad - base_bad) and not other and not sf_bad), mine + other, time.time() - t0      # H37 (toast265 shot 14 forearm_long 2.3x + card264 shot 4 object_buried 58%, both logged "clean" by verify while the final gate failed them): the hand / object / framing rules of the candidate's own stills decide too, not only the repeats
    finally:
        for f in Path(tp).parent.glob(Path(tp).name + "*"):
            try:
                f.unlink()
            except OSError:
                pass


VERIFY_K = 4               # candidates tried per repeated shot (the autofix's own first, then the next swaps of the same repair)


def verify_repeat_fixes(props: dict, pre: list, probes: list, prefix: str, scale: str, verdict: dict, deadline: float | None, tooldir: Path, env: dict) -> list:
    """Dec 11 (H18): after the autofix, every shot that failed repeated_shot is checked on a REAL render of its gate frames (the gate's own repeat functions against the other shots' stills) before the round ends: the autofix's candidate first,
    then up to VERIFY_K - 1 more swaps of the same repair (each starts from the shot as it was); the first candidate that repeats nothing (and breaks no plan rule) is kept, else the one with the fewest fails. A candidate that adds a plan-time rule
    fail (hands.plan_rule_fails: composition, object clashes...) is refused without a render. Edits props["ah"]["shots"]; -> notes for verdict["autofix"]"""
    import copy
    from . import hands, hands_gate
    shots = props["ah"]["shots"]
    notes: list = []
    ids = sorted({x["shot"] for x in verdict["fails"] if x["rule"] == "repeated_shot" and isinstance(x.get("shot"), int) and 0 <= x["shot"] < len(shots) and (shots[x["shot"]].get("act") or {}).get("arg") is not None})
    ids = sorted(set(ids) | {i for i in range(min(len(shots), len(pre))) if (shots[i].get("act") or {}).get("arg") is not None and shots[i] != pre[i] and str(shots[i]["act"].get("kind") or "").startswith("hand_")})      # H35 (card264 H34: the autofix of shot 4's object_buried moved its camera to one that repeats shots 10 + 14, never judged): a shot the autofix CHANGED is judged on a real render too
    if not ids or os.environ.get("QG_VERIFY", "1") == "0":
        return notes
    base_bad = {x["shot"] for x in check_repeat_hands(probes, prefix, pre)}
    base_plan = hands.plan_rule_fails(pre)
    spent = []
    _bp: dict = {}

    def base_plan_i(i: int) -> set:
        if i not in _bp:
            keep = shots[i]
            shots[i] = copy.deepcopy(pre[i])
            _bp[i] = hands.plan_rule_fails(shots)
            shots[i] = keep
        return _bp[i]

    for i in ids:
        rules = _repeat_rules(verdict, i)
        cands = [copy.deepcopy(shots[i])]      # the autofix's own change first
        best = None
        fallback = None      # H29 (cupcake260 shot 14): the refused candidate with the fewest NEW plan-rule fails; refused candidates cost no render, so they do not use up the VERIFY_K rendered tries
        rendered = 0
        for k in range(VERIFY_K * 3):
            if rendered >= VERIFY_K:
                break
            if k:
                shots[i] = copy.deepcopy(pre[i])
                try:
                    hands_gate.swap(shots, i, _TRIED, rules)
                except Exception as e:  # noqa: BLE001
                    notes.append(f"shot {i}: verify swap stopped ({type(e).__name__})")
                    break
                cands.append(copy.deepcopy(shots[i]))
            else:
                shots[i] = copy.deepcopy(cands[0])
            new_fails = hands.plan_rule_fails(shots) - base_plan_i(i)      # H32 (cupcake260 shot 13, cloud 49055511720: all 8 candidates refused for a clash with shot 5, whose autofix camera change made it, not the candidate): a candidate is judged by what IT breaks, against the plan with shot i as it was before its own change
            if new_fails:
                notes.append(f"shot {i}: candidate {k} refused (a plan rule breaks: {sorted(new_fails)[:2]})")
                if fallback is None or len(new_fails) < fallback[0]:
                    fallback = (len(new_fails), copy.deepcopy(shots[i]), k)
                continue
            rendered += 1
            est = (sum(spent) / len(spent)) if spent else 40.0
            if deadline is not None and time.time() + est + 60 > deadline:
                notes.append(f"shot {i}: no time to verify more candidates")
                break
            ok, why, sec = _judge_candidate(props, shots, i, probes, prefix, f"vfy{i}_{k}", scale, base_bad, tooldir, env)
            spent.append(sec)
            score = (0 if ok else 1, len(why), k)
            print(f"[verify] shot {i} candidate {k}: {'clean' if ok else 'repeats / fails ' + str(why)} ({sec:.0f} s)", flush=True)
            if best is None or score < best[0]:
                best = (score, copy.deepcopy(shots[i]), k)
            if ok:
                break
        if (best is None or best[0][0]) and not (str(pre[i]["act"].get("kind") or "").endswith("_mid") and pre[i]["act"]["arg"].get("slot") is not None):
            notes.append(f"shot {i}: global re-slot skipped (kind {pre[i]['act'].get('kind')}, slot {pre[i]['act']['arg'].get('slot')})")
        if (best is None or best[0][0]) and str(pre[i]["act"].get("kind") or "").endswith("_mid") and pre[i]["act"]["arg"].get("slot") is not None:      # H39 (shake263 + toast265 shot 15, cloud 49090236525: every candidate refused, the re-slot never ran, no note): judged on the shot as it was BEFORE the candidates, the last swap may have dropped its slot      # H36 (shake263 shot 15 vs 8, H35: every camera / slot swap of the one mid was refused, its neighbours had no room): the mids around it move too, with the measured pair forbidden to the allocator (H21's re-plan), and the result is judged on a real render
            shots[i] = copy.deepcopy(pre[i])
            try:
                from . import framing_slots
                why_ = " ".join(str(x.get("detail")) for x in verdict["fails"] if x["rule"] == "repeated_shot" and x["shot"] == i)
                mm = re.findall(r"shot (\d+)", why_)
                mids_ = framing_slots.mids_of(shots)
                if not (mm and i in mids_ and int(mm[0]) in mids_):
                    notes.append(f"shot {i}: global re-slot not tried (pair {mm[:1]}, mids {mids_})")      # H39: no silent exit
                if mm and i in mids_ and int(mm[0]) in mids_:
                    snap_ = copy.deepcopy(shots)
                    pos_ = mids_.index(i)
                    done_ = False
                    tried_g: set = set()
                    excl_: set = set()      # H43: placements of shot i already rendered as a repeat, closed to the allocator in every later window
                    forb_ = [(int(mm[0]), i)]      # H42 (shake263 shot 15 + card264 shot 3, cloud 49104725623: every re-slot only moved the repeat to another shot, 4 / 8 / 10, and the allocator was never told): each pair a render measured as one picture is forbidden to the next search, and the three windows run twice
                    for wid_ in (2, 4, None, 2, 4, None):      # H38 (card264 shots 3 + 4 + 10: the +-2 window of the pinned neighbours had no assignment, the call returned False and verify gave up silently; the whole mid list has one): widen the window until the allocator finds a placement
                        if deadline is not None and time.time() + (sum(spent) / len(spent) if spent else 40.0) + 60 > deadline:
                            notes.append(f"shot {i}: no time for the global re-slot")
                            break
                        shots[i] = copy.deepcopy(pre[i])
                        t_ = copy.deepcopy(shots)
                        if not framing_slots.assign_global(t_, forbid=forb_, exclude=excl_, free=None if wid_ is None else {m_ for k_, m_ in enumerate(mids_) if abs(k_ - pos_) <= wid_}) or (hands.plan_rule_fails(t_) - base_plan_i(i)):
                            notes.append(f"shot {i}: global re-slot (window {wid_ or 'all'}) found no placement")
                            shots[:] = copy.deepcopy(snap_)
                            continue
                        a_i = t_[i]["act"]["arg"]
                        sig_ = (a_i.get("view"), tuple(a_i.get("slot") or ()), a_i.get("lay"))      # H40 (shake263 shot 15): a window that lands the shot on a placement a smaller window already rendered as a repeat is not rendered again
                        excl_.add((i, a_i.get("view"), tuple(round(x, 3) for x in (a_i.get("slot") or ())), a_i.get("lay")))
                        if sig_ in tried_g:
                            notes.append(f"shot {i}: global re-slot (window {wid_ or 'all'}) gave the placement already rendered as a repeat")
                            shots[:] = copy.deepcopy(snap_)
                            continue
                        tried_g.add(sig_)
                        shots[:] = t_
                        mv_ = {k_ for k_ in range(len(shots)) if k_ != i and shots[k_].get("act") != snap_[k_].get("act")}
                        ok2, why2, sec2 = _judge_candidate(props, shots, i, probes, prefix, f"vfy{i}_g", scale, base_bad, tooldir, env, mv_)
                        spent.append(sec2)
                        print(f"[verify] shot {i} global re-slot (window {wid_ or 'all'}): {'clean' if ok2 else 'repeats / fails ' + str(why2)} ({sec2:.0f} s)", flush=True)
                        notes.append(f"shot {i}: mids around it re-allocated with the pair ({mm[0]}, {i}) forbidden (window {wid_ or 'all'}): {'repeats nothing' if ok2 else 'still repeats'}")
                        if ok2:
                            done_ = True
                            break
                        for pr_ in _LAST_PAIRS:
                            if tuple(sorted(pr_)) not in {tuple(sorted(q_)) for q_ in forb_}:
                                forb_.append(pr_)
                        shots[:] = copy.deepcopy(snap_)
                    if done_:
                        continue
                    shots[:] = snap_      # no better: the shots as they were before this try
            except Exception as e:  # noqa: BLE001
                notes.append(f"shot {i}: global re-slot stopped ({type(e).__name__})")
        if best is not None:
            shots[i] = best[1]
            notes.append(f"shot {i}: verified on a real render, candidate {best[2]} kept ({'repeats nothing' if best[0][0] == 0 else 'still repeats: best of ' + str(len(cands))})")
        elif fallback is not None:      # every candidate broke a plan rule: keep the one that breaks the fewest (the first, which broke the most, is no longer kept by default)
            shots[i] = fallback[1]
            notes.append(f"shot {i}: every candidate broke a plan rule; candidate {fallback[2]} kept (fewest: {fallback[0]})")
        else:
            shots[i] = copy.deepcopy(cands[0])
    return notes


def run_loop(props_path: str, prefix: str, frames: str, rounds: int = 4, scale: str = "0.4", deadline: float | None = None) -> dict:
    """render stills with the probe, check, autofix the props file, re-render; returns the last verdict (also written to <prefix>gates.json).
    deadline (time.time(), Dec 11 cloud budget): an autofix round whose re-render (as long as the round just run) would end after it is not started: verdict["stopped"] says so, the verdict stays the last judged one."""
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
    for r in range(rounds + 1):      # Dec 10: `rounds` autofix rounds PLUS a last render + check of the autofixed plan (a camera changed by the last autofix was never re-rendered: the verdict judged the old picture)
        t_round = time.time()
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, frames, scale, props_path], cwd=tooldir, env=env, check=False)
        t_round = time.time() - t_round
        probes = load(f"{prefix}probe.json")
        verdict = check(probes)
        cur = json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"]
        if any(p.get("hands") for p in probes):
            if os.environ.get("QG_LEARN", "1") != "0":      # Dec 10: every render teaches the planner what it measured (insert object sizes, forearm ratios per camera, head-over-work per mid camera): pipeline/hands_obj.json
                try:
                    from . import hands_obj
                    hands_obj.learn(probes, cur)
                except Exception as e:  # noqa: BLE001
                    print(f"[quality_gates] hands_obj.learn skipped: {e}", flush=True)
            hf = check_hands(probes, cur) + check_held(probes, cur) + check_props(probes, cur) + check_framing(probes) + check_face_cut(probes) + check_person_cut(probes) + check_near(probes) + check_hands_level(probes) + check_object_pixels(probes, prefix) + check_repeat_hands(probes, prefix, cur)
            fr = [int(x) for x in frames.split(",")]
            if len(fr) == len(cur):
                hf += thumb_repeats(prefix, cur, fr)
            verdict["fails"] += hf
            verdict["summary"]["hands_fails"] = len(hf)
        col = check_colour(probes, prefix, cur)
        # jersey_colour stays ADVISORY (verdict["warnings"]) until it shows no false positives: on Messi / Brunson the shoulder-joint samples of a tank top still land on bare skin (8 of 15 Brunson frames). QG_STRICT_COLOUR=1 makes it a hard fail.
        if os.environ.get("QG_STRICT_COLOUR") == "1":
            verdict["fails"] += col
        else:
            verdict["warnings"] = col
        verdict["ok"] = not verdict["fails"]
        verdict["summary"]["jersey_colour_warnings"] = len(col)
        verdict["round"] = r
        verdict["quick"] = quick
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if verdict["ok"] or r >= rounds:
            break
        if deadline is not None and time.time() + 1.1 * t_round + 20 > deadline:      # the autofixed plan could not be re-rendered and judged in time: leave the plan as judged
            verdict["stopped"] = f"deadline before autofix round {r + 1} ({max(0, deadline - time.time()):.0f} s left, a round takes {t_round:.0f} s)"
            Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
            print(f"[gates] {verdict['stopped']}", flush=True)
            break
        props = json.loads(Path(props_path).read_text(encoding="utf-8"))
        pre = json.loads(json.dumps(props["ah"]["shots"]))
        verdict["autofix"] = autofix(props["ah"]["shots"], verdict)
        try:      # H18: the repeated shots' repairs are judged on a real render (the gate's own repeat checks), not left to the autofix's predictions
            verdict["autofix"] += verify_repeat_fixes(props, pre, probes, prefix, scale, verdict, deadline, tooldir, env)
        except Exception as e:  # noqa: BLE001
            print(f"[gates] verify_repeat_fixes skipped: {type(e).__name__}: {e}", flush=True)
        print(f"[gates] round {r}: fails {[(x['rule'], x['shot']) for x in verdict['fails']]} -> autofix {verdict['autofix']}", flush=True)
        Path(props_path).write_text(json.dumps(props), encoding="utf-8")
    return verdict


if __name__ == "__main__":
    if len(sys.argv) == 3:
        v = check(load(sys.argv[2]))
        print(json.dumps(v["summary"], indent=1))
        for x in v["fails"][:40]:
            print(x)
        sys.exit(0 if v["ok"] else 1)
    v = run_loop(sys.argv[1], sys.argv[2], sys.argv[3], rounds=int(os.environ.get("QG_ROUNDS", "4")))
    print(json.dumps({"ok": v["ok"], "summary": v["summary"], "autofix": v.get("autofix")}, indent=1))
    sys.exit(0 if v["ok"] else 1)
