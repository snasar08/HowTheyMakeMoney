"""Dec 12 w36: world process gaps (camera in view at every line length, real crayon / bottle parts, picture overrides warn, nearest parts)."""
import copy
import glob
import json
import random
import re
from pathlib import Path

from pipeline import toon, world_format as wf
from pipeline.lint import lint

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = sorted(glob.glob(str(ROOT / "content" / "scripts" / "2[0-9][0-9]-world-*.json")))


def _script(n: str) -> dict:
    return json.loads(Path(next(p for p in SCRIPTS if Path(p).name.startswith(n))).read_text(encoding="utf-8"))


def test_transition_keeps_a_piece_in_view_at_every_line_length():
    for p in SCRIPTS:
        base = wf.world_lines(toon.make_plan(json.loads(Path(p).read_text(encoding="utf-8"))))
        for trial in range(25):
            rnd, lines, a = random.Random(trial), copy.deepcopy(base), 0
            for ln in lines:
                ln["n"], ln["a"] = rnd.randint(30, 150), a
                a += ln["n"]
            bad = [b for b in wf.check_world(lines, wf.camera_track(lines, a)) if "no set-piece in view" in b]
            assert not bad, (Path(p).name, trial, [ln["n"] for ln in lines], bad[:2])


def test_crayon_and_bottle_are_real_parts():
    src = (ROOT / "toon" / "src" / "videos" / "afterhour" / "worldpic.ts").read_text(encoding="utf-8")
    for nm in ("crayon", "bottle"):
        assert nm in wf.PROP_NAMES and re.search(r"\n  " + nm + r": \(c, k\)", src) and nm in wf.PROP_CM
    assert "crayon: 1.0" in src and "bottle: 1.24" in src
    for n, prop in (("235", "crayon"), ("236", "bottle")):
        s = _script(n)
        assert s["brand"]["props"] == [prop] and wf.missing_parts(s) == []
        assert wf.world_theme(s)["prop"] == prop


def test_orbit_override_warns_and_shows_the_named_prop():
    s = _script("235")
    lines = wf.world_lines(toon.make_plan(s))
    ln = lines[2]
    assert ln["orbit"] and ln["was"] == "line" and ln["named"] == "crayon"
    warns = wf.world_warnings(s)
    assert any("row of crayons stretching away" in w and "ROW OF CRAYONS" in w for w in warns)
    err, warn = lint(s)
    assert not err and any("was replaced by the orbit view" in w for w in warn)


def test_unnamed_thing_in_orbit_view_warns_it_is_not_drawn():
    s = _script("233")
    assert any("'rocket'" in w and "NOT drawn" in w for w in wf.world_warnings(s))


def test_missing_prop_lists_nearest_parts():
    s = copy.deepcopy(_script("235"))
    s["brand"]["props"] = ["crayonn"]
    err = wf.lint_world(s)
    assert any("MISSING" in e and "crayonn ~ crayon" in e for e in err)
    assert "bottle" in wf.nearest_parts("bottles") and wf.nearest_parts("zzzzqq")


def test_world_scripts_first_comment_picks_a_side():
    for p in [x for x in SCRIPTS if Path(x).name >= "230"]:      # (the older Dec 3-10 test scripts predate the rule)
        err, _ = lint(json.loads(Path(p).read_text(encoding="utf-8")))
        assert not [e for e in err if "first_comment" in e], p
