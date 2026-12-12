"""Dec 12 (H20): a repeat is a PAIR. cocoa230 shots 15 + 16 looked like shot 5 in every candidate; the search kept shot 5 (it passed alone) and ran out of candidates for 15 / 16. The joint stage gives the partner candidates and re-walks with it moved."""
from pathlib import Path

from pipeline import shot_search as ss


def _shot(look):
    return {"a": 0, "n": 30, "look": look, "act": {"kind": "hand_pour_mid", "arg": {}}}


class _Gate:
    """a picture 'group' = look // 10: two shots of one group repeat each other"""
    def kind(self, sh, probes):
        return "mid"

    def shot_fails(self, probes, sh, prefix):
        return []

    def repeat(self, i, rec, earlier):
        return (["repeated_shot"] if any(e["shot"]["look"] // 10 == rec["shot"]["look"] // 10 for e in earlier) else []), 0.0

    def partners(self, i, rec, earlier):
        return [e["i"] for e in earlier if e["shot"]["look"] // 10 == rec["shot"]["look"] // 10]


def _render(plan, shots, frames, prefix, scale):
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    for f in frames:
        Path(f"{prefix}{f}.jpg").write_bytes(b"x")
    return [{"f": f} for f in frames]


def _variants(shots, i, k, rnd):
    look = shots[i]["look"]
    if i == 2:
        return [dict(shots[i], look=look + 1), dict(shots[i], look=look + 2)]      # the same group: this shot alone has no way out
    if i == 0:
        return [dict(shots[i], look=look + 20)]      # the partner can leave the group
    return []


def test_the_earlier_shot_a_repeat_looks_like_moves(tmp_path):
    shots = [_shot(1), _shot(11), _shot(2)]
    rep = ss.search(shots, {}, _variants, _Gate(), render=_render, cache_dir=tmp_path, slots=1, log=lambda *_: None)
    assert rep["unresolved"] == [] and 0 in rep["changed"]
    assert shots[0]["look"] // 10 != shots[2]["look"] // 10


def test_a_partner_that_cannot_help_changes_nothing(tmp_path):
    shots = [_shot(1), _shot(11), _shot(2)]
    rep = ss.search(shots, {}, lambda s, i, k, r: _variants(s, i, k, r) if i == 2 else [], _Gate(), render=_render, cache_dir=tmp_path, slots=1, log=lambda *_: None)
    assert rep["unresolved"] == [2] and rep["changed"] == [] and shots[0]["look"] == 1
