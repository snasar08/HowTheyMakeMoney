"""Dec 10 (LIVE IT, cloud run 48673008693: face_cut / card_hidden / face_covered / bystander_big on messi, taylor, jokic, oprah): plan-time framing rules that predict the gate's measures from plan data only (no render).

Cause 1 (card_hidden jokic 0 / oprah 0, face_covered): a shot with a figure card needs a free band above his head (the card is >= 6.2% text height, so ~30% of the frame). The variety levers (vary_similar_shots, ah_variety,
shot_search ...) moved the camera IN (alt.k 0.6 - 0.85), the hero filled 55-70% of the frame and the card had no free spot. A carded act shot keeps alt.k >= CARD_K_MIN.
Cause 2 (face_cut messi 5, oprah 12 / 13): a two-person act (handshake_deal: the dealer stands 1.2 m beside him) filmed from a close, swung camera (k 0.72 / yaw -0.6) cuts the dealer's face at the frame edge, and a close
wide makes the dealer a 21% bystander. A pair act keeps alt.k >= PAIR_K_MIN, |yaw| <= PAIR_YAW_MAX, the camera centred on the pair (alt.dx = the pair's midpoint), and its wide pictures k >= PAIR_K_MIN.
"""
from __future__ import annotations

CARD_K_MIN = 1.0              # a carded act cut: the camera is never nearer than the act view (AH_OPEN_ALT_CARDS used 1.0 for the same reason)
PAIR_K_MIN = 1.0
PAIR_YAW_MAX = 0.3
PAIR_YAW_MIN = 0.0            # Dec 10 round 2 (cloud 48707446678, oprah 13 face 71 deg, messi 5 58 deg): the hero stands turned 0.8 rad toward +x (his partner), so a camera swung to -x (negative yaw) sees his ear. Yaw is in [0, 0.3].
PAIR_ACTS = {"handshake_deal": 0.0}      # act -> alt.dx. Round 2: the renderer frames the pair itself (buildroom.pairFix: midpoint, both whole bodies inside +-0.86, hero >= 30%), alt.k / dx no longer matter, so dx stays 0
DX_TOL = 0.25
PIC_NO_FACE = ("stack_boxes", "sort_records", "build_model", "dribble", "layup", "dunk", "raise_trophy", "handshake_deal", "post_video", "shoot", "count_cash", "slap_card", "paint_banner", "stamp_papers", "sign_at_desk", "code_screens", "sign_contract")      # Dec 12 (L35, kelly 1 code_screens face: head cut 78% + idle, dolly 8 sign_contract face: idle - the hands that work the screens / the clipboard are below a chest-up face frame, like sign_at_desk); Dec 12 (L27, jokic 13 sit_idle in 4 rounds, messi 2: a seated chest-up FACE frame never holds the paper he signs: its share 0.0% of the frame); Dec 11 (L24: the two desk-level hands-on acts keep their hands at 0.7 - 1.15 m, 0.4 - 0.8 m to his side: a chest-up face frame follows his head and holds none of them); Dec 11 (L22, cloud 48884202825: every idle of a FACE picture on oprah 4 / 6, jokic 10 / 15 = a chest-up face frame hides the working hands of these acts: arms moved 0 - 0.14 m, hands 0 m from any prop)          # acts whose prop passes in front of his face: a face picture is never planned (jokic 6: 37% of the head hidden by the lifted trophy; Dec 11 L13, oprah 12 bystander_big 36-38%: a face picture of a PAIR act has the partner's body beside the lens, a pair act is framed on the pair)
PIC_NO_PIC = ()      # acts that may have NO wide / mid / face / crowd picture at all (their work cannot be framed by a picture camera). Empty: the seated sign_at_desk keeps its pictures, the renderer trucks the picture camera to the paper (Ah.tsx pic branch)
FACE_AN_MIN = {"guitar": 0.0, "post_video": 0.0, "handshake_deal": 0.0}      # Dec 10 round 2 (taylor 6, cloud 48707446678: 23% of his face behind the guitar neck, face picture an -0.6): the face picture camera of a guitar act stays on the side where the neck is not in front of his face (an >= 0)
# Dec 11 (L9, cloud 48757456625: oprah 4 subject_occluded 63% / face_dark / head_grey, oprah 13 subject_occluded 71% + bystander_big 48%): both acts turn him 0.8 rad toward +x (rotation.y 0.8) and put the big thing on THAT side: post_video's 0.95 x 1.85 m phone stands 1.25 m from him at azimuth 94 deg (it covers 67-130 deg
# as seen from him), handshake_deal's dealer stands 0.7 m away at azimuth 90 deg. The face picture camera sits at azimuth (his face direction - an): an < 0 swings the lens round to the phone / dealer side (an -0.6 = azimuth 80 deg, an -1.0 = 103 deg, straight behind the thing), an >= 0 swings it away. FACE_VARIANTS 0 (an 0.3) and 2 (an 0.9) stay.
FACE_SAFE = {"an": 0.3, "dk": 1.0, "sx": 0.0}
# Dec 11 (LIVE round 4, taylor 1 / 8 / 10 on cloud 48730028237): a wide / mid picture camera (renderer picRig: from = hero + (8.06 sin a, 4.2 h, 8.06 cos a) x k) must not be FAR (k > 1.0: wide k 1.3 left him 28% of the frame) or STEEP (elevation atan(4.2 h / (8.06 k)) over
# 33 deg: h 1.3 / k 0.7 = 44 deg looks at the top of his head). The renderer also measures the azimuth from where his face points (Ah.tsx camOf), so a turned hero is not filmed from behind.
PIC_K_MAX = 1.0
PIC_EL_MAX = 33.0
PIC_BY, PIC_BZ = 4.2, 8.06      # = Ah.tsx picRig by / bz of a wide picture


