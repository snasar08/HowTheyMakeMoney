"""Near-repeat shot detector (pixel check). SELF-CONTAINED (numpy + PIL only) so every style's gate can import it unchanged.

Spec (Sam / Dec 7): downscale each shot's middle frame to 32x57 grayscale and compare it with the previous 2 shots; SSIM (global-statistics form, see ssim()) above SSIM_MAX = "repeated_shot".

    from pipeline.repeat_check import repeated_shots
    fails = repeated_shots([(shot_id, "path/to/middle_frame.jpg", optional_mask_rect_ndc, optional_group), ...])      # shots in playing order
    -> [{"rule": "repeated_shot", "shot": 6, "frame": None, "detail": "..."}]

The optional group (a WORLD / BUILD "line": one sentence = one picture) limits the comparison to shots of the same group: across groups the picture changes by construction (another set-piece, another caption) while the sky / ground gradient of a
wide shot always correlates, so a cross-group score is noise. The optional mask rect ([x0, y0, x1, y1] in NDC, e.g. the caption pill that stays identical across a line) is blanked in both pictures so a shared caption cannot make two different pictures look alike.
"""
from __future__ import annotations

from pathlib import Path

SIZE = (32, 57)          # width x height of the comparison picture (9:16)
SSIM_MAX = 0.45          # above this = the same picture twice. Sam's spec said 0.85 (windowed SSIM); calibrated on the LEGO sheet (lego4): the known near-repeat (truck + hero, act vs insert) scores 0.50, the most similar pair of clearly different shots 0.37, all others <= 0.32
LOOKBACK = 2             # compared with the previous 2 shots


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


def repeated_shots(items, thresh: float = SSIM_MAX, lookback: int = LOOKBACK) -> list[dict]:
    """items: [(shot, image_path, mask_rect_ndc | None, group | None), ...] in playing order (the 3rd and 4th elements are optional). Returns the repeated_shot fails."""
    pics = []
    for it in items:
        shot, path = it[0], it[1]
        mask = it[2] if len(it) > 2 else None
        grp = it[3] if len(it) > 3 else None
        if path and Path(path).exists():
            pics.append((shot, *_gray(path, mask), grp))
    fails = []
    for n, (sh, a, ma, ga) in enumerate(pics):
        for pj, b, mb, gb in pics[max(0, n - lookback):n]:
            if ga is not None and gb is not None and ga != gb:
                continue
            s = ssim(a, b, ~(ma | mb))
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"looks like shot {pj}: SSIM {s:.2f} > {thresh} (32x57 grayscale middle frames)"})
                break
    return fails


INSERT_SSIM_MAX = 0.70   # insert vs EVERY earlier insert, compared on the PRODUCT crop (32x32 grayscale, product box + 10%): whole inserts all share the same white floor / red wall (0.5-0.8), the crop does not. Calibrated on Nintendo tt48: the Famicom insert vs the "870M+" insert (same picture) 0.76, the most similar pair of different products 0.61


def _crop_gray(path, box):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("L")
    W, H = im.size
    w, h = box[2] - box[0], box[3] - box[1]
    x0, x1 = max(-1.0, box[0] - 0.1 * w), min(1.0, box[2] + 0.1 * w)
    y0, y1 = max(-1.0, box[1] - 0.1 * h), min(1.0, box[3] + 0.1 * h)
    c = im.crop((int((x0 + 1) / 2 * W), int((1 - y1) / 2 * H), max(int((x1 + 1) / 2 * W), int((x0 + 1) / 2 * W) + 2), max(int((1 - y0) / 2 * H), int((1 - y1) / 2 * H) + 2)))
    return np.asarray(c.resize((32, 32), Image.BILINEAR), dtype=np.float64)


def repeated_inserts(items, thresh: float = INSERT_SSIM_MAX) -> list[dict]:
    """items: [(shot, image_path, product_box_ndc), ...] of the INSERT shots in playing order; each is compared with every earlier insert."""
    pics = []
    for shot, path, box in items:
        if path and box and Path(path).exists():
            pics.append((shot, _crop_gray(path, box)))
    fails = []
    for n, (sh, a) in enumerate(pics):
        for pj, b in pics[:n]:
            s = ssim(a, b)
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"insert looks like the earlier insert of shot {pj}: product-crop SSIM {s:.2f} > {thresh}"})
                break
    return fails


PALETTE_MAX = 0.45       # Dec 8 (Nintendo tt50, shots 1-3: the same street door three times, whole-frame SSIM 0.04-0.34 so repeated_shot missed it): histogram intersection of the two frames' colours (hue 12 x saturation 3 x value 3, card region blanked)
PALETTE_LOOKBACK = 3     # above this = the same set + the same prop again. The luma SSIM above compares WHERE things sit, so a door / hero that moved scores low; the palette does not care where. Used only for shots of ONE set with ONE landmark (the outside street / town door), never for room shots (they share the red room by design: same_framing judges those)


def _palette(path, mask=None):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGB").resize((54, 96), Image.BILINEAR)
    a = np.asarray(im.convert("HSV"), dtype=np.float64)
    k = ((a[..., 0] / 256 * 12).astype(int) % 12) * 9 + (a[..., 1] / 256 * 3).astype(int) * 3 + (a[..., 2] / 256 * 3).astype(int)
    ok = np.ones(k.shape, dtype=bool)
    if mask:
        W, H = k.shape[1], k.shape[0]
        x0, x1 = int(max(0, (min(mask[0], mask[2]) + 1) / 2 * W)), int(min(W, (max(mask[0], mask[2]) + 1) / 2 * W + 1))
        y0, y1 = int(max(0, (1 - max(mask[1], mask[3])) / 2 * H)), int(min(H, (1 - min(mask[1], mask[3])) / 2 * H + 1))
        ok[y0:y1, x0:x1] = False
    h = np.bincount(k[ok].ravel(), minlength=108).astype(np.float64)
    return h / max(1.0, h.sum())


def repeated_sets(items, thresh: float = PALETTE_MAX, lookback: int = PALETTE_LOOKBACK) -> list[dict]:
    """items: [(shot, image_path, mask_rect_ndc | None), ...] of the shots of ONE outside set in playing order (only these are passed). Each is compared with the previous `lookback` of them by colour-palette intersection."""
    import numpy as np
    pics = [(it[0], _palette(it[1], it[2] if len(it) > 2 else None)) for it in items if it[1] and Path(it[1]).exists()]
    fails = []
    for n, (sh, a) in enumerate(pics):
        for pj, b in pics[max(0, n - lookback):n]:
            if isinstance(sh, int) and isinstance(pj, int) and sh - pj > lookback:      # only shots that are close together in the reel (the opening door and the ending door are one street, far apart)
                continue
            s = float(np.minimum(a, b).sum())
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"same outside set and prop as shot {pj}: palette intersection {s:.2f} > {thresh}"})
                break
    return fails
