"""Dec 9 planning-time framing (Nintendo tt52: same_framing on 5 shots, the autofix never converged).
The head box the gate measures (quality_gates.check_framing: centre + size of his head in the frame) is computed HERE from the plan, with the Python mirror of the room camera
(facemap._camof + buildroom.frameFix), so the planner can give every room shot a framing slot that does not clash with the 3 shots before it, and the gate is only the confirmation."""
from __future__ import annotations

import statistics

from . import facemap

PROBE_AT = (0.25, 0.6)      # the two gate frames of a shot (ci/run_gate.py "auto")
SIT_HEAD = 1.45      # his head centre above the root when seated (the probe measures root + headY; the camera lens fits 1.15)


def head_at(s: dict, frac: float) -> tuple[float, float, float] | None:
    """(cx, cy, r) of the hero's head in NDC at `frac` of the shot: the probe's definition (centre of the head, r = the half height of a 0.42 m span above it as a share of the frame half height)"""
    chars = s.get("chars") or []
    if not chars:
        return None
    hero = chars[min(s.get("subject") or 0, len(chars) - 1)]
    at = (s.get("act") or {}).get("at") or hero.get("at")
    if hero.get("fg") or not isinstance(at, (list, tuple)):
        return None
    n = max(1, int(s.get("n") or 1))
    u = facemap._ease(frac * n / max(1, n - 1)) if False else facemap._ease(frac)
    pos, look, fov = facemap._camof(s, u)
    sc = float(hero.get("scale") or 1)
    height = float((hero.get("look") or {}).get("height") or 1)
    sit = hero.get("pose") == "sit"
    ry = max(0.0, at[1] - 0.55) if sit else at[1]
    hy = ry + ((SIT_HEAD if sit else 1.55 + (height - 1) * 1.55) * sc)
    rx, rz = facemap.root_of(s, at)
    c = facemap._ndc(pos, look, fov, (rx, hy, rz))
    t = facemap._ndc(pos, look, fov, (rx, hy + 0.42 * sc, rz))
    return c[0], c[1], abs(t[1] - c[1])


_MODEL_SKIP = ("slots", "tried", "slot")      # planner bookkeeping: the camera / head model never reads them
_HEAD_MEMO: dict = {}


def model_key(s: dict) -> str:
    """what the Python camera mirror can read of a shot (everything but the planner's own slot bookkeeping): the memo key of the pure per-shot model results"""
    return repr([(k, v) for k, v in s.items() if k not in _MODEL_SKIP])      # (dict order: the same shot built in another order is only a cache miss)


def head_box(s: dict) -> tuple[float, float, float] | None:
    """median over the gate's two frames, the way check_framing medians a shot's probed frames.
    Dec 12 (B19, ikea230 cloud 48951705861: the plan stage took 1076 s against 188 s, so the plan repair had no time left and the reel failed 31): the planner asks this for every (shot, lens) pair over and over (ranked_slots, palette_clash, rescue_unfit, act swaps), so the result is memoised on what the model reads of the shot"""
    k = model_key(s)
    if k in _HEAD_MEMO:
        return _HEAD_MEMO[k]
    hs = [h for h in (head_at(s, f) for f in PROBE_AT) if h]
    box = tuple(statistics.median(h[i] for h in hs) for i in range(3)) if hs else None
    if len(_HEAD_MEMO) > 40000:
        _HEAD_MEMO.clear()
    _HEAD_MEMO[k] = box
    return box


CLASH_MARGIN = 1.5      # the planner wants every head box this many gate-thresholds away from the 3 before it (the gate's own limit is 1.0): room for the model's small error
THIN_MARGIN = 1.1       # a slot below CLASH_MARGIN is still listed (up to 3 a shot) when it clears the gate's own limit (1.0) by this much
LOOKBACK = 3            # quality_gates.FRAME_LOOKBACK
DOOR_HEAD = {"open_door": (0.0, 0.15, 0.15), "door_wave": (0.22, 0.15, 0.15)}      # measured (Nintendo tt50-52): the door acts walk him in / out, so the room camera model does not apply to them


def distance(a, b) -> float:
    from .quality_gates import framing_distance
    return framing_distance(a, b)


def shot_head(s: dict) -> tuple[float, float, float] | None:
    """the head box the gate will measure for this shot, None for shots the gate skips (inserts, explicit cameras) or that have no hero"""
    act = s.get("act") or {}
    if s.get("cam") or s.get("insert") or act.get("pins"):
        return None
    if act.get("kind") in DOOR_HEAD:
        return DOOR_HEAD[act["kind"]]
    if not s.get("build"):
        return None
    return head_box(s)


def neighbours(shots: list, i: int, heads: dict | None = None) -> list[tuple[int, tuple]]:
    """the head boxes of the LOOKBACK shots before shot i and the LOOKBACK after it (shots the gate compares with): measured ones (heads[j]) win over the planner's model"""
    out = []
    for rng in (range(i - 1, -1, -1), range(i + 1, len(shots))):
        n = 0
        for j in rng:
            h = (heads or {}).get(j) or shot_head(shots[j])
            if h is None:
                continue
            out.append((j, h))
            n += 1
            if n >= LOOKBACK:
                break
    return out


def fixed_shot(o: dict) -> bool:
    """a shot whose camera no planner pass moves (an explicit camera, a door shot, the warehouse's down-the-aisle lens): the planner assigning the shots before it (before_only) must still keep clear of it"""
    a = o.get("alt") or {}
    return bool(o.get("cam") or (o.get("act") or {}).get("kind") in DOOR_HEAD or (a.get("dy") == -0.35 and abs(a.get("yaw") or 0) >= 0.5))