def pic_elevation(wr: dict) -> float:
    import math
    k, h = float((wr or {}).get("k", 1.0) or 1.0), float((wr or {}).get("h", 1.0) or 1.0)
    return math.degrees(math.atan2(PIC_BY * h, PIC_BZ * max(k, 1e-6)))


# Dec 11 (L7, cloud 48743494597: hero_tiny messi 13 / 16 mid 40-43% (gate floor 55), oprah 5 wide 35% (floor 38), oprah 4 face 54.8%): the hero's height in the frame is predicted from the picture camera, no render. Measured on the 4 reels of that run (26 wide / mid pictures):
# height% x lens distance = 320-385 (a tall hero / a far pose reads smaller), so hero% ~ PIC_HK / d with d = k x hypot(PIC_BY x h, PIC_BZ); a face picture reads 80 / dk (dk 1.0 -> 75-78, 1.25 -> 64, 1.5 -> 55-61). The plan floor = the gate's TINY_MIN + a margin.
PIC_HK = 320.0
FACE_HK = 80.0
PIC_PRED_MIN = {"wide": 40.0, "mid": 58.0, "face": 60.0}      # (gate TINY_MIN: wide 38, mid / face 55)
SQ_ACT_PITCH = {"count_cash": 28.0, "sign_at_desk": 8.0, "dribble": 21.0, "layup": 21.0}      # Dec 12 (L30, jokic 7 back_view "lens 23 deg above his head + head bent 21 deg down" in a layup mid picture, 8 dribble: the head pitch MEASURED on cloud 48961989574 probes: dribble 21 - 22, layup 7 - 21; soccer_dribble 5 - 10 is inside the bound)

SQ_ACT_DROP = {"count_cash": 0.45}      # Dec 11 (L13, cloud 48770963313 messi 14: predicted lens 4 deg above his mouth, measured 13 deg = 41 with the head bent 28 > 34): a hero bent over his cash has his mouth well under the 1.3 m the predictor assumed (0.5 m measured at the first gate frame); the predictor puts it this far lower
DY_FLOOR, K_CEIL = -0.5, 1.25      # fix_act_top_down: the lowest lens offset (m) before the camera backs off, the farthest act camera factor
TOP_DOWN_EFF = 34.0      # = quality_gates.TOP_DOWN_EFF: lens elevation above his mouth + his head pitch


def pic_distance(wr: dict) -> float:
    import math
    k, h = float((wr or {}).get("k", 1.0) or 1.0), float((wr or {}).get("h", 1.0) or 1.0)
    return k * math.hypot(PIC_BY * h, PIC_BZ)


