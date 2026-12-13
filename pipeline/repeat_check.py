"""Near-repeat shot detector (pixel check). SELF-CONTAINED (numpy + PIL only) so every style's gate can import it unchanged.

Spec (Sam / Dec 7, round 7): downscale each shot's middle frame to 32x57 grayscale and compare it with EVERY earlier shot of the reel (not only the previous 2, not only the same line); SSIM (global-statistics form, see ssim()) above SSIM_MAX = "repeated_shot".

    from pipeline.repeat_check import repeated_shots
    fails = repeated_shots([(shot_id, "path/to/middle_frame.jpg", optional_mask_rect_ndc, optional_group), ...])      # shots in playing order
    -> [{"rule": "repeated_shot", "shot": 6, "frame": None, "detail": "..."}]

The optional group element of an item is ignored (kept so older callers still work): a picture that returns later in the reel is a repeat whatever line it belongs to. The optional mask rect ([x0, y0, x1, y1] in NDC, e.g. the caption pill that stays identical across a line) is blanked in both pictures so a shared caption cannot make two different pictures look alike.
"""
from __future__ import annotations

from pathlib import Path

SIZE = (32, 57)          # width x height of the comparison picture (9:16)
SSIM_MAX = 0.45          # above this = the same picture twice. Sam's spec said 0.85 (windowed SSIM). Re-calibrated on the LEGO sheet lego6 against EVERY earlier shot: the three near-identical tower wides (shots 1, 10, 16) score 0.84 (1/10), 0.64 (10/16), 0.63 (1/16) and fail; a high-pass / row-mean variant of the metric would have let 10/16 and 1/16 through (0.2), so the plain grayscale form stays
LOOKBACK = None          # None = every earlier shot of the reel


def _gray(path, mask=None):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("L").resize(SIZE, Image.BILINEAR)
    a = np.asarray(im, dtype=np.float64)
    m = np.zeros(a.shape, dtype=bool)
    if mask:
        W, H = SIZE
        x0, x1 = int(max(0, (min(mask[0], mask[2]) + 1) / 2 * W)), int(min(W, (max(mask[0], mask[2]) + 1) / 2 * W + 1))
        y0, y1 = int(max(0, (1 - max(mask[1], mask[3])) / 2 * H)), int(min(H, (1 - min(mask[1], mask[3])) / 2 * H + 1))
        m[y0:y1, x0:x1] = True
    return a, m


def ssim(a, b, valid=None) -> float:
    """SSIM of two equally sized grayscale arrays (0..255) from the GLOBAL statistics of the picture (one window = the whole 32x57 frame, masked pixels left out).
    Windowed SSIM on a 32x57 picture is dominated by pixel-level structure (a hero shifted by 3 px scored 0.26); the global form measures the shared layout / tone, which is what 'the same picture twice' means."""
    import numpy as np
    v = np.ones(a.shape, dtype=bool) if valid is None else valid
    if v.sum() < 50:
        return 0.0
    x, y = a[v], b[v]
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mx, my = x.mean(), y.mean()
    cv = ((x - mx) * (y - my)).mean()
    return float(((2 * mx * my + c1) * (2 * cv + c2)) / ((mx ** 2 + my ** 2 + c1) * (x.var() + y.var() + c2)))


LAST_SCORES: dict = {}      # shot -> (best SSIM against the earlier shots, that shot) of the last repeated_shots() call


def repeated_shots(items, thresh: float = SSIM_MAX, lookback=LOOKBACK) -> list[dict]:
    """items: [(shot, image_path, mask_rect_ndc | None, group | None), ...] in playing order (the 3rd and 4th elements are optional). Every shot is compared with every earlier shot. Returns the repeated_shot fails."""
    pics = []
    for it in items:
        shot, path = it[0], it[1]
        mask = it[2] if len(it) > 2 else None
        grp = it[3] if len(it) > 3 else None
        if path and Path(path).exists():
            pics.append((shot, *_gray(path, mask), grp))
    fails = []
    LAST_SCORES.clear()
    for n, (sh, a, ma, ga) in enumerate(pics):
        hit = False
        for pj, b, mb, gb in (pics[:n] if lookback is None else pics[max(0, n - lookback):n]):
            s = ssim(a, b, ~(ma | mb))
            if s > LAST_SCORES.get(sh, (-1.0, None))[0]:
                LAST_SCORES[sh] = (round(s, 2), pj)      # Dec 11 (w7): the best SSIM of every shot against the earlier ones, logged in gates.json (summary.ssim_best): the plan-time PX_MAX is calibrated against it
            if s > thresh and not hit:
                hit = True
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"looks like shot {pj}: SSIM {s:.2f} > {thresh} (32x57 grayscale middle frames, compared with every earlier shot)"})
    return fails


def decode_px(s: str | None):
    """the plan-time picture (Ah.tsx planProbe, logged as PLANPIX): 32 x 57 luma characters (chr(33 + 90 * luma / 255)), top row first -> float array 0..255, or None"""
    import numpy as np
    if not s or len(s) != SIZE[0] * SIZE[1]:
        return None
    return (np.frombuffer(s.encode("latin-1"), dtype=np.uint8).astype(np.float64) - 33).reshape(SIZE[1], SIZE[0]) * (255.0 / 90.0)


def mask_of(rect):
    """boolean mask of the caption rect (NDC x0, y0, x1, y1), blanked in both pictures like _gray does"""
    import numpy as np
    m = np.zeros((SIZE[1], SIZE[0]), dtype=bool)
    if rect:
        W, H = SIZE
        x0, x1 = int(max(0, (min(rect[0], rect[2]) + 1) / 2 * W)), int(min(W, (max(rect[0], rect[2]) + 1) / 2 * W + 1))
        y0, y1 = int(max(0, (1 - max(rect[1], rect[3])) / 2 * H)), int(min(H, (1 - min(rect[1], rect[3])) / 2 * H + 1))
        m[y0:y1, x0:x1] = True
    return m


def ssim_px(a, ma, b, mb) -> float:
    """the gate's SSIM of two decoded pictures (decode_px) with their caption masks (mask_of)"""
    return ssim(a, b, ~(ma | mb))