def clearance(shots: list, i: int, alt: dict, heads: dict | None = None, before_only: bool = False) -> float:
    """the smallest gate distance between shot i (with `alt`) and its neighbours (9.0 when it has none)"""
    h = head_box(dict(shots[i], alt=alt))
    if h is None:
        return 9.0
    ds = [distance(h, hn) for j, hn in neighbours(shots, i, heads) if not (before_only and j > i and not fixed_shot(shots[j]))]
    return min(ds) if ds else 9.0


FACE_TOUCH = 69.0      # Dec 12 (B24): lens_keeping_face only touches a shot whose modelled face angle is past this (the gate fails above MAX_FACE_ANGLE 70)
FACE_LIMIT = 62.0      # the gate fails a face more than MAX_FACE_ANGLE (70) off the camera; the model below is within ~4 deg of the probe (cloud tt54, 18 of 18 standing frames), so 8 deg of air
FACE_ACTS = ("show_product", "play_game", "carry_in", *facemap.ACT_FACE)      # acts where he stands: his facing is fixed by the act (a walking / door act turns during the shot, the gate exempts a walker)


def face_angle(s: dict, frac: float) -> float | None:
    """memoised on what the model reads of the shot (see head_box); the work is _face_angle"""
    k = (model_key(s), frac)
    if k in _FACE_MEMO:
        return _FACE_MEMO[k]
    if len(_FACE_MEMO) > 40000:
        _FACE_MEMO.clear()
    _FACE_MEMO[k] = r = _face_angle(s, frac)
    return r


_FACE_MEMO: dict = {}


def _face_angle(s: dict, frac: float) -> float | None:
    """degrees between where his face points (root -> mouth) and the camera: the probe's face.ang, from the plan (facemap._camof + the act's facing). None for shots the model does not cover"""
    import math
    act = s.get("act") or {}
    if s.get("cam") or s.get("insert") or act.get("pins") or not s.get("build") or act.get("kind") not in FACE_ACTS:
        return None
    chars = s.get("chars") or []
    if not chars:
        return None
    at = act.get("at") or chars[min(s.get("subject") or 0, len(chars) - 1)].get("at")
    if not isinstance(at, (list, tuple)):
        return None
    pos, _look, _fov = facemap._camof(s, facemap._ease(frac))
    rx, rz = facemap.root_of(s, at)
    mx, mz = facemap.mouth_of(s, at)
    f, c = (mx - rx, mz - rz), (pos[0] - rx, pos[2] - rz)
    lf, lc = math.hypot(*f), math.hypot(*c)
    if lf < 1e-6 or lc < 1e-6:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, (f[0] * c[0] + f[1] * c[1]) / (lf * lc)))))


PRODUCT_ACTS = ("carry_in", "eat_bite")      # acts whose subject is a thing in his hands: the lens must be a medium or closer (carry_framed)
CARRY_MIN_FR = 0.42      # a carry_in shot is framed at least a medium (hero >= 42% of the frame): the carried piece is the subject and must read


def carry_framed(s: dict) -> bool:
    """Dec 10 (Nintendo cloud 48588032593, eye check: "the desk he carries is tiny and dark, far away in a dim corner"): a carry_in shot never takes the full-size (far) class or a low angle: the piece in his arms must be big enough to read"""
    kind = (s.get("act") or {}).get("kind")
    if kind not in PRODUCT_ACTS:
        return True
    a = s.get("alt") or {}
    if kind == "eat_bite":      # Dec 12 (B25, subway240 shot 4: product_small 0.056 < 0.08 on a WIDE lens, the food he bites is a small thing in a whole-room frame; the medium low-angle lens of shots 3 / 5 passed): the food is the subject, a wide lens never shows it
        return a.get("fr") is None or float(a["fr"]) >= CARRY_MIN_FR
    return a.get("fr") is None or (float(a["fr"]) >= CARRY_MIN_FR and a.get("camY") is None)


# text an act draws in the room that must be fully in frame (gate text_off_screen), as 4 corners relative to heroAt: watch_counter's big screen (acts/build.ts: face 1.88 x 0.94 at (0.8, 1.9, -0.33))
ACT_TEXT = {"watch_counter": [(-0.28, 1.36, -1.23), (1.88, 1.36, -1.23), (-0.28, 2.44, -1.23), (1.88, 2.44, -1.23)],
            "push_button": [(-0.05, 1.65, -0.3), (1.15, 1.65, -0.3), (-0.05, 2.25, -0.3), (1.15, 2.25, -0.3)],      # (acts/build.ts push_button: the 1.4 x 0.7 board at (0.55, 1.95, -0.3), scaled 0.85)
            "hand_disc": [(-0.6, 1.75, 0.3), (1.45, 1.75, -0.55)],      # (Dec 11, B11: the clerk behind the counter (acts/build.ts hand_disc, head at x 1.3) was hidden by noBystanders and is drawn now: he and the hero both stay in frame)
            "high_five": [(-0.7, 1.75, 0.0), (1.05, 1.75, -0.45), (0.2, 2.25, 0.1)]}      # Dec 11 (B11, nintendo229 last room shot: he high-fives NOBODY, the coworker stood outside a far / panned frame): both people (head height) and the hands' meeting point stay in frame; he walks in from x -1.6 and his mate from x 1.8 (acts/build.ts high_five), so the box is a little wider than their final spots      # (the counter face of acts/build.ts watch_counter: 2.16 x 1.08 at x 0.8, y 1.9, 1.5 m behind him)
