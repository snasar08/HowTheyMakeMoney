"""Dec 10: the planner's head box (pipeline/framing.py) against what the renderer MEASURED (Nintendo tt52 / tt53 probes, the same props): one camera model for both sides, no per-case corrections."""
import json
from pathlib import Path

from pipeline import framing

ROOT = Path(__file__).resolve().parent.parent

BASE = {"set": "buildroom", "view": "wide", "n": 44, "a": 0, "build": {"pieces": []}, "chars": [{"look": {}, "at": [0, 0, 0], "pose": "stand"}]}


def shot(kind, **alt):
    return {**BASE, "act": {"kind": kind}, "alt": {"k": 1.0, "dy": 0.0, "dx": 0.0, **alt}}


# (act, alt, frame fraction, measured head cx, cy, r): the probe's head box in the rendered frame
RIGHT = [  # camera on his RIGHT (alt.yaw > 0)
    ("show_product", {"yaw": 0.25, "dy": 0.2, "dx": 0.5, "fr": 0.58}, -0.221, 0.197, 0.160),
    ("show_product", {"yaw": 0.25, "k": 1.4, "dx": 0.5, "fr": 0.3}, -0.332, -0.104, 0.126),
    ("show_product", {"yaw": 0.6, "k": 1.4, "fr": 0.3}, -0.293, -0.101, 0.127),
]
LEFT = [  # camera on his LEFT (alt.yaw < 0)
    ("play_game", {"yaw": -0.25, "dy": 0.1, "dx": 0.5, "fr": 0.42}, -0.348, 0.075, 0.177),
    ("show_product", {"yaw": -0.25, "dy": 0.0, "fr": 0.42, "camY": 0.35}, -0.381, 0.094, 0.177),
    ("show_product", {"yaw": -0.6, "dx": -0.5, "fr": 0.42, "camY": 0.35}, -0.118, 0.101, 0.178),
]


def check(rows):
    for kind, alt, cx, cy, r in rows:
        h = framing.head_at(shot(kind, **alt), 0.5)
        assert abs(h[0] - cx) < 0.07 and abs(h[1] - cy) < 0.07 and abs(h[2] - r) < 0.03, (kind, alt, h, (cx, cy, r))


def test_camera_on_his_right_matches_the_render():
    check(RIGHT)


def test_camera_on_his_left_matches_the_render():
    check(LEFT)


def test_no_per_case_correction_left():
    assert not hasattr(framing, "_measured") and not hasattr(framing, "YAW_DOUBT")


def test_the_aisle_lens_has_its_own_size_classes_and_moves_like_any_slot():
    """Dec 11 (cloud 48761807554, IKEA: 5 of 7 same_framing pairs held the fixed down-the-aisle shot): the aisle lens cycles its size class and keeps its slot list"""
    from pipeline import framing, toon
    pool = toon.aisle_pool()
    assert len({a.get("fr") for a in pool}) == len(toon.AISLE_FRS) and all(a["dy"] == -0.35 and abs(a["yaw"]) == 0.5 for a in pool)
    d = json.loads((ROOT / "content/scripts/230-build-ikea.json").read_text(encoding="utf-8"))
    shots = toon.ah_shots(toon.make_plan(d), search=False)
    aisle = [i for i, s in enumerate(shots) if s.get("aisle")]
    assert len(aisle) >= 4 and all(shots[i].get("slots") for i in aisle)
    assert len({shots[i]["alt"].get("fr") for i in aisle}) >= 3      # (never one head box every 4th shot)
    assert not framing.clashes(shots)      # Dec 11 (B11): back to NO clashes with the 0.34 hero floor (B10 had relaxed it to one pair)
    for i in aisle:
        assert all(a["dy"] == -0.35 for a in framing.ranked_slots(shots, i, limit=12, thin_max=12))      # (the ranked list of an aisle shot stays in the aisle)


def test_a_figure_card_never_sits_on_the_counter_board():
    """Dec 11 (B11, spotify231 shot 11, card_over_sign: the '100M+' card over 7% of the in-room counter board): the planner keeps the board's projected rectangle off the card's strip at the top of the frame"""
    card = [{"text": "100M+", "kind": "screen", "sub": "SONGS"}]
    near = dict(shot("watch_counter", yaw=-0.6, dy=0.2, dx=-0.5, fr=0.58), cards=card)      # (the cloud's lens: board top at NDC y 0.71, card from 0.64)
    far = dict(shot("watch_counter", yaw=-0.4, dy=0.0, dx=-0.5, fr=0.3, k=1.4), cards=card)
    assert not framing.act_text_ok(near)
    assert framing.act_text_ok(far)
    assert framing.act_text_ok(dict(near, cards=[]))      # (no card, no overlap: the board alone may sit anywhere inside the frame)


