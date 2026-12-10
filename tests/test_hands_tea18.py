"""Dec 10 (HANDS-ON cloud run on tea18 / hands2 / hands3): process fixes behind the new fails."""
import json
from pathlib import Path

from pipeline import hands, hands_look

ROOT = Path(__file__).resolve().parent.parent


def _script(slug):
    return json.loads(next((ROOT / "content/scripts").glob(f"{slug}-*.json")).read_text(encoding="utf-8"))


def test_recipe_vessel_is_the_served_mug_or_cup():
    assert hands.hands_theme(_script("229"))["vessel"] == "cup"
    assert hands.hands_theme(_script("230"))["vessel"] == "mug"
    act = hands.act_for({"step": "pour", "hands": "chocolate syrup", "text": "Pour in a swirl of chocolate syrup."}, hands.hands_theme(_script("230")))
    assert act["arg"]["vessel"] == "mug"


def test_a_pour_result_never_looks_from_the_handle_side():
    ok = [v for v in hands.MID_VIEWS if hands.pour_side_ok(v)]
    assert ok and len(ok) < len(hands.MID_VIEWS)
    assert not hands.pour_side_ok("actmidOr") and not hands.pour_side_ok("actmidNr") and not hands.pour_side_ok("actmidPr")


def test_look_table_goes_stale_when_the_insert_camera_code_changes(monkeypatch, tmp_path):
    h0 = hands_look.source_hash()
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8").replace("\r\n", "\n")
    a = src.index("const zoomV =")
    fake = tmp_path / "Ah.tsx"
    fake.write_text(src[:a] + src[a:].replace("a.arg!.dolly as number", "1", 1), encoding="utf-8")
    monkeypatch.setattr(hands_look, "CAM_SRC", fake)
    assert hands_look.source_hash() != h0