TEXT_EDGE = 0.94      # NDC: the gate's text box must be inside +-1; keep 6% of air
# Dec 11 (B12, cloud 48878163238: face_cut 34 on all 3 reels): the people an ACT brings are drawn since B11 (noBystanders spared them) but nothing kept them in frame. The gate (probe.ts faceCutChars) takes the TOP 30% of a person's bounding box (his raised arm
# included) and wants it inside +-FACE_X (0.82) sideways and fully in the frame. These boxes are the partner's head zone relative to heroAt (x0, x1, y0, y1, z) over the whole act: hand_disc's clerk (x 1.3, right arm up to x 1.9 / y 2.2 for the cheer), high_five's mate
# (walks in from x 1.8 to 0.95, hand up at x 0.2 / y 2.15). Only acts whose partner IS the point are here: the other act people (cut_ribbon's fans, staff_in's designers) stay hidden by noBystanders.
ACT_PEOPLE = {"staff_in": [(0.1, 2.1, 1.0, 2.0, 0.0)],      # Dec 12 (B26, airbnb280): the designers ARE the line ("8,200 people", "2M guests"): drawn (actPartner) and kept in frame, never hidden behind noBystanders
              "hand_disc": [(0.95, 2.0, 1.4, 2.3, -0.45)],
              "high_five": [(0.5, 1.3, 1.45, 2.2, -0.45)]}
# Dec 11 (B13, ikea230 shot 22 + spotify231 shot 19: face_cut 1 on every high_five although the mate's HEAD sat at NDC 0.5): the gate takes the TOP 30% of the person's whole AABB (probe.faceCutChars) and that box spans the person's full width
# (both arms: measured 0.58 m either side of his root, z -1.05..+0.15 around heroAt), not just the head. The mate WALKS in from x 1.8 to 0.95 in 0.5 s (acts/build.ts high_five), so the box depends on the act time of each gate frame:
# t = (int(n * frac) + t0) / 30 + act.off, exactly the renderer's clock (Ah.tsx tl). Measured: root x 1.04 -> bb x 0.45..1.62, y 1.47..2.11 (NDC x1 1.03 > 0.82 = cut).
# Dec 11 (B14, nintendo229 shot 12 + ikea230 shot 19: face_cut 1 at [1.3, -0.55] = the hand_disc CLERK; the head zone above is one z plane, the gate's box is the whole person: top 30% of his AABB, the raised right arm (x 1.9, y 2.2) included, z -0.9..-0.1 around heroAt): static box, he stands at x 1.3
HAND_DISC_AABB = {"x": lambda t: 1.45, "half": 0.55, "y": (1.3, 2.3), "z": (-0.9, -0.1)}
ACT_PEOPLE_AABB = {"hand_disc": HAND_DISC_AABB, "high_five": {"x": lambda t: 1.25 - 0.45 * min(1.0, max(0.0, t) / 0.5), "half": 0.6, "y": (1.45, 2.2), "z": (-1.05, 0.15)}}
FACE_X = 0.80      # NDC sideways limit of a partner's head zone (probe.FACE_MARGIN 0.82 less a hair); the top / bottom limit is the frame (0.96)


def act_text_ok(s: dict) -> bool:
    """Dec 10 (Spotify cloud 48588032593 shot 11, text_off_screen: the counter screen half out of a CLOSE frame): the text an act draws stays inside the frame over the gate's frames"""
    kind = (s.get("act") or {}).get("kind")
    pts = ACT_TEXT.get(kind)
    chars = s.get("chars") or []
    if not (pts or ACT_PEOPLE.get(kind)) or not chars or s.get("cam") or not s.get("build"):
        return True
    pts = pts or []
    at = (s.get("act") or {}).get("at") or chars[min(s.get("subject") or 0, len(chars) - 1)].get("at")
    if not isinstance(at, (list, tuple)):
        return True
    cards = bool(s.get("cards"))
    for f in PROBE_AT:
        pos, look, fov = facemap._camof(s, facemap._ease(f))
        nd = []
        for p in pts:
            x, y, z = facemap._ndc(pos, look, fov, (at[0] + p[0], at[1] + p[1], at[2] + p[2]))
            if z <= 0 or abs(x) > TEXT_EDGE or abs(y) > TEXT_EDGE:
                return False
            nd.append((x, y))
        if cards and (s.get("act") or {}).get("kind") in TEXT_SIGN and _card_share(nd) > CARD_SIGN_AIR:
            return False
        for x0, x1, y0, y1, z in ACT_PEOPLE.get(kind, []):      # the partner's head zone: all 4 corners sideways inside FACE_X, fully in the frame
            for px in (x0, x1):
                for py in (y0, y1):
                    x, y, zz = facemap._ndc(pos, look, fov, (at[0] + px, at[1] + py, at[2] + z))
                    if zz <= 0 or abs(x) > FACE_X or abs(y) > 0.96:
                        return False
        bb = ACT_PEOPLE_AABB.get(kind)
        if bb:      # the gate's person box (see ACT_PEOPLE_AABB): the act time of THIS gate frame decides where the walking partner is
            t = (int(int(s.get("n") or 0) * f) + int(s.get("t0") or 0)) / 30.0 + float((s.get("act") or {}).get("off") or 0.0)
            cx = bb["x"](t)
            for px in (cx - bb["half"], cx + bb["half"]):
                for py in bb["y"]:
                    for pz in bb["z"]:
                        x, y, zz = facemap._ndc(pos, look, fov, (at[0] + px, at[1] + py, at[2] + pz))
                        if zz <= 0 or abs(x) > FACE_X or abs(y) > 0.96:
                            return False
    return True


