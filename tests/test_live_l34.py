"""Dec 12 (L34): named tennis / signing props, no explicit pull-back camera in the LIVE room, planner repairs that are not blocked by an old idle cut, a late card move, a time share for the gate rounds."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
ACTS = ROOT / "toon" / "src" / "videos" / "afterhour" / "acts"


def _props(name: str) -> dict:
    return json.loads((ROOT / "ci" / "gate_props" / f"{name}.json").read_text(encoding="utf-8"))


def test_tennis_and_signing_props_are_named_things():
    s2, s3, dl = (ACTS / "sports2.ts").read_text(encoding="utf-8"), (ACTS / "sports3.ts").read_text(encoding="utf-8"), (ACTS / "daily.ts").read_text(encoding="utf-8")
    assert 'g.name = "tennis racket"' in s2 and 'net.name = "tennis net"' in s2 and 'm.name = "ball"' in s2
    assert 'net.name = "tennis net"' in s3
    assert 'board.name = "contract clipboard"' in dl and 'pen.name = "signing pen"' in dl
    assert "userData.noOcc = true" in dl.split("sign_contract: {")[1].split("drive_car:")[0]


def test_live_gate_props_have_no_fixed_pull_back_camera():
    for r in ("messi", "osaka", "dolly", "kelly"):
        assert not [i for i, s in enumerate(_props(r)["ah"]["shots"]) if s.get("cam")], r


def test_gate_job_has_the_tuned_reels_and_a_search_share():
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    assert [r["name"] for r in job["reels"]] == ["messi", "osaka", "dolly", "kelly"]
    src = (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")
    assert "search_share" in src and "or 49) * 60" in src


def test_card_small_has_an_autofix_and_long_subs_split():
    shots = [{"a": 0, "n": 40, "cards": [{"text": "X", "w": 1.4}], "chars": [1]}]
    v = {"fails": [{"rule": "card_small", "shot": 0, "frame": 5, "detail": "5.3%"}]}
    qg.autofix(shots, v, {})
    assert shots[0]["cards"][0]["w"] > 1.4
    assert "bi > 0) lines.push(sw.slice(0, bi)" in (ROOT / "toon" / "src" / "videos" / "afterhour" / "cards.ts").read_text(encoding="utf-8")


def test_repair_cut_is_not_blocked_by_an_old_idle_cut():
    src = (ROOT / "pipeline" / "toon.py").read_text(encoding="utf-8")
    assert "bad0 = {q for q, x in enumerate(shots) if act_motion.bad(x)}" in src and "def live_idle_pics" in src