SIT_PIC_K = 0.83      # Dec 11 (L22, cloud 48884202825 messi 1: predicted 40.9, measured 37.6 / 38.4 = 0.83 of the unscaled prediction on the lower frame: the floor held 0.9 only on the old shots)  (L9,  cloud 48757456625: messi 1 hero_tiny 37.8 < 38, predicted 41.4): a SEATED hero reads 6 - 9% shorter than PIC_HK / d (measured 0.91 / 0.94 of the prediction on both gate frames)


def _sit_k(s: dict) -> float:
    ch = (s.get("chars") or [{}])[min(int(s.get("subject") or 0), max(0, len(s.get("chars") or [{}]) - 1))] or {}
    return SIT_PIC_K if ch.get("pose") == "sit" else 1.0


def pic_hero_pct(s: dict) -> float | None:
    """predicted hero height (% of the frame) of a wide / mid / face picture; None when the shot has no such picture"""
    if s.get("crowd"):
        return None
    if s.get("pic") in ("wide", "mid") and s.get("wr"):
        return PIC_HK * _sit_k(s) / max(pic_distance(s["wr"]), 1e-6)
    if s.get("pic") == "face" and s.get("fr"):
        return FACE_HK / max(float((s["fr"] or {}).get("dk", 1.0) or 1.0), 1e-6)
    return None


def pic_tiny(s: dict) -> bool:
    p = pic_hero_pct(s)
    return p is not None and not pair_wide(s) and p < PIC_PRED_MIN[s["pic"]] - 1e-6


def pic_pitch_el(s: dict) -> float:
    """predicted lens elevation above his mouth (deg) + the head pitch of his act: the 'top of his head' measure of a wide / mid picture"""
    import math
    if s.get("pic") not in ("wide", "mid") or not s.get("wr"):
        return 0.0
    wr = s["wr"]
    k, h = float(wr.get("k", 1.0) or 1.0), float(wr.get("h", 1.0) or 1.0)
    el = math.degrees(math.atan2(PIC_BY * h - 1.3, PIC_BZ * max(k, 1e-6)))      # (lens height above the mouth at ~1.3 m)
    return el + SQ_ACT_PITCH.get(_act(s).get("kind"), 0.0)


def act_el_pitch(s: dict) -> float | None:
    """Dec 11 (L9, messi 14: count_cash act cut, lens 13 deg above his mouth + head bent 28 deg = 41 > 34 = top of his head): the predicted lens elevation above his mouth (facemap._camof at both gate frames, the act's alt swing included) + the head pitch of his act; None when the cut is not an ordinary act cut of a bending act.
    The head pitch is measured 25 - 28 deg at the first gate frame of count_cash (messi 14 28, taylor 11 26, jokic 15 26), 17 - 22 at the second: the first counts. facemap over-states the elevation by 0 - 7 deg (it ignores the act dolly-back guard), so the rule is conservative."""
    import math
    kind = _act(s).get("kind")
    if kind not in SQ_ACT_PITCH or not hero_cut(s):
        return None
    try:
        from . import facemap
        n = max(1, int(s.get("n") or 1))
        els = []
        for k in (0.25, 0.6):
            u = facemap._ease(int(n * k) / max(1, n - 1))
            pos, look, _fov = facemap._camof(s, u)
            at = _act(s).get("at") or (s.get("chars") or [{}])[0].get("at") or [0, 0, 0]
            els.append(math.degrees(math.atan2(pos[1] - 1.3 + SQ_ACT_DROP.get(kind, 0.0), math.hypot(pos[0] - at[0], pos[2] - at[2]))))
        return max(els) + SQ_ACT_PITCH[kind]
    except Exception:
        return None


def act_top_down_bad(s: dict) -> bool:
    v = act_el_pitch(s)
    return v is not None and v > TOP_DOWN_EFF - 0.5 and (_alt(s).get("dy", 0.0) > DY_FLOOR + 1e-6 or float(_alt(s).get("k", 1.0) or 1.0) < K_CEIL - 1e-6)