def lens_keeping_partner(s: dict) -> bool:
    """Dec 11 (B14): the act partner is the point of hand_disc / high_five (a high five with nobody is a bad picture): look for the lens NEAREST the shot's own (k, yaw, dx, dy) that keeps the partner's boxes whole at every gate frame
    (act_text_ok) and, if there is one, set it on the shot (alt + slots). -> True when the shot now passes, False = no lens does (the caller leaves the partner out)"""
    a0 = dict(s.get("alt") or {})
    if not a0:
        return False
    cands = []
    f0 = float(a0.get("fr", 0.42))
    for k in (1.0, 1.2, 1.4, 1.7, 2.0):
        for yaw in (-0.6, -0.4, -0.25, 0.25, 0.4, 0.5, 0.6):
            for dx in (-0.5, 0.0, 0.5):
                for fr in dict.fromkeys((f0, 0.46, 0.42, 0.34, 0.3)):      # Dec 12 (B23, spotify231 shot 9: face_cut 1 on the third hand_disc cut, the 12 lenses of the pool that keep the clerk whole all have fr <= 0.34 and the shot's own fr was 0.58): the hero fraction is part of the lens too
                    d = abs(k - float(a0.get("k", 1.0))) * 1.5 + abs(yaw - float(a0.get("yaw", 0.0))) + abs(dx - float(a0.get("dx", 0.0))) * 0.5 + abs(fr - f0) * 2.0
                    cands.append((d, k, yaw, dx, fr))
    for _d, k, yaw, dx, fr in sorted(cands):
        alt = {**a0, "k": k, "yaw": yaw, "dx": dx}
        if "fr" in a0 or fr != f0:
            alt["fr"] = fr
        t = {**s, "alt": alt}
        if act_text_ok(t) and all((fa := face_angle(t, f)) is None or fa <= FACE_LIMIT for f in PROBE_AT):      # Dec 12 (B24, ikea230 shot 21: face_hidden 74 / 76 deg + back_only, B23's wider search (fr) put the partner lens at yaw -0.6 / dx -0.5 and the hand_disc turned his back to it): the partner lens must also keep his face within the gate's limit
            s["alt"] = alt
            s["slots"], s["slot"], s["tried"] = [dict(alt)] + [x for x in (s.get("slots") or []) if x != alt], 0, []
            return True
    return False


def lens_keeping_face(s: dict, ok=None, relax: tuple = ()) -> bool:
    """Dec 12 (B24, ikea230 shot 21 hand_disc / shot 18 cash_cart, face_hidden 73-76 deg + back_only on cloud 48987553959): the planner's lax fallback tiers (vary_room_mediums) can leave a shot on a lens that turns his face away (> FACE_LIMIT) when the strict pool has no clean slot.
    The nearest lens of the whole grid (k, yaw, dx, fr) to the shot's own that passes the planner's whole fit (face_ok: act text / partner boxes, carried piece, hero size, face angle) replaces it (alt + slots). -> True when the shot passes afterwards (or already did), False = no lens does (shot untouched). `ok(alt)` = an extra test of the caller (head-box clearance to the neighbours): lenses that pass it are taken first"""
    a0 = dict(s.get("alt") or {})
    if not a0 or all((fa := face_angle(s, f)) is None or fa <= FACE_TOUCH for f in PROBE_AT):      # only a shot whose FACE is turned away is touched (a lens that fails another planner fit but shows his face has passed the gate before; FACE_LIMIT carries 8 deg of air, the cloud failed 73-76 deg and passed the 62-68 ones)
        return bool(a0)
    f0 = float(a0.get("fr", 0.42))
    cands = []
    for k in (1.0, 1.2, 1.4, 1.7, 2.0):
        for yaw in (-0.6, -0.4, -0.25, 0.25, 0.4, 0.5, 0.6):
            for dx in (-0.5, -0.25, 0.0, 0.25, 0.5):
                for fr in dict.fromkeys((f0, 0.58, 0.5, 0.46, 0.42, 0.34, 0.3)):
                    for dy in dict.fromkeys((float(a0.get("dy", 0.0)), 0.0, 0.1, 0.2)):
                        d = abs(k - float(a0.get("k", 1.0))) * 1.5 + abs(yaw - float(a0.get("yaw", 0.0))) + abs(dx - float(a0.get("dx", 0.0))) * 0.5 + abs(fr - f0) * 2.0 + abs(dy - float(a0.get("dy", 0.0))) * 2.0
                        cands.append((d, k, yaw, dx, fr, dy))
    tiers = [ok] if ok else []
    for m in relax:      # (looser margins: the same test with `m` as its 4th default argument)
        if ok:
            tiers.append(lambda al, _m=m: ok(al, _m))
    for need in tiers + [None]:
        for _d, k, yaw, dx, fr, dy in sorted(cands):
            alt = {**a0, "k": k, "yaw": yaw, "dx": dx, "dy": dy}
            if "fr" in a0 or fr != f0:
                alt["fr"] = fr
            if face_ok({**s, "alt": alt}) and (need is None or need(alt)):
                s["alt"] = alt
                s["slots"], s["slot"], s["tried"] = [dict(alt)] + [x for x in (s.get("slots") or []) if x != alt], 0, []
                return True
    return False


