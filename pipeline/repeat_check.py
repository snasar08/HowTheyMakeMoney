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
    for n, (sh, a, ma, ga) in enumerate(pics):
        for pj, b, mb, gb in (pics[:n] if lookback is None else pics[max(0, n - lookback):n]):
            s = ssim(a, b, ~(ma | mb))
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"looks like shot {pj}: SSIM {s:.2f} > {thresh} (32x57 grayscale middle frames, compared with every earlier shot)"})
                break
    return fails


INSERT_SSIM_MAX = 0.45    # insert vs EVERY earlier insert on the object crop (32x32 grayscale, object box + 10%): Sam Dec 8 asked for the same 0.45 as the whole-picture check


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
    """items: [(shot, image_path, object_box_ndc), ...] of the INSERT shots in playing order; each is compared with EVERY earlier insert on the object's own crop (ported from BUILD 800b365)."""
    pics = []
    for shot, path, box in items:
        if path and box and Path(path).exists():
            pics.append((shot, _crop_gray(path, box)))
    fails = []
    for n, (sh, a) in enumerate(pics):
        for pj, b in pics[:n]:
            s = ssim(a, b)
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"insert looks like the earlier insert of shot {pj}: object-crop SSIM {s:.2f} > {thresh}"})
                break
    return fails


# Dec 9 (tea8 inserts 1/3/5: the same cup on its saucer three times, and repeated_inserts said 0.43 / 0.25 / 0.27 < 0.45). WHY it missed: the crop was compared as 32x32 GRAYSCALE with a global SSIM, so the
# backdrop tone behind the object (dark green / olive / beige) and the cup's turned handle moved the score, not the object (a palette histogram was tried too: 0.31-0.60 for the same cup, the brand colours also
# sit in the backdrops). What does not change with the backdrop, the camera or the turn is the object's REAL size: the probe measures its world box (wsize x, y, z, metres). Two inserts whose object has the same
# height (within OBJ_HEIGHT_TOL) and the same larger horizontal extent (within OBJ_WIDTH_TOL) show the same object again (cup 0.159 m x3, tea box 0.257 m x2, note 0.21 m x2 in tea8).
OBJ_HEIGHT_TOL = 0.05
OBJ_WIDTH_TOL = 0.25


def repeated_objects(items, h_tol: float = OBJ_HEIGHT_TOL, w_tol: float = OBJ_WIDTH_TOL) -> list[dict]:
    """items: [(shot, object_world_size_xyz) or (shot, act_kind, object_world_size_xyz), ...] of the INSERT shots in playing order. An insert of the same act kind (when given) whose object has the same height and about the same width as an earlier insert's shows the same object again (two DIFFERENT objects can share a height by chance)."""
    sizes = [(it[0], float(it[-1][1]), max(float(it[-1][0]), float(it[-1][2])), it[1] if len(it) == 3 else None) for it in items if it[-1] and len(it[-1]) == 3 and it[-1][1]]
    fails = []
    for n, (sh, ha, wa, ka) in enumerate(sizes):
        for pj, hb, wb, kb in sizes[:n]:
            if ka != kb:
                continue
            if abs(ha - hb) / max(ha, hb) <= h_tol and abs(wa - wb) / max(wa, wb, 1e-6) <= w_tol:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"insert shows the same object as the earlier insert of shot {pj} (height {ha:.3f} / {hb:.3f} m, width {wa:.2f} / {wb:.2f} m): show another object or another hand step"})
                break
    return fails


# Dec 10 (tea12: ten inserts on the same green-checker table with the same red booth behind, and repeated_inserts / repeated_objects passed): those two compare the OBJECT, not the picture around it. The look of an insert is its
# surface + backdrop, which a coarse colour histogram of the whole frame captures (what does not change when the object / hands move): 8x8x8 RGB bins of a 34x60 picture, histogram intersection (4 bins per channel was too coarse: the cream surfaces all fell in one bin). tea12's ten consecutive insert
# pairs score 0.60-0.72 (checker mat + red booth every time); the Dec 10 inserts (own surface + place each) score 0.44-0.65. Two inserts less than SETUP_WINDOW shots apart above SETUP_MAX are the same picture.
SETUP_MAX = 0.62
SETUP_WINDOW = 4