def fix_act_top_down(s: dict) -> bool:
    """lower the act cut's camera (alt.dy -0.15 a step, never under -0.9) until elevation + head pitch is inside the gate's top_down bound"""
    changed = False
    for _ in range(14):      # (Dec 11 L25: 8 steps ran out half way from dy 0.3 to the floor and back off to k 1.1: a camera planned 48 deg above a bent-over head stayed 0.3 deg over the bound)
        if not act_top_down_bad(s):
            break
        a = _alt(s)
        if float(a.get("dy", 0.0) or 0.0) > DY_FLOOR + 1e-6:
            a["dy"] = round(max(DY_FLOOR, float(a.get("dy", 0.0) or 0.0) - 0.15), 3)
        elif float(a.get("k", 1.0) or 1.0) < K_CEIL - 1e-6:      # Dec 11 (L13): a lens lower than 1.1 m looks along the table top (the cash / paper is edge-on): from there the camera backs off instead (a longer lens ray = a smaller elevation)
            a["k"] = round(min(K_CEIL, float(a.get("k", 1.0) or 1.0) + 0.15), 3)
        else:
            break
        s["alt"] = a
        changed = True
    return changed


def fit_pic(s: dict) -> dict:
    """the nearest wide / mid camera (k, h) inside every picture rule: not far (k <= PIC_K_MAX unless it is a pair wide), lens elevation <= PIC_EL_MAX, elevation + the act's head pitch <= TOP_DOWN_EFF, predicted hero height >= PIC_PRED_MIN"""
    import math
    wr = dict(s["wr"])
    k, h = float(wr.get("k", 1.0) or 1.0), float(wr.get("h", 1.0) or 1.0)
    pair = pair_wide(s)
    pitch = SQ_ACT_PITCH.get(_act(s).get("kind"), 0.0)
    floor = PIC_PRED_MIN.get(s.get("pic"), 40.0)
    k = k if pair else min(k, PIC_K_MAX)
    for _ in range(4):
        h = min(h, math.tan(math.radians(PIC_EL_MAX - 1.0)) * PIC_BZ * k / PIC_BY, (1.3 + math.tan(math.radians(max(5.0, TOP_DOWN_EFF - 1.0 - pitch))) * PIC_BZ * k) / PIC_BY)
        if not pair:
            k = min(k, PIC_HK * _sit_k(s) / (floor + 0.4) / math.hypot(PIC_BY * h, PIC_BZ))
    wr["k"], wr["h"] = round(k, 3), round(max(0.2, h), 3)
    return wr


MID_K_MIN = {"count_cash": 0.55, "laptop_chart": 0.55}      # (Dec 12 L26, oprah 8: laptop_chart mid k 0.45 sx 0.8 = head box 2.04 wide, face_cut 94-95%: a head bent over the laptop is forward of his root like the cash counter's)
# Dec 11 (L15, cloud 48784326267 messi 16, also 48778111010: face_cut 82-84% inside, head box 2.17 wide at a mid k 0.4): a hero bent over his cash has his head forward of his root, a k 0.4 close-up fills the whole frame width with it (hero 88%); k 0.55 = the head box 1.6 wide (inside), hero about 64% (> the mid floor)


def mid_close(s: dict) -> bool:
    """a mid picture closer than its act allows (a head that bends toward the lens does not fit the close mid)"""
    return s.get("pic") == "mid" and bool(s.get("wr")) and not s.get("crowd") and float(s["wr"].get("k", 1.0) or 1.0) < MID_K_MIN.get(_act(s).get("kind"), 0.0) - 1e-6


def pic_cam_bad(s: dict) -> bool:
    if s.get("pic") not in ("wide", "mid", "face") or s.get("crowd"):
        return False
    if s.get("pic") == "face":
        return pic_tiny(s)
    if not s.get("wr"):
        return False
    far = float(s["wr"].get("k", 1.0) or 1.0) > PIC_K_MAX + 1e-6 and not pair_wide(s)      # (a two-person act's wide is pulled BACK by the pair rules: far is its remedy)
    return far or pic_elevation(s["wr"]) > PIC_EL_MAX + 0.5 or pic_tiny(s) or pic_pitch_el(s) > TOP_DOWN_EFF + 0.5


