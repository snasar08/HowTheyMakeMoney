"""Dec 11 LIVE IT round 3 (cloud 48717244822, oprah 18 fails / jokic 2): card_small, card_hidden, occlusion, bystander_big / face_cut / face_dark on the pair act."""
from pathlib import Path

from pipeline import framing_rules as fr, shot_search

SRC = Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour"


def _read(rel):
    return (SRC / rel).read_text(encoding="utf-8")


def test_number_n_is_abbreviated_and_long_plain_cards_are_a_lint_error():
    assert fr.fit_card_text({"text": "NUMBER 1 IN CHICAGO", "kind": "sign"})["text"] == "#1 IN CHICAGO"
    assert fr.fit_card_text({"text": "NUMBER 1 IN CHICAGO", "kind": "sign", "sub": "X"})["text"] == "NUMBER 1 IN CHICAGO"      # a label card keeps its words
    assert not fr.card_text_errors({"text": "NUMBER 1 IN CHICAGO", "kind": "sign"})      # after the abbreviation: "#1 IN" / "CHICAGO"
    assert not fr.card_text_errors({"text": "149 SHOWS", "kind": "sign"})      # figure + word: big number
    assert not fr.card_text_errors({"text": "HARPO", "kind": "sign", "sub": "OPRAH SPELLED BACKWARDS"})
    assert fr.card_text_errors({"text": "HIGHEST RATED TALK SHOW", "kind": "sign"})
    s = {"chars": [{}], "act": {"kind": "home_cheer"}, "cards": [{"text": "HIGHEST RATED TALK SHOW", "kind": "sign"}], "n": 40, "a": 0}
    assert [e["rule"] for e in fr.errors([s])] == ["card_text"] and "card_text" in shot_search.PLAN_RULES


def test_draw_card_wraps_long_plain_text():
    c = _read("cards.ts")
    assert "lines[0].length >= 13" in c and "lines.splice(0, 1" in c


def test_hidden_card_reaches_the_final_guard_and_the_desk_outline_is_no_occluder():
    ah = _read("Ah.tsx")
    assert "(s.act?.pins || b.pov3)) { m.userData.hide = true" in ah      # only guard-less shots still hide in the overlay block
    assert "G.traverse((o) => { o.userData.noOcc = true; })" in _read("acts/sports3.ts")      # bx() puts an INK outline mesh under every box


def test_pair_camera_uses_the_gates_bystander_measure_and_faces_the_partner_side():
    ah, br, pr = _read("Ah.tsx"), _read("buildroom.ts"), _read("probe.ts")
    assert "bystanderFit(bb.root, hrt, pc, 0.18, 0.93)" in ah
    assert "export const bystanderFit" in pr and "(!fit || fit(PROBE))" in br
    assert "PAIR_AZ_MIN" in br and "handshake_deal: 0.4" in br


def _shot(a, n, cards, **kw):
    return {"a": a, "n": n, "chars": [{}], "cards": cards, "act": {"kind": "count_cash"}, "_txt": "line one", **kw}


def test_first_cut_card_moves_to_the_next_cut_of_its_line():
    from pipeline import toon
    card = {"text": "$3.4 BILLION", "kind": "screen", "sub": "FORBES, 2026"}
    s = [_shot(0, 42, [dict(card)]), _shot(42, 57, [dict(card)]), _shot(99, 52, [], _txt="line two")]      # ah_open deep-copies the card onto every part of the take
    assert toon.live_card_after_hook(s) == 1 and not s[0]["cards"] and s[1]["cards"] == [card]
    s = [_shot(0, 42, [dict(card)]), _shot(42, 57, [])]
    assert toon.live_card_after_hook(s) == 1 and s[1]["cards"] and not s[0]["cards"]
    s = [_shot(0, 42, [dict(card)]), _shot(42, 57, [], pic="face"), _shot(99, 40, [], _txt="line two")]      # a face picture has no free band; the next line is not its line
    assert toon.live_card_after_hook(s) == 0 and s[0]["cards"]
    assert toon.live_card_after_hook([_shot(0, 42, [dict(card)])]) == 0      # nothing to move to