def _hist(path):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB").resize((34, 60), Image.BILINEAR)).reshape(-1, 3) // 32
    h = np.bincount(a[:, 0] * 64 + a[:, 1] * 8 + a[:, 2], minlength=512).astype(float)
    return h / h.sum()


def setup_similarity(a, b) -> float:
    """Histogram intersection of two _hist() vectors (1.0 = the same colours in the same amounts)."""
    import numpy as np
    return float(np.minimum(a, b).sum())


def repeated_insert_setups(items, thresh: float = SETUP_MAX, window: int = SETUP_WINDOW) -> list[dict]:
    """items: [(shot, image_path or a _hist vector), ...] of the INSERT shots in playing order. An insert whose whole picture (surface + backdrop colours) matches an earlier insert fewer than `window` shots before it is a repeated picture."""
    pics = []
    for shot, src in items:
        if hasattr(src, "shape"):
            pics.append((shot, src))
        elif src and Path(src).exists():
            pics.append((shot, _hist(src)))
    fails = []
    for n, (sh, a) in enumerate(pics):
        for pj, b in pics[:n]:
            if sh - pj >= window:
                continue
            s = setup_similarity(a, b)
            if s > thresh:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"insert has the same surface + backdrop as the insert of shot {pj} {sh - pj} shots earlier: colour-histogram intersection {s:.2f} > {thresh}"})
                break
    return fails


# Dec 11 (tea24: the coordinator's eye check of the sheet found him standing at the green counter in profile at the same angle and size in 5 mids; every pixel rule passed). WHY the gate missed it: repeated_shots compares the
# probed frame as a 32x57 grayscale (SSIM 0.26-0.40 for those pairs: the hero shifts a few pixels and the background differs in tone), same_framing compares only the 3 mids before and keeps his head's SIGN (a camera on the
# other side of the table draws the SAME picture mirrored: cx +0.14 vs -0.14 counted as 0.28 apart), and nothing looked at the camera's height or the table class. A picture of him is the same when, MIRROR-FOLDED, his head
# box (|cx|, cy, r), the camera's elevation above the work and the table class (rect / round / L) all agree: every mid against EVERY earlier mid (not 3).
COMP_DX, COMP_DY, COMP_DR, COMP_DEL = 0.25, 0.20, 0.15, 8.0


def comp_dist(a: tuple, b: tuple) -> float:
    """a, b = (cx, cy, r, camera elevation deg, table class). In units of the windows: <= 1 = the same picture of him (mirrored sides folded); a different table class = 9 (a round table is not the counter)."""
    if a[4] != b[4]:
        return 9.0
    return max(abs(abs(a[0]) - abs(b[0])) / COMP_DX, abs(a[1] - b[1]) / COMP_DY, abs(a[2] - b[2]) / max(a[2], b[2], 1e-6) / COMP_DR, abs(a[3] - b[3]) / COMP_DEL)


def repeated_compositions(rows, margin: float = 1.0) -> list[dict]:
    """rows: [(shot, (cx, cy, r, elevation, table_class)), ...] of the shots that show him (not inserts) in playing order. Every shot is compared with EVERY earlier one (comp_dist, mirror-folded)."""
    fails = []
    for n, (sh, a) in enumerate(rows):
        for pj, b in rows[:n]:
            d = comp_dist(a, b)
            if d <= margin:
                fails.append({"rule": "repeated_shot", "shot": sh, "frame": None, "detail": f"same composition as shot {pj} (looks like shot {pj}): his head box {tuple(round(x, 2) for x in a[:3])} vs {tuple(round(x, 2) for x in b[:3])} mirror-folded, camera {a[3]:.0f} vs {b[3]:.0f} deg up, the same {a[4]} table: another size, height, side or table"})
                break
    return fails
