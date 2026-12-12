"""Dec 12 (LIVE IT L27, L26 cloud 48935373418 = 19 fails): one pose per frame (the sway bug that made the probe measure another lens than the still drew), no act three cuts in a row, a repeat is solved as a PAIR in the plan check,
the slap_card deck."""
import copy
import json
from pathlib import Path

from pipeline import quality_gates as qg, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")


def _props(r):
    return json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))


def test_sway_is_taken_off_before_the_act_ticks_so_every_pass_of_a_frame_poses_the_same():
    t = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    a = t.index("hr1.userData.swayAdd = 0")
    assert a < t.index("const ap = b.run?.tick(tt)") and "hr1.position.x -= (hr1.userData.swayAdd as number) ?? 0" in t[a - 120:a + 40]
    assert "hr0.position.x += add - ((hr0.userData.swayAdd as number) ?? 0)" in t      # (the sway line itself is unchanged: it now always starts from a swayAdd of 0)


def test_one_act_plays_at_most_two_cuts_in_a_row():
    d = _props("oprah")
    shots = copy.deepcopy(d["ah"]["shots"])
    run = [i for i, s in enumerate(shots) if (s.get("act") or {}).get("kind") == "laptop_chart"]
    assert len(run) >= 2
    for s in shots:
        s.pop("_runok", None)
    kinds = [(s.get("act") or {}).get("kind") for s in shots]
    a = run[0]
    for q in (a, a + 1, a + 2):      # three cuts of one act in a row, one line
        shots[q]["act"] = {**shots[a]["act"]}
        shots[q]["_txt"] = shots[a].get("_txt")
    errs = [e for e in toon.act_adjacent_errors(shots) if "in a row of the act" in e["detail"]]
    assert any(e["shot"] == a + 2 for e in errs), kinds
    shots[a + 2]["_runok"] = shots[a]["act"]["kind"]      # stamped = no other act answers its line
    assert not [e for e in toon.act_adjacent_errors(shots) if "in a row of the act" in e["detail"] and e["shot"] == a + 2]


def test_gate_reels_never_run_one_act_three_cuts_unstamped():
    for r in REELS:
        d = _props(r)
        nz = len(d["plan"].get("live_zones") or [])
        assert not [f for f in qg.check_plan(d["ah"]["shots"], True, nz) if f["rule"] == "act_adjacent"], r
        assert not [e for e in toon.act_adjacent_errors(d["ah"]["shots"]) if "in a row of the act" in e["detail"]], r      # (a run the plan could not break carries `_runok`)


def test_planner_replaces_a_third_cut_when_another_act_answers_its_line():
    d = _props("jokic")
    kinds = [(s.get("act") or {}).get("kind") for s in d["ah"]["shots"]]
    assert kinds.count("raise_trophy") <= 2, kinds


def test_partners_of_names_the_earlier_shot_a_failing_shot_looks_like():
    rep = {"px_pairs": [{"i": 5, "j": 1, "d": 27.0}, {"i": 5, "j": 3, "d": 33.0}, {"i": 12, "j": 0, "d": 31.0}, {"i": 16, "j": 5, "d": 30.0}, {"i": 9, "j": 2, "d": 60.0}]}
    assert ss.partners_of(rep, [5, 12]) == [0, 1]      # the nearest partner of each; 16's partner is a failing shot itself (not listed)
    assert ss.partners_of(rep, [5, 12, 16], limit=1) == [0]
    assert ss.partners_of(rep, [9]) == []      # d 60 is not close


def test_px_check_solves_a_repeat_as_a_pair():
    src = (ROOT / "pipeline" / "shot_search.py").read_text(encoding="utf-8")
    assert "partners = partners_of(rep, fails_now) if ps >= 1 else []" in src and "bad = sorted(set(fails_now) | set(partners))" in src
    assert "cured nothing, undone" in src


def test_slap_card_holds_a_visible_deck_the_working_hand_travels_to():
    t = (SRC / "acts" / "live.ts").read_text(encoding="utf-8")
    assert "const deck = bx(G, 0.5, 0.2, 0.12" in t and "deck.visible = deckBand.visible = t > T1 - 0.2" in t
    assert "the free hand HOLDS the deck from below" in t
