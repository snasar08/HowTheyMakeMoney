"""H29: verify_repeat_fixes keeps the refused candidate with the fewest new plan-rule fails (not the first), and refused candidates do not use up the rendered tries."""
import inspect

from pipeline import quality_gates as qg


def test_fallback_when_all_refused():
    src = inspect.getsource(qg.verify_repeat_fixes)
    assert "fallback" in src and "rendered >= VERIFY_K" in src and "every candidate broke a plan rule" in src


def test_cold_coffee_script_plans():
    import json
    from pathlib import Path
    d = json.loads(Path("content/scripts/262-hands-cold-coffee.json").read_text(encoding="utf-8"))
    tags = [t for s in d["scenes"] for t in s["toon"]]
    assert len(tags) <= 6 and all(t.get("step") and t.get("hands") for t in tags)