PIC_NO_MID = ("stack_boxes", "sort_records", "build_model", "sign_at_desk", "count_cash", "paint_banner", "raise_trophy", "slap_card")      # Dec 11 (L25, exact camera sweep of oprah 6 over all 6 mid cameras x both mirror sides: slap_card mid is clean only 23 - 30% of the act time, the board stands 0.9 m beside him and a tight mid frame holds him or the board, never his slapping hand; wide 61 - 91%); Dec 11 (L24, picture-camera calibration: count_cash mid = idle ALL 5.9 s, the bill-counting hands sit at desk level under the chin / over the big face line; raise_trophy mid = idle 1.1 s runs, the pump is overhead above the tracked frame (re-measured with the pump lowered to 2.0 m: still idle, so the mid stays banned; the wide picture measures clean); paint_banner mid: its banner stands 0.6 - 1.4 m to his side, outside a tracked mid frame); Dec 11 (L16: a pin map / a ranking board stands 0.9 m beside him, a mid close-up holds him OR the board, and its fit snapped every mid variant to one camera = act_type_repeat taylor 10; the wide + face pictures stay). Dec 11 (L15, cloud 48784326267 jokic 13 no_person): a SEATED work act (the paper lies on the desk beside him, 1 m or more off his centre) has no mid close-up: a k 0.45 mid (about 1 m of the scene across the frame) holds him OR the paper, trucking to the paper slid him out of the frame, and keeping him in leaves sit_idle. Its wide holds both (messi 1), its face picture shows him faced to the lens


def pic_banned(ptype, kind, static: bool = False) -> bool:
    """a picture type the act must never get: a face picture of PIC_NO_FACE acts, a wide / mid / face / crowd picture of PIC_NO_PIC acts, ANY prop picture (Dec 12 L26, oprah 15 / jokic 6 / messi 6, 16: a close-up of a trophy on its cabinet with nobody in the frame: every LIVE cut shows him), a MID picture of a pair act (Dec 11 L15, oprah 13 hero_tiny 39 < 55: a pair picture keeps k >= PAIR_K_MIN so both bodies fit, a mid close-up needs the hero at >= 55% of the frame - the two cannot both hold; the pair is filmed by its wide / its own camera)"""
    if ptype == "prop" or (ptype == "face" and kind in PIC_NO_FACE) or (ptype in ("wide", "mid", "face", "crowd") and kind in PIC_NO_PIC) or (ptype == "mid" and (kind in PAIR_ACTS or kind in PIC_NO_MID)):
        return True
    if static or ptype not in ("wide", "mid", "face"):
        return False
    from . import act_motion      # Dec 12 (L32): a picture the act's MEASURED motion table calls idle for most of the act (a chest-up face frame hides the swing, a mid frame loses the hand) is never planned for ANY act: no hand-kept PIC_NO_* list to forget for a new person's act
    return act_motion.pic_dead(kind, ptype)


ACT_SIDE_TOLD = ("raise_trophy",)      # Dec 12 (L26): acts whose own-camera cuts from OPPOSITE sides of him count as two different shot types (they have no other type to alternate with)


def two_type(kind) -> bool:
    """Dec 12 (L26: no prop picture any more): an act with only TWO legal shot types - its own camera and a wide (a pair act, or an act with no face AND no mid picture: raise_trophy, slap_card, paint_banner, count_cash) - plays a 3-cut line with one type twice;
    the two wides / acted cuts that are not adjacent differ by side / size (toon.type_alike)"""
    return kind in PAIR_ACTS or (kind in PIC_NO_FACE and kind in PIC_NO_MID)


def no_pic(s: dict) -> bool:
    """a picture cut of an act that must not have this picture: a face picture of PIC_NO_FACE acts, any wide / mid / face / crowd picture of PIC_NO_PIC acts (a hand insert is not a picture cut)"""
    k = _act(s).get("kind")
    return not _act(s).get("pins") and pic_banned(s.get("pic"), k)


