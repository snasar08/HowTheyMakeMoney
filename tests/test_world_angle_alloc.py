"""Dec 16 joint per-line angle allocation (toon/src/videos/afterhour/angleAlloc.ts): every same-class pair within 2 shots of a line is >= the aim apart (the gate wants quality_gates.YAW_APART = 25 deg),
as close to the requested view as possible; when no allocation reaches the aim the one with the LARGEST minimum gap is taken. Runs the real TS under deno / node (skipped without a runtime)."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.quality_gates import YAW_APART

ROOT = Path(__file__).resolve().parent.parent
RT = shutil.which("deno")
D = math.pi / 180


def run(parts, aim=None):
    arg = {"parts": parts}
    if aim is not None:
        arg["aim"] = aim
    r = subprocess.run([RT, "run", "-A", str(ROOT / "toon/scripts/alloc_check.ts"), json.dumps(arg)], capture_output=True, text=True, timeout=120, cwd=ROOT / "toon")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def cands(*degs):
    return [{"dd": i * 0.1, "yaw": d * D} for i, d in enumerate(degs)]


pytestmark = pytest.mark.skipif(RT is None, reason="needs deno")


def test_four_acts_in_a_row_all_pairs_within_two_are_apart():
    # the requested views are all within 10 degrees of each other; every act can swing to -40..+40 in 10 degree steps (his front window)
    grid = [0, -10, 10, -20, 20, -30, 30, -40, 40]
    parts = [{"cls": 1, "cands": cands(*[g + b for g in grid]) } for b in (0, 3, 6, 9)]
    o = run(parts)
    assert o["gap"] >= 28 * D - 1e-6, o
    ys = o["yaws"]
    for i in range(4):
        for j in range(i + 1, min(4, i + 3)):
            assert abs(ys[i] - ys[j]) >= YAW_APART


def test_keeps_the_requested_view_when_it_already_passes():
    parts = [{"cls": 2, "cands": cands(0, 5)}, {"cls": 1, "cands": cands(3, 40)}, {"cls": 2, "cands": cands(60, 5)}]
    o = run(parts)
    assert o["pick"] == [0, 0, 0]      # different classes stay put; the two wides are 60 deg apart


def test_inserts_are_exempt_and_other_class_does_not_count():
    parts = [{"cls": 1, "cands": cands(0, 40)}, {"cls": 0, "cands": cands(0)}, {"cls": 2, "cands": cands(2, 50)}]
    assert run(parts)["pick"] == [0, 0, 0]


def test_a_pair_two_apart_counts_with_an_insert_between():
    parts = [{"cls": 1, "cands": cands(0, 40)}, {"cls": 0, "cands": cands(0)}, {"cls": 1, "cands": cands(5, -30, 60)}]
    o = run(parts)
    assert o["gap"] >= 28 * D - 1e-6 and o["pick"][0] == 0      # the second act moves the least that clears 28 deg: -30 (35 apart) beats 60


def test_no_solution_takes_the_largest_minimum_gap():
    # act 1 can only be at 0 / 12 / 20 degrees from act 0 (fixed): the best reachable gap is 20
    parts = [{"cls": 1, "cands": cands(0)}, {"cls": 1, "cands": cands(4, 12, 20, 9)}]
    o = run(parts)
    assert o["pick"] == [0, 2] and abs(o["gap"] - 20 * D) < 1e-6


def test_wraps_round_the_circle():
    parts = [{"cls": 2, "cands": cands(175)}, {"cls": 2, "cands": cands(-175, -150)}]      # 10 deg apart through 180: swing to -150 (35 apart)
    o = run(parts)
    assert o["pick"] == [0, 1]


def test_a_single_shot_line_is_untouched():
    assert run([{"cls": 1, "cands": cands(0, 30)}])["pick"] == [0]
