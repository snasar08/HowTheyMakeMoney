from pipeline import toon_director


def _sc(narr, toon):
    return {"narration": narr, "visual": {"type": "lowpoly"}, "toon": toon}


def test_extra_beat_does_not_shift_later_scenes():
    s = {"scenes": [_sc("One line here.", [{"act": "a", "card": "1"}, {"act": "b", "card": "2"}]),
                    _sc("Next line now.", [{"act": "c", "card": "3"}])]}
    got = toon_director.align_toon(s)
    assert [g["act"] for g in got] == ["a", "c"]
    assert got[1]["card"] == "3"


def test_missing_beat_repeats_without_card():
    s = {"scenes": [_sc("First line. Second line.", [{"act": "a", "card": "9", "things": ["x"]}])]}
    got = toon_director.align_toon(s)
    assert len(got) == 2 and got[1]["act"] == "a" and "card" not in got[1] and "things" not in got[1]
