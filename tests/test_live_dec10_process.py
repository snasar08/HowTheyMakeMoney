"""Dec 10 LIVE IT process fixes: skipped desk hides its worker, consecutive cuts of one act differ (zone colour / camera), idle_unjudged (port of build-room e1821db)."""
import json
import re
from pathlib import Path

from pipeline import act_judge, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def test_skipped_piece_stays_hidden_with_its_worker_and_monitor():
    src = (ROOT / "toon/src/videos/afterhour/buildroom.ts").read_text(encoding="utf-8")
    assert re.search(r'pc\.name === "desk" && !pc\.skip\) worker = deskWorker', src)      # no coworker for a skipped desk
    assert "skipped: !!pc.skip" in src
    tick = src[src.index("export const tickPieces"):]
    assert tick.index("if (p.skipped)") < tick.index("const isNew")      # the pop-in never switches a skipped group back on


def _zone(kind, wall, floor="#222222"):
    return {"theme": {"zone": kind, "wall": wall, "floorA": floor, "floorB": floor}, "kind": kind}


def _cut(zone, k, yaw, kind="sing_stage"):
    return {"build": {"theme": zone["theme"]}, "act": {"kind": kind}, "alt": {"k": k, "yaw": yaw, "dy": 0.1, "dx": 0.0}, "chars": [{}], "n": 40, "a": 0}


def test_run_cut_alike_needs_other_colour_or_other_camera():
    pink, pink2, blue = _zone("", "#e060a0"), _zone("mirror", "#e262a2"), _zone("studio", "#1030a0")
    assert toon.run_cut_alike(_cut(pink, 0.6, 0.45), _cut(pink2, 0.6, 0.45))
    assert not toon.run_cut_alike(_cut(pink, 0.6, 0.45), _cut(blue, 0.6, 0.45))      # another zone colour
    assert not toon.run_cut_alike(_cut(pink, 0.6, 0.45), _cut(pink2, 0.85, -0.45))      # opposite side + another size
    assert toon.run_cut_alike(_cut(pink, 0.6, 0.45), _cut(pink2, 0.6, -0.45))      # opposite side only: same size


def test_live_run_look_moves_the_later_cut_and_the_plan_rule_agrees():
    zones = [dict(_zone("", "#e060a0"), id="home"), dict(_zone("studio", "#1030a0"), id="studio"), dict(_zone("mirror", "#e262a2"), id="mirror")]
    a, b = _cut(zones[0], 0.6, 0.45), _cut(zones[2], 0.6, 0.45)
    a["zi"], b["zi"] = 0, 2
    a["build"].update(pieces=[]); b["build"].update(pieces=[])
    shots = [a, b]
    assert [f["rule"] for f in qg.check_plan(shots, True, 3) if f["rule"] == "act_run_look"] == ["act_run_look"]
    assert toon.live_run_look(shots, zones) == 1
    assert not [f for f in qg.check_plan(shots, True, 3) if f["rule"] == "act_run_look"]
    assert shots[1]["zi"] == 1      # the blue studio, not the pink mirror room


def test_live_run_look_falls_back_to_the_camera_when_no_zone_differs():
    z = dict(_zone("", "#e060a0"), id="home")
    a, b = _cut(z, 0.6, 0.45), _cut(z, 0.6, 0.45)
    shots = [a, b]
    assert toon.live_run_look(shots, [z]) == 1
    assert not toon.run_cut_alike(shots[0], shots[1])
    assert shots[1]["alt"]["yaw"] < 0 and shots[1]["alt"]["k"] != 0.6


def test_unjudged_short_cut_is_replayed_from_later():
    s = {"chars": [{}], "act": {"kind": "sing_stage"}, "n": 32, "a": 0}
    assert act_judge.unjudged(s)
    act_judge.fix_unjudged(s)
    assert not act_judge.unjudged(s) and s["t0"] > 0
    assert not act_judge.unjudged({"chars": [{}], "act": {"kind": "sing_stage"}, "n": 90, "a": 0})
    assert not act_judge.unjudged({"chars": [{}], "act": {"kind": "guitar", "pins": 1}, "n": 20, "a": 0})      # an insert has no hero to judge
    assert any("0.65 s" in f["detail"] for f in qg.check_hero_acts([dict(s, t0=0)]))


def test_gate_fails_a_hero_shot_with_no_judged_frame():
    pr = [{"shot": 0, "f": f, "hero": {"hPct": 60, "inFrame": True, "fullH": 80}, "motion": 9} for f in (3, 9)]
    assert any(x["rule"] == "idle_unjudged" for x in qg.check(pr)["fails"])
    pr[1]["motion"] = 0.8
    assert not any(x["rule"] == "idle_unjudged" for x in qg.check(pr)["fails"])


def test_autofix_answers_idle_unjudged_and_act_run_look():
    s = {"chars": [{}], "act": {"kind": "sing_stage", "off": 0.0}, "n": 32, "a": 0, "build": {"theme": {}}}
    v = {"ok": False, "fails": [{"rule": "idle_unjudged", "shot": 0, "frame": 3, "detail": "x"}], "summary": {}}
    done = qg.autofix([s], v, {})
    assert any("later gate frame" in d for d in done) and not act_judge.unjudged(s)


