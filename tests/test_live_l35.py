"""Dec 12 (L35): card plate sized for 6% at plan time, card_small / hero_tiny autofix by the measured value, parallel verify batches."""
import copy
import json
import os
from pathlib import Path

from pipeline import quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def test_live_card_w_grows_with_long_figure_lines():
    assert toon.live_card_w({"text": "WORLD NO. 1", "kind": "sign", "sub": "JANUARY 2019"}) == 1.85
    assert toon.live_card_w({"text": "1974", "kind": "flip", "sub": "NUMBER ONE"}) == 1.4
    assert toon.live_card_w({"text": "$34 MILLION", "kind": "screen", "sub": "FROM ENDORSEMENTS"}) == 1.4      # (a figure + word: a big number over the word)
    assert 1.4 < toon.live_card_w({"text": "ALMOST 400", "kind": "screen", "sub": "EXPERIMENTS"}) < 1.85


def test_card_small_autofix_uses_the_measured_share():
    shots = [{"a": 0, "n": 40, "cards": [{"text": "X", "w": 1.4}], "chars": [1]}]
    qg.autofix(shots, {"fails": [{"rule": "card_small", "shot": 0, "frame": 5, "detail": "card text is 5.0% of the frame height (< 6%)"}]}, {})
    assert shots[0]["cards"][0]["w"] >= 1.85


def test_verify_batches_candidates_and_keeps_the_first_clean(monkeypatch, tmp_path):
    from tests.test_live_l26 import _props
    monkeypatch.setenv("RENDER_SLOTS", "3")
    d = copy.deepcopy(_props("oprah"))
    shots = d["ah"]["shots"]
    pre = copy.deepcopy(shots)
    i = 9
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "repeated_shot", "shot": i, "frame": 1, "detail": "shot 9 looks like shot 1"}], "summary": {}}
    calls = []

    def judge(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset(), commit=True):
        calls.append(tag)
        n = int(tag.split("_")[1])
        return (n >= 2), ([] if n >= 2 else ["repeated_shot"]), 1.0
    monkeypatch.setattr(qg, "_verify_judge", judge)
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    notes = qg.verify_repeat_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {})
    assert any("repeats nothing" in n for n in notes), notes
    assert len(calls) >= 2 and not qg._PENDING


def test_gate_job_runs_without_the_idle_search():
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    assert not job.get("search")