def face_pic_bad(s: dict) -> bool:
    k = _act(s).get("kind")
    return s.get("pic") == "face" and k in FACE_AN_MIN and float((s.get("fr") or {}).get("an", 0.0) or 0.0) < FACE_AN_MIN[k] - 1e-6


def face_ok(kind, fr: dict) -> bool:
    return kind not in FACE_AN_MIN or float((fr or {}).get("an", 0.0) or 0.0) >= FACE_AN_MIN[kind] - 1e-6


def _act(s: dict) -> dict:
    return s.get("act") if isinstance(s.get("act"), dict) else {}


def hero_cut(s: dict) -> bool:
    """an ordinary acted hero cut: the act's own camera (alt) frames it (no explicit camera, no picture, no insert, no hand insert)"""
    a = _act(s)
    return bool(a.get("kind")) and not s.get("cam") and not s.get("pic") and not s.get("insert") and not a.get("pins") and bool(s.get("chars"))


def card_room_needed(s: dict) -> bool:
    return hero_cut(s) and bool(s.get("cards")) and not s.get("hud")


def pair_cut(s: dict) -> bool:
    return hero_cut(s) and _act(s).get("kind") in PAIR_ACTS


def pair_wide(s: dict) -> bool:
    return s.get("pic") in ("wide", "mid") and _act(s).get("kind") in PAIR_ACTS and not _act(s).get("pins")


def _alt(s: dict) -> dict:
    return dict(s.get("alt") or {"k": 1.0, "yaw": 0.0, "dy": 0.0, "dx": 0.0})


def errors(shots: list) -> list[dict]:
    out = []
    for i, s in enumerate(shots):
        if no_pic(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"{s.get('pic')} picture of {_act(s).get('kind')!r}: the prop / the partner / the paper is out of it or in front of his face (subject_occluded / bystander_big / sit_idle); the act's own camera frames it"})
        if mid_close(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"mid picture of {_act(s).get('kind')!r} at k {(s.get('wr') or {}).get('k')} (< {MID_K_MIN[_act(s)['kind']]}): his bent head fills the frame width (face_cut); keep k >= {MID_K_MIN[_act(s)['kind']]}"})
        if face_pic_bad(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"face picture of {_act(s).get('kind')!r} from an {(s.get('fr') or {}).get('an')}: the prop passes in front of his face (subject_occluded); keep an >= {FACE_AN_MIN[_act(s)['kind']]}"})
        if act_top_down_bad(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"acted cut of {_act(s).get('kind')!r}: lens about {act_el_pitch(s) - SQ_ACT_PITCH[_act(s)['kind']]:.0f} deg above his mouth + head bent {SQ_ACT_PITCH[_act(s)['kind']]:.0f} deg = {act_el_pitch(s):.0f} (> {TOP_DOWN_EFF:.0f}): the top of his head (back_view); lower the camera (alt.dy)"})
        if pic_cam_bad(s) and s.get("pic") == "face" and not face_pic_bad(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"face picture dk {(s.get('fr') or {}).get('dk')}: he is about {pic_hero_pct(s):.0f}% of the frame (< {PIC_PRED_MIN['face']:.0f}, the gate's hero_tiny floor {55}); keep dk <= {FACE_HK / PIC_PRED_MIN['face']:.2f}"})
        elif pic_cam_bad(s) and s.get("pic") != "face":
            wr = s["wr"]
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"{s.get('pic')} picture camera k {wr.get('k')} h {wr.get('h')}: {'far (k > ' + str(PIC_K_MAX) + '), ' if float(wr.get('k', 1.0) or 1.0) > PIC_K_MAX + 1e-6 else ''}lens {pic_elevation(wr):.0f} deg above him (> {PIC_EL_MAX:.0f}), predicted hero {pic_hero_pct(s) or 0:.0f}% of the frame (floor {PIC_PRED_MIN[s['pic']]:.0f}), elevation + head pitch {pic_pitch_el(s):.0f} (> {TOP_DOWN_EFF:.0f}): tiny hero / top of his head; keep k <= {PIC_K_MAX} and fit_pic()"})
        for c in (s.get("cards") or [])[:1]:      # Dec 11 (oprah 8 card_small): a long plain sign text cannot reach 6% of the frame height
            for e in card_text_errors(c):
                out.append({"rule": "card_text", "shot": i, "frame": s.get("a"), "detail": e})
        a = _alt(s)
        k = float(a.get("k", 1.0) or 1.0)
        if card_room_needed(s) and k < CARD_K_MIN - 1e-6:
            out.append({"rule": "card_framing", "shot": i, "frame": s.get("a"), "detail": f"the figure card has no free band: camera k {k:.2f} (< {CARD_K_MIN}) fills the frame with him; a carded act cut keeps k >= {CARD_K_MIN}"})
        if pair_cut(s):
            yaw, dx = float(a.get("yaw", 0.0) or 0.0), float(a.get("dx", 0.0) or 0.0)
            kk = max(CARD_K_MIN, PAIR_K_MIN) if s.get("cards") else PAIR_K_MIN
            if k < kk - 1e-6 or not (PAIR_YAW_MIN - 1e-6 <= yaw <= PAIR_YAW_MAX + 1e-6) or abs(dx - PAIR_ACTS[_act(s)["kind"]]) > DX_TOL:
                out.append({"rule": "pair_framing", "shot": i, "frame": s.get("a"), "detail": f"two-person act {_act(s)['kind']!r}: camera k {k:.2f} yaw {yaw:.2f} dx {dx:.2f} cuts the second face; keep k >= {kk}, yaw in [{PAIR_YAW_MIN}, {PAIR_YAW_MAX}] (his face turns toward the partner), dx {PAIR_ACTS[_act(s)['kind']]} (the pair's midpoint)"})
        elif pair_wide(s) and float((s.get("wr") or {}).get("k", 1.0) or 1.0) < PAIR_K_MIN - 1e-6:
            out.append({"rule": "pair_framing", "shot": i, "frame": s.get("a"), "detail": f"wide picture of the two-person act {_act(s)['kind']!r} at k {(s.get('wr') or {}).get('k')}: the second person fills > 20% of the frame; keep wr.k >= {PAIR_K_MIN}"})
    return out


