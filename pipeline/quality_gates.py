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
    hs_all = [p["hero"]["hPct"] for p in probes if p.get("hero") and not p.get("insert")]
    summary = {"frames": len(probes), "shots": len(by_shot), "hero_pct_min": min(hs_all) if hs_all else None, "hero_pct_median": statistics.median(hs_all) if hs_all else None,
               "small_shots": small, "occlusions": sum(1 for x in fails if x["rule"] == "occlusion"), "sit_no_seat": sum(1 for x in fails if x["rule"] == "sit_no_seat"),
               "idle_frames": sum(1 for x in fails if x["rule"] == "idle"), "text_off": sum(1 for x in fails if x["rule"] == "text_off_screen"),
               "min_motion": min([p.get("motion", 9) for p in probes if p.get("hero") and p.get("motion", 9) < 9] or [None])}
    return {"ok": not fails, "fails": fails, "summary": summary}


MIN_PRODUCT = 0.08       # Dec 4 (Chipotle: burritos were tiny table props): on an eat_bite shot the food piece in his hand covers >= 8% of the frame
MIN_PINS = 0.15         # a product insert shows the piece at least this big
UNNAMED_AREA = 0.05      # an unnamed primitive (sphere / cylinder ...) over 5% of the frame is "nothing" (the red ball): name the model or remove it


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
        if s.get("build") and (kind == "eat_bite" or (kind in ("show_product", "play_game") and pins)):      # Dec 4: the size rule belongs to the product INSERT (act shots show his face, not a big piece)
            a, need = (p.get("product") or {}).get("area", 0), (MIN_PINS if pins else MIN_PRODUCT)
            if a < need:
                fails.append({"rule": "product_small", "shot": sh, "frame": f, "detail": f"product piece covers {a:.3f} of the frame (< {need})"})
        if kind == "place_model" and any(q.get("name") == "mini_town" for q in (s.get("build") or {}).get("pieces", [])) and not (p.get("town") or {}).get("n"):
            fails.append({"rule": "town_missing", "shot": sh, "frame": f, "detail": "a counted-places shot shows no brand mini buildings"})
    return fails


CARD_MASK = [-1.0, 0.40, 1.0, 1.0]      # the year / figure card at the top of a line stays identical across the line's shots: blanked in both pictures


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
    out = repeated_shots(items) + repeated_inserts(ins) + repeated_sets(outside)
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


def autofix(shots: list[dict], verdict: dict) -> list[str]:
    """Edit the plan's shots in place for what the probe found; returns what it did. Camera first (dolly in / swing), then the act."""
    done = []
    by = {}
    for x in verdict["fails"]:
        by.setdefault(x["rule"], set()).add(x["shot"])
    for i in sorted(by.get("hero_small", set()) | by.get("hero_off_frame", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            k = max(0.4, round((shots[i].get("alt") or {}).get("k", 1.0) * 0.75, 3))   # stepwise: each round dollies 25% closer
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: dolly in (k {k})")
    for i in sorted(by.get("hero_huge", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            k = min(2.2, round(a.get("k", 1.0) * 1.3, 3))
            shots[i]["alt"] = {**a, "k": k}
            done.append(f"shot {i}: hero fills the frame, dolly out (k {k})")
    for i in sorted(by.get("face_hidden", set())):
        if 0 <= i < len(shots) and not shots[i].get("cam"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "k": 1.0, "dy": 0.0})
            n = int(a.get("faceFix", 0))
            yaw = [0.0, -0.45, 0.45, -0.9, 0.9][n % 5]          # swing the camera round to the front of the face: straight on, then either side
            shots[i]["alt"] = {**a, "yaw": yaw, "faceFix": n + 1}
            done.append(f"shot {i}: face hidden, camera yaw {yaw}")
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
    for i in sorted(by.get("face_cut", set())):      # Dec 7: a bystander's face cut by the frame: decided per SHOT, the set's people are left out of the whole shot (never popping in and out)
        if 0 <= i < len(shots):
            shots[i]["noBystanders"] = True
            done.append(f"shot {i}: bystanders left out of the whole shot (a face was cut by the frame edge)")
    for i in sorted(by.get("repeated_shot", set())):      # Dec 7: the same picture twice: swing that shot's camera to the other side and change its size (a repeated INSERT is the planner's: another product / view)
        if 0 <= i < len(shots) and not shots[i].get("cam") and not shots[i].get("insert"):
            a = dict(shots[i].get("alt") or {"yaw": 0.0, "dy": 0.0, "k": 1.0})
            yaw = -0.6 if a.get("yaw", 0) >= 0 else 0.6
            k = round(min(1.6, max(0.55, a.get("k", 1.0) * (0.8 if a.get("k", 1.0) >= 1.0 else 1.3))), 3)
            shots[i]["alt"] = {**a, "yaw": yaw, "k": k}
            done.append(f"shot {i}: repeated picture, camera yaw {yaw} k {k}")
    for i in sorted(by.get("sit_no_seat", set())):
        if 0 <= i < len(shots) and (shots[i].get("act") or {}).get("kind") in SIT_ACTS:
            shots[i]["act"] = {**shots[i]["act"], "kind": "point_map"}
            done.append(f"shot {i}: sit act swapped for point_map (no seat)")
    for i in sorted(by.get("idle", set())):      # Dec 4: an idle shot is NOT papered over with another act (that repeated carry_box under a warehouse line): the act itself must have a real action; reported only
        done.append(f"shot {i}: IDLE (needs a real continuous action in its act, not a swap)")
    return done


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
        if probes:
            verdict["fails"] += check_colour(probes, prefix, cur) + check_build(probes, cur) + check_product_pixels(probes, prefix) + check_repeat(probes, prefix, cur)
        verdict["ok"] = not verdict["fails"]
        verdict["summary"]["jersey_colour_fails"] = sum(1 for x in verdict["fails"] if x["rule"] == "jersey_colour")
        verdict["round"] = r
        verdict["quick"] = quick
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if verdict["ok"]:
            break
        props = json.loads(Path(props_path).read_text(encoding="utf-8"))
        verdict["autofix"] = autofix(props["ah"]["shots"], verdict)
        Path(props_path).write_text(json.dumps(props), encoding="utf-8")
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