# Dec 11 (B11, spotify231 shot 11, card_over_sign: the '100M+' card [-0.36, 0.642, 0.36, 0.9] over 7% of the in-room counter board [-0.66, 0.21, 0.67, 0.71]): an act board (a SIGN the gate reads) never sits under the figure card at the top of the frame. The planner keeps the board's projected
# rectangle (the same 4 corners as above, the model matches the probe to 0.01) off the card's strip (CARD_BOX, NDC: the widest card the renderer draws, 0.45 each side of the centre, from y 0.62 up), with the gate's 3% as the limit.
TEXT_SIGN = ("watch_counter", "push_button")
CARD_BOX = (-0.45, 0.62, 0.45, 0.95)
CARD_SIGN_AIR = 0.02


def _card_share(nd: list) -> float:
    xs, ys = [q[0] for q in nd], [q[1] for q in nd]
    w, h = min(max(xs), CARD_BOX[2]) - max(min(xs), CARD_BOX[0]), min(max(ys), CARD_BOX[3]) - max(min(ys), CARD_BOX[1])
    area = max(1e-9, (max(xs) - min(xs)) * (max(ys) - min(ys)))
    return w * h / area if w > 0 and h > 0 else 0.0


HERO_PCT_PER_R = 297.0      # measured on the cloud probes (ikea230 / spotify231 / nintendo229, 118 frames): the gate's hero height % = 297 x head radius r (NDC), +-1.5%
HERO_MIN_R = 0.139         # r the planner keeps: 41.3% against the gate's MIN_HERO 40 (quality_gates.hero_small)


def hero_big(s: dict) -> bool:
    """Dec 12 (B17, ikea230 shot 13: 'he is tiny far back', hero_small 39.1%): the planner-side hero_small. The head box the gate will measure (head_box) must be at least HERO_MIN_R; shots the model does not cover (door acts, inserts, explicit cameras) pass"""
    h = shot_head(s)
    return h is None or (s.get("act") or {}).get("kind") in DOOR_HEAD or h[2] >= HERO_MIN_R


def face_ok(s: dict) -> bool:
    """his face stays within FACE_LIMIT of the camera over the gate's frames (planner-side face_hidden); + a carry_in shot stays framed big enough to show what he carries; + he is not smaller than the gate's hero_small allows (hero_big)"""
    if not carry_framed(s) or not act_text_ok(s) or not hero_big(s):
        return False
    return all((a := face_angle(s, f)) is None or a <= FACE_LIMIT for f in PROBE_AT)


def facing_key(alt: dict | None) -> tuple:
    """(size class, camera side, background zone) of an alt: the gate's same_zone fails two shots within 4 that share all three"""
    a = alt or {}
    yaw = float(a.get("yaw") or 0.0)
    return (a.get("fr"), a.get("camY"), (yaw > 0) - (yaw < 0), round(abs(yaw), 2))


def _face_med(s: dict) -> float | None:
    a = [x for x in (face_angle(s, f) for f in PROBE_AT) if x is not None]
    return statistics.median(a) if a else None


def palette_clash(shots: list, i: int, alt: dict) -> bool:
    """Dec 10 (Nintendo cloud: shot 10 vs shot 4 = same_zone, palette 0.74 > 0.7 between two DIFFERENT slots): the gate's same_zone from the plan: a hero shot within 4 either side with a similar head size (the gate's 10% + 2 points of air)
    and a similar facing (15 + 4 deg) whose slot's MEASURED background palette (pipeline/room_fit.py) is within the gate limit (MARGIN) of this slot's. A room / slot that was never measured never clashes."""
    from . import room_fit
    from .repeat_check import ZONE_SIZE, ZONE_ANG
    s = dict(shots[i], alt=alt)
    h = head_box(s)
    if h is None or room_fit.palette_of(s, alt) is None:
        return False
    ang = _face_med(s)
    hero = [j for j, o in enumerate(shots) if j == i or (o.get("build") and not o.get("cam") and not (o.get("act") or {}).get("pins"))]
    k = hero.index(i)
    for j in hero[max(0, k - 4):k] + hero[k + 1:k + 5]:
        o = shots[j]
        if not o.get("alt") or (o.get("act") or {}).get("kind") in DOOR_HEAD:
            continue
        h2 = head_box(o)
        if h2 is None or abs(h[2] - h2[2]) / max(h[2], h2[2], 1e-6) > ZONE_SIZE + 0.02:
            continue
        ang2 = _face_med(o)
        if ang is not None and ang2 is not None and abs(ang - ang2) > ZONE_ANG + 4:
            continue
        if (is_close(alt) and is_close(o["alt"])) or room_fit.clash(s, alt, o, o["alt"]):      # Dec 11 (IKEA build2d same_zone 16 vs 13: table 0.71, gate 0.99): two close-ups of one size and facing are one background (the red wall) however the lens swings; the measured table reads low for them
            return True
    return False


