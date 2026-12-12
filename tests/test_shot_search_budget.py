"""Dec 11: the HANDS shot search obeys a deadline (ported from BUILD): what cannot be afforded is not rendered, the best plan so far stays."""
import time

from pipeline import shot_search as ss


def _shot(n=30):
    return {"a": 0, "n": n, "act": {"kind": "hand_pour", "arg": {}}}


class _Gate:
    def kind(self, sh, probes):
        return "close"

    def shot_fails(self, probes, sh, prefix):
        return []

    def repeat(self, i, rec, earlier):
        return [], 0.0


def _render(plan, shots, frames, prefix, scale):
    from pathlib import Path
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    for f in frames:
        Path(f"{prefix}{f}.jpg").write_bytes(b"x")
    return [{"f": f} for f in frames]


def test_expired_deadline_renders_nothing_and_says_why(tmp_path):
    shots = [_shot(30), _shot(50)]
    var = lambda s, i, k, r: [dict(s[i], n=s[i]["n"] + 1)]  # noqa: E731
    rep = ss.search(shots, {}, var, _Gate(), render=_render, cache_dir=tmp_path, slots=1, deadline=time.time() - 1, confirm_frames=10)
    assert rep["renders"] == 0 and "deadline" in rep.get("stopped", "")


def test_open_deadline_renders_everything(tmp_path):
    shots = [_shot(30), _shot(50)]
    var = lambda s, i, k, r: [dict(s[i], n=s[i]["n"] + 1)]  # noqa: E731
    rep = ss.search(shots, {}, var, _Gate(), render=_render, cache_dir=tmp_path, slots=1, deadline=time.time() + 3600, confirm_frames=4)
    assert rep["renders"] == 2 and not rep.get("stopped") and rep["failed"] == 0      # H19: round 0 draws the planner's own picks only, nothing failed so no variant is paid


class _FailFirst(_Gate):
    """the planner's pick of shot 1 fails (n == 50), every variant (n != 50) passes"""

    def shot_fails(self, probes, sh, prefix):
        return [{"rule": "repeated_shot"}] if sh["n"] == 50 else []


def test_variants_are_rendered_only_for_the_shots_that_fail(tmp_path):
    shots = [_shot(30), _shot(50), _shot(70)]
    var = lambda s, i, k, r: [dict(s[i], n=s[i]["n"] + 1)]  # noqa: E731
    rep = ss.search(shots, {}, var, _FailFirst(), render=_render, cache_dir=tmp_path, slots=1, deadline=time.time() + 3600, confirm_frames=4)
    assert rep["renders"] == 4 and rep["changed"] == [1] and not rep["unresolved"]      # 3 own picks + the 1 variant of the failing shot (the old round 0 drew 6)
    assert shots[1]["n"] == 51
