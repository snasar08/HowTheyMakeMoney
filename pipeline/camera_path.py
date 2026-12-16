"""Dense per-frame camera-path gate for WORLD reels (Dec 15, post 49671457290, billy 281).

The style gate renders two stills a shot (25% / 60%). guard_frames (post time) reads the finished mp4 frame by frame: it blocked billy 281 with "short shot: 13 frames at 15.1s (frame 453-465)"
although every gated still was clean. The camera of the factory line cut to its pad 15 frames before the line starts (the weights in worldpic.ts) and stood 2 cm from a 12 m rig box of the
neighbour pad: a yellow wall over the whole frame for 10 frames, then the sweep past it read as a second cut. Neither the cut frame nor the frames after it are ever a gated still.

toon/scripts/campath.mjs evaluates the REAL camera (worldpic.ts, no pixels, ~0.2 s a frame) for every frame: lens, look point and `gap` (how far the first rig mesh stands on the view's centre ray).
This module judges that path with the same numbers the post-time guard uses (guard_frames.MIN_SHOT), BLOCKING, thresholds never loosened:
  camera_short_shot  two camera cuts (a lens / look jump of >= CUT_M metres in one frame) closer than MIN_SHOT frames
  lens_blocked       the lens stands within GAP_M of a rig mesh on the view's centre ray for >= GAP_RUN frames in a row (a wall over the picture)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CUT_M = 4.0        # metres the lens (or the look point) moves in ONE frame to count as a cut (a walking camera moves < 0.5 m a frame, a flight a few tenths)
GAP_M = 1.5        # the first rig mesh on the centre ray is nearer than this = the lens is against a wall
GAP_RUN = 3        # ... for this many frames in a row
try:
    from .guard_frames import MIN_SHOT
except Exception:  # noqa: BLE001
    MIN_SHOT = 20


def _dist(a: list[float], b: list[float]) -> float:
    return max(abs(x - y) for x, y in zip(a, b))


def analyse(path: list[dict], min_shot: int = MIN_SHOT, cut_m: float = CUT_M, gap_m: float = GAP_M, gap_run: int = GAP_RUN) -> list[dict]:
    """fails of one camera path ([{f, shot, from, look, gap}], one entry a frame, frames without a world have no `from`)"""
    fails: list[dict] = []
    cuts: list[int] = []
    prev = None
    for r in path:
        if "from" not in r:
            prev = None
            continue
        if prev is not None and (_dist(r["from"], prev["from"]) >= cut_m or _dist(r["look"], prev["look"]) >= cut_m):
            cuts.append(int(r["f"]))
        prev = r
    n = len(path)
    edges = [0] + cuts + [n]
    for i in range(1, len(edges) - 1):      # the first / last picture may be cut by the clip edge (guard_frames does the same): only the pictures BETWEEN two camera cuts count
        a, b = edges[i], edges[i + 1]
        if i + 1 < len(edges) - 1 and b - a < min_shot:
            fails.append({"rule": "camera_short_shot", "shot": None, "frame": a, "detail": f"the camera cuts at frame {a} and again at {b}: a {b - a}-frame picture (< {min_shot}); guard_frames blocks it after the render"})
    run, start = 0, 0
    for r in path:
        g = r.get("gap")
        if g is not None and g < gap_m:
            if run == 0:
                start = int(r["f"])
            run += 1
        else:
            if run >= gap_run:
                fails.append({"rule": "lens_blocked", "shot": r.get("shot"), "frame": start, "detail": f"frames {start}-{start + run - 1}: a rig mesh stands < {gap_m} m in front of the lens (a wall over the picture)"})
            run = 0
    if run >= gap_run:
        fails.append({"rule": "lens_blocked", "shot": path[-1].get("shot"), "frame": start, "detail": f"frames {start}-{start + run - 1}: a rig mesh stands < {gap_m} m in front of the lens (a wall over the picture)"})
    return fails


def has_world(props: dict) -> bool:
    return any(s.get("world") for s in (props.get("ah") or {}).get("shots") or [])


def run(props_path: str, out_json: str, timeout: int = 1500) -> list[dict]:
    """evaluate the camera of every frame (node, toon/scripts/campath.mjs) and judge it"""
    props = json.loads(Path(props_path).read_text(encoding="utf-8"))
    if not has_world(props):
        return []
    from .quality_gates import node_cmd
    r = subprocess.run([*node_cmd(), "scripts/campath.mjs", str(Path(props_path).resolve()), str(Path(out_json).resolve())], cwd=ROOT / "toon", capture_output=True, text=True, timeout=timeout, env=os.environ.copy())
    if r.returncode != 0 or not Path(out_json).exists():
        return [{"rule": "camera_path_missing", "shot": None, "frame": None, "detail": f"campath.mjs failed ({r.returncode}): {(r.stderr or r.stdout)[:500]} ... {(r.stderr or r.stdout)[-200:]}"}]
    return analyse(json.loads(Path(out_json).read_text(encoding="utf-8")))


def merge(prefix: str, props_path: str, v: dict) -> list[dict]:
    """ci/run_gate.py: fold the camera-path fails into the verdict (<prefix>gates.json too). A WORLD reel whose path could not be evaluated FAILS (gate-clean must mean post-clean)."""
    add = run(props_path, f"{prefix}campath.json")
    if add:
        v["ok"] = False
        v["fails"] = list(v.get("fails") or []) + add
        v.setdefault("summary", {})["camera_path"] = len(add)
        gp = Path(f"{prefix}gates.json")
        g = json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {}
        if isinstance(g, dict):
            g["ok"] = False
            g["fails"] = v["fails"]
            g.setdefault("summary", {})["camera_path"] = len(add)
            gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
    return add


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("props")
    ap.add_argument("--out", default="campath.json")
    a = ap.parse_args(argv)
    f = run(a.props, a.out)
    print(json.dumps(f, indent=1))
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