def fix_shot(s: dict, extra_k: float = 0.0) -> bool:
    """bring one shot inside the rules (k up, yaw down, dx on the pair); extra_k pulls the camera back further (the gate autofix). True when the shot changed."""
    changed = False
    if no_pic(s):      # a picture of an act that must not have one: the act's own camera
        for q in ("pic", "fr", "wr", "pk", "pw", "award", "obj_line", "pv"):
            s.pop(q, None)
        s["insert"] = False
        s["alt"] = {"k": PAIR_K_MIN if _act(s).get("kind") in PAIR_ACTS else 0.85, "yaw": 0.15 if _act(s).get("kind") in PAIR_ACTS else 0.0, "dy": 0.1 if _act(s).get("kind") in PAIR_ACTS else 0.25, "dx": 0.0}
        s.pop("insert", None)
        return True
    if mid_close(s):
        s["wr"] = {**s["wr"], "k": MID_K_MIN[_act(s)["kind"]]}
        changed = True
    if face_pic_bad(s):
        s["fr"] = dict(FACE_SAFE)
        changed = True
    if act_top_down_bad(s):
        changed = fix_act_top_down(s) or changed
    if pic_cam_bad(s):      # (the pair wide keeps k >= 1.0 = PIC_K_MAX, so both rules meet at 1.0)
        if s.get("pic") == "face":
            fr = dict(s["fr"])
            fr["dk"] = round(min(float(fr.get("dk", 1.0) or 1.0), FACE_HK / (PIC_PRED_MIN["face"] + 0.4)), 3)
            s["fr"] = fr
        else:
            wr = fit_pic(s)
            s["wr"] = wr
        changed = True
    if card_room_needed(s) or pair_cut(s):
        a = _alt(s)
        k0 = float(a.get("k", 1.0) or 1.0)
        kmin = max(CARD_K_MIN if card_room_needed(s) else 0.0, PAIR_K_MIN if pair_cut(s) else 0.0)
        a["k"] = round(min(1.8, max(k0, kmin) + extra_k), 3)
        if pair_cut(s):
            a["yaw"] = round(max(PAIR_YAW_MIN, min(PAIR_YAW_MAX, float(a.get("yaw", 0.0) or 0.0))), 3) or 0.15
            a["dx"] = PAIR_ACTS[_act(s)["kind"]]
        if a != (s.get("alt") or {}):
            s["alt"] = a
            changed = True
    if pair_wide(s):
        wr = dict(s.get("wr") or {})
        if float(wr.get("k", 1.0) or 1.0) < PAIR_K_MIN or extra_k:
            wr["k"] = round(min(1.8, max(float(wr.get("k", 1.0) or 1.0), PAIR_K_MIN) + extra_k), 3)
            s["wr"] = wr
            changed = True
    return changed


