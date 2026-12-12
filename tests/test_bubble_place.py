"""Silent end-ask bubble: box + tail never touches the caption band [cap-60, cap+60] and stays above the Shorts bottom UI."""
import types

import pytest

from pipeline import fx, render

BOTTOM_UI = 1610   # the limit _silent_top uses


def _place(cap, img_h):
    me = types.SimpleNamespace(SILENT_SCALE=render.Renderer.SILENT_SCALE, _starts=[0.0], _caption_y=lambda a, b: cap)
    c = {"si": 0, "start": 0.0, "end": 5.0}
    top = render.Renderer._silent_top(me, c, img_h, 1000)
    box = img_h - int(round(46 * me.SILENT_SCALE))
    return top, box, img_h


@pytest.mark.parametrize("cap", [render.CAP_BASE, 1600, 1120])
@pytest.mark.parametrize("img_h", [200, 209 + 37, 330])   # one-line, two-line bubble images
def test_bubble_clear_of_caption(cap, img_h):
    top, box, h = _place(cap, img_h)
    bottom = top + h   # box + tail + shadow
    assert bottom <= cap - 60 or top >= cap + 60
    assert top + box <= BOTTOM_UI


def test_spelled_number_marks_both_words():
    w = "NINE BILLION DOLLARS FOR NOTHING".split()
    assert fx.hook_marks(w) >= {0, 1}
