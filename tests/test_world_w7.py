"""Dec 11 WORLD w7: the insert rig takes LIVE IT's look (thick shaded sleeve, wide cuff + band, big fists, the held item as wide as the gap between the hands), the logs carry the SSIM pairs PX_MAX is calibrated from."""
from pathlib import Path

from pipeline import repeat_check as rc, world_plan as wp
from tests.test_world_w5 import _px
from tests.test_world_plan import fake_probe, lego_props

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_insert_rig_has_the_live_it_parts():
    for part in ("forearm_sleeve", "forearm_cuff", "forearm_band", "forearm_hand", "forearm_thumb", "forearm_ink"):
        assert part in SRC
    assert "vertexColors: true" in SRC      # the sleeve is shaded in bands, never one flat colour
    assert "new THREE.CylinderGeometry(0.2, 0.135, 1, 24)" in SRC      # a thick sleeve (the old 0.125 / 0.075 strips read as light beams)
    assert "0.76 / Math.max(0.05, x1 - x0)" in SRC      # the held item is fitted to the gap between the hands, absolutely each frame


def test_repeat_check_logs_the_best_ssim_of_every_shot(tmp_path):
    from PIL import Image
    import numpy as np
    rng = np.random.default_rng(1)
    items = []
    base = rng.integers(0, 255, (57 * 4, 32 * 4), dtype=np.uint8)
    for i, noise in enumerate((0, 0, 255)):
        a = base if noise == 0 else rng.integers(0, 255, base.shape, dtype=np.uint8)
        p = tmp_path / f"{i}.png"
        Image.fromarray(a).save(p)
        items.append((i, str(p), None, None))
    fails = rc.repeated_shots(items)
    assert [f["shot"] for f in fails] == [1]
    assert rc.LAST_SCORES[1][1] == 0 and rc.LAST_SCORES[1][0] > 0.9 and 2 in rc.LAST_SCORES


def test_planner_reports_a_px_score_for_every_shot():
    props = lego_props()

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                p["px"] = _px(c["comp"]["h"], c["comp"]["pos"])
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert rep["px_scores"] and all(-1.0 <= v[0] <= 1.0 and (v[1] is None or isinstance(v[1], int)) for v in rep["px_scores"].values())
