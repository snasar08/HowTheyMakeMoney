"""Dec 10: the repeat gate compares the whole picture of inserts too (surface + backdrop), calibrated on tea12's ten consecutive inserts (all on the green checker top with the red booth)."""
from pathlib import Path

from PIL import Image

from pipeline.repeat_check import SETUP_WINDOW, repeated_insert_setups

SHOTS = [0, 2, 4, 6, 8, 10, 11, 13, 14, 16, 17]       # the insert shots of the tea12 sheet, one 34x60 tile each


def _tiles(tmp_path):
    st = Image.open(Path(__file__).parent / "data" / "tea12_inserts.png").convert("RGB")
    out = []
    for k, sh in enumerate(SHOTS):
        p = tmp_path / f"i{sh}.png"
        st.crop((k * 34, 0, k * 34 + 34, 60)).save(p)
        out.append((sh, str(p)))
    return out


def test_tea12_consecutive_inserts_are_flagged(tmp_path):
    fails = repeated_insert_setups(_tiles(tmp_path))
    got = {f["shot"] for f in fails}
    assert len(got) >= 7, got                       # tea12: nearly every insert looks like one of the inserts just before it
    assert all(f["rule"] == "repeated_shot" for f in fails)


def test_far_apart_inserts_and_different_looks_pass(tmp_path):
    tiles = _tiles(tmp_path)
    assert repeated_insert_setups(tiles, window=1) == []          # a window of 1 compares nothing
    red = tmp_path / "red.png"; Image.new("RGB", (34, 60), (200, 30, 30)).save(red)
    blue = tmp_path / "blue.png"; Image.new("RGB", (34, 60), (30, 30, 200)).save(blue)
    assert repeated_insert_setups([(0, str(red)), (2, str(blue))]) == []
    assert repeated_insert_setups([(0, str(red)), (SETUP_WINDOW, str(red))]) == []       # the same look again after the window is allowed
    assert repeated_insert_setups([(0, str(red)), (2, str(red))])
