"""B26: an act that IS people (staff_in designers) is drawn and kept in frame (act_people_hidden), a hero who never touches what the act works fails (hero_presenting, probe workGap)"""
import re
from pathlib import Path

from pipeline import framing, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
FAR = {"k": 1.4, "yaw": -0.25, "dy": 0.0, "dx": 0.0, "fr": 0.3}
NEAR = {"k": 0.6, "yaw": 0.4, "dy": 0.0, "dx": 0.5, "fr": 0.7}


def _shot(alt, kind="staff_in"):
    return {"a": 100, "n": 40, "t0": 0, "set": "buildroom", "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{"at": [0, 0, 0], "pose": "stand"}], "alt": alt, "view": "ms"}


def test_staff_in_is_a_people_act():
    assert "staff_in" in framing.ACT_PEOPLE and "staff_in" in toon.PARTNER_FREE_SUBS


def test_near_lens_hides_the_designers_and_fails():
    assert not framing.act_text_ok(_shot(NEAR))
    assert any(f["rule"] == "act_people_hidden" for f in qg.check_hero_acts([_shot(NEAR)]))


def test_designers_are_drawn_not_hidden_by_no_bystanders():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    seg = src[src.index("const staff_in"):src.index("/** cut_ribbon")]
    assert "userData.actPartner = true" in seg


def test_presenting_gate_reads_work_gap():
    p = {"shot": 0, "f": 10, "hero": {"fullH": 0.5, "hPct": 40}, "workGap": 0.9, "motion": 1.0}
    assert any(f["rule"] == "hero_presenting" for f in qg.check([p])["fails"])
    assert not any(f["rule"] == "hero_presenting" for f in qg.check([dict(p, workGap=0.1)])["fails"])
    cash = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert "userData.work = true" in cash and re.search(r"out\.workGap", (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8"))
