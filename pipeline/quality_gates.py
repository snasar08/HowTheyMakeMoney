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
import math
import os
import statistics
import subprocess
import sys
from pathlib import Path

MIN_HERO = 30.0            # % of the frame height
MAX_SMALL_SHARE = 0.0      # no non-cutaway shot may be below MIN_HERO
OCCLUDER_AREA = 0.08
IDLE_MOTION = 0.18         # metres over 0.6 s
# ---- WORLD format (style 3): the hero is 30%+ of the frame in every act shot (same floor as the other styles), never a huge head that blocks the picture
WORLD_MIN_HERO = 30.0      # % of the frame height (median of a shot's probed frames)
WORLD_MAX_HERO = 62.0      # % per frame: above this the head blocks the frame
FACE_MIN_LUMA = 40         # median luma (0..255) of the face region of the still: below this the face does not read
FACE_REL = 0.40            # ... and never under 40% of the hero (calibrated on the toon ramp: a lit cheek reads ~0.45-0.5x its albedo luma and extra light cannot lift it past the top ramp step; a face in shadow reads 0.2-0.3x)'s own skin-tone luma (real varied skin tones: a dark tone reads at a lower absolute luma)
# ---- Dec 7 WORLD round 4 (Sam's eye check of the LEGO sheet): the caption is a 2D overlay >= 6% of the frame tall, every shot has a real action, shots of a line alternate
#      wide payoff / hero acting / insert, a scale payoff shows the WHOLE named thing, the world is lit (sky, ground, distance)
CAP_MIN_H = 6.0            # % of the frame height: cap height of the caption's letters
CAP_INK_MIN = 0.03         # share of the caption pill's pixels in the still that are the caption's gold: the text is really on top
WIDE_MIN_HERO = 5.0        # % of the frame height: in a wide payoff shot the hero is the known reference object and must be in the frame
EDGE = 0.97                # NDC: the payoff object's box may not touch the frame edge in a wide shot
IDLE_POSES = {"stand", "cheer", "wave", "shrug", "think", "talk", "point", "facepalm", "sleep"}   # a pose that is not an action (arms out / standing); the hero walks, carries, stacks, measures, points while walking
LIMB_MIN, TRAVEL_MIN = 0.15, 0.35     # hands moving relative to his root (hero units over 0.6 s) OR the root travelling (hero metres)
PRESENT_POSES = {"walk_point", "walk_pointl", "point"}      # round 6: an arm held out to PRESENT the thing is not an act; held > 0.5 s (a probed frame past 0.65 s into its shot) it fails pose_idle
FOREARM_MIN = 0.20         # round 6 forearm_short (BUILD insertrig.ts): a visible forearm of an insert shows >= 20% of the frame height inside the frame ...
FOREARM_EDGE = True        # ... and reaches the bottom edge of the frame (a stub floating in the picture fails)
SCALE_STEP = 1.5           # round 6 scale_order: when the real ratio between two number shots of one unit family is >= 1.5x (or <= 1/1.5), the on-screen ratio must go the same way by at least this much
HAND_CM = 9.0              # round 7 hands_empty: a hand (the sphere of the forearm rig, 0.17 rig units across) is ~9 cm wide: the scale of the rig ...
HAND_GAP_CM = 3.0          # ... each hand of a forearm insert must reach the held object's bounding box within 3 cm (a hand with nothing in it floats beside the thing)
HAND_D = 0.17              # the hand sphere's diameter in rig units (worldpic.ts faParts)
REF_MIN_PX, STILL_H = 12, 768      # round 7 reference_visible: the earlier number's object is >= 12 px tall in the 0.4-scale still (768 px high) ...
YAW_APART = 0.436          # 25 degrees (BUILD's similar_shot rule)
ENV_MIN_LUMA = 85          # mean luma of a world still: a lit daytime world (sky, ground, distance), never a dark purple void
VIGNETTE_MIN = 0.80        # mean luma of the four corners / the centre
FRAME_ASPECT = 1920 / 1080  # frame height / width: the probe's face radius is in NDC-y units, in NDC-x it is this much wider
FACE_EDGE = 0.98           # NDC: the whole face circle (centre + radius) must lie inside +-0.98 (a face partly outside the frame is a cut head)
BACK_DOT = -0.15           # facing (his forward . direction to the camera) at or under this = seen from behind
DETAIL_MIN_VIS = 0.70      # insert / detail shot: the named object's VISIBLE area >= 70% of its unoccluded area (the hero / a prop / an arm is never in front of it)
PAYOFF_FILL = 0.20         # wide payoff shot: the named object (or its sign) fills >= 20% of the frame area ...
PAYOFF_LONG = 0.55         # ... or, for an elongated object (a tower / a row, long side >= 3x the short side in pixels), spans >= 55% of the frame along its long side
HEAD_HIDDEN = 0.4          # round 10 face_covered (ported from BUILD): share of the head's 5 sample rays blocked by something in front of his face (a tower, a prop, a wall)
PRESENT_MAX = 0.40         # round 10 presenting: share of the last 1.4 s of a shot (8 samples) in which he faces the lens (> 0.6) with neither hand within 0.25 hero units of a tool / the named thing: he presents, he does not work
HEAD_MARGIN = 0.90         # round 11 head_edge: NDC; the WHOLE head circle (centre + radius, probe "head") stays inside +-0.90 = a 5% safe margin of the frame on every side
BODY_COVER_MAX = 0.15      # round 11 body_covered: share of the hero's body sample rays (head, hands, 5 heights x 3 widths) blocked by scenery in front of him
WIDE_READ_HERO = 12.0      # round 11 wide_unreadable (Dec 11 w10: 8 -> 12, Sam: a 9-10% hero beside a long belt / tall tower does not read; the long-thin allowance no longer saves such a wide, the planner demotes it to an act): a wide shows the hero at >= 12% of the frame height ...
WIDE_HERO_FLOOR = 24.0     # Dec 11 w22 (redbull w21 shots 0 / 13 passed at 20-21%, the owner sees a speck beside the globe ring; mms shots 3 / 13 were 22-24%, every wide that reads is >= 25%): 18 -> 24, the planner zooms in or turns the wide into an act. Before: Dec 11 w18 (switch w17 opener: probe 15% passed, the owner sees a ~5-10% speck; every other wide of that reel is 35-44%): 15 -> 18. Before: Dec 11 w16 (Sam, redbull sheet: an orbit / earth wide with a 6-11% hero passed because the named thing filled 30% of the frame): whatever the named thing fills, a wide shows the hero at >= 15% of the frame height or the planner turns it into an act shot (a mid)
WIDE_READ_PAYOFF = 0.20    # ... or the named thing's box fills >= 20% of the frame AREA (no long-thin allowance, no sign: a tiny pad on an empty floor is not a readable wide)
END_POSES = {"place", "pickup"}      # round 11 ending_presenting: poses that are work; in the ending a hero facing the lens (> 0.6) with the hands still on an object in any other pose presents it
BACK_ANG_MAX = 50.0        # Dec 11 back_view (ported from HANDS-ON / LIVE IT, same number: faces show at 55-61 deg, hide at 65-67): his HEAD points more than this far from the lens (horizontal, or in 3D with a bowed head) = no face in the picture; every hero frame, no walk-away / ending exemption (Sam: nobody shown from behind)
INS_HAND_DX, INS_HAND_DY, INS_HAND_UP = 0.22, 0.15, 0.05      # insert_arms: a hand's centre (NDC) may sit this far outside the held item's screen box: sideways (a hand is ~0.15 wide), below it, above its top
CROWN_TOP = 73.0           # Dec 11 w19 (switch w18 cloud 48835695974 sheet: bent pickups at crown 67 / 69 / 72 showed hair and no face from a lens 16-21 deg above him, passed under 50; upright heads at a normal lens are 74-100): was 50. back_view (head down): the top of his head is within this many degrees of the lens direction = we look at his crown (measured on mms: upright 55-100, bowed pickups 10-35)
BACK_A3_MAX = 54.0         # Dec 11 w17 (switch w16 cloud 48821670145 sheet: shots 3 / 14 showed the crown / back of his head at 3D 60-62 deg, el 35-43 (a high lens), top 44-48: passed under 63 / 38): the 3D angle bar is 58 and the crown bar 50 (tightened; faces seen from a high lens vanish earlier than from level)
BOW_PITCH_MIN = -8.5      # Dec 11 w18 (switch w17 cloud 48828525102 sheet: row 1 tile 4 / row 4 a bowed head showed hair, probe pitch -9 passed every bar): his head itself pitched down more than this many degrees (probe fdir.pitch) = a bowed head
BOW_APP_MIN = -19.5        # Dec 11 w19: was -24 (w18 pickups -21 / -23 passed and read as a bowed crown; faces that read are -11 .. -18). ... or the head pitch minus the lens elevation (a high lens looks down on a nodding head) below this: we see his crown, not his face (switch w17: -26 .. -29 at the crown frames, -17 .. -19 at the faces that read)
BACK_MIN_HERO = 12.0       # back_view only judges a hero at least this big (% of the frame height): a 9% dollhouse figure has no readable face either way
FRAME_DARK = 30            # mean luma of a whole world still under this = the camera is inside something / an empty frame


