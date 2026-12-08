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
OCCLUDER_AREA = 0.08
IDLE_MOTION = 0.18         # metres over 0.6 s


def load(path) -> list[dict]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d.get("probes", [])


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
OBJ_MIN_SHARE = 0.15       # HANDS insert (close-up): the step object covers >= 15% of the frame (planner aims at ~30%)
HAND_PEN_MAX = 0.01        # a hand sphere may sit at most 1 cm inside the object box
HERO_WIDE_MIN = 0.15      # a wide frame shows the hero at >= 15% of its area (his box)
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
        if o.get("occ"):
            add("obj_occluded", o["occ"])
        for a in ([] if p.get("rig") else p.get("arms") or []):     # an insert rig's sleeves run out through the frame edge (hands.close_ok proves it): only the real body needs a visible shoulder
            if a.get("hand") and not a.get("shoulder"):
                add("arm_floating", "a hand is in frame but its shoulder is not (disembodied arm)")
        if not close and float(o.get("face") or 0) > 0.25:
            add("face_covered", f"the step object covers {float(o.get('face')) * 100:.0f}% of his face box")
        if not close and o.get("share", 0) < 0.003:
            add("result_invisible", "the result shot does not show the step object")
        hb = (p.get("hero") or {}).get("box")
        if not close and str(shots[sh].get("view") or "").startswith("actwide") and not kind.startswith("hand_throw") and hb:      # Dec 8 (tea6 shot 6: a tiny hero in a whole cafe): a wide shows the hero at >= 15% of the frame
            ar = max(0.0, min(1.0, hb[2]) - max(-1.0, hb[0])) * max(0.0, min(1.0, hb[3]) - max(-1.0, hb[1])) / 4
            if ar < HERO_WIDE_MIN:
                add("wide_hero_small", f"the hero covers {ar * 100:.1f}% of the wide frame (< 15%)")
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


def check_repeat_hands(probes: list[dict], prefix: str, shots: list[dict]) -> list[dict]:
    """Dec 8 repeated_shot (pixel, s3 repeat_check.py, threshold 0.45): every shot's probed frame (32x57 grayscale, global SSIM) against EVERY earlier non-insert shot, and every INSERT against EVERY earlier insert on the object's own crop (BUILD rule, ported)."""
    from .repeat_check import repeated_inserts, repeated_shots
    by: dict = {}
    for p in probes:
        if isinstance(p.get("shot"), int) and p.get("hands"):
            by.setdefault(p["shot"], []).append(p)
    items, ins = [], []
    for sh in sorted(by):
        ps = sorted(by[sh], key=lambda q: q.get("f", 0))
        mid = ps[len(ps) // 2]
        img = f"{prefix}{mid.get('f')}.jpg"
        if mid.get("rig"):
            ins.append((sh, img, (mid.get("obj") or {}).get("box")))
        else:
            items.append((sh, img))
    out = repeated_shots(items) + repeated_inserts(ins)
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
    hand_rules = ("obj_small", "object_cut", "sleeve_over_object", "face_covered", "obj_occluded", "arm_floating", "repeated_picture", "repeated_shot", "result_invisible", "wide_hero_small", "hand_intersects", "hands_empty")
    if any(r in by for r in hand_rules):                      # HANDS shots: swap the camera (then the kit / mirror) of every shot that failed a hands rule
        from . import hands_gate
        tried = _TRIED
        for i in sorted(set().union(*[by[r] for r in hand_rules if r in by])):
            if 0 <= i < len(shots):
                rules = {r for r in hand_rules if i in by.get(r, set())}
                if "repeated_shot" in rules:
                    rules.add("repeated_picture")      # the pixel rule uses the same swap as the thumbnail one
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


def run_loop(props_path: str, prefix: str, frames: str, rounds: int = 4, scale: str = "0.4") -> dict:
    """render stills with the probe, check, autofix the props file, re-render; returns the last verdict (also written to <prefix>gates.json)"""
    tooldir = Path(__file__).resolve().parent.parent / "toon"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    verdict: dict = {}
    for r in range(rounds):
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, frames, scale, props_path], cwd=tooldir, env=env, check=False)
        probes = load(f"{prefix}probe.json")
        verdict = check(probes)
        cur = json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"]
        if any(p.get("hands") for p in probes):
            hf = check_hands(probes, cur) + check_object_pixels(probes, prefix) + check_repeat_hands(probes, prefix, cur)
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
        Path(f"{prefix}gates.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
        if verdict["ok"]:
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
    v = run_loop(sys.argv[1], sys.argv[2], sys.argv[3])
    print(json.dumps({"ok": v["ok"], "summary": v["summary"], "autofix": v.get("autofix")}, indent=1))
    sys.exit(0 if v["ok"] else 1)
