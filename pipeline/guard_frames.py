"""Machine check of a FINISHED Short (no AI, no sound): ffmpeg decodes small gray thumbnails, numpy finds
 (a) near-empty frames lasting more than EMPTY_RUN frames outside whip cuts,
 (b) any single shot shown under MIN_SHOT frames,
 (c) the same picture shown twice, REPEAT_GAP_S or more apart.
check(video_path) -> list of problem strings (empty list = clean). About 2-4 s per 30 s Short."""
from __future__ import annotations

import subprocess

import numpy as np

W, H = 54, 96                 # thumbnail size (9:16)
EMPTY_DETAIL = 0.030          # mean gradient (0..1 gray) below this = no hero / no set detail
EMPTY_RUN = 6                 # more than this many empty frames in a row is a hole, not a whip
CUT_DIFF = 0.12               # mean abs frame diff (0..1) at or above this = part of a cut / whip
CUT_MERGE = 3                 # hot frames this close are ONE transition (a whip is ~5-11 frames of continuous motion)
FLIGHT_DIFF = 0.045           # a short piece that keeps moving this much inside is one continuing camera flight (POV fly-through), not a sliver
MIN_SHOT = 20                 # frames; a shot shorter than this is a flash, not a picture
REPEAT_GAP_S = 2.0
REPEAT_DIFF = 0.030           # mean abs diff of two shot thumbnails below this = the same picture
REPEAT_MIN_FRAMES = 12


def read_frames(path: str, size=(W, H)):
    """-> (float32 array [n, H, W] in 0..1, fps). Decodes at the file's own frame rate."""
    fps = 30.0
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=60).stdout.strip().split("/")
        fps = float(out[0]) / float(out[1]) if len(out) == 2 and float(out[1]) else float(out[0])
    except Exception:
        pass
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"scale={size[0]}:{size[1]}:flags=area,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=600)
    a = np.frombuffer(p.stdout, np.uint8)
    n = a.size // (size[0] * size[1])
    return a[: n * size[0] * size[1]].reshape(n, size[1], size[0]).astype(np.float32) / 255.0, fps


def detail(fr: np.ndarray) -> np.ndarray:
    """per frame: mean gradient magnitude (a flat colour or a pure blur scores ~0)"""
    gx = np.abs(np.diff(fr, axis=2)).mean(axis=(1, 2))
    gy = np.abs(np.diff(fr, axis=1)).mean(axis=(1, 2))
    return gx + gy


def segments(fr: np.ndarray):
    """-> (cut_frames, shots): cut_frames = the middle frame of each transition cluster; shots = [(a, b)] frame ranges between transitions"""
    n = len(fr)
    d = np.zeros(n, np.float32)
    if n > 1:
        d[1:] = np.abs(fr[1:] - fr[:-1]).mean(axis=(1, 2))
    hot = np.flatnonzero(d >= CUT_DIFF)
    clusters: list = []
    for f in hot:
        if clusters and f - clusters[-1][-1] <= CUT_MERGE:
            clusters[-1].append(int(f))
        else:
            clusters.append([int(f)])
    spans = [(c[0], c[-1] + 1) for c in clusters]            # a transition occupies [first hot frame, last hot frame]
    mids = [(c[0] + c[-1]) // 2 for c in clusters]           # a whip is half the old picture, half the new one: shots run centre to centre
    edges = [0] + mids + [n]
    shots = [(a, b) for a, b in zip(edges, edges[1:]) if b > a]
    return spans, shots


def check(video_path: str) -> list:
    fr, fps = read_frames(video_path)
    n = len(fr)
    if n < 2:
        return ["video has no frames"]
    problems = []
    det = detail(fr)
    spans, shots = segments(fr)
    # (a) empty frames: a run longer than EMPTY_RUN of detail-less frames (a whip is blur for ~5 frames, then a picture again)
    empty = det < EMPTY_DETAIL
    i = 0
    while i < n:
        if empty[i]:
            j = i
            while j < n and empty[j]:
                j += 1
            if j - i > EMPTY_RUN:
                problems.append(f"empty: {j - i} near-empty frames at {i / fps:.1f}s (frame {i}-{j - 1})")
            i = j
        else:
            i += 1
    # (b) a shot shown under MIN_SHOT frames (the first and last shot may be cut by the clip edge, but still count when whole)
    for a, b in shots:
        inner = float(np.abs(fr[a + 1:b] - fr[a:b - 1]).mean()) if b - a > 2 else 0.0
        if b - a < MIN_SHOT and inner < FLIGHT_DIFF:
            problems.append(f"short shot: {b - a} frames at {a / fps:.1f}s (frame {a}-{b - 1})")
    # (c) the same picture twice, more than REPEAT_GAP_S apart: compare each shot's middle thumbnail
    thumbs = [(a, b, fr[(a + b) // 2]) for a, b in shots if b - a >= REPEAT_MIN_FRAMES]
    for x in range(len(thumbs)):
        for y in range(x + 1, len(thumbs)):
            a0, b0, t0 = thumbs[x]; a1, _, t1 = thumbs[y]
            if (a1 - b0) / fps >= REPEAT_GAP_S and float(np.abs(t0 - t1).mean()) < REPEAT_DIFF:
                problems.append(f"repeat: picture at {a0 / fps:.1f}s shown again at {a1 / fps:.1f}s")
    return problems


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        r = check(p)
        print(p, "OK" if not r else "")
        for line in r:
            print("  ", line)