def payoff_fill(box, signs=None, raw: bool = False, area_only: bool = False) -> float:
    """how much of the frame the named thing fills: >= 1.0 passes. box = payoff NDC [x0, y0, x1, y1]; signs = boxes of the fully visible signs / badges (the named sign counts as the named thing).
    Area share of the frame, or for an elongated object (long side >= 3x the short side in pixels) the share of the frame along its long side."""
    best = 0.0
    for b in [box] + list(signs or []):
        if not b:
            continue
        w, h = max(0.0, min(1, b[2]) - max(-1, b[0])), max(0.0, min(1, b[3]) - max(-1, b[1]))
        area = w * h / 4
        wp, hp = w / 2, h / 2 * FRAME_ASPECT      # both in frame-width units
        r = area / PAYOFF_FILL
        if not area_only and min(wp, hp) > 1e-6 and max(wp, hp) / min(wp, hp) >= 3:
            r = max(r, (w / 2 if wp > hp else h / 2) / PAYOFF_LONG)
        best = max(best, r)
    return best * PAYOFF_FILL if raw else best


def load(path) -> list[dict]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d.get("probes", [])


def parse_frames(frames: str) -> list[int]:
    """comma or space separated frame numbers; anything else raises (ci/run_gate.py)"""
    out = [int(x) for x in str(frames).replace(",", " ").split()]
    if not out:
        raise ValueError("empty frame list")
    return out


def node_cmd() -> list[str]:
    """the JS runtime that runs toon/scripts/*.mjs: node, else deno (this PC has only deno)"""
    import shutil
    return ["node"] if shutil.which("node") else ["deno", "run", "-A"]


JUDGE_TL = 0.65            # probe.ts judges a frame for idle / presenting / pose only when it is more than 0.65 s into its shot (motion 9 before that)
JUDGE_AIR = 0.08           # Dec 10 idle_unjudged: the LATER gate frame of a short WORLD shot sits this far past it, so the work rules judge it
FPS = 30


TRANSIT = 22      # frames (>= guard_frames.MIN_SHOT 20: the flight is a visible piece of its own): the camera flies to the next line's pad during the LAST 22 frames of a line (worldpic.ts T_TRANSIT / camAt); that stretch shows the next pad, not the shot's own hero


def shot_tail(shot: dict) -> int:
    """Dec 10 (mms shot 4: presenting + body_covered at frame 204 = the clock line's hero, 11 frames before its line): frames at the END of a WORLD shot that lie in the camera flight to the next line's pad.
    Only the last shot of a line that is followed by another line has one; the gate frames of that shot stay in front of it."""
    w = shot.get("world") if isinstance(shot, dict) else None
    if not w:
        return 0
    try:
        lines = w["full"]["lines"]
        nxt = lines[int(w["line"]) + 1]["a"]
    except (KeyError, IndexError, TypeError, ValueError):
        return 0
    return TRANSIT + 1 if int(shot["a"]) + int(shot["n"]) >= int(nxt) else 0


def gate_fracs(n: int, tail: int = 0) -> tuple:
    """the two gate frames of a shot of n frames as fractions of it: 25% and 60%, the LATER one moved past the 0.65 s the probe needs to judge the hero's work (a 30-frame WORLD cut sampled at 18 frames = 0.6 s was never judged:
    a hero standing still passed). Shots too short for any judged frame keep 25% / 60% and fail idle_unjudged. `tail` = frames at the end of the shot that are the camera flight to the next pad (shot_tail): the later frame stays in front of them
    (it may then sit before the judged time: world_format.world_parts gives the last cut of a line room for both). ci/run_gate.py, the local loops, the WORLD planner and the shot search all take their frames from here."""
    n = max(1, int(n))
    f2 = max(int(n * 0.6), int(math.ceil((JUDGE_TL + JUDGE_AIR) * FPS)))
    if f2 > n - 1:
        f2 = int(n * 0.6)
    if tail and f2 > n - tail:
        f2 = max(1, n - tail)
    f1 = min(int(n * 0.25), max(0, f2 - 1))
    return f1 / n + 1e-9, f2 / n + 1e-9


def auto_frames(shots: list[dict]) -> list[int]:
    """Dec 10 (ported from build-room): the two gate frames of every shot, shared by every runner (ci/run_gate.py, local loops, shot_search). WORLD shots: gate_fracs (the later frame is a judged frame, in front of the camera flight to the next pad)."""
    out = []
    for s in shots:
        a, n = int(s["a"]), int(s["n"])
        k1, k2 = gate_fracs(n, shot_tail(s)) if s.get("world") else (0.25, 0.6)
        out += [a + int(n * k1), a + int(n * k2)]
    return out


def unjudged_world_shots(shots: list[dict]) -> list[int]:
    """Dec 11 (cloud 48721335520: idle_unjudged on switch 2 / mms 1 although world_parts had been fixed): indexes of WORLD hero shots whose LATER gate frame is not past the 0.65 s the probe needs to judge his work, although the cut is long
    enough to have one. A props file cut by an older planner (ci/gate_props written before the world_parts TAIL change) has them; the job re-cuts such a file (world_format.recut) instead of gating stale cuts."""
    out = []
    for i, s in enumerate(shots):
        w = s.get("world") if isinstance(s, dict) else None
        if not w or w.get("kind") == "insert":
            continue
        n = int(s["n"])
        if n < math.ceil((JUDGE_TL + JUDGE_AIR) * FPS):
            continue
        k2 = gate_fracs(n, shot_tail(s))[1]
        if int(n * k2) / FPS <= JUDGE_TL:
            out.append(i)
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


