"""Long-form film thumbnails: score every candidate, block the bad ones, keep the best (Sam, Dec 10: thumbnails are
"maybe the most important thing").

A film lists 3 distinct candidates in its json "thumbs" (different moment / composition, see docs/FILM_GUIDE.md section 12).
Each candidate is rendered in FOUR passes by the Film2D composition (toon/src/videos/film2d/Film2D.tsx):
  normal  the thumbnail itself (1280x720)
  face    mask pass: hero heads green, monster heads blue, everything else black, the big words red (additive: yellow where a
          word lies on a visible head)
  heads   mask pass: the heads only (the full head area, to see how much of a face a prop hides)
  obj     mask pass: the story things only, white on black (their size and contrast against the ground are measured)
`python -m pipeline.film2d thumbs FILM out.json` writes the three props files; stills give <prefix><frame>.jpg for each pass.

BLOCKING checks (a candidate with any fail never becomes the thumbnail):
  words      1-3 words, at most 14 letters
  text_size  capital height >= 80 px (= 10.5 px at 168x94, the size of a suggested-video thumbnail)
  text_edge  words fully inside the frame (10 px margin)
  contrast   lightest vs darkest part of the words (fill vs outline) at 168x94: WCAG contrast ratio >= 3
  face_size  hero head diameter >= 150 px (>= 20 px at 168x94)
  face_side  hero head centre at least 8 % of the width off the middle (one side), not cut by the frame edge
  face_clear >= 85 % of the hero head visible (props / words do not cover it)
  text_face  0 px of words on a hero head and a 10 px gap between the words box and the head box
  emotion    hero expression is one of the BIG ones (wow = joy, despair, gasp = shock: huge eyes, open mouth, strong brows); the
             old small faces (cry sad angry shock scared determined grin smile, which read as a grimace) no longer count
  skin_tone  the hero's skin in the picture (median inside the head) within dE 30 of the film's cast.hero.skin (no wash-out to cream / orange)
  fig_ground the head against the ground just around it (10-30 px and 30-90 px ring, above the shoulders): CIE dE76 >= 28 in both rings
  hue_clash  skin and ground not both saturated with hues within 35 degrees (brown hero on an orange sky)
  obj_size   the story object (obj pass) >= 130 px on its long side and >= 9000 px area (>= 17 px at 168x94), fully inside the frame (obj_edge)
  obj_contrast  the object's colour against the ground around it: dE >= 22
  spoiler    no end-state prop (film json "spoilers": {"things": [{"name", "v_min", "text"}], "words": []}) and no spoiler word on the picture
  hl_count / hl_clash  at most ONE highlighted word (th.red) and its colour (th.hl, default yellow) dE >= 40 from the ground around the words
             (red on an orange sky is the case this stops)
  object     1 or 2 story objects (beat "things")
  bright     mean luma >= 0.25 and p95-p5 luma range >= 0.45
  dup_film   not a near-duplicate (luma distance >= 0.06) of another film's thumbnail, and not the same words
  dup_short  not a near-duplicate of any Short cover (analytics/covers, centre band)
  size       JPEG under 1.9 MB (YouTube limit 2 MB)
Candidates of one film must also differ from each other (distance >= 0.06), else the later one is dropped (dup_sibling).
Score 0-100 among the passing ones: bigger face, bigger words, strong emotion, one object, brightness, distinct, hero on the left.

  python -m pipeline.thumb_check pick FILM.json --normal P --face P --heads P --obj P [--sheet OUT.jpg]   P = prefix, files <P><frame>.jpg
      writes content/films2d/<stem>-thumb.jpg (best), -thumb-b.jpg, -thumb-c.jpg (the rest, best first) and
      content/films2d/thumbs/<stem>.json (scores, metrics, sha1 of the saved thumbnail); exit 1 when no candidate passes
  python -m pipeline.thumb_check verify FILM.json     blocking: saved thumbnail exists, its sha1 matches the report, report passed
  python -m pipeline.thumb_check sheet OUT.jpg FILM.json [FILM.json ...] [--old OLD.jpg ...]   all candidates + scores + 168x94 row (from the reports); --old = one earlier thumbnail per film, drawn first
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FILMS = ROOT / "content" / "films2d"
REPORTS = FILMS / "thumbs"
COVERS = ROOT / "analytics" / "covers"
W, H = 1280, 720
SW, SH = 168, 94
BIG = {"wow", "despair", "gasp"}   # Sam, Dec 10: expressions must be BIG and readable at 168x94 (the old cry / determined faces were tiny or a toothy grimace)
MAX_BYTES = 1_900_000
DE_GROUND, DE_SKIN, DE_OBJ, DE_HL, HUE_MIN = 28.0, 30.0, 22.0, 40.0, 35.0
DUP = 0.06           # mean |luma difference| at 48x27 (contrast-normalised) below which two pictures count as the same picture


# ---------------------------------------------------------------- pixels
def _load(p) -> Image.Image:
    return Image.open(p).convert("RGB").resize((W, H), Image.BILINEAR)


def _luma(a: np.ndarray) -> np.ndarray:
    return (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]) / 255.0


def sig(img: Image.Image) -> np.ndarray:
    """48x27 luma signature, contrast-normalised so a brighter copy still matches"""
    a = np.asarray(img.convert("L").resize((48, 27), Image.BOX), dtype=np.float64) / 255.0
    return (a - a.mean()) / max(0.08, a.std()) * 0.2


def dist(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a - b).mean())


def cover_band(p: Path) -> Image.Image:
    """a vertical Short cover -> its centre 16:9 band (the part a film thumbnail could repeat)"""
    im = Image.open(p).convert("RGB")
    w, h = im.size
    bh = int(w * 9 / 16)
    return im.crop((0, (h - bh) // 2, w, (h - bh) // 2 + bh))


def _comps(mask: np.ndarray, min_area: int):
    from scipy import ndimage
    lab, n = ndimage.label(mask)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        area = int((lab[sl] == i).sum())
        if area >= min_area:
            out.append({"box": (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop), "area": area})
    return sorted(out, key=lambda c: -c["area"])


def lab(rgb) -> np.ndarray:
    """sRGB 0-255 (..., 3) -> CIE Lab (D65)"""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = lin @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def delta_e(a, b) -> float:
    return float(np.linalg.norm(lab(a) - lab(b)))


def hue_sat(rgb) -> tuple[float, float, float]:
    import colorsys
    r, g, b = (float(x) / 255 for x in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360, s, v


def hue_dist(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def median_rgb(img: np.ndarray, mask: np.ndarray):
    return np.median(img[mask], axis=0) if mask.any() else None


def _ring(dist: np.ndarray, lo: float, hi: float, keep: np.ndarray) -> np.ndarray:
    r = (dist >= lo) & (dist <= hi) & keep
    return r


def _box_gap(a, b) -> int:
    """pixel gap between two boxes (x0,y0,x1,y1); negative = overlap"""
    dx = max(a[0] - b[2], b[0] - a[2])
    dy = max(a[1] - b[3], b[1] - a[3])
    return max(dx, dy)


# ---------------------------------------------------------------- one candidate
def hero_expr(beat: dict, cast_names=("voice",)) -> str:
    for c in beat.get("chars", []):
        look = c.get("look")
        if isinstance(look, str) and look in cast_names:
            continue
        if isinstance(look, dict) and look.get("monster"):
            continue
        return c.get("expr", "neutral")
    return "neutral"


def analyze(normal: Path, face: Path, heads: Path, th: dict, obj: Path | None = None, film: dict | None = None) -> dict:
    """metrics + fails of one candidate (th = the film's thumbs entry, obj = the story-thing mask pass, film = the film json for cast skin + spoilers)"""
    film = film or {}
    from scipy import ndimage
    img = _load(normal)
    a = np.asarray(img, dtype=np.float64)
    fa = np.asarray(_load(face))
    ha = np.asarray(_load(heads))
    fails, m = [], {}
    hm = None
    words = th["words"].split()
    m["words"] = len(words)
    if not 1 <= len(words) <= 3 or len(th["words"].replace(" ", "")) > 14:
        fails.append("words")
    # --- the words (red channel of the face pass)
    txt = fa[..., 0] > 128
    tc = _comps(txt, 400)
    if tc:
        x0 = min(c["box"][0] for c in tc); y0 = min(c["box"][1] for c in tc)
        x1 = max(c["box"][2] for c in tc); y1 = max(c["box"][3] for c in tc)
        tbox = (x0, y0, x1, y1)
        cap = y1 - y0 - 16          # 10 px outline + 6 px shadow
        m["text_cap_px"] = cap
        m["text_cap_px_small"] = round(cap * SW / W, 1)
        if cap < 80:
            fails.append("text_size")
        if x0 < 10 or y0 < 6 or x1 > W - 10 or y1 > H - 6:
            fails.append("text_edge")
        # contrast at 168x94: lightest vs darkest part of the words (fill + outline) on the small picture, WCAG ratio
        small = _luma(np.asarray(img.resize((SW, SH), Image.BOX), dtype=np.float64))
        tm = np.asarray(Image.fromarray((txt * 255).astype(np.uint8)).resize((SW, SH), Image.BOX)) > 100
        region = ndimage.binary_dilation(tm, iterations=1)
        if region.sum() >= 20:
            hi, lo = float(np.percentile(small[region], 95)), float(np.percentile(small[region], 5))
            m["text_contrast"] = round((hi + 0.05) / (lo + 0.05), 2)
        else:
            m["text_contrast"] = 0.0
        if m["text_contrast"] < 3.0:
            fails.append("contrast")
    else:
        tbox = None
        m["text_cap_px"] = 0
        fails += ["text_size", "contrast"]
    # --- the hero face
    full = (ha[..., 1] > 128) & (ha[..., 2] < 128)
    vis = (fa[..., 1] > 128) & (fa[..., 2] < 128)
    comps = _comps(full, 800)
    if not comps:
        fails += ["face_size", "face_side", "face_clear"]
        m["face"] = None
    else:
        c = comps[0]
        x0, y0, x1, y1 = c["box"]
        lb, _n = ndimage.label(full)
        hm = lb == (np.bincount(lb.ravel())[1:].argmax() + 1)
        diam = float(np.sqrt(4 * c["area"] / np.pi))
        cx = (x0 + x1) / 2 / W
        pad = 30
        sl = (slice(max(0, y0 - pad), y1 + pad), slice(max(0, x0 - pad), x1 + pad))
        v = int(vis[sl].sum())
        on_text = int((vis & txt)[sl].sum())
        cut = x0 <= 2 or y0 <= 2 or x1 >= W - 3 or y1 >= H - 3
        m["face"] = {"diam_px": round(diam), "diam_px_small": round(diam * SW / W, 1), "cx": round(cx, 3),
                     "visible": round(min(1.0, v / c["area"]), 2), "text_px": on_text, "cut": cut}
        if diam < 150:
            fails.append("face_size")
        if abs(cx - 0.5) < 0.08 or cut:
            fails.append("face_side")
        if m["face"]["visible"] < 0.85:
            fails.append("face_clear")
        gap = _box_gap(tbox, (x0, y0, x1, y1)) if tbox else 999
        m["face"]["text_gap_px"] = gap
        if on_text > 0 or gap < 10:
            fails.append("text_face")
    # --- story: emotion + object
    expr = hero_expr(th["beat"])
    m["expr"] = expr
    if expr not in BIG:
        fails.append("emotion")
    n_obj = len(th["beat"].get("things", []))
    m["objects"] = n_obj
    if n_obj not in (1, 2):
        fails.append("object")
    # --- figure / ground, skin tone, object, highlight (Sam, Dec 10: the hero must not melt into the sky)
    ext = np.zeros((H, W), bool)
    if tbox:
        ext[max(0, tbox[1] - 12):tbox[3] + 12, max(0, tbox[0] - 12):tbox[2] + 12] = True
    omask = None
    if obj is not None:
        oa = np.asarray(_load(obj))
        omask = oa[..., 0] > 128
        ocs = _comps(omask, 300)
        if not ocs:
            m["obj"] = None
            fails += ["obj_size"]
        else:
            ox0 = min(c["box"][0] for c in ocs); oy0 = min(c["box"][1] for c in ocs)
            ox1 = max(c["box"][2] for c in ocs); oy1 = max(c["box"][3] for c in ocs)
            big = ocs[0]["box"]
            long_side = max(big[2] - big[0], big[3] - big[1])
            area = sum(c["area"] for c in ocs)
            m["obj"] = {"long_px": int(long_side), "long_px_small": round(long_side * SW / W, 1), "area_px": int(area),
                        "box": [int(ox0), int(oy0), int(ox1), int(oy1)]}
            if long_side < 130 or area < 9000:
                fails.append("obj_size")
            if ox0 < 6 or oy0 < 6 or ox1 > W - 6 or oy1 > H - 6:
                fails.append("obj_edge")
    else:
        fails.append("obj_size")
        m["obj"] = None
    objz = ndimage.binary_dilation(omask, iterations=12) if omask is not None and omask.any() else np.zeros((H, W), bool)
    if hm is not None:
        dist = ndimage.distance_transform_edt(~hm)
        ys, xs = np.nonzero(hm)
        cy, ry = (ys.min() + ys.max()) / 2, (ys.max() - ys.min()) / 2
        above = np.arange(H)[:, None] < cy + 0.3 * ry          # above the shoulders: the ground behind the head, not the hero's own body
        keep = above & ~ext & ~objz
        near_m, far_m = _ring(dist, 10, 30, keep), _ring(dist, 30, 90, keep)
        if near_m.sum() < 400:
            near_m = _ring(dist, 10, 30, ~ext)
        if far_m.sum() < 400:
            far_m = _ring(dist, 30, 90, ~ext)
        er = ndimage.binary_erosion(hm, iterations=14)        # inside the ink outline / rim: skin, eyes, mouth (the median is the skin)
        skin = median_rgb(a, er if er.any() else hm)
        near, far = median_rgb(a, near_m), median_rgb(a, far_m)
        d_near, d_far = delta_e(skin, near), delta_e(skin, far)
        hs, hg = hue_sat(skin), hue_sat(far)
        hd = hue_dist(hs[0], hg[0]) if hs[1] > 0.25 and hg[1] > 0.25 and hs[2] > 0.2 and hg[2] > 0.2 else 180.0
        m["ground"] = {"skin": [int(v) for v in skin], "near": [int(v) for v in near], "far": [int(v) for v in far],
                       "de_near": round(d_near, 1), "de_far": round(d_far, 1), "hue_dist": round(hd, 1)}
        if min(d_near, d_far) < DE_GROUND:
            fails.append("fig_ground")
        if hd < HUE_MIN:
            fails.append("hue_clash")
        want = ((film.get("cast") or {}).get("hero") or {}).get("skin")
        if want:
            m["skin_de"] = round(delta_e(skin, hex_rgb(want)), 1)
            if m["skin_de"] > DE_SKIN:
                fails.append("skin_tone")
        if omask is not None and omask.any() and m.get("obj"):
            eo = ndimage.binary_erosion(omask, iterations=2)
            oc = median_rgb(a, eo if eo.any() else omask)
            ring_o = _ring(ndimage.distance_transform_edt(~omask), 20, 70, ~ext & ~ndimage.binary_dilation(hm, iterations=20))
            m["obj"]["de"] = round(delta_e(oc, median_rgb(a, ring_o) if ring_o.any() else far), 1)
            if m["obj"]["de"] < DE_OBJ:
                fails.append("obj_contrast")
    else:
        fails += ["fig_ground"]
    # highlighted word (th.red): at most one, and a colour that stands out from the ground around the words
    hlw = [w for w in th.get("red", []) if w]
    if len(hlw) > 1:
        fails.append("hl_count")
    if hlw and tc:
        hl = hex_rgb(th.get("hl", "#ffe21f"))
        wd = ndimage.distance_transform_edt(~txt)
        ring_w = _ring(wd, 16, 70, ~hm if hm is not None else np.ones((H, W), bool))
        if ring_w.sum() > 200:
            gw = median_rgb(a, ring_w)
            d_hl = delta_e(hl, gw)
            hh, gh = hue_sat(hl), hue_sat(gw)
            red_on_warm = (hue_dist(hh[0], 10) < 25 and gh[1] > 0.3 and (gh[0] < 55 or gh[0] > 340))
            m["hl"] = {"de": round(d_hl, 1), "ground": [int(v) for v in gw]}
            if d_hl < DE_HL or red_on_warm:
                fails.append("hl_clash")
    # spoilers: the end-state props / words listed in the film json must not be on the picture
    sp = film.get("spoilers") or {}
    for t in th["beat"].get("things", []):
        v = t.get("v", 0)
        v = max(v) if isinstance(v, (list, tuple)) and v else (v or 0)
        for r in sp.get("things", []):
            if r.get("name") == t.get("name") and v >= r.get("v_min", 0) and (not r.get("text") or r["text"].lower() in str(t.get("text", "")).lower()):
                fails.append("spoiler")
    if {w.upper() for w in words} & {w.upper() for w in sp.get("words", [])}:
        fails.append("spoiler")
    # --- brightness / contrast of the whole picture
    y = _luma(a)
    m["luma_mean"] = round(float(y.mean()), 3)
    m["luma_range"] = round(float(np.percentile(y, 95) - np.percentile(y, 5)), 3)
    if m["luma_mean"] < 0.25 or m["luma_range"] < 0.45:
        fails.append("bright")
    # --- size / format
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    m["jpeg_bytes"] = len(buf.getvalue())
    return {"words": th["words"], "metrics": m, "fails": fails, "sig": sig(img).tolist()}


def score(c: dict) -> float:
    m = c["metrics"]
    s = 0.0
    if m.get("face"):
        s += min(1.0, m["face"]["diam_px"] / 260) * 20 + (5 if m["face"]["cx"] < 0.45 else 2) + 5 * m["face"]["visible"]
    s += min(1.0, m.get("text_cap_px", 0) / 130) * 15 + min(1.0, m.get("text_contrast", 0) / 8) * 10
    s += {1: 5, 2: 5, 3: 2}.get(m["words"], 0)
    s += max(0.0, 1 - abs(m["luma_mean"] - 0.45) / 0.3) * 10 + min(1.0, m["luma_range"] / 0.7) * 5
    s += 10 if m["expr"] in BIG else 0
    g = m.get("ground")
    if g:
        s += min(1.0, min(g["de_near"], g["de_far"]) / 60) * 10      # figure / ground separation
    if m.get("obj"):
        s += min(1.0, m["obj"]["area_px"] / 30000) * 5 + min(1.0, m["obj"].get("de", 0) / 50) * 5
    s += 10 if m["objects"] == 1 else 6 if m["objects"] == 2 else 0
    s += min(1.0, m.get("sibling_min", 1.0) / 0.15) * 10
    return round(s, 1)


# ---------------------------------------------------------------- references
def _num(name: str) -> int | None:
    digits = "".join(ch for ch in Path(name).name.split("-")[0] if ch.isdigit())
    return int(digits) if digits else None


def other_film_sigs(stem: str) -> list[tuple[str, np.ndarray]]:
    out = []
    own = _num(stem)
    for p in sorted(FILMS.glob("*-thumb*.jpg")):
        if _num(p.name) == own:
            continue
        try:
            out.append((p.name, sig(Image.open(p).convert("RGB"))))
        except Exception:
            pass
    return out


def other_film_words(stem: str) -> set[str]:
    out = set()
    own = _num(stem)
    for p in sorted(REPORTS.glob("*.json")) if REPORTS.exists() else []:
        if _num(p.name) == own:
            continue
        try:
            out |= {w.upper() for w in json.loads(p.read_text(encoding="utf-8")).get("picked_words", "").split()}
        except Exception:
            pass
    return out


def cover_sigs() -> list[tuple[str, np.ndarray]]:
    out = []
    for p in sorted(COVERS.glob("*.jpg")) if COVERS.exists() else []:
        try:
            out.append((p.name, sig(cover_band(p))))
        except Exception:
            pass
    return out


def check_dups(cands: list[dict], stem: str, covers=None) -> None:
    films = other_film_sigs(stem)
    covers = cover_sigs() if covers is None else covers
    taken = other_film_words(stem)
    for c in cands:
        s = np.array(c["sig"])
        d = [(dist(s, o), n) for n, o in films]
        if d and min(d)[0] < DUP:
            c["fails"].append("dup_film")
        c["metrics"]["nearest_film"] = {"name": min(d)[1], "dist": round(min(d)[0], 3)} if d else None
        if {w.upper() for w in c["words"].split()} & taken:
            c["fails"].append("dup_film")
        dc = [(dist(s, o), n) for n, o in covers]
        if dc and min(dc)[0] < DUP:
            c["fails"].append("dup_short")
        c["metrics"]["nearest_cover"] = {"name": min(dc)[1], "dist": round(min(dc)[0], 3)} if dc else None
        if c["metrics"]["jpeg_bytes"] > MAX_BYTES:
            c["fails"].append("size")
    # candidates of one film must differ from each other: the lower-numbered one wins, the later copy is dropped
    for i, c in enumerate(cands):
        sibs = [dist(np.array(c["sig"]), np.array(o["sig"])) for j, o in enumerate(cands) if j != i]
        c["metrics"]["sibling_min"] = round(min(sibs), 3) if sibs else 1.0
        for j in range(i):
            if dist(np.array(c["sig"]), np.array(cands[j]["sig"])) < DUP:
                c["fails"].append("dup_sibling")
    for c in cands:
        c["fails"] = sorted(set(c["fails"]))


# ---------------------------------------------------------------- pick
def sha1(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


def _save_jpeg(src: Path, dst: Path) -> None:
    im = _load(src)
    for q in (95, 92, 88, 84, 80):
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=q, optimize=True)
        if len(buf.getvalue()) <= MAX_BYTES:
            break
    dst.write_bytes(buf.getvalue())


def pick(film_path: Path, normal: str, face: str, heads: str, obj: str | None = None, write: bool = True) -> dict:
    film = json.loads(film_path.read_text(encoding="utf-8"))
    stem = film_path.stem
    ths = film["thumbs"]
    cands = []
    for i, th in enumerate(ths):
        f = 30 * i
        c = analyze(Path(f"{normal}{f}.jpg"), Path(f"{face}{f}.jpg"), Path(f"{heads}{f}.jpg"), th,
                    Path(f"{obj}{f}.jpg") if obj else None, film)
        c["index"], c["frame"] = i, f
        cands.append(c)
    if len(cands) < 3:
        for c in cands:
            c["fails"].append("need_3_candidates")
    check_dups(cands, stem)
    for c in cands:
        c["score"] = score(c)
        c["passed"] = not c["fails"]
    ok = sorted([c for c in cands if c["passed"]], key=lambda c: (-c["score"], c["index"]))
    rest = sorted([c for c in cands if not c["passed"]], key=lambda c: -c["score"])
    order = ok + rest
    report = {"film": stem, "passed": bool(ok), "picked": ok[0]["index"] if ok else None,
              "picked_words": ok[0]["words"] if ok else "", "candidates": []}
    if write:
        names = ["", "-b", "-c"]
        for rank, c in enumerate(order[:3]):
            dst = FILMS / f"{stem}-thumb{names[rank]}.jpg"
            if rank == 0 and not ok:       # nothing passed: never write the main thumbnail (a stale one would look checked)
                dst = FILMS / f"{stem}-thumb-failed.jpg"
            _save_jpeg(Path(f"{normal}{c['frame']}.jpg"), dst)
            c["saved_as"] = dst.name
            c["sha1"] = sha1(dst)
        if ok:
            report["sha1"] = order[0]["sha1"]
    for c in order:
        report["candidates"].append({k: v for k, v in c.items() if k != "sig"})
    if write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / f"{stem}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def verify(film_path: Path) -> tuple[bool, str]:
    """blocking gate used by films.yml: the designed thumbnail exists, was checked and was not changed afterwards"""
    stem = film_path.stem
    th = FILMS / f"{stem}-thumb.jpg"
    rep = REPORTS / f"{stem}.json"
    if not th.exists():
        return False, f"{th.name} missing"
    if not rep.exists():
        return False, f"no thumbnail check report ({rep.relative_to(ROOT).as_posix()})"
    r = json.loads(rep.read_text(encoding="utf-8"))
    if not r.get("passed"):
        return False, "the thumbnail check found no passing candidate"
    if r.get("sha1") != sha1(th):
        return False, f"{th.name} changed after it was checked (re-run pipeline.thumb_check pick)"
    return True, f"{th.name} ok ({r['candidates'][0]['score']} pts, words {r['picked_words']})"


# ---------------------------------------------------------------- sheet
def _font(n: int):
    for f in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, n)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(out: Path, films: list[Path], olds: list[Path] | None = None) -> None:
    """per film: 3 candidates side by side (640x360) with rank / score / fails, and each at 168x94 (native size) below;
    olds = one earlier thumbnail per film, drawn first (OLD) so the new ones can be compared with it"""
    tw, th_ = 640, 360
    rows = []
    for fp in films:
        stem = fp.stem
        r = json.loads((REPORTS / f"{stem}.json").read_text(encoding="utf-8"))
        nold = 1 if olds else 0
        big = Image.new("RGB", (tw * (3 + nold) + 10 * (2 + nold), 34 + th_ + 70 + SH + 14), (24, 24, 24))
        d = ImageDraw.Draw(big)
        d.text((8, 4), f"{stem}   picked: {r.get('picked_words') or 'NONE PASSED'}", font=_font(22), fill=(255, 255, 255))
        if olds:
            im = Image.open(olds[films.index(fp)]).convert("RGB")
            big.paste(im.resize((tw, th_), Image.LANCZOS), (0, 34))
            d.text((4, 34 + th_ + 4), "[OLD pick] for comparison", font=_font(20), fill=(255, 200, 90))
            big.paste(im.resize((SW, SH), Image.BOX), (4, 34 + th_ + 70))
            d.text((SW + 12, 34 + th_ + 76), "168x94 (native size)", font=_font(14), fill=(160, 160, 160))
        for k, c in enumerate(r["candidates"][:3]):
            im = Image.open(FILMS / c["saved_as"]).convert("RGB")
            x = (k + nold) * (tw + 10)
            big.paste(im.resize((tw, th_), Image.LANCZOS), (x, 34))
            tag = "PICK" if k == 0 and r.get("passed") else ("FAIL" if c["fails"] else "ok")
            col = (90, 230, 120) if c["passed"] else (255, 110, 90)
            d.text((x + 4, 34 + th_ + 4), f"[{tag}] {c['words']}   {c['score']} pts", font=_font(20), fill=col)
            m = c["metrics"]
            fc = m.get("face") or {}
            g = m.get("ground") or {}
            d.text((x + 4, 34 + th_ + 28), f"face {fc.get('diam_px', '-')}px  words {m.get('text_cap_px', '-')}px  {m['expr']}  ground dE {g.get('de_near', '-')}/{g.get('de_far', '-')}  obj {(m.get('obj') or {}).get('long_px', '-')}px", font=_font(14), fill=(200, 200, 200))
            d.text((x + 4, 34 + th_ + 46), ("fails: " + ",".join(c["fails"])) if c["fails"] else "all checks passed", font=_font(15), fill=col)
            big.paste(im.resize((SW, SH), Image.BOX), (x + 4, 34 + th_ + 70))
            d.text((x + SW + 12, 34 + th_ + 76), "168x94 (native size)", font=_font(14), fill=(160, 160, 160))
        rows.append(big)
    sh = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), (24, 24, 24))
    y = 0
    for r in rows:
        sh.paste(r, (0, y))
        y += r.height
    out.parent.mkdir(parents=True, exist_ok=True)
    sh.save(out, "JPEG", quality=88)


