"""Self-review of a FINISHED coded reel (Dec 18, after the UPS pilot MdAfJPH-lYY: Sam liked it but saw repeated motion and a dead loan
stretch). Cheap checks on the mp4 + the reel's props + the render probe, every one BLOCKING unless marked warn. Rules: content/CODED_REEL_GUIDE.md.

  dead_stretch     inside one shot, a ~1.2 s window where the picture barely changes once the camera move is taken out
                   (captions + top badge masked; frame i vs i+36 aligned by FFT phase correlation over 5 zooms; a cell of the 6x10 grid is
                   "hot" when >45% of its pixels changed; a window with <= 3 hot cells is dead; a dead run >= 1.5 s blocks)
  pose_repeat      the same hero pose / act in more than 2 shots (probe "pose"/"act"; the shot list's "prop" when a shots.json is given)
  caption_cross    a 3-word caption chunk that holds the end of one sentence and the start of the next (block), or would wrap to 2 rows (block);
                   a chunk across a comma clause is a warn
  badge_early      the top badge (line label) is on screen > 0.8 s before its number / word is said
  dup_number       the same number twice on screen in one line: the top badge AND a world tag (textPlane / shots.json texts)
  skin_tones       hero skin sampled at the probe's face point: fewer than 3 tone bands, or one band on > 50% of the people
  face_caption     the hero's head (probe circle x1.35) reaches down into the word-caption band (y >= 1450 px)
  hero_centred     warn: hero centred (|x| < 0.25) in > 60% of the probed shots

  shot list       (toon/src/videos/coded/<name>/shots.json) missing; a shot with > 1.2 s between action beats; a named word shown only as a
                   tag / not at all; a static camera; a person with no skin tone
usage: python ci/coded_review.py <video.mp4> <props.json> <probe.json> [--src toon/src/videos/coded/<name>] [--shots <dir>/shots.json] [--out review.json]
exit 1 when a blocking rule fires (prints the list), 0 when clean."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FPS, H, W = 30, 160, 90
CAP_TOP, CAP_BOT, BADGE_BOT = 0.74, 0.88, 0.17          # word-caption band (top 1450 px of 1920 + a 2nd row) and the top badge, as fractions of the height
DEAD_WIN, DEAD_HOT, DEAD_CELL, DEAD_MIN = 36, 3, 0.45, 45
POSE_MAX, BADGE_LEAD, TONE_BANDS, TONE_SHARE = 2, 0.8, 3, 0.5
CAP_W, CAP_CHAR, CAP_GAP = 1000, 60, 18                  # caption row width (left/right 40), ~px per Arial Black 82 caps letter (+stroke), gap
SMART_CHUNKS = True       # Dec 18: reels from 301 on chunk captions by width + clause (Reel.tsx chunks()); the UPS pilot (300) used plain 3-word chunks
NUMWORD = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "10": "ten", "19": "nineteen", "20": "twenty", "100": "hundred"}


# ------------------------------------------------------------------ frames
def gray_frames(video: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def cuts(G: np.ndarray, cut: float = 28.0) -> list[tuple[int, int]]:
    """the same cut rule as pipeline/scenesheet (mean abs diff > 28, a whip pan of a few frames is one cut)"""
    d = [0.0] + [float(np.abs(G[i] - G[i - 1]).mean()) for i in range(1, len(G))]
    hard = [i for i in range(1, len(G)) if d[i] > cut]
    hard = [c for k, c in enumerate(hard) if k + 1 == len(hard) or hard[k + 1] - c > 2]
    c = [0] + hard + [len(G)]
    return [(a, b) for a, b in zip(c, c[1:]) if b > a]


def _blur(a: np.ndarray) -> np.ndarray:
    k = np.array([1, 4, 6, 4, 1], np.float32) / 16
    a = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, a)
    return np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 0, a)


def _zoom(a: np.ndarray, s: float) -> np.ndarray:
    if s == 1:
        return a
    yy = ((np.arange(H) - H / 2) / s + H / 2).clip(0, H - 1).astype(int)
    xx = ((np.arange(W) - W / 2) / s + W / 2).clip(0, W - 1).astype(int)
    return a[yy][:, xx]


MASK = np.ones((H, W), bool)
MASK[: int(BADGE_BOT * H)] = False
MASK[int(CAP_TOP * H): int(CAP_BOT * H)] = False


def hot_cells(a: np.ndarray, b: np.ndarray) -> int:
    """cells of a 16x15 px grid where > 45% of the pixels changed between a and b after the best global shift + zoom (= the camera move)"""
    a = _blur(a)
    best = None
    for s in (0.9, 0.95, 1.0, 1.05, 1.1):
        bz = _zoom(_blur(b), s)
        F = np.fft.fft2(a - a.mean()) * np.conj(np.fft.fft2(bz - bz.mean()))
        r = np.fft.ifft2(F / (np.abs(F) + 1e-6)).real
        dy, dx = np.unravel_index(r.argmax(), r.shape)
        dy, dx = (dy - H if dy > H // 2 else dy), (dx - W if dx > W // 2 else dx)
        sh = np.roll(np.roll(bz, dy, 0), dx, 1)
        m = MASK.copy()
        if dy > 0: m[:dy] = False
        if dy < 0: m[dy:] = False
        if dx > 0: m[:, :dx] = False
        if dx < 0: m[:, dx:] = False
        diff = (np.abs(a - sh) > 18) & m
        v = diff.sum() / max(1, m.sum())
        if best is None or v < best[0]:
            best = (v, diff, m)
    _, diff, m = best
    n = 0
    for y in range(0, H - H % 16, 16):
        for x in range(0, W - W % 15, 15):
            mm = m[y:y + 16, x:x + 15]
            if mm.mean() > 0.5 and diff[y:y + 16, x:x + 15].sum() / mm.sum() > DEAD_CELL:
                n += 1
    return n


def dead_stretches(G: np.ndarray, shots: list[tuple[int, int]], step: int = 3) -> list[dict]:
    """dead windows of one shot are joined (overlapping, or < 0.35 s apart); a joined span of >= DEAD_MIN frames blocks. One lone
    dead window (1.2 s) never blocks: a plane just entering the sky can read as one."""
    out = []
    for k, (a, b) in enumerate(shots):
        spans: list[list[int]] = []
        for i in range(a, min(b, len(G) - 1) - DEAD_WIN + 1, step):      # Dec 18: the last shot may end at len(G) (index past the end)
            if hot_cells(G[i], G[i + DEAD_WIN]) <= DEAD_HOT:
                if spans and i <= spans[-1][1] + int(0.35 * FPS):
                    spans[-1][1] = i + DEAD_WIN
                else:
                    spans.append([i, i + DEAD_WIN])
        for s0, s1 in spans:
            if s1 - s0 >= DEAD_MIN:
                out.append({"rule": "dead_stretch", "shot": k, "from_s": round(s0 / FPS, 2), "to_s": round(s1 / FPS, 2),
                            "why": "nothing new happens for %.1f s (only the camera drifts)" % ((s1 - s0) / FPS)})
    return out


# ------------------------------------------------------------------ probe
def pose_repeats(probe: list[dict], shots_json: list[dict] | None) -> list[dict]:
    per: dict[str, set] = {}
    for r in probe:
        for key in ("pose", "act"):
            if r.get(key):
                per.setdefault(f"{key}:{r[key]}", set()).add(r["shot"])
    for i, s in enumerate(shots_json or []):
        for key in ("pose", "prop"):
            v = str(s.get(key) or "").strip().lower()
            if v and v not in ("none", "-"):
                per.setdefault(f"{key}:{v}", set()).add(i)
    out, seen = [], set()
    for k, v in sorted(per.items(), key=lambda kv: -len(kv[1])):
        name = k.split(":", 1)[1]
        if len(v) > POSE_MAX and (name, tuple(sorted(v))) not in seen:
            seen.add((name, tuple(sorted(v))))
            out.append({"rule": "pose_repeat", "what": k, "shots": sorted(v), "why": f"'{name}' in {len(v)} shots (max {POSE_MAX})"})
    return out


def face_caption(probe: list[dict]) -> list[dict]:
    cap_ndc = 1 - 2 * 1450 / 1920
    bad = {}
    for r in probe:
        h = r.get("head")
        if h and h[4] and h[1] - 1.35 * h[3] < cap_ndc:
            bad.setdefault(r["shot"], []).append(r["f"])
    return [{"rule": "face_caption", "shot": k, "frames": v, "why": "the word caption sits over the hero's face / chin"} for k, v in bad.items()]


def hero_centred(probe: list[dict]) -> list[dict]:
    xs: dict[int, list] = {}
    for r in probe:
        if r.get("head"):
            xs.setdefault(r["shot"], []).append(abs(r["head"][0]))
    if not xs:
        return []
    c = [k for k, v in xs.items() if np.mean(v) < 0.25]
    share = len(c) / len(xs)
    return [{"rule": "hero_centred", "warn": True, "shots": c, "why": f"hero centred in {len(c)}/{len(xs)} shots"}] if share > 0.6 else []


BANDS = [(60, "deep"), (100, "dark"), (140, "medium"), (180, "tan"), (999, "light")]     # rendered luma (0-255) of the skin at the cheek


def _band(y: float) -> str:
    return next(n for lim, n in BANDS if y < lim)


def _luma_hex(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def skin_tones(video: str, probe: list[dict], shots_json: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """median RENDERED skin colour around the probe's face point (mouth level, skin-hued pixels only: R >= G > 0.45 R, R > B + 10) of the
    first probed frame of each shot. People: shots.json 'who' when given, else one person per line unless two shots of a line differ by
    > 20 luma. Blocks when the people use < 3 tone bands, one band holds > 50% of them, or (>= 4 people) nobody renders light (luma >= 180).
    With shots.json 'skin' (the hex given to the character), also blocks when the render drifts > 30 luma from it (lights / ink / tone map)."""
    first: dict[int, dict] = {}
    for r in probe:
        if r.get("head") and r["head"][4] and r["shot"] not in first:
            first[r["shot"]] = r
    rows = []
    for k, r in sorted(first.items()):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{r['f'] / FPS:.4f}", "-i", video, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
        if len(raw) != 1080 * 1920 * 3:
            continue
        im = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(np.float32)
        cx, cy, rx, ry = r["head"][:4]
        px, py = int((cx + 1) / 2 * 1080), int((1 - (cy + 0.2 * ry)) / 2 * 1920)
        rr = max(6, int(0.5 * rx / 2 * 1080))
        p = im[max(0, py - rr):py + rr, max(0, px - rr):px + rr].reshape(-1, 3)
        R, Gc, B = p[:, 0], p[:, 1], p[:, 2]
        lum = p @ np.array([0.299, 0.587, 0.114])
        p = p[(lum > 25) & (lum < 240) & (R >= Gc) & (Gc > 0.45 * R) & (R > B + 10)]      # skin hue only: no ink, eye whites, beard, hat, cap
        if len(p) < 20:
            continue
        rgb = np.median(p, 0)
        y = float(rgb @ np.array([0.299, 0.587, 0.114]))
        sj = (shots_json or [])[k] if shots_json and k < len(shots_json) else {}
        rows.append({"shot": k, "line": r.get("line"), "frame": r["f"], "rgb": [int(v) for v in rgb], "luma": round(y), "band": _band(y),
                     "who": sj.get("who"), "declared": sj.get("skin")})
    people: list[dict] = []
    for x in rows:
        if x["who"]:
            if not any(q["who"] == x["who"] for q in people):
                people.append(x)
        elif not any(q.get("line") == x["line"] and abs(q["luma"] - x["luma"]) <= 20 for q in people):
            people.append(x)
    bands: dict[str, int] = {}
    for q in people:
        bands[q["band"]] = bands.get(q["band"], 0) + 1
    out = []
    n = len(people)
    if n >= 4:
        top = max(bands.values())
        why = []
        if len(bands) < TONE_BANDS:
            why.append(f"only {len(bands)} tone band(s)")
        if top / n > TONE_SHARE:
            why.append(f"{top}/{n} people in one band")
        if not bands.get("light"):
            why.append("nobody renders light-skinned (luma >= 180)")
        if why:
            out.append({"rule": "skin_tones", "bands": bands, "people": n, "why": "; ".join(why)})
    for x in rows:
        if x.get("declared"):
            d = x["luma"] - _luma_hex(x["declared"])
            if abs(d) > 30:
                out.append({"rule": "skin_drift", "shot": x["shot"], "why": f"skin {x['declared']} renders {d:+.0f} luma off (lights / ink / tone map)"})
    return out, rows


# ------------------------------------------------------------------ props (voice timing + captions)
UNITS = ("million", "billion", "thousand", "trillion", "percent")


def _num_unit(ws: list[dict]) -> bool:
    """the chunk ends in a number followed by its unit word ("25 million"): the two stay together on screen"""
    return len(ws) >= 3 and bool(re.search(r"\d", ws[-2]["w"])) and re.sub(r"[^a-z]", "", ws[-1]["w"].lower()) in UNITS


def caption_chunks(lines: list[dict]) -> list[dict]:
    """the exact chunking of the coded reel's <Words/> (Reel.tsx): pieces starting with . - , ' % glue to the word before; 3 words per chunk; never across a line"""
    out = []
    for li, ln in enumerate(lines):
        mw: list[dict] = []
        for w in ln["words"]:
            if mw and re.match(r"^[.\-,'%]", w["w"]):
                mw[-1] = {**mw[-1], "w": mw[-1]["w"] + w["w"]}
            else:
                mw.append({"w": w["w"], "t": ln["a"] / FPS + w["t"]})
        if ln.get("smart", True) and SMART_CHUNKS:
            # Dec 18 (Dunesday reel): up to 3 words, never wider than one row, and a chunk ENDS at a comma or a sentence end
            # (Reel.tsx chunks() of coded reels from 301 on is the same code); a 1-word tail of a clause joins the chunk before when it fits.
            cur: list[dict] = []
            for w in mw:
                wpx = len(re.sub(r"[.,!?]$", "", w["w"])) * CAP_CHAR
                cw = sum(len(re.sub(r"[.,!?]$", "", x["w"])) * CAP_CHAR for x in cur) + CAP_GAP * len(cur) + wpx
                if cur and (len(cur) >= 3 or cw > CAP_W):
                    out.append({"line": li, "words": cur}); cur = []
                cur.append(w)
                if re.search(r"[.,!?;:]$", w["w"]):
                    prev = out[-1] if out and out[-1]["line"] == li else None
                    if len(cur) == 1 and prev and len(prev["words"]) < 3 and not re.search(r"[.,!?;:]$", prev["words"][-1]["w"]) \
                            and sum(len(re.sub(r"[.,!?]$", "", x["w"])) * CAP_CHAR for x in prev["words"] + cur) + CAP_GAP * len(prev["words"]) <= CAP_W:
                        prev["words"] = prev["words"] + cur
                    elif len(cur) == 1 and prev and len(prev["words"]) >= 3 and not re.search(r"[.,!?;:]$", prev["words"][-1]["w"]):
                        k = 2 if _num_unit(prev["words"]) else 1      # Dec 18 (302): never split "25 | million": 3+1 -> 1+3 when the 3 end in a number + its unit
                        cur = prev["words"][-k:] + cur; prev["words"] = prev["words"][:-k]      # no lone 1-word tail: 3+1 -> 2+2
                        out.append({"line": li, "words": cur})
                    else:
                        out.append({"line": li, "words": cur})
                    cur = []
            if cur:
                out.append({"line": li, "words": cur})
            continue
        for i in range(0, len(mw), 3):
            out.append({"line": li, "words": mw[i:i + 3]})
    return out


def caption_checks(lines: list[dict]) -> list[dict]:
    out = []
    for c in caption_chunks(lines):
        ws = [w["w"] for w in c["words"]]
        txt = " ".join(re.sub(r"[.,!?]$", "", w).upper() for w in ws)
        for j, w in enumerate(ws[:-1]):
            if re.search(r"[.!?]$", w):
                out.append({"rule": "caption_cross", "at_s": round(c["words"][0]["t"], 2), "text": txt, "why": "one caption holds the end of a sentence and the next one"})
            elif w.endswith(",") and j < len(ws) - 1:
                out.append({"rule": "caption_clause", "warn": True, "at_s": round(c["words"][0]["t"], 2), "text": txt, "why": "caption runs across a comma clause"})
        width = sum(len(re.sub(r"[.,!?]$", "", w)) * CAP_CHAR for w in ws) + CAP_GAP * (len(ws) - 1)
        if width > CAP_W:
            out.append({"rule": "caption_wrap", "at_s": round(c["words"][0]["t"], 2), "text": txt, "why": f"~{width}px wide: wraps to 2 rows (max {CAP_W})"})
    # a lone word left at the end of a sentence (e.g. 'NOT') is a warn
    for c in caption_chunks(lines):
        if len(c["words"]) == 1 and len(re.sub(r"\W", "", c["words"][0]["w"])) <= 4:
            out.append({"rule": "caption_lone", "warn": True, "at_s": round(c["words"][0]["t"], 2), "text": c["words"][0]["w"].upper(), "why": "a lone short word on screen"})
    return out


def _num_keys(label: str) -> list[str]:
    m = re.findall(r"\d+", label)
    if m:
        k = [m[0]]
        if m[0] in NUMWORD:
            k.append(NUMWORD[m[0]])
        return k
    return [re.sub(r"[^a-z]", "", label.lower().split()[-1])] if label.strip() else []


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def badge_early(lines: list[dict]) -> list[dict]:
    out = []
    for i, ln in enumerate(lines):
        shown = 0 if i == 0 else ln["a"] / FPS
        keys = _num_keys(ln.get("label", ""))
        t = None
        for w in ln["words"]:
            if any(_norm(w["w"]).startswith(k) for k in keys if k):
                t = ln["a"] / FPS + w["t"]
                break
        if t is not None and t - shown > BADGE_LEAD:
            out.append({"rule": "badge_early", "line": i, "label": ln["label"], "shown_s": round(shown, 2), "said_s": round(t, 2),
                        "why": f"badge '{ln['label']}' shows {t - shown:.1f} s before it is said"})
    return out


def _digits(s: str) -> str:
    m = re.findall(r"\d[\d,.]*", s)
    return re.sub(r"[^\d]", "", m[0]).rstrip("0") if m else ""


def world_texts(src: str | None, shots_json: list[dict] | None, nlines: int) -> dict[int, list[str]]:
    """texts the reel puts in the world, per line: shots.json 'texts' (preferred) or the textPlane("...") strings of each
    '// ==== N.' world section of the reel source (N = line number, 1-based)"""
    per: dict[int, list[str]] = {}
    if shots_json:
        for s in shots_json:
            per.setdefault(int(s.get("line", 0)), []).extend(s.get("texts") or [])
        return per
    if not src:
        return per
    for f in sorted(Path(src).glob("*.ts*")):
        cur = None
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*//\s*=+\s*(\d+)\.", line)
            if m:
                cur = int(m.group(1)) - 1
            if cur is not None and 0 <= cur < nlines:
                for t in re.findall(r"textPlane\(\s*\"([^\"]+)\"", line):
                    per.setdefault(cur, []).append(t)
    return per


def dup_numbers(lines: list[dict], texts: dict[int, list[str]]) -> list[dict]:
    out = []
    for i, ln in enumerate(lines):
        d = _digits(ln.get("label", ""))
        if not d:
            continue
        same = [t for t in texts.get(i, []) if _digits(t) == d]
        if same:
            out.append({"rule": "dup_number", "line": i, "label": ln["label"], "also": same, "why": f"'{ln['label']}' badge and tag {same} on screen together"})
    return out


# ------------------------------------------------------------------ shot list (toon/src/videos/coded/<name>/shots.json, template in content/CODED_REEL_GUIDE.md)
BEAT_GAP = 1.2           # s: the longest a shot may go without a new action beat
STATIC_CAM = ("", "static", "none", "locked", "still")


def shotlist_checks(shots_json: list[dict] | None) -> list[dict]:
    if not shots_json:
        return [{"rule": "no_shot_list", "why": "no shots.json next to the reel source: write the shot list first (content/CODED_REEL_GUIDE.md)"}]
    out = []
    for i, s in enumerate(shots_json):
        t0, t1 = float(s.get("from", 0)), float(s.get("to", 0))
        ts = sorted(float(b.get("t", 0)) for b in s.get("beats") or [])
        marks = [t0] + [t for t in ts if t0 <= t <= t1] + [t1]
        gap = max((b - a for a, b in zip(marks, marks[1:])), default=t1 - t0)
        if gap > BEAT_GAP:
            out.append({"rule": "shot_beats", "shot": i, "why": f"{gap:.1f} s with no new action beat (max {BEAT_GAP}) in '{s.get('scene', '')}'"})
        for n in s.get("named") or []:
            if n.get("as") in ("tag", "none", None) and not re.search(r"\d", str(n.get("word", ""))):
                out.append({"rule": "named_not_3d", "shot": i, "why": f"'{n.get('word')}' is said but shown as {n.get('as') or 'nothing'}, not a 3D thing"})
        if str(s.get("cam", "")).strip().lower() in STATIC_CAM:
            out.append({"rule": "static_camera", "shot": i, "why": "the camera does not move"})
        if not s.get("who") or not s.get("skin"):
            out.append({"rule": "no_skin_tone", "shot": i, "why": "shot list gives no person / skin tone"})
    return out


def src_dir() -> Path | None:
    try:
        name = json.loads((ROOT / "ci/coded_reel.json").read_text(encoding="utf-8")).get("name")
    except Exception:  # noqa: BLE001
        return None
    d = ROOT / "toon/src/videos/coded" / str(name)
    return d if name and d.is_dir() else None


def load_shots(src: str | Path | None) -> list[dict] | None:
    f = Path(src) / "shots.json" if src else None
    if not f or not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("shots") if isinstance(d, dict) else d


def pre_render(props: dict, probe: list[dict] | None = None, src: str | Path | None = None) -> list[dict]:
    """the checks that need no finished video (ci/coded_gate.py runs them on the stills pass): shot list, pose/prop repeats, captions,
    badge timing, doubled numbers, face under the caption. Returns blocking findings only."""
    src = src or src_dir()
    sj = load_shots(src)
    found = (shotlist_checks(sj) + pose_repeats(probe or [], sj) + caption_checks(props["lines"]) + badge_early(props["lines"])
             + dup_numbers(props["lines"], world_texts(str(src) if src else None, sj, len(props["lines"]))) + face_caption(probe or []))
    return [x for x in found if not x.get("warn")]


# ------------------------------------------------------------------ contact sheets for the human-style look (guide step 4)
def contact_sheets(video: str, out: str, close: float | None = None) -> list[str]:
    """5 fps (every 6th frame) in sheets of 32 tiles (8 x 4, 180x320) with the time on each tile -> out/s0.jpg ...;
    with close=T: every frame of the second starting at T (30 tiles, 10 x 3) -> out/close_T.jpg"""
    from PIL import Image, ImageDraw
    Path(out).mkdir(parents=True, exist_ok=True)
    tw, th = (180, 320) if close is None else (135, 240)
    vf = f"select='not(mod(n\\,6))',scale={tw}:{th}" if close is None else f"scale={tw}:{th}"
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{close:.3f}", "-t", "1"] if close is not None else []) + ["-i", video, "-vf", vf, "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, th, tw, 3)
    per, cols = (32, 8) if close is None else (30, 10)
    paths = []
    for s0 in range(0, len(fr), per):
        part = fr[s0:s0 + per]
        sh = Image.new("RGB", (cols * tw, ((len(part) + cols - 1) // cols) * th), "white")
        for i, a in enumerate(part):
            n = (s0 + i) * 6 if close is None else int(round(close * FPS)) + s0 + i
            t = Image.fromarray(a.copy())
            d = ImageDraw.Draw(t)
            d.rectangle((0, 0, 92, 14), fill=(0, 0, 0))
            d.text((3, 2), f"{n / FPS:5.2f}s f{n}", fill=(255, 255, 0))
            sh.paste(t, ((i % cols) * tw, (i // cols) * th))
        p = f"{out}/s{s0 // per}.jpg" if close is None else f"{out}/close_{close:.1f}.jpg"
        sh.save(p, quality=80)
        paths.append(p)
    return paths


# ------------------------------------------------------------------ main
def review(video: str, props: dict, probe: list[dict], src: str | None = None, shots_json: list[dict] | None = None) -> dict:
    G = gray_frames(video)
    shots = cuts(G)
    tones, tone_rows = skin_tones(video, probe, shots_json)
    found = (dead_stretches(G, shots) + shotlist_checks(shots_json) + pose_repeats(probe, shots_json) + caption_checks(props["lines"]) + badge_early(props["lines"])
             + dup_numbers(props["lines"], world_texts(src, shots_json, len(props["lines"]))) + tones + face_caption(probe) + hero_centred(probe))
    block = [x for x in found if not x.get("warn")]
    return {"ok": not block, "blocking": block, "warn": [x for x in found if x.get("warn")], "shots": [[round(a / FPS, 2), round(b / FPS, 2)] for a, b in shots],
            "skin": tone_rows, "frames": int(len(G))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("props"); ap.add_argument("probe")
    ap.add_argument("--src"); ap.add_argument("--shots"); ap.add_argument("--out")
    ap.add_argument("--sheets", help="also write the 5 fps contact sheets here"); ap.add_argument("--close", type=float, help="with --sheets: only every frame of the second at this time")
    a = ap.parse_args(argv)
    if a.sheets:
        print("\n".join(contact_sheets(a.video, a.sheets, a.close)))
        if a.close is not None:
            return 0
    props = json.loads(Path(a.props).read_text(encoding="utf-8"))
    probe = json.loads(Path(a.probe).read_text(encoding="utf-8"))
    sj = load_shots(Path(a.shots).parent) if a.shots else load_shots(a.src or src_dir())
    r = review(a.video, props, probe, a.src, sj)
    if a.out:
        Path(a.out).write_text(json.dumps(r, indent=1), encoding="utf-8")
    for x in r["blocking"]:
        print(f"BLOCK {x['rule']}: {x['why']}  {json.dumps({k: v for k, v in x.items() if k not in ('rule', 'why')})}")
    for x in r["warn"]:
        print(f"warn  {x['rule']}: {x['why']}  {json.dumps({k: v for k, v in x.items() if k not in ('rule', 'why', 'warn')})}")
    print(f"coded review: {'OK' if r['ok'] else 'BLOCKED'} ({len(r['blocking'])} blocking, {len(r['warn'])} warn)")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
