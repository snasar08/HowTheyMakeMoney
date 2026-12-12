"""Dec 12 (B23): source-level guards for the B22 cloud findings (run 48980611711)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")


def test_eat_bite_is_not_looped_at_3_3_seconds():      # t % 3.3 restarted the take at the gate frames: food back on the plate, product_small 5
    line = next(x for x in BUILD.splitlines() if x.startswith("const LOOP:"))
    assert "eat_bite" not in line.split("//")[0]


def test_cut_ribbon_flutter_line_is_code_not_comment():      # the second ribbon half was swallowed by a // comment
    assert any(x.strip().startswith("rB.position.set(") for x in BUILD.splitlines())


def test_act_calibration_rewrites_its_template_for_every_row():      # act_motion.calibrate overwrites the file: row 2 found no example shot (B22 measured eat_bite only)
    src = (ROOT / "pipeline/calibrate_auto.py").read_text(encoding="utf-8")
    i = src.index('for row in need["acts"]:')
    assert "pj.write_text" in src[i:i + 400]


def test_partner_lens_search_varies_the_hero_fraction():
    from pipeline import framing
    import inspect
    assert "0.34" in inspect.getsource(framing.lens_keeping_partner)


def test_table_top_is_thick_enough_not_to_be_a_slab():
    src = (ROOT / "toon/src/videos/afterhour/signs.ts").read_text(encoding="utf-8")
    assert "box(g, 1.7, 0.22, 0.8," in src
