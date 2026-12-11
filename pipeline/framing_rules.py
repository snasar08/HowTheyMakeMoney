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
PIC_NO_FACE = ("raise_trophy",)          # acts whose prop passes in front of his face: a face picture is never planned (jokic 6: 37% of the head hidden by the lifted trophy)
FACE_AN_MIN = {"guitar": 0.0}      # Dec 10 round 2 (taylor 6, cloud 48707446678: 23% of his face behind the guitar neck, face picture an -0.6): the face picture camera of a guitar act stays on the side where the neck is not in front of his face (an >= 0)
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


def pic_cam_bad(s: dict) -> bool:
    if s.get("pic") not in ("wide", "mid") or s.get("crowd") or not s.get("wr"):
        return False
    far = float(s["wr"].get("k", 1.0) or 1.0) > PIC_K_MAX + 1e-6 and not pair_wide(s)      # (a two-person act's wide is pulled BACK by the pair rules: far is its remedy)
    return far or pic_elevation(s["wr"]) > PIC_EL_MAX + 0.5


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
        if face_pic_bad(s):
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"face picture of {_act(s).get('kind')!r} from an {(s.get('fr') or {}).get('an')}: the prop passes in front of his face (subject_occluded); keep an >= {FACE_AN_MIN[_act(s)['kind']]}"})
        if pic_cam_bad(s):
            wr = s["wr"]
            out.append({"rule": "pic_framing", "shot": i, "frame": s.get("a"), "detail": f"{s.get('pic')} picture camera k {wr.get('k')} h {wr.get('h')}: {'far (k > ' + str(PIC_K_MAX) + '), ' if float(wr.get('k', 1.0) or 1.0) > PIC_K_MAX + 1e-6 else ''}lens {pic_elevation(wr):.0f} deg above him (> {PIC_EL_MAX:.0f}): tiny hero / top of his head; keep k <= {PIC_K_MAX} and elevation <= {PIC_EL_MAX:.0f}"})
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
    if face_pic_bad(s):
        s["fr"] = dict(FACE_SAFE)
        changed = True
    if pic_cam_bad(s):      # (the pair wide keeps k >= 1.0 = PIC_K_MAX, so both rules meet at 1.0)
        import math
        wr = dict(s["wr"])
        k = float(wr.get("k", 1.0) or 1.0)
        k = k if pair_wide(s) else min(k, PIC_K_MAX)
        wr["k"] = round(k, 3)
        wr["h"] = round(min(float(wr.get("h", 1.0) or 1.0), math.tan(math.radians(PIC_EL_MAX - 1.0)) * PIC_BZ * k / PIC_BY), 3)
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