def main(a: list[str]) -> int:
    if not a:
        print(__doc__)
        return 0
    cmd = a[0]

    def opt(k):
        return a[a.index(k) + 1] if k in a else None

    if cmd == "pick":
        film = Path(a[1])
        rep = pick(film, opt("--normal"), opt("--face"), opt("--heads"), opt("--obj"))
        for c in rep["candidates"]:
            print(f"{c['index']} {c['words']:<10} {c['score']:5.1f}  {'PASS' if c['passed'] else 'FAIL ' + ','.join(c['fails'])}  -> {c.get('saved_as')}")
        if opt("--sheet"):
            sheet(Path(opt("--sheet")), [film])
        print("RESULT", "passed" if rep["passed"] else "NO CANDIDATE PASSED")
        return 0 if rep["passed"] else 1
    if cmd == "verify":
        p = Path(a[1])
        n = _num(p.name)
        if n is None or n >= 900 or "test" in p.parts:
            print(f"[thumb_check] {p.name}: internal / test film, nothing to verify")
            return 0
        ok, why = verify(p)
        print(("::notice title=thumbnail::" if ok else "::error title=thumbnail::") + why)
        return 0 if ok else 1
    if cmd == "sheet":
        rest = a[2:]
        olds = [Path(x) for x in rest[rest.index("--old") + 1:]] if "--old" in rest else None
        films = [Path(x) for x in (rest[:rest.index("--old")] if "--old" in rest else rest)]
        sheet(Path(a[1]), films, olds)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
