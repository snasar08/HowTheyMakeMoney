"""Dec 2 (1000-view jail): silent end ask, voice lines without the spoken ask, the yellow number in the plain hook,
and the stayed/shares summary in retention.md."""
import json
from pathlib import Path

from pipeline import fx, retention, render, voice_prepass

ROOT = Path(__file__).resolve().parent.parent


def _script():
    return json.loads((ROOT / "content/scripts/170-famous-josh-allen.json").read_text(encoding="utf-8"))


def test_silent_is_default():
    assert render.CTA_MODE == "silent"


def test_voice_lines_skip_spoken_ask(monkeypatch):
    s = _script()
    monkeypatch.delenv("CTA_MODE", raising=False)
    lines = [x for x in voice_prepass.lines_for(s) if x.strip()]
    assert s["cta"] not in lines and s["loop"] in lines
    monkeypatch.setenv("CTA_MODE", "spoken")
    assert any(s["cta"].split()[0] in x for x in voice_prepass.lines_for(s))


def test_plain_hook_keeps_number_yellow():
    w = "FROM ZERO SCHOLARSHIP OFFERS TO $330 MILLION".split()
    marks = fx.hook_marks(w)
    plain = {i for i in marks if any(ch.isdigit() for ch in w[i]) or w[i].strip(".,!?:;\"'()") in fx._SCALE}
    assert [w[i] for i in sorted(plain)] == ["$330", "MILLION"]


def test_retention_summary():
    rows = [{"stayed_pct": 55.0, "drop_at_pct": 90, "shares": 0}, {"stayed_pct": 65.0, "drop_at_pct": 20, "shares": 2},
            {"stayed_pct": 60.0, "drop_at_pct": 85, "shares": 1}]
    line = retention.summary_lines(rows)[0]
    assert "median 60.0%" in line and "2 of 3" in line and "Shares: 3" in line
    assert retention.summary_lines([{"views": 3}]) == []