def check(probes: list[dict], end_line: int | None = None) -> dict:
    """{"ok", "fails": [{rule, shot, frame, detail}], "summary": {...}}"""
    fails, by_shot = [], {}
    if end_line is None:      # Dec 13 w53: a caller that judges a SUBSET of the reel (the planner, one part at a time) passes the reel's real last line; the max of the subset is not the ending
        end_line = max([p.get("line") for p in probes if p.get("world") and p.get("line") is not None] or [None], key=lambda v: -1 if v is None else v)
    for p in probes:
        by_shot.setdefault(p.get("shot"), []).append(p)
        h = p.get("hero")
        lbw = p.get("label") or {}
        rl = p.get("rl") or []      # round 10 label_overlap / label_cropped: the in-world size labels that are drawn (probe.ts "reflabel" boards)
        for r_ in rl:
            if not r_.get("ins"):
                fails.append({"rule": "label_cropped", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"an in-world size label {r_.get('r')} is cut by the frame edge"})
        cr = lbw.get("rect")
        if p.get("world") and rl:
            if cr and p.get("kind") != "wide":
                fails.append({"rule": "label_overlap", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"{len(rl)} in-world size label(s) on screen beside the caption in a {p.get('kind')} shot: two size labels at once"})
            elif len(rl) > 1:
                fails.append({"rule": "label_overlap", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"{len(rl)} in-world size labels on screen at once (one per shot)"})
            elif cr and any(min(r_["r"][2], cr[2]) - max(r_["r"][0], cr[0]) > 0 and min(r_["r"][3], cr[3]) - max(r_["r"][1], cr[1]) > 0 for r_ in rl):
                fails.append({"rule": "label_overlap", "shot": p.get("shot"), "frame": p.get("f"), "detail": "an in-world size label sits behind the caption"})
        if p.get("world") and lbw.get("rect"):
            if lbw.get("capH", 0) < CAP_MIN_H:
                fails.append({"rule": "caption_small", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"cap height {lbw.get('capH')}% of the frame < {CAP_MIN_H}%"})
            if lbw.get("layer") != "overlay":      # a caption drawn inside the 3D scene can be covered by ANY mesh (flying bricks, the hero, a wall): only the 2D overlay is on top of everything
                fails.append({"rule": "caption_occluded", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"caption is not an overlay layer; {lbw.get('behind')} 3D objects overlap its rect"})
        if p.get("world") and p.get("kind") == "wide":
            pb = p.get("payoff")
            if not pb or max(abs(pb[0]), abs(pb[1]), abs(pb[2]), abs(pb[3])) >= EDGE:
                fails.append({"rule": "payoff_cropped", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"the named thing's box {pb} touches / leaves the frame edge in a wide payoff shot"})
            elif payoff_fill(pb, p.get("sg")) < 1.0:      # round 5 payoff_small: tiny is fine only if the named thing is big
                fails.append({"rule": "payoff_small", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"the named thing fills {payoff_fill(pb, p.get('sg'), raw=True) * 100:.0f}% of the frame (< {PAYOFF_FILL * 100:.0f}% area; a sign counts too; a long thin thing needs {PAYOFF_LONG * 100:.0f}% along its length)"})
        dt = p.get("det")
        if p.get("world") and p.get("insert") and dt is not None:      # round 5 detail_occluded: ray-sampled in the probe (first hit is the named object vs anything in front of it)
            if dt.get("free", 0) < 4:
                fails.append({"rule": "detail_occluded", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"the named object covers only {dt.get('free', 0)} of {dt.get('total')} samples of the insert frame: it is not shown"})
            elif dt.get("vis", 0) < DETAIL_MIN_VIS:
                fails.append({"rule": "detail_occluded", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"named object {dt['vis'] * 100:.0f}% visible (< {DETAIL_MIN_VIS * 100:.0f}%), covered by {dt.get('blockers')}"})
        if p.get("world") and p.get("insert") and p.get("fa") is not None:      # round 6 forearm_short: both forearms on screen, each >= 20% of the frame height long and touching the bottom edge
            fa = p["fa"]
            if len(fa) < 2:
                fails.append({"rule": "forearm_short", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"{len(fa)} forearm(s) visible in an insert (need 2)"})
            for a in fa:
                if a.get("len", 0) < FOREARM_MIN or (FOREARM_EDGE and not a.get("touch")):
                    fails.append({"rule": "forearm_short", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"forearm shows {a.get('len', 0) * 100:.0f}% of the frame height (< {FOREARM_MIN * 100:.0f}%) / bottom edge touched: {a.get('touch')}: a stub, not an arm"})
        if p.get("world") and p.get("insert") and p.get("ha") is not None:      # round 7 hands_empty: each forearm's hand touches the held object (a gap under 3 cm at the rig's hand scale)
            ha = p["ha"]
            if len(ha) < 2:
                fails.append({"rule": "hands_empty", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"{len(ha)} hand(s) in an insert (need 2)"})
            for a in ha:
                cm = None if a.get("gap") is None else a["gap"] * HAND_CM / HAND_D
                if cm is None or cm >= HAND_GAP_CM:
                    fails.append({"rule": "hands_empty", "shot": p.get("shot"), "frame": p.get("f"), "detail": ("no held object in the frame" if cm is None else f"a hand is {cm:.1f} cm from the held object (>= {HAND_GAP_CM:.0f} cm): it holds nothing")})
        if p.get("world") and p.get("insert") and p.get("hb") and p.get("hp"):      # Dec 11 insert_arms (mms conveyor insert: the hands hung 0.3 frame heights below the item and the pad-coloured sleeves read as light beams): each hand sits on the item's lower sides on SCREEN (the 3D box of hands_empty counted hidden helpers)
            bx = p["hb"]["box"]
            for hx, hy in p["hp"]:
                if hx < bx[0] - INS_HAND_DX or hx > bx[2] + INS_HAND_DX or hy < bx[1] - INS_HAND_DY or hy > bx[3] + INS_HAND_UP:
                    fails.append({"rule": "insert_arms", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"a hand at {hx:.2f},{hy:.2f} is not on the held item (screen box {bx[0]:.2f},{bx[1]:.2f} to {bx[2]:.2f},{bx[3]:.2f}, margin x {INS_HAND_DX} / below {INS_HAND_DY} / above {INS_HAND_UP}): the arms hold nothing, they hang beside the picture"})
                    break
        qq = p.get("q")
        if p.get("world") and p.get("kind") == "wide" and qq and qq.get("ratio") and qq.get("m") and qq.get("r") and qq.get("rin") and qq["r"] * STILL_H < REF_MIN_PX and not qq.get("rlab"):      # ... or carries a small text label that is fully in the frame
            fails.append({"rule": "reference_visible", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"the earlier number's object is {qq['r'] * STILL_H:.0f} px tall (< {REF_MIN_PX} px of {STILL_H}) and has no text label in the frame"})
        if p.get("world") and p.get("kind") == "wide" and qq and qq.get("ratio"):      # round 6 scale_order: the earlier number's object beside this one: bigger must LOOK bigger, in proportion direction
            m_, r_, rt = qq.get("m"), qq.get("r"), qq["ratio"]
            if not m_ or not r_ or not qq.get("rin"):
                fails.append({"rule": "scale_order", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"the earlier quantity (x{rt:.3g} of this one) is not in the frame: no scale reference"})
            else:
                on = m_ / r_
                if (rt >= SCALE_STEP and on < SCALE_STEP) or (rt <= 1 / SCALE_STEP and on > 1 / SCALE_STEP) or (1 / SCALE_STEP < rt < SCALE_STEP and not (1 / SCALE_STEP <= on <= SCALE_STEP)):
                    fails.append({"rule": "scale_order", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"real ratio x{rt:.3g} but on screen x{on:.2f} (this {m_:.2f} vs the earlier {r_:.2f} of the frame height): the bigger number does not look bigger"})
        if not h:
            if p.get("world") and not p.get("insert"):
                fails.append({"rule": "hero_missing", "shot": p.get("shot"), "frame": p.get("f"), "detail": "no hero on screen (world)"})
            continue
        f, sh = p.get("f"), p.get("shot")
        if p.get("insert"):          # an explicit-camera cutaway on an object: only the text rule applies
            t = p.get("text") or {}
            if t.get("off"):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": t})
            continue
        if p.get("world"):          # WORLD: the label must not sit on the HQ sign / a badge and must be fully on screen; the hero must not fill the frame
            lb = p.get("label") or {}
            if lb.get("over"):
                fails.append({"rule": "label_over_sign", "shot": sh, "frame": f, "detail": lb["over"]})
            if p.get("clipped"):
                fails.append({"rule": "text_clipped", "shot": sh, "frame": f, "detail": p["clipped"]})
            rc = lb.get("rect")
            hb = (p.get("hero") or {}).get("box")
            if rc and hb:      # the caption band is a safe zone: the hero must not stand in it
                ox, oy = min(rc[2], hb[2]) - max(rc[0], hb[0]), min(rc[3], hb[3]) - max(rc[1], hb[1])
                if ox > 0 and oy > 0 and ox * oy > 0.10 * (rc[2] - rc[0]) * (rc[3] - rc[1]):
                    fails.append({"rule": "caption_over_hero", "shot": sh, "frame": f, "detail": {"label": rc, "hero": hb}})
            if hb:      # a sign (a number, the HQ name) must not sit behind his head
                w_, h_ = hb[2] - hb[0], hb[3] - hb[1]
                hd = [hb[0] + 0.2 * w_, hb[3] - 0.38 * h_, hb[2] - 0.2 * w_, hb[3]]
                for sg in p.get("sg") or []:
                    ox, oy = min(sg[2], hd[2]) - max(sg[0], hd[0]), min(sg[3], hd[3]) - max(sg[1], hd[1])
                    if ox > 0 and oy > 0 and ox * oy > 0.15 * (sg[2] - sg[0]) * (sg[3] - sg[1]):
                        fails.append({"rule": "sign_covered", "shot": sh, "frame": f, "detail": {"sign": sg, "head": [round(v, 3) for v in hd]}})
                        break
            if rc and (rc[0] < -1 or rc[2] > 1 or rc[1] < -1 or rc[3] > 1):
                fails.append({"rule": "text_off_screen", "shot": sh, "frame": f, "detail": {"label": rc}})
            fc = p.get("face")
            if fc and fc[3] and (abs(fc[0]) > 0.9 or abs(fc[1]) > 0.95):      # his FACE must be inside the frame (a hero half off the edge cannot read)
                fails.append({"rule": "hero_off_frame", "shot": sh, "frame": f, "detail": f"face at {fc[0]:.2f},{fc[1]:.2f}"})
            if fc and fc[3] and (abs(fc[0]) + fc[2] * FRAME_ASPECT > FACE_EDGE or abs(fc[1]) + fc[2] > FACE_EDGE):      # round 5 face_cut: a face PARTLY outside the frame (head cut at the edge)
                fails.append({"rule": "face_cut", "shot": sh, "frame": f, "detail": f"face circle at {fc[0]:.2f},{fc[1]:.2f} radius {fc[2] * FRAME_ASPECT:.2f} x / {fc[2]:.2f} y reaches the frame edge"})
            if p.get("pose") in PRESENT_POSES and p.get("kind") != "insert" and p.get("tl", 0) > 0.65:
                fails.append({"rule": "pose_idle", "shot": sh, "frame": f, "detail": f"pose {p.get('pose')} (an arm held out to present) held {p.get('tl')} s: not an act (act {p.get('act')})"})
            if p.get("armHeld") and p.get("kind") != "insert" and p.get("pose") != "jump":
                fails.append({"rule": "arms_out", "shot": sh, "frame": f, "detail": f"an arm held out to the side for the whole last 0.6 s (pose {p.get('pose')})"})
            if p.get("pose") in IDLE_POSES and p.get("kind") != "insert":
                fails.append({"rule": "pose_idle", "shot": sh, "frame": f, "detail": f"pose {p.get('pose')} is not an action (act {p.get('act')})"})
            if p.get("armsOut") and p.get("pose") != "jump":
                fails.append({"rule": "arms_out", "shot": sh, "frame": f, "detail": f"both arms spread (pose {p.get('pose')})"})
            if p.get("limb", 9) < LIMB_MIN and p.get("motion", 9) < TRAVEL_MIN * 2.9:
                fails.append({"rule": "hero_idle", "shot": sh, "frame": f, "detail": f"limb {p.get('limb')} / travel {p.get('motion')}: no action"})
            hd_ = p.get("head")      # round 11 head_edge: the whole head circle + a 5% margin inside the frame
            if hd_ and hd_[4] and (abs(hd_[0]) + hd_[2] > HEAD_MARGIN or abs(hd_[1]) + hd_[3] > HEAD_MARGIN):
                fails.append({"rule": "head_edge", "shot": sh, "frame": f, "detail": f"head circle at {hd_[0]:.2f},{hd_[1]:.2f} radius {hd_[2]:.2f} x / {hd_[3]:.2f} y reaches past +-{HEAD_MARGIN} (5% safe margin)"})
            if float(p.get("bodyHidden") or 0) > BODY_COVER_MAX:      # round 11 body_covered: scenery (a mountain face, a bar, a giant brick) between the lens and his body
                fails.append({"rule": "body_covered", "shot": sh, "frame": f, "detail": f"{float(p['bodyHidden']) * 100:.0f}% of his body is hidden behind {p.get('bodyBy')} (> {BODY_COVER_MAX * 100:.0f}%)"})
            if p.get("kind") == "wide" and (h.get("hPct", 0) < WIDE_HERO_FLOOR or (h.get("hPct", 0) < WIDE_READ_HERO and (p.get("payoff") is None or payoff_fill(p.get("payoff"), None, raw=True, area_only=True) < WIDE_READ_PAYOFF))):
                fails.append({"rule": "wide_unreadable", "shot": sh, "frame": f, "detail": f"hero {h.get('hPct')}% of the frame height (< {WIDE_HERO_FLOOR}%; the named thing fills {0 if not p.get('payoff') else payoff_fill(p['payoff'], None, raw=True, area_only=True) * 100:.0f}% of the frame): a wide that shows him as a speck"})
            if p.get("line") == end_line and p.get("kind") != "insert" and p.get("tl", 0) > 0.65 and p.get("facing") is not None and p["facing"] > 0.6 and p.get("limb", 9) < LIMB_MIN and p.get("pose") not in END_POSES:
                fails.append({"rule": "ending_presenting", "shot": sh, "frame": f, "detail": f"ending: faces the lens (facing {p['facing']}) with his hands still on the object (limb {p.get('limb')}, pose {p.get('pose')}): present, not work (place the last piece, plant, measure)"})
            fd = p.get("fdir")      # Dec 11 back_view: the head's own frame (probe.ts fdir) against the lens
            if fd and hd_ and hd_[4] and float(h.get("hPct") or 0) >= BACK_MIN_HERO:
                if float(fd.get("ang") or 0) > BACK_ANG_MAX or float(fd.get("a3") or 0) > BACK_A3_MAX:
                    fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"his head points {float(fd.get('ang') or 0):.0f} deg (3D {float(fd.get('a3') or 0):.0f}) off the lens (> {BACK_ANG_MAX:.0f}): filmed from behind / bowed away, no face in the picture (pose {p.get('pose')}, act {p.get('act')})"})
                elif fd.get("pitch") is not None and (float(fd["pitch"]) < BOW_PITCH_MIN or float(fd["pitch"]) - float(fd.get("el") or 0) < BOW_APP_MIN):
                    fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"head bowed: pitch {float(fd['pitch']):.0f} deg with the lens {float(fd.get('el') or 0):.0f} deg above him (< {BOW_PITCH_MIN:.1f} / apparent < {BOW_APP_MIN:.0f}): hair, not a face (pose {p.get('pose')}, act {p.get('act')})"})
                elif float(fd.get("top", 180)) < CROWN_TOP:
                    fails.append({"rule": "back_view", "shot": sh, "frame": f, "detail": f"head down: the top of his head is {float(fd['top']):.0f} deg from the lens (< {CROWN_TOP:.0f}): we see his crown, not his face (pose {p.get('pose')}, act {p.get('act')})"})
            if float(p.get("headHidden") or 0) >= HEAD_HIDDEN:      # round 10 face_covered (BUILD's rays): something stands in front of his face
                fails.append({"rule": "face_covered", "shot": sh, "frame": f, "detail": f"{float(p['headHidden']) * 100:.0f}% of his head is hidden behind {p.get('headBy')}"})
            if p.get("unsup"):      # round 10 unsupported (HANDS-ON's check): a rope / tape hanging in mid-air, a hero off the ground
                fails.append({"rule": "unsupported", "shot": sh, "frame": f, "detail": "floating in mid-air, neither held nor resting: " + "; ".join(p["unsup"][:3])})
            if float(p.get("pres") or 0) > PRESENT_MAX:      # round 10 presenting: facing the lens with empty hands for > 40% of the shot (a talking gesture / a walk in place is not an act)
                fails.append({"rule": "presenting", "shot": sh, "frame": f, "detail": f"faces the lens with his hands on nothing for {float(p['pres']) * 100:.0f}% of the last 1.4 s (> {PRESENT_MAX * 100:.0f}%): he presents instead of working (act {p.get('act')}, pose {p.get('pose')})"})
            if p.get("gapNow") is not None and p.get("kind") == "act" and p.get("pose") != "walk" and p.get("facing") is not None and float(p["facing"]) > 0.6 and float(p["gapNow"]) > 0.25:      # Dec 11 w18: the same rule at the START of a shot (tl <= 0.65, no 1.4 s window): his hands are on nothing at this very frame
                fails.append({"rule": "presenting", "shot": sh, "frame": f, "detail": f"faces the lens with his hands {float(p['gapNow']):.2f} hero units from the tool (> 0.25) at the start of the shot: he stands beside the work, he does not do it (act {p.get('act')}, pose {p.get('pose')})"})
            if h.get("fullH", 0) > WORLD_MAX_HERO and p.get("kind") != "wide":
                fails.append({"rule": "hero_big", "shot": sh, "frame": f, "detail": f"{h.get('fullH')}% of the frame"})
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
    wl = {}      # WORLD: two consecutive shots of the SAME line with the same camera framing (hero box + size) are a repeated shot
    for sh in sorted(k for k in by_shot if k is not None):
        ps = [p for p in by_shot[sh] if p.get("world") and p.get("hero") and p.get("line") is not None]
        if ps:
            wl[sh] = (ps[0]["line"], ps[0]["hero"]["box"], ps[0]["hero"]["hPct"])
    prev = None
    for sh in sorted(wl):
        if prev is not None and wl[sh][0] == wl[prev][0]:
            (_, b1, h1), (_, b2, h2) = wl[prev], wl[sh]
            c1, c2 = ((b1[0] + b1[2]) / 2, (b1[1] + b1[3]) / 2), ((b2[0] + b2[2]) / 2, (b2[1] + b2[3]) / 2)
            if abs(c1[0] - c2[0]) < 0.12 and abs(c1[1] - c2[1]) < 0.12 and abs(h1 - h2) < 5:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"same framing as shot {prev} (line {wl[sh][0]})"})
        prev = sh
    # BUILD's similar_shot (ported): within one line, a shot looks like one of the previous 2 unless the camera angle differs >= 25 deg, OR the size class differs, OR one is an insert
    look = {}
    for sh in sorted(k for k in by_shot if k is not None):
        ps = [p for p in by_shot[sh] if p.get("world") and p.get("line") is not None]
        if not ps:
            continue
        kind = ps[0].get("kind")
        cls = 0 if kind == "insert" else (2 if kind == "wide" else 1)
        look[sh] = (ps[0]["line"], kind == "insert", cls, statistics.median([p.get("yaw", 0.0) for p in ps]))
    ks = sorted(look)
    for n, sh in enumerate(ks):
        for pj in ks[max(0, n - 2):n]:
            (l1, i1, c1, y1), (l2, i2, c2, y2) = look[pj], look[sh]
            dy = abs((y1 - y2 + 3.14159265) % 6.2831853 - 3.14159265)
            if l1 == l2 and not i1 and not i2 and c1 == c2 and dy < YAW_APART:
                fails.append({"rule": "similar_shot", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"looks like shot {pj}: same size class, camera angle {dy * 57.3:.0f} deg apart (< 25) and neither is an insert"})
                break
    # round 5 back_only: a hero seen only from behind in a shot (every probed frame of it) fails, except in the ending (the last line: he walks off / looks at the result)
    last_line = end_line
    for sh in sorted(k for k in by_shot if k is not None):
        fs = [p["facing"] for p in by_shot[sh] if p.get("world") and p.get("hero") and not p.get("insert") and p.get("facing") is not None]
        if fs and all(v <= BACK_DOT for v in fs) and by_shot[sh][0].get("line") != last_line:
            fails.append({"rule": "back_only", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"hero seen only from behind (facing {statistics.median(fs):.2f})"})
    # Dec 10 idle_unjudged (ported from build-room e1821db): a WORLD hero shot none of whose probed frames is more than 0.65 s into the shot is never judged for idle / presenting / pose (probe motion 9): a man standing still passes
    for sh in sorted(k for k in by_shot if k is not None):
        hp = [p for p in by_shot[sh] if p.get("world") and p.get("hero") and not p.get("insert") and p.get("tl") is not None]
        sn = [p["sn"] for p in hp if p.get("sn") is not None]
        if hp and sn and min(sn) >= math.ceil((JUDGE_TL + JUDGE_AIR) * FPS) and all(float(p["tl"]) <= JUDGE_TL for p in hp):      # (a cut under 0.73 s cannot be judged whatever the frames: no fix exists, the planner gives short lines ONE cut)
            fails.append({"rule": "idle_unjudged", "shot": sh, "frame": hp[-1].get("f"), "detail": f"every probed frame is within the first {JUDGE_TL} s of the shot (latest {max(float(p['tl']) for p in hp):.2f} s): his work is never judged; the cut must be longer than {JUDGE_TL + JUDGE_AIR:.2f} s"})
    small = []
    for sh, ps in by_shot.items():
        hs = [p["hero"]["hPct"] for p in ps if p.get("hero") and not p.get("insert")]
        floor = (WIDE_MIN_HERO if any(p.get("kind") == "wide" for p in ps) else WORLD_MIN_HERO) if any(p.get("world") for p in ps) else MIN_HERO
        if hs and statistics.median(hs) < floor:
            small.append(sh)
    if small:        # Dec 4 round 5: EVERY non-cutaway shot's hero median must be >= 30% (the one-in-four allowance let a tiny hero through)
        for sh in small:
            fl = (WIDE_MIN_HERO if any(p.get("kind") == "wide" for p in by_shot[sh]) else WORLD_MIN_HERO) if any(p.get("world") for p in by_shot[sh]) else MIN_HERO
            fails.append({"rule": "hero_small", "shot": sh, "frame": by_shot[sh][0].get("f"), "detail": f"median {statistics.median([p['hero']['hPct'] for p in by_shot[sh] if p.get('hero')]):.1f}% < {fl}%"})
    hs_all = [p["hero"]["hPct"] for p in probes if p.get("hero") and not p.get("insert")]
    summary = {"frames": len(probes), "shots": len(by_shot), "hero_pct_min": min(hs_all) if hs_all else None, "hero_pct_median": statistics.median(hs_all) if hs_all else None,
               "small_shots": small, "occlusions": sum(1 for x in fails if x["rule"] == "occlusion"), "sit_no_seat": sum(1 for x in fails if x["rule"] == "sit_no_seat"),
               "idle_frames": sum(1 for x in fails if x["rule"] == "idle"), "label_over_sign": sum(1 for x in fails if x["rule"] == "label_over_sign"), "caption_over_hero": sum(1 for x in fails if x["rule"] == "caption_over_hero"), "sign_covered": sum(1 for x in fails if x["rule"] == "sign_covered"), "hero_big": sum(1 for x in fails if x["rule"] == "hero_big"), "text_off": sum(1 for x in fails if x["rule"] == "text_off_screen"),
               "caption_small": sum(1 for x in fails if x["rule"] == "caption_small"), "caption_occluded": sum(1 for x in fails if x["rule"] == "caption_occluded"), "payoff_cropped": sum(1 for x in fails if x["rule"] == "payoff_cropped"), "similar_shot": sum(1 for x in fails if x["rule"] == "similar_shot"), "detail_occluded": sum(1 for x in fails if x["rule"] == "detail_occluded"), "payoff_small": sum(1 for x in fails if x["rule"] == "payoff_small"), "face_cut": sum(1 for x in fails if x["rule"] == "face_cut"), "back_only": sum(1 for x in fails if x["rule"] == "back_only"), "pose_idle": sum(1 for x in fails if x["rule"] in ("pose_idle", "arms_out", "hero_idle")), "presenting": sum(1 for x in fails if x["rule"] == "presenting"), "face_covered": sum(1 for x in fails if x["rule"] == "face_covered"), "back_view": sum(1 for x in fails if x["rule"] == "back_view"), "insert_arms": sum(1 for x in fails if x["rule"] == "insert_arms"), "unsupported": sum(1 for x in fails if x["rule"] == "unsupported"), "label_overlap": sum(1 for x in fails if x["rule"] == "label_overlap"), "label_cropped": sum(1 for x in fails if x["rule"] == "label_cropped"), "forearm_short": sum(1 for x in fails if x["rule"] == "forearm_short"), "scale_order": sum(1 for x in fails if x["rule"] == "scale_order"), "hands_empty": sum(1 for x in fails if x["rule"] == "hands_empty"), "reference_visible": sum(1 for x in fails if x["rule"] == "reference_visible"), "head_edge": sum(1 for x in fails if x["rule"] == "head_edge"), "body_covered": sum(1 for x in fails if x["rule"] == "body_covered"), "wide_unreadable": sum(1 for x in fails if x["rule"] == "wide_unreadable"), "ending_presenting": sum(1 for x in fails if x["rule"] == "ending_presenting"),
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


def check_face(probes: list[dict], prefix: str, skin: str | None = None) -> list[dict]:
    """WORLD lighting gate: sample the still around the hero's head (the probe's face circle); the median luma must reach FACE_MIN_LUMA so a face always reads."""
    try:
        from PIL import Image
    except Exception:
        return []
    fails = []
    for p in probes:
        fc, h, f = p.get("face"), p.get("hero"), p.get("f")
        if not p.get("world") or not fc or not h or not fc[3] or not h.get("inFrame") or abs(fc[0]) > 0.9 or abs(fc[1]) > 0.95:
            continue
        img = Path(f"{prefix}{f}.jpg")
        if not img.exists():
            continue
        im = Image.open(img).convert("L")
        W, H = im.size
        cx, cy, r = (fc[0] + 1) / 2 * W, (1 - fc[1]) / 2 * H, max(3.0, fc[2] * H / 2 * 0.45)      # cheeks only: hair, eyes and the outline would pull the median down
        px = sorted(im.crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r))).getdata())
        if len(px) < 12:
            continue
        med = px[len(px) // 2]
        floor = FACE_MIN_LUMA
        if skin and len(skin) == 7:
            r, g, b = (int(skin[i:i + 2], 16) for i in (1, 3, 5))
            floor = min(FACE_MIN_LUMA, max(28, FACE_REL * (0.3 * r + 0.59 * g + 0.11 * b)))
        if med < floor:
            fails.append({"rule": "face_dark", "shot": p.get("shot"), "frame": f, "detail": f"face luma {med} < {floor:.0f}"})
    return fails


def check_dark(probes: list[dict], prefix: str) -> list[dict]:
    """WORLD: a still whose mean luma is under FRAME_DARK is an empty / inside-a-mesh frame"""
    try:
        from PIL import Image, ImageStat
    except Exception:
        return []
    out = []
    for p in probes:
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if p.get("world") and img.exists() and ImageStat.Stat(Image.open(img).convert("L")).mean[0] < FRAME_DARK:
            out.append({"rule": "frame_dark", "shot": p.get("shot"), "frame": p.get("f"), "detail": "camera inside a mesh or an empty frame"})
    return out


def check_caption(probes: list[dict], prefix: str) -> list[dict]:
    """WORLD: the caption must be really visible ON TOP in the still: its pill rect holds the caption's gold ink (nothing in 3D can have covered it)."""
    try:
        from PIL import Image
    except Exception:
        return []
    out = []
    for p in probes:
        rc = (p.get("label") or {}).get("rect")
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if not p.get("world") or not rc or not img.exists():
            continue
        im = Image.open(img).convert("RGB")
        W, H = im.size
        box = im.crop((int((rc[0] + 1) / 2 * W), int((1 - rc[3]) / 2 * H), int((rc[2] + 1) / 2 * W), int((1 - rc[1]) / 2 * H)))
        px = list(box.getdata())
        gold = sum(1 for r, g, b in px if r > 200 and 150 < g < 245 and b < 120)
        if px and gold / len(px) < CAP_INK_MIN:
            out.append({"rule": "caption_occluded", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"only {gold / len(px):.3f} of the caption pill is caption ink in the still"})
    return out


def check_env(probes: list[dict], prefix: str) -> list[dict]:
    """WORLD: a real lit environment: the still's mean luma (not a dark purple void) and the corners not darker than the centre (no vignette)."""
    try:
        from PIL import Image, ImageStat
    except Exception:
        return []
    out = []
    for p in probes:
        img = Path(f"{prefix}{p.get('f')}.jpg")
        if not p.get("world") or not img.exists():
            continue
        im = Image.open(img).convert("L")
        W, H = im.size
        mean = ImageStat.Stat(im).mean[0]
        cw, ch = W // 6, H // 8
        corners = [im.crop(b) for b in ((0, 0, cw, ch), (W - cw, 0, W, ch), (0, H - ch, cw, H), (W - cw, H - ch, W, H))]
        cm = sum(ImageStat.Stat(c).mean[0] for c in corners) / 4
        mid = ImageStat.Stat(im.crop((W // 3, H // 3, 2 * W // 3, 2 * H // 3))).mean[0]
        if mean < ENV_MIN_LUMA:
            out.append({"rule": "env_dark", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"mean luma {mean:.0f} < {ENV_MIN_LUMA}: not a lit world"})
        if mid > 1 and cm / mid < VIGNETTE_MIN and cm < ENV_MIN_LUMA:
            out.append({"rule": "vignette", "shot": p.get("shot"), "frame": p.get("f"), "detail": f"corners {cm:.0f} vs centre {mid:.0f}"})
    return out


def check_repeat(probes: list[dict], prefix: str) -> list[dict]:
    """Round 5 repeated_shot (pixel): each shot's middle probed frame, 32x57 grayscale, SSIM against the previous 2 shots (pipeline/repeat_check.py, self-contained: shared with the other styles)."""
    from .repeat_check import repeated_shots
    by: dict = {}
    for p in probes:
        if p.get("shot") is not None and p.get("world"):
            by.setdefault(p["shot"], []).append(p)
    items = []
    for sh in sorted(by):
        ps = sorted(by[sh], key=lambda q: q.get("f", 0))
        mid = ps[len(ps) // 2]
        items.append((sh, f"{prefix}{mid.get('f')}.jpg", (mid.get("label") or {}).get("rect"), mid.get("line")))
    out = repeated_shots(items)
    for x in out:
        x["frame"] = (by[x["shot"]][0] or {}).get("f")
    return out


LABEL_Y = [-0.62, 0.66, 0.3, -0.35]      # the label's height in the frame (fraction of the half height), tried in turn by the label_over_sign autofix


def _world_fix(shots: list[dict], verdict: dict) -> list[str]:
    """WORLD autofix: edit the ONE world (lines + theme) shared by every shot and re-sample its camera track."""
    from . import world_format as wf
    ws = [s for s in shots if s.get("world")]
    full = ws[0]["world"]["full"]
    lines, th = full["lines"], full["theme"]
    done, by = [], {}
    for x in verdict["fails"]:
        by.setdefault(x["rule"], set()).add(x["shot"])
    line_of = lambda sh: shots[sh]["world"]["line"] if 0 <= sh < len(shots) and shots[sh].get("world") else None
    for rule in ("label_over_sign", "text_off_screen", "caption_over_hero"):
        for sh in sorted(by.get(rule, set())):
            li = line_of(sh)
            if li is None:
                continue
            cur = lines[li].get("ly", LABEL_Y[0])
            if rule == "caption_over_hero":      # put the caption on the side of the frame the hero is NOT on
                cs = [(x["detail"]["hero"][1] + x["detail"]["hero"][3]) / 2 for x in verdict["fails"] if x["rule"] == rule and x["shot"] == sh]
                nxt = -0.62 if sum(cs) / len(cs) > 0.05 else 0.66
                if nxt != cur:
                    lines[li]["ly"] = nxt; done.append(f"line {li}: label height {cur} -> {nxt} (caption_over_hero)"); continue
            nxt = LABEL_Y[(LABEL_Y.index(cur) + 1) % len(LABEL_Y)] if cur in LABEL_Y else LABEL_Y[1]
            lines[li]["ly"] = nxt
            done.append(f"line {li}: label height {cur} -> {nxt} ({rule})")
    for sh in sorted((by.get("hero_off_frame", set()) | by.get("sign_covered", set()) | by.get("face_cut", set())) - by.get("hero_big", set())):      # the hero slid off the frame: a different camera move (the move decides where the look point swings)
        li = line_of(sh)
        if li is not None:
            order = ["orbit", "push", "pullout", "fly"]
            nm = next(m for m in order if m != lines[li]["move"] and (li == 0 or m != lines[li - 1]["move"]) and (li + 1 >= len(lines) or m != lines[li + 1]["move"]))
            lines[li]["move"] = nm
            lines[li]["R"] = wf.r0(lines[li].get("ho", 5.0))
            done.append(f"line {li}: move -> {nm} (hero off the frame)")
    for sh in sorted(by.get("repeated_shot", set())):      # the camera did not move between two shots of one line: a move that sweeps more
        li = line_of(sh)
        if li is not None:
            nm = "orbit" if lines[li]["move"] != "orbit" else "pullout"
            lines[li]["move"] = nm
            lines[li]["R"] = wf.r0(lines[li].get("ho", 5.0))
            done.append(f"line {li}: move -> {nm} (repeated shot)")
    for sh in sorted(by.get("occlusion", set())):      # something stands between the camera and the hero: the other side of him (the camera stays on his front side)
        for q in full.get("parts") or []:
            if q["a"] <= shots[sh]["a"] < q["a"] + q["n"] and q["kind"] == "act":
                q["off"] = -q["off"]; q["side"] = -q.get("side", 1) or 1
                done.append(f"shot {sh}: camera to the other side of the hero (off {q['off']}) - occlusion")
    for sh in sorted(by.get("back_view", set())):      # Dec 11: his head points away from the lens / is bowed to the floor: first the other side of him (an act) or a swing (a wide); on the next round the line's act clock moves on (he is at another point of the move), alternating
        for q in full.get("parts") or []:
            if q["a"] <= shots[sh]["a"] < q["a"] + q["n"] and q["kind"] != "insert":
                q["bvn"] = int(q.get("bvn", 0)) + 1
                li = q.get("line")
                if q["bvn"] % 2 == 0 and li is not None and li < len(lines):
                    lines[li]["ph"] = round((float(lines[li].get("ph", 0.0)) + 0.6) % 3.8, 2)
                    done.append(f"line {li}: act clock {lines[li]['ph']} s (back view)")
                elif q["kind"] == "act":
                    q["off"] = -q["off"]; q["side"] = -q.get("side", 1) or 1
                    done.append(f"shot {sh}: camera to the other side of the hero (off {q['off']}) - back view")
                elif not (q["kind"] == "wide" and li is not None and li < len(lines) and lines[li].get("orbit")):
                    q["off"] = round(q["off"] + (0.5 if q["off"] >= 0 else -0.5), 2)
                    done.append(f"shot {sh}: camera swung (off {q['off']}) - back view")
    for sh in sorted(by.get("face_covered", set())):      # round 10: something stands in front of his face: an act shot goes to the other side of him, any other shot swings 30 degrees
        for q in full.get("parts") or []:
            if q["a"] <= shots[sh]["a"] < q["a"] + q["n"] and q["kind"] != "insert":
                if q["kind"] == "act":
                    q["off"] = -q["off"]; q["side"] = -q.get("side", 1) or 1
                    done.append(f"shot {sh}: camera to the other side of the hero (off {q['off']}) - face covered")
                elif not (q["kind"] == "wide" and q.get("line") is not None and q["line"] < len(lines) and lines[q["line"]].get("orbit")):
                    q["off"] = round(q["off"] + (0.5 if q["off"] >= 0 else -0.5), 2)
                    done.append(f"shot {sh}: camera swung (off {q['off']}) - face covered")
    for sh in sorted(by.get("payoff_small", set())):      # the named thing is too small in the wide shot: that line's wide shot 20% nearer
        li = line_of(sh)
        if li is not None:
            lines[li]["wk"] = round(max(0.5, float(lines[li].get("wk", 1.0)) * 0.8), 2)
            done.append(f"line {li}: wide shot nearer (wk {lines[li]['wk']}) - payoff small")
    for sh in sorted(by.get("payoff_cropped", set())):      # the named thing does not fit: the wide shot of that line goes 25% further back
        li = line_of(sh)
        if li is not None:
            lines[li]["wk"] = round(float(lines[li].get("wk", 1.0)) * 1.25, 2)
            done.append(f"line {li}: wide shot back (wk {lines[li]['wk']}) - payoff cropped")
    for sh in sorted(by.get("similar_shot", set()) | by.get("repeated_shot", set()) | by.get("detail_occluded", set())):      # swing that shot's camera a further 30 degrees (a pixel-level repeat or an occluded detail too)
        parts = full.get("parts") or []
        for q in parts:
            if q["a"] <= shots[sh]["a"] < q["a"] + q["n"] and (q["kind"] != "insert" or sh in by.get("detail_occluded", set())):
                if q["kind"] == "wide" and q.get("line") is not None and q["line"] < len(lines) and lines[q["line"]].get("orbit"):      # round 9: the orbit view's tower line must stay side-on to the camera: never swing its wide shot (the backdrop makes it differ)
                    continue
                q["off"] = round(q["off"] + (0.5 if q["off"] >= 0 else -0.5), 2)
                done.append(f"shot {sh}: camera swung (off {q['off']}) - similar shot")
    for sh in sorted(by.get("hero_big", set())):
        li = line_of(sh)
        if li is not None:
            lines[li]["R"] = round(lines[li]["R"] * 1.3, 2)
            done.append(f"line {li}: camera back (R {lines[li]['R']}) - hero too big")
    for sh in sorted(by.get("hero_small", set())):
        li = line_of(sh)
        if li is not None:
            lines[li]["R"] = round(max(lines[li]["R"] * 0.9, wf.r0(lines[li].get("ho", 5.0)) * 0.8), 2)   # never nearer than ~11 m to the hero
            done.append(f"line {li}: camera in (R {lines[li]['R']}) - hero too small")
    for sh in sorted(by.get("frame_dark", set())):
        li = line_of(sh)
        if li is not None:
            lines[li]["R"] = round(lines[li]["R"] * 1.15, 2)
            done.append(f"line {li}: camera back (R {lines[li]['R']}) - frame dark / inside a mesh")
    if by.get("face_dark"):
        th["lift"] = min(1.0, round(float(th.get("lift", 0)) + 0.25, 2))      # scales the hero's own face-fill light (worldpic.ts), never the whole scene (that blew out the white moon / cans)
        done.append(f"lighting lift {th['lift']} (face too dark)")
    if done:
        total = max(s["a"] + s["n"] for s in ws)
        full["track"] = wf.camera_track(lines, total)
        for s in ws:
            s["world"]["full"] = full
    return done


SIT_ACTS = ("sign_at_desk", "type_code")
SWAP_ACT = {"idle": "point_map"}


def autofix(shots: list[dict], verdict: dict) -> list[str]:
    """Edit the plan's shots in place for what the probe found; returns what it did. Camera first (dolly in / swing), then the act."""
    if shots and shots[0].get("world"):
        return _world_fix(shots, verdict)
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


def short_world_pieces(shots: list[dict]) -> list[dict]:
    """Dec 14: the plan-time twin of pipeline/guard_frames (b), so a gate-clean plan is post-clean: every WORLD cut AND every camera flight between two lines is a visible piece, and none may run under guard_frames.MIN_SHOT frames.
    A cut's own picture is its length minus the flight at its end (shot_tail); the flight is min(TRANSIT, 40% of its line). Returns [{shot, frames, what}]."""
    from .guard_frames import MIN_SHOT
    out = []
    for i, s in enumerate(shots):
        w = s.get("world") if isinstance(s, dict) else None
        if not w:
            continue
        tail = shot_tail(s)
        own = int(s["n"]) - tail
        if own < MIN_SHOT:
            out.append({"shot": i, "frames": own, "what": "cut"})
        if tail:
            ln = int(w["full"]["lines"][int(w["line"])]["n"])
            fl = min(TRANSIT, round(ln * 0.4))
            if fl < MIN_SHOT:
                out.append({"shot": i, "frames": fl, "what": "flight"})
    return out


def full_verdict(probes: list[dict], prefix: str, cur: list[dict]) -> dict:
    """the whole gate on one set of probes + stills: the probe rules, the colour / lighting / caption / environment pixel gates and the SSIM repeat. run_loop and the WORLD shot search (pipeline/shot_search.py) both call this one function."""
    verdict = check(probes)
    col = check_colour(probes, prefix, cur)
    # jersey_colour stays ADVISORY (verdict["warnings"]) until it shows no false positives: on Messi / Brunson the shoulder-joint samples of a tank top still land on bare skin (8 of 15 Brunson frames). QG_STRICT_COLOUR=1 makes it a hard fail.
    if os.environ.get("QG_STRICT_COLOUR") == "1":
        verdict["fails"] += col
    else:
        verdict["warnings"] = col
    skin = ((cur[0].get("world") or {}).get("full") or {}).get("look", {}).get("skin") if cur else None
    verdict["fails"] += [{"rule": "short_shot", "shot": x["shot"], "frame": None, "detail": f"{x['what']} of {x['frames']} frames (< guard_frames.MIN_SHOT): the post guard holds it"} for x in short_world_pieces(cur)]
    verdict["fails"] += check_face(probes, prefix, skin) + check_dark(probes, prefix) + check_caption(probes, prefix) + check_env(probes, prefix) + check_repeat(probes, prefix)     # WORLD lighting gate (no-op for the other styles: only frames flagged "world")
    verdict["summary"]["face_dark"] = sum(1 for x in verdict["fails"] if x["rule"] == "face_dark")
    from . import repeat_check as _rc
    verdict["ssim_best"] = {str(k): list(v) for k, v in sorted(_rc.LAST_SCORES.items())}      # Dec 11 (w7): every shot's best graded SSIM against the earlier shots (the plan-time px_scores of g_world_plan.json are calibrated against it)
    verdict["ok"] = not verdict["fails"]
    verdict["summary"]["jersey_colour_warnings"] = len(col)
    return verdict


def run_loop(props_path: str, prefix: str, frames: str, rounds: int = 4, scale: str = "0.4") -> dict:
    """render stills with the probe, check, autofix the props file, re-render; returns the last verdict (also written to <prefix>gates.json)"""
    tooldir = Path(__file__).resolve().parent.parent / "toon"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    verdict: dict = {}
    quick = quick_on()
    if quick:
        scale = f"{float(scale) * QUICK_SCALE_FACTOR:g}"
        fl = quick_frames([int(x) for x in str(frames).replace(",", " ").split()], json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"])
        frames = ",".join(str(x) for x in fl)
        print(f"[quality_gates] QUICK MODE: scale {scale}, {len(fl)} frame(s): a fix-loop check, NOT the confirmation (run without QG_QUICK)", flush=True)
    for r in range(rounds + 1):      # Dec 10 (style-s4): `rounds` autofix rounds PLUS a last render + check of the autofixed plan (the camera the last autofix changed was never re-rendered: the verdict judged the old picture). rounds=0 = one render, no autofix
        subprocess.run([*node_cmd(), "scripts/stills.mjs", "AhShort", prefix, frames, scale, props_path], cwd=tooldir, env=env, check=False)
        probes = load(f"{prefix}probe.json")
        cur = json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"]
        verdict = full_verdict(probes, prefix, cur)
        verdict["round"] = r
        verdict["quick"] = quick
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if verdict["ok"] or r >= rounds:
            break
        props = json.loads(Path(props_path).read_text(encoding="utf-8"))
        verdict["autofix"] = autofix(props["ah"]["shots"], verdict)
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