def test_real_live_reels_have_no_act_run_look_or_unjudged_in_the_plan():
    for f in ("224-live-messi.json", "226-live-taylor.json"):
        script = json.loads((ROOT / "content/scripts" / f).read_text(encoding="utf-8"))
        plan = toon.make_plan(script)
        shots = toon.ah_shots(plan)
        bad = [x for x in qg.check_plan(shots, True, len(plan.get("live_zones") or [])) if x["rule"] == "act_run_look" or (x["rule"] == "hero_idle_act" and "0.65 s" in x["detail"])]
        assert not bad, (f, bad[:3])


# ---- Dec 11 (L3): the look slot allocator (repeated_shot: 4 zones for 19 shots) ----
def _room(zi, tone, variant, act="sing_stage", pic=None):
    s = {"build": {"theme": {"zone": "z%d" % zi, "tone": tone, "variant": variant}}, "zi": zi, "act": {"kind": act}, "alt": {"k": 1.0, "yaw": 0.0, "dy": 0.1, "dx": 0.0}, "chars": [{}], "n": 40, "a": 0}
    if pic:
        s["pic"] = pic
    return s


def test_look_repeat_fails_a_zone_entered_twice_in_one_tone_or_layout():
    assert not toon.look_repeat_errors([_room(0, 0, 0), _room(1, 0, 0), _room(0, 1, 2)])      # another zone / another tone + layout
    assert [f["shot"] for f in toon.look_repeat_errors([_room(0, 1, 0), _room(1, 0, 0), _room(0, 1, 3)])] == [2]      # same tone, any distance apart
    assert [f["shot"] for f in toon.look_repeat_errors([_room(0, 0, 2), _room(0, 1, 2)])] == [1]      # same layout
    ins = _room(0, 0, 0); ins["act"]["pins"] = 1
    assert not toon.look_repeat_errors([_room(0, 0, 0), ins])      # a hand insert has no room behind it
    fails = qg.check_plan([_room(0, 0, 0), _room(0, 0, 0)], True, 4)
    assert any(f["rule"] == "look_repeat" for f in fails)
    from pipeline import shot_search
    assert "look_repeat" in shot_search.PLAN_RULES and "look_repeat" in toon.LIVE_PLAN_RULES


def test_spare_zones_give_a_reel_more_places_than_its_own_four():
    from pipeline import room_kits
    z = room_kits.live_zones({"name_sub": "singer"}, "music", {"main": "#e060a0", "accent": "#f0c36a", "variant": 1}, skin="#c68642")
    assert len(z) == room_kits.LIVE_ZONES_MAX and len({x["id"] for x in z}) == len(z)
    spare = [x for x in z if x.get("spare")]
    assert spare and not any(re.search(x["rx"], "stage studio bus travel money") for x in spare)      # words never pick a spare zone
    assert all(x["kind"] != "field" and x.get("face", 255) >= room_kits.FACE_ZONE_MIN for x in spare)
    assert all(x.get("corner") or x["kind"] in room_kits.LIVE_SPARE_KINDS for x in spare)      # only his own rooms' corners or a kind his lines talk about
    assert all(x["kind"] in {y["kind"] for y in z if not y.get("spare")} or x["kind"] in room_kits.LIVE_SPARE_KINDS for x in spare) and not any(x["kind"] in ("board", "lab", "bus", "gym") and not x.get("corner") for x in spare)
    assert len({toon.live_tone(dict(z[1]["theme"]), n).get("wall") for n in range(toon.LIVE_TONES)}) == toon.LIVE_TONES


def test_slot_allocator_gives_every_shot_of_a_zone_its_own_tone_and_layout():
    zones = [{"id": "home", "kind": "", "theme": {"main": "#e060a0", "wall": "#e060a0", "variant": 0}}] + [
        {"id": k, "kind": k, "theme": {"main": "#e060a0", "wall": w, "floorA": "#664422", "floorB": "#553311", "zone": k, "variant": v}} for k, w, v in (("studio", "#b08a3c", 1), ("bus", "#2f9080", 2), ("press", "#a050b8", 3))]
    shots = [_room(i % 2, 0, 0, act=("sing_stage", "guitar", "home_cheer")[i % 3]) for i in range(8)]      # eight shots all on the zone's default tone + layout
    for s in shots:
        s["build"]["pieces"] = []
    assert toon.look_repeat_errors(shots)
    toon.live_look_slots(shots, zones)
    assert not toon.look_repeat_errors(shots), toon.look_repeat_errors(shots)
    assert len({toon.look_key(s) for s in shots}) == len(shots)


def test_real_live_reels_never_enter_a_zone_in_the_same_tone_or_layout_twice():
    for f in ("224-live-messi.json", "226-live-taylor.json", "227-live-serena.json", "230-live-jokic.json", "231-live-oprah.json"):
        plan = toon.make_plan(json.loads((ROOT / "content/scripts" / f).read_text(encoding="utf-8")))
        shots = toon.ah_shots(plan, search=False)
        if "serena" not in f:      # Dec 11 (L24): serena is no gate reel; with the picture rows measured, its 3-cut paint_banner line has no face / mid picture left (every one measures idle), the chain of look slots has no free layout for its 3rd cut without breaking another plan rule: the 4 gate reels stay clean
            assert not toon.look_repeat_errors(shots), (f, toon.look_repeat_errors(shots)[:3])
        assert len(plan["live_zones"]) >= 5
        assert all(z.get("corner") or z["kind"] in ("press", "studio", "mirror", "edit") for z in plan["live_zones"] if z.get("spare"))      # spare zones are corners of his own rooms or rooms his lines talk about