def test_the_act_partner_stays_in_frame():
    """Dec 11 (B11, nintendo229 last room shot: he high-fived nobody): both people of a high_five / hand_disc stay in frame; the planner offers only lenses that show them"""
    assert framing.act_text_ok(shot("high_five", yaw=-0.6, dy=0.0, dx=0.0, fr=0.3, k=1.4))
    assert not framing.act_text_ok(shot("high_five", yaw=0.25, dy=0.2, dx=0.5, fr=0.58))
    assert not framing.act_text_ok(shot("hand_disc", yaw=0.25, dy=0.2, dx=-0.5, fr=0.58))


def test_the_act_partner_is_in_the_scene_and_not_hidden_as_a_bystander():
    """the coworker's add call once sat inside a comment (never in the scene); noBystanders hides only the room's own people (actCast marks the act's)"""
    ts = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert "mate.root.rotation.y = -1.2; c.root.add(mate.root);" in ts
    ah = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "(!o.userData.actPartner || s.hidePartner) && !cast.has(o)" in ah and "actCast" not in ah      # Dec 11 (B14): B12 added hidePartner (a cut with no lens that shows its partner whole leaves him out); the partner is still never hidden as a plain bystander
    assert "clerk.root.userData.actPartner = true" in ts and "mate.root.userData.actPartner = true" in ts      # Dec 11 (B12): only the PARTNER the planner frames stays; cut_ribbon's fans / staff_in's designers are hidden like every bystander


def test_the_partners_whole_head_zone_stays_inside_the_face_margin():
    """Dec 11 (B12, cloud 48878163238: face_cut 34): the lenses that cut the clerk / mate in the cloud (the same alts, measured) are refused, the ones that showed them whole stay. nintendo229 shot 14 / ikea230 shots 19-22 / spotify231 shots 9, 10, 19 cut him; nintendo229 shots 12, 19 and spotify231 shot 8 did not"""
    cut = [("hand_disc", dict(k=1.0, yaw=-0.25, dy=0.18, fr=0.54)), ("hand_disc", dict(k=1.0, yaw=-0.5, dy=-0.35)),
           ("hand_disc", dict(k=1.0, yaw=-0.25, dy=0.2, fr=0.58)), ("high_five", dict(k=1.2, yaw=0.25, dy=0.05, fr=0.38)), ("hand_disc", dict(k=1.0, yaw=-0.25, dy=0.0, fr=0.42, camY=0.35)),
           ("hand_disc", dict(k=1.4, yaw=0.6, dy=0.0, fr=0.3)), ("high_five", dict(k=1.0, yaw=-0.25, dy=0.0, fr=0.42, camY=0.35))]
    shown = [("high_five", dict(k=1.4, yaw=-0.6, dy=0.0, fr=0.3)), ("hand_disc", dict(k=1.4, yaw=-0.6, dy=0.0, fr=0.3))]
    assert not any(framing.act_text_ok(shot(k, **a)) for k, a in cut)
    assert all(framing.act_text_ok(shot(k, **a)) for k, a in shown)


def test_figure_lines_do_something_with_sales_before_they_watch_a_chart():
    """Dec 11 (B11, nintendo229 shots 16 / 18: "870 million units" / "6.2 billion games" stood him at a chart): a FIGURE line (a 'screen' card) swapped off the show_product cap takes cash_cart / push_button before watch_counter"""
    from pipeline import toon

    def room(k, kind, card):
        return {"build": {"pieces": []}, "chars": [{"pose": "stand"}], "act": {"kind": kind}, "_k": k, "cards": [{"kind": card}]}

    def ins(k):
        return {"build": {"pieces": []}, "chars": [{"pose": "stand"}], "act": {"kind": "show_product", "pins": 1}, "_k": k, "cards": [{"kind": "screen"}]}
    shots = [room(0, "hand_disc", "flip"), room(1, "hand_disc", "flip")]
    for k in range(2, 7):
        shots += [ins(k), room(k, "show_product", "flip" if k < 5 else "screen")]
    assert toon.cap_act_uses(shots) >= 2
    figure = [s["act"]["kind"] for s in shots[-4:] if not s["act"].get("pins")]
    assert figure[-2:] == ["cash_cart", "push_button"] and "watch_counter" not in figure