def acceptable(shots: list, i: int, alt: dict) -> bool:
    """a slot shot i may take: not the look of its 2 neighbours either side (similar_shot) and not the size class + side + zone of any room shot within 4 either side (same_zone)"""
    from . import toon
    s = shots[i]
    if not face_ok(dict(s, alt=alt)):      # Dec 10 (tt54 shot 14: a camera on his right + the act turning him away = 71 deg): a slot that would hide his face is never offered
        return False
    hero = [j for j, o in enumerate(shots) if j == i or (o.get("build") and not o.get("cam") and not (o.get("act") or {}).get("pins"))]      # the gate counts HERO shots (inserts are not): 4 before / 4 after in that list
    k = hero.index(i)
    for j in hero[max(0, k - 4):k] + hero[k + 1:k + 5]:
        o = shots[j]
        if o.get("alt") and o["alt"].get("fr") is not None and facing_key(o["alt"]) == facing_key(alt):
            return False
    for j in (i - 2, i - 1, i + 1, i + 2):
        if 0 <= j < len(shots) and toon._similar(dict(s, alt=alt), shots[j]):
            return False
    if near_close(shots, i, alt) or front_over(with_alt(shots, i, alt), i):      # Dec 11: never two close-ups within 2 shots (repeated_shot), never a slot that takes the reel past the faces_lens quota
        return False
    return True


def framing_pal(shots: list, i: int, alt: dict) -> int:
    return 1 if palette_clash(shots, i, alt) else 0


def ranked_slots(shots: list, i: int, heads: dict | None = None, before_only: bool = False, limit: int = 8, thin_max: int = 3, fine: bool = False) -> list[dict]:
    """the planner's slot list for shot i: every (size class, camera side, background zone, hero position) whose head box clears the neighbours, widest clearance first.
    fine=True (Dec 10 slot allocator): the in-between lenses (toon.fine_pool) join the pool, after the base slots of equal clearance"""
    from . import toon
    out, thin = [], []
    pool = [toon.slot_alt(c) for c in (toon.framing_pool() + (toon.fine_pool() if fine else []))] if not shots[i].get("aisle") else toon.aisle_pool()      # Dec 11: a down-the-aisle shot keeps its lens look (low, swung): it moves between the aisle size classes only
    for alt in pool:
        d = clearance(shots, i, alt, heads, before_only)
        if d >= CLASH_MARGIN and acceptable(shots, i, alt):
            out.append((d, alt))
        elif d > THIN_MARGIN and acceptable(shots, i, alt):
            thin.append((d, alt))
    pc = lambda x: framing_pal(shots, i, x[1])      # Dec 10: a slot whose measured palette repeats a neighbour's (same_zone) is listed AFTER every slot that does not (a crowded reel may have nothing else)
    out.sort(key=lambda x: (pc(x), -x[0]))
    thin.sort(key=lambda x: (pc(x), -x[0]))
    return [a for _d, a in (out + thin[:max(0, thin_max - len(out))])[:limit]]      # late in a crowded reel fewer than 3 slots keep the full margin: the best ones that still clear the gate (> THIN_MARGIN) fill the list up to 3


FRONT_ANG = 25.0       # quality_gates.FRONT_ANG: a face within 25 deg of the camera "faces the lens"
FRONT_AIR = 4.0        # the model is within ~4 deg of the probe: a shot under FRONT_ANG + 4 counts as front
FRONT_SHARE = 0.46     # the gate fails more than 50% of the hero shots facing the lens: the planner stays under 46%


def _front_rows(shots: list) -> list[tuple]:
    """(face angle or None, shot index) of every hero shot the gate's faces_lens counts. A hero shot the model does not cover (a walking act) counts in the total only; a door_wave ending counts as front (it faces the lens)."""
    rows = []
    for i, o in enumerate(shots):
        if o.get("cam") or o.get("insert") or (o.get("act") or {}).get("pins") or not o.get("chars") or not o.get("build"):
            continue
        a = _face_med(o)
        if a is None and (o.get("act") or {}).get("kind") == "door_wave":
            a = 5.0
        rows.append((a, i))
    return rows


def front_excess(shots: list) -> list[int]:
    """Dec 10 (IKEA cloud: faces_lens, 14 of 24 shots; the gate only reports the most frontal ones past half, the autofix has to guess): the shots, most frontal first, that put the reel over FRONT_SHARE of its hero shots facing the lens, from the plan's own face model."""
    rows = _front_rows(shots)
    front = sorted((a, i) for a, i in rows if a is not None and a < FRONT_ANG + FRONT_AIR)
    keep = int(FRONT_SHARE * len(rows))
    return [i for _a, i in front[:max(0, len(front) - keep)]]


def front_over(shots: list, i: int) -> bool:
    """Dec 11 (Spotify build3d: the planner was inside the quota, shot_search + the autofix then took slots that face the lens, 11 of 21 = faces_lens): shot i faces the lens AND the reel has more of them than FRONT_SHARE allows.
    Every slot picker (acceptable, the shot search's greedy) asks this with the candidate slot already in `shots`, so no later pass can push the reel over the quota."""
    rows = _front_rows(shots)
    front = [j for a, j in rows if a is not None and a < FRONT_ANG + FRONT_AIR]
    return i in front and len(front) > int(FRONT_SHARE * len(rows))


def with_alt(shots: list, i: int, alt: dict) -> list:
    return shots[:i] + [dict(shots[i], alt=alt)] + shots[i + 1:]


CLOSE_FR = 0.5      # a size class at or above this is a CLOSE-UP (hero >= half the frame)


def is_close(alt: dict | None) -> bool:
    return float((alt or {}).get("fr") or 0) >= CLOSE_FR


WIDE_FR = 0.36      # a size class at or below this is a WIDE shot (the whole room in frame: the 0.30 base lens, the 0.34 aisle lens)


def is_wide(alt: dict | None) -> bool:
    fr = (alt or {}).get("fr")
    return fr is not None and float(fr) <= WIDE_FR


