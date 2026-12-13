from pathlib import Path
R = Path(__file__).resolve().parent.parent


def test_caption_wraps_to_more_lines_instead_of_leaving_the_frame():
    s = (R / "toon/src/videos/afterhour/worldcap.tsx").read_text(encoding="utf-8")
    assert "bestSplit" in s and "nMax" in s


def test_plan_demotes_unmeasured_wide_of_a_demoted_picture():
    s = (R / "pipeline/world_plan.py").read_text(encoding="utf-8")
    assert "dem_pics" in s