def fix(shots: list) -> int:
    """planner pass (end of the plan): every shot inside the rules. Returns how many changed."""
    return sum(1 for s in shots if fix_shot(s))


def widen(shots: list, verdict_fails: list | None = None) -> list[str]:
    """gate autofix: (1) card_framing / pair_framing (plan rules) -> inside the rules; (2) card_hidden / face_cut / face_covered / bystander_big on an acted cut or a wide of a pair act that is already inside them -> pulled back +0.2 k"""
    done = []
    fails = [f for f in (verdict_fails or []) if isinstance(f.get("shot"), int) and 0 <= f["shot"] < len(shots)]
    for i in sorted({f["shot"] for f in fails if f["rule"] in ("card_framing", "pair_framing", "pic_framing")}):
        if fix_shot(shots[i]):
            done.append(f"shot {i}: framing rule - camera k >= {CARD_K_MIN}, centred on the pair")
    for i in sorted({f["shot"] for f in fails if f["rule"] in ("card_hidden", "face_cut", "face_covered", "bystander_big")}):
        s = shots[i]
        if hero_cut(s) or pair_wide(s):
            if not fix_shot(s):
                fix_shot(s, extra_k=0.2)
            done.append(f"shot {i}: framing - camera pulled back (k {(s.get('alt') or s.get('wr') or {}).get('k')})")
    return done


# ---- Dec 11 (oprah 8, cloud 48717244822: card_small 2.9%): a plain sign / screen text (no figure, no label) is drawn on one or two lines (cards.ts drawCard), the plate is never wider than the frame, so the letters
# reach 6% of the frame height only when the longest line is <= CARD_LINE_MAX characters (measured: text% = 0.19 / longest line at the 1100 x 700 plate, wf 0.92)
import re as _re

CARD_LINE_MAX = 9
_PLAIN_KINDS = ("sign", "screen")


def fit_card_text(card: dict) -> dict:
    """planner: 'NUMBER 1 IN CHICAGO' -> '#1 IN CHICAGO' (the same words, 4 characters shorter); other texts are left to card_text_errors"""
    if isinstance(card, dict) and card.get("kind", "sign") in _PLAIN_KINDS and not card.get("sub"):
        t = _re.sub(r"\bNUMBER\s+(\d+)\b", r"#\1", str(card.get("text", "")), flags=_re.I)
        if t != card.get("text"):
            return {**card, "text": t}
    return card


def card_text_errors(card: dict | None) -> list[str]:
    """lint: a plain sign / screen text whose best two-line split still has a line over CARD_LINE_MAX characters cannot reach the gate's 6% text height (card_small)"""
    if not isinstance(card, dict) or card.get("kind", "sign") not in _PLAIN_KINDS or card.get("sub") or "\n" in str(card.get("text", "")):
        return []
    t = str(fit_card_text(card).get("text", "")).strip()
    if len(t) < 13 or _re.match(r"^[$\u20ac\u00a3]?\d[\d.,]*[%kKmMbB]?\s+[^\d\n]+$", t):
        return []      # short, or a figure + word (drawn as a big number over the word)
    ws = t.split()
    best = min((max(len(" ".join(ws[:i])), len(" ".join(ws[i:]))) for i in range(1, len(ws))), default=len(t))
    return [f"card {t!r}: its longest line is {best} characters even on two lines (> {CARD_LINE_MAX}): the letters would be under 6% of the frame height (card_small); shorten it (a figure + a word, '#1 IN CHICAGO') or move the words into the figure's label"] if best > CARD_LINE_MAX else []