def near_close(shots: list, i: int, alt: dict) -> bool:
    """Dec 11 (IKEA build2d: repeated_shot 13 vs 12, every one of 15 candidate cameras failed it): a CLOSE-UP within 2 shots of another close-up is the same picture to the gate's 32x57 grayscale SSIM (measured, 24 stills: close next to close 16 of 22 over the 0.45 limit,
    close-ups alone 9 of 21, any other size 8 of 40) whatever the side / swing / position: the hero fills the frame in front of the same wall. A slot that makes shot i a close-up beside another close-up is never offered.
    Dec 12 (B25, cloud 49000056149 = 13 fails: subway 9 / 13, pixar 22, spotify 9 were all WIDE next to WIDE; 4 of 7 adjacent wide pairs failed repeated_shot, 0 of 15 adjacent medium pairs): the whole room is in frame in both, the card and the back wall make the same
    luminance layout. A slot that makes shot i a WIDE shot right beside (the shot before / after) another wide one is never offered either."""
    s = shots[i]
    if s.get("cam") or s.get("insert") or (s.get("act") or {}).get("pins"):
        return False
    if is_close(alt):
        kind, reach = is_close, (i - 2, i - 1, i + 1, i + 2)
    elif is_wide(alt):
        kind, reach = is_wide, (i - 1, i + 1)
    else:
        return False
    return any(0 <= j < len(shots) and j != i and shots[j].get("build") and not shots[j].get("cam") and not (shots[j].get("act") or {}).get("pins") and kind(shots[j].get("alt")) for j in reach)


def balance_faces(shots: list) -> int:
    """the planner's faces_lens rule: a shot over the quota takes the best slot (clear of its neighbours, face between FRONT_ANG + air and FACE_LIMIT: profile / three-quarter, never his back) from the base slots, then the in-between ones.
    A shot with no such slot stays (the gate and the autofix still look). Returns how many changed."""
    n = 0
    for _ in range(4):
        moved = False
        for i in front_excess(shots):
            s = shots[i]
            if not s.get("slots") or not isinstance(s.get("alt"), dict) or (s.get("act") or {}).get("kind") in DOOR_HEAD:
                continue
            ok = lambda al, s=s: (a := _face_med(dict(s, alt=al))) is not None and FRONT_ANG + FRONT_AIR + 2 <= a <= FACE_LIMIT - 4
            for fine in (False, True):
                cand = [a for a in ranked_slots(shots, i, None, limit=80, thin_max=80, fine=fine) if a != s["alt"] and ok(a)]
                if cand:
                    s["alt"], s["slots"], s["slot"], s["tried"] = cand[0], [cand[0]] + [a for a in s["slots"] if a != cand[0]], 0, []
                    n += 1
                    moved = True
                    break
        if not moved:
            break
    return n


def _ranked_keep(shots: list, i: int, heads, limit: int, thin_max: int, keep) -> list[dict]:
    """ranked_slots filtered by `keep`: the base slots first; only when none of them is left the in-between (fine) slots join (Dec 10 slot allocator)"""
    got = [a for a in ranked_slots(shots, i, heads, limit=limit, thin_max=thin_max) if keep(a)]
    return got or [a for a in ranked_slots(shots, i, heads, limit=limit, thin_max=thin_max, fine=True) if keep(a)]


def next_slot(shots: list, i: int, heads: dict | None = None, want=None) -> dict | None:
    """the NEXT unused slot of shot i's planner list (the list is made now when the plan has none): slots already tried on this shot are never taken again; the first untried slot that clears both neighbours' boxes
    (the measured ones where known) wins, else the widest-clearing untried one; a list with nothing left is rebuilt against the measured boxes.
    `want(cur_alt, slot_alt) -> bool` is a rule's own wish (the other side of the camera, nearer the front, a wider size ...): slots that satisfy it come first, the wish is dropped only when none does."""
    s = shots[i]
    cur_alt = dict(s.get("alt") or {})
    slots = list(s.get("slots") or [])
    tried = set(s.get("tried") or [])
    cur = int(s.get("slot", 0)) if slots else -1
    if not slots:
        slots = [cur_alt] + ranked_slots(shots, i, heads)
        cur = 0
    tried.add(cur)
    order = list(range(cur + 1, len(slots))) + list(range(0, cur))

    def scan(w, pal=True):
        best = None
        for k in order:
            if k in tried or slots[k] == cur_alt or not acceptable(shots, i, slots[k]) or (w and not w(cur_alt, slots[k])) or (pal and palette_clash(shots, i, slots[k])):
                continue
            d = clearance(shots, i, slots[k], heads)
            if d >= CLASH_MARGIN:
                return d, k
            if best is None or d > best[0]:
                best = (d, k)
        return best

    for w in ((want, None) if want else (None,)):
        best = scan(w)
        if best is None:      # every listed slot repeats a neighbour's palette: first a fresh list (the neighbours' slots have moved since it was made), then the palette is a preference, the head box + facing are the rule
            every = _ranked_keep(shots, i, heads, 24, 12, lambda a: a != cur_alt and (not w or w(cur_alt, a)))
            fresh = [a for a in every if not palette_clash(shots, i, a)]
            if fresh:
                rest = [a for a in every if a != fresh[0]]
                return {"alt": fresh[0], "slots": [fresh[0]] + (rest if rest else [cur_alt]), "slot": 0, "tried": []}      # (the list keeps the others: the autofix needs somewhere to go)
            best = scan(w, False)
        if best and best[0] >= CLASH_MARGIN:
            return {"alt": slots[best[1]], "slots": slots, "slot": best[1], "tried": sorted(tried | {best[1]})}
        if best is None or best[0] <= 1.0:      # nothing left in the list clears: a fresh list against the measured boxes
            fresh = _ranked_keep(shots, i, heads, 24 if w else 8, 12 if w else 3, lambda a: a != cur_alt and (not w or w(cur_alt, a)))
            if fresh:
                return {"alt": fresh[0], "slots": [fresh[0]] + fresh[1:], "slot": 0, "tried": []}
            continue
        return {"alt": slots[best[1]], "slots": slots, "slot": best[1], "tried": sorted(tried | {best[1]})}
    return None


