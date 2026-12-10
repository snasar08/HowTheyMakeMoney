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
    masks = [] if not mask else (list(mask) if isinstance(mask[0], (list, tuple)) else [mask])      # one rect or a list of rects (NDC)
    for mk in masks:
        W, H = k.shape[1], k.shape[0]
        x0, x1 = int(max(0, (min(mk[0], mk[2]) + 1) / 2 * W)), int(min(W, (max(mk[0], mk[2]) + 1) / 2 * W + 1))
        y0, y1 = int(max(0, (1 - max(mk[1], mk[3])) / 2 * H)), int(min(H, (1 - min(mk[1], mk[3])) / 2 * H + 1))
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


SAMPLE_GAP = 12          # Dec 9 (Nintendo tt51 tiles 21 / 22: ONE ending shot sampled twice showed the same picture, the cross-shot gate never compared a shot with itself): two probed frames of ONE shot at least 12 frames (0.4 s) apart ...


FROZEN_BOX = 0.08       # Dec 10 in-shot frozen: his box edges (NDC) / head centre + size moved less than this between the two samples = his pose and place did not change (measured: tt51 endings 0.025 / 0.045 frozen, a working hero 0.37)
FROZEN_HEAD = 0.03


WORK_MOTION = 0.18      # idle.ts IDLE_MIN: his hands / root / head travel at least this far (m, over 0.6 s) at BOTH samples = he is working


def hero_frozen(p1: dict | None, p2: dict | None) -> bool:
    """did the hero do nothing between two probes of ONE shot? Not frozen when (a) his box (limbs included) or head moved / changed size, or (b) he stands / sits and his hands keep working at both samples (the probe's wrist / root / head
    path >= WORK_MOTION: a typing or product-using hero barely changes his box). A WALKING hero must change place: walking on the spot (tt51's ending: pose walk, box unchanged) is frozen whatever his legs do.
    No box to judge by = frozen (the strict, old reading)."""
    b1, b2 = ((p1 or {}).get("hero") or {}).get("box"), ((p2 or {}).get("hero") or {}).get("box")
    if not b1 or not b2 or any(v is None for v in list(b1) + list(b2)):
        return True
    if max(abs(x - y) for x, y in zip(b1, b2)) > FROZEN_BOX:
        return False
    h1, h2 = (p1 or {}).get("head"), (p2 or {}).get("head")
    if h1 and h2 and max(abs(h1[k] - h2[k]) for k in ("cx", "cy", "r")) > FROZEN_HEAD:
        return False
    walking = "walk" in ((p1 or {}).get("pose"), (p2 or {}).get("pose"))
    m1, m2 = (p1 or {}).get("motion"), (p2 or {}).get("motion")
    if not walking and m1 is not None and m2 is not None and min(m1, m2) >= WORK_MOTION:
        return False
    return True


def repeated_samples(items, thresh: float = SSIM_MAX, gap: int = SAMPLE_GAP) -> list[dict]:
    """items: [(shot, [(frame, image_path, probe | None), ...], mask_rect_ndc | None), ...]. In-shot FROZEN (Dec 10, was "the same picture twice"): a shot probed at two frames >= `gap` apart whose pictures score SSIM > thresh
    (32x57 grayscale, card region blanked) AND whose hero did not change (pose / place: hero_frozen) is a shot where nothing happens: the ending of Nintendo tt51 was one held shot, sampled twice, the hero frozen.
    A hero who works in a held shot (his arms / body move) is a different picture of the same shot and passes. The threshold is unchanged."""
    fails = []
    for shot, fr, mask in items:
        pics = [(f, *_gray(p, mask), pr) for f, p, pr in sorted(fr, key=lambda x: x[0]) if p and Path(p).exists()]
        hit = None
        for i, (f1, a1, m1, p1) in enumerate(pics):
            for f2, a2, m2, p2 in pics[i + 1:]:
                sc = ssim(a1, a2, ~(m1 | m2)) if f2 - f1 >= gap else 0.0
                if sc > thresh and hero_frozen(p1, p2):
                    hit = (f1, f2, sc)
                    break
            if hit:
                break
        if hit:
            fails.append({"rule": "repeated_shot", "shot": shot, "frame": hit[0], "detail": f"shot {shot} frames {hit[0]} and {hit[1]} show the same picture twice, frozen (SSIM {hit[2]:.2f} > {thresh}) and the hero did not move (nothing happens: push the camera or give him an action)"})
    return fails


ZONE_BG = 0.70           # Dec 9 (Nintendo tt51 tiles 5 / 6: the same card room, same size, the hero small at the left vs right; same_framing compares only head position): the BACKGROUND (frame minus the hero's box and the card) palette intersection (hue 12 x sat 3 x val 3) above this ...
ZONE_SIZE = 0.10         # ... AND the head size within 10% ...
ZONE_ANG = 15.0          # ... AND his facing within 15 degrees ...
ZONE_LOOKBACK = 4        # ... within the previous 4 shots = the same zone + size class + facing. Calibrated on tt51: the card-room pair 0.73; every other pair of a similar size 0.50 or less except two close-ups against the red wall (0.94)


def same_zone(items, thresh: float = ZONE_BG, lookback: int = ZONE_LOOKBACK) -> list[dict]:
    """items: [(shot, image_path, masks_ndc (card + hero box) | None, head_r, face_angle_deg | None), ...] in playing order (hero shots only)."""
    import numpy as np
    pics = [(it[0], _palette(it[1], it[2]), float(it[3]), it[4]) for it in items if it[1] and Path(it[1]).exists() and it[3]]
    fails = []
    for n, (sh, a, r, ang) in enumerate(pics):
        for pj, b, r2, ang2 in pics[max(0, n - lookback):n]:
            if abs(r - r2) / max(r, r2, 1e-6) > ZONE_SIZE or (ang is not None and ang2 is not None and abs(ang - ang2) > ZONE_ANG):
                continue
            s = float(np.minimum(a, b).sum())
            if s > thresh:
                fails.append({"rule": "same_zone", "shot": sh, "frame": None, "detail": f"same background zone, size class and facing as shot {pj}: background palette {s:.2f} > {thresh}, head size {r:.2f} vs {r2:.2f}, facing {ang} vs {ang2} deg"})
                break
    return fails