def joint_slot(shots: list, i: int, reach: int = 3, per: int = 4) -> tuple | None:
    """Dec 11 (B11, ikea230: a carry_in cut had NO slot: its only face-safe lenses sat on the size class of the first cut of the same line / next to a close-up, and moving only shot 2 could never clear them; B10 relaxed the test to 'one clash'):
    when shot i has no slot of its own, a NEIGHBOUR within `reach` (that the planner may move: it has a slot list, no explicit camera / door / aisle lens) takes one of its own `per` best other slots and shot i is asked again. First pair that gives shot i a slot wins.
    -> (j, partner alt, i's pick) or None. Nothing is applied."""
    for j in sorted((j for j in range(max(0, i - reach), min(len(shots), i + reach + 1)) if j != i), key=lambda j: (abs(j - i), j)):
        o = shots[j]
        if o.get("cam") or not o.get("build") or not o.get("slots") or fixed_shot(o) or (o.get("act") or {}).get("pins") or (o.get("act") or {}).get("kind") in DOOR_HEAD:
            continue
        for alt in ranked_slots(shots, j, limit=per + 1, thin_max=per + 1) or ranked_slots(shots, j, limit=per + 1, thin_max=per + 1, fine=True):
            if alt == o.get("alt"):
                continue
            sh2 = with_alt(shots, j, alt)
            pick = next_slot(sh2, i)
            if pick and pick["alt"] != shots[i].get("alt"):
                return j, alt, pick
    return None


DOOR_SLOTS = [{"k": 1.2, "yaw": 0.3, "dy": 0.0, "dx": 0.0}, {"k": 1.2, "yaw": -0.3, "dy": 0.0, "dx": 0.0}, {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0}, {"k": 1.5, "yaw": -0.3, "dy": 0.0, "dx": 0.0}, {"k": 1.5, "yaw": 0.3, "dy": 0.0, "dx": 0.0}]


def next_door_slot(s: dict) -> dict | None:
    """a door shot (the street side, DOOR_HEAD) has no room slots: its list is these few lenses, the next untried one"""
    tried = set(s.get("tried") or [])
    for k, alt in enumerate(DOOR_SLOTS):
        if k not in tried and alt != {x: (s.get("alt") or {}).get(x) for x in alt}:
            return {"alt": dict(alt), "slots": [dict(a) for a in DOOR_SLOTS], "slot": k, "tried": sorted(tried | {k})}
    return None


def side(alt: dict | None) -> int:
    y = float((alt or {}).get("yaw") or 0.0)
    return (y > 0) - (y < 0)


def retake(shots: list, i: int, want=None, heads: dict | None = None) -> dict | None:
    """the one place an autofix moves a shot's camera: the next slot of the planner's ranked list (clear of the neighbours' head boxes, never the look of the shots around it), chosen by the rule's wish.
    Applies it to shots[i] and returns the pick (None: no slot left)."""
    s = shots[i]
    door = (s.get("act") or {}).get("kind") in DOOR_HEAD
    pick = next_door_slot(s) if door else next_slot(shots, i, heads, want)
    if pick:
        s["alt"], s["slots"], s["slot"], s["tried"] = pick["alt"], pick["slots"], pick["slot"], pick["tried"]
    return pick


# the rules' wishes (cur = the alt now in use, c = a candidate slot)
def want_other_side(cur, c):
    return side(c) != side(cur)


def want_new_picture(cur, c):
    return side(c) != side(cur) and c.get("fr") != cur.get("fr")


def want_front(cur, c):
    """face_hidden / back_only: his face turned from the lens: a slot nearer the front (smaller swing), the other side first"""
    return abs(float(c.get("yaw") or 0)) <= abs(float(cur.get("yaw") or 0)) and (side(c) != side(cur) or abs(float(c.get("yaw") or 0)) < abs(float(cur.get("yaw") or 0)))


def want_profile(cur, c):
    """faces_lens: further round to his profile, same side"""
    return side(c) == side(cur) and abs(float(c.get("yaw") or 0)) > abs(float(cur.get("yaw") or 0))


def want_closer(cur, c):
    return (c.get("fr") or 0.42) > (cur.get("fr") or 0.42)


def want_wider(cur, c):
    return (c.get("fr") or 0.42) < (cur.get("fr") or 0.42)


def clashes(shots: list, heads: dict | None = None) -> list[tuple[int, int]]:
    """(shot, earlier shot) pairs the gate's same_framing would fail, from the planner's model: the head box of a shot within the thresholds of any of the 3 non-insert shots before it"""
    hs = [(i, (heads or {}).get(i) or shot_head(s)) for i, s in enumerate(shots)]
    hs = [(i, h) for i, h in hs if h is not None]
    out = []
    for n, (i, h) in enumerate(hs):
        for j, h2 in hs[max(0, n - LOOKBACK):n]:
            if distance(h, h2) <= 1.0:
                out.append((i, j))
                break
    return out
