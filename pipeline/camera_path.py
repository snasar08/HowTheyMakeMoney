"""Dense per-frame camera-path gate for WORLD reels (Dec 15, post 49671457290, billy 281).

The style gate renders two stills a shot (25% / 60%). guard_frames (post time) reads the finished mp4 frame by frame: it blocked billy 281 with "short shot: 13 frames at 15.1s (frame 453-465)"
although every gated still was clean. The camera of the factory line cut to its pad 15 frames before the line starts (the weights in worldpic.ts) and stood 2 cm from a 12 m rig box of the
neighbour pad: a yellow wall over the whole frame for 10 frames, then the sweep past it read as a second cut. Neither the cut frame nor the frames after it are ever a gated still.

toon/scripts/campath.mjs evaluates the REAL camera (worldpic.ts, no pixels, ~0.2 s a frame) for every frame: lens, look point and `gap` (how far the first rig mesh stands on the view's centre ray).
This module judges that path with the same numbers the post-time guard uses (guard_frames.MIN_SHOT), BLOCKING, thresholds never loosened:
  camera_short_shot  two camera cuts (a lens / look jump of >= CUT_M metres in one frame) closer than MIN_SHOT frames
  similar_shot       (Dec 16) quality_gates' look-alike rule on the camera path: within one line a shot whose size class (wide / act; an insert is exempt) equals one of the previous 2 shots' and whose median camera yaw
                     (the shot's two gate frames, quality_gates.gate_fracs) is < YAW_APART away. Before the render: the gate and the shot search see it without a pixel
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


def shot_yaws(path: list[dict], shots: list[dict]) -> dict:
    """{shot index: (line, kind, class, median yaw)} of the WORLD shots: the yaw / kind / line of the camera path at the shot's two gate frames (the frames the style gate probes; quality_gates.auto_frames)"""
    from .quality_gates import gate_fracs, shot_tail
    by = {int(r["f"]): r for r in path if "yaw" in r}
    out: dict = {}
    for i, s in enumerate(shots):
        if not s.get("world"):
            continue
        a, n = int(s["a"]), int(s["n"])
        k1, k2 = gate_fracs(n, shot_tail(s))
        rs = [by[f] for f in (a + int(n * k1), a + int(n * k2)) if f in by]
        if not rs:
            continue
        kind = rs[0].get("kind")
        ys = sorted(float(r["yaw"]) for r in rs)
        med = ys[len(ys) // 2] if len(ys) % 2 else (ys[len(ys) // 2 - 1] + ys[len(ys) // 2]) / 2      # statistics.median of the gate's own probes
        out[i] = (rs[0].get("line"), kind == "insert", 0 if kind == "insert" else (2 if kind == "wide" else 1), med)
    return out


def similar_shots(path: list[dict], shots: list[dict]) -> list[dict]:
    """quality_gates.check's similar_shot rule on the camera path (same constant YAW_APART, same previous-2 window, same class / insert exemptions)"""
    from .quality_gates import YAW_APART
    look = shot_yaws(path, shots)
    ks = sorted(look)
    fails = []
    for n, sh in enumerate(ks):
        for pj in ks[max(0, n - 2):n]:
            (l1, i1, c1, y1), (l2, i2, c2, y2) = look[pj], look[sh]
            dy = abs((y1 - y2 + 3.14159265) % 6.2831853 - 3.14159265)
            if l1 == l2 and not i1 and not i2 and c1 == c2 and dy < YAW_APART:
                fails.append({"rule": "similar_shot", "shot": sh, "frame": int(shots[sh]["a"]), "detail": f"camera path: looks like shot {pj}: same size class, camera angle {dy * 57.3:.0f} deg apart (< {YAW_APART * 57.3:.0f}) and neither is an insert"})
                break
    return fails


def analyse(path: list[dict], min_shot: int = MIN_SHOT, cut_m: float = CUT_M, gap_m: float = GAP_M, gap_run: int = GAP_RUN, shots: list[dict] | None = None) -> list[dict]:
    """fails of one camera path ([{f, shot, from, look, gap, line, kind, yaw}], one entry a frame, frames without a world have no `from`); `shots` (props ah.shots) also judges the look-alike rule"""
    fails: list[dict] = similar_shots(path, shots) if shots else []
    return fails + _motion_fails(path, min_shot, cut_m, gap_m, gap_run)


def _motion_fails(path: list[dict], min_shot: int, cut_m: float, gap_m: float, gap_run: int) -> list[dict]:
    """camera_short_shot + lens_blocked of ONE run of consecutive frames (the whole reel, or a window of the pre-render screen: the run's first / last picture is exempt like the clip edges)"""
    fails: list[dict] = []
    if not path:
        return fails
    cuts: list[int] = []
    prev = None
    for r in path:
        if "from" not in r:
            prev = None
            continue
        if prev is not None and (_dist(r["from"], prev["from"]) >= cut_m or _dist(r["look"], prev["look"]) >= cut_m):
            cuts.append(int(r["f"]))
        prev = r
    edges = [int(path[0]["f"])] + cuts + [int(path[-1]["f"]) + 1]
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


# ---------------------------------------------------------------- the pre-render screen (Dec 16, billy 49719361239 / 49758021620 / 49783300134)
# Every shot-search candidate cost a still render (~25 s a still) before the gate could see its look-alike; the camera path sees it without a pixel. screen() judges ONE candidate plan on the stretch it can change:
# the two gate frames of every shot of the owners' lines (similar_shot) and the owners' own frames +- MIN_SHOT (camera_short_shot, lens_blocked), one campath.mjs run over just those frames.
SCREEN_RULES = ("similar_shot", "camera_short_shot", "lens_blocked")


def screen_frames(shots: list[dict], owners: list[int]) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """([(a, b)] windows of consecutive frames for cuts / lens, [(f, f)] the gate frames of the lines of `owners`)"""
    from .quality_gates import gate_fracs, shot_tail
    lines = {(shots[i].get("world") or {}).get("line") for i in owners if 0 <= i < len(shots) and shots[i].get("world")}
    wins = []
    for i in owners:
        if 0 <= i < len(shots) and shots[i].get("world"):
            a, n = int(shots[i]["a"]), int(shots[i]["n"])
            wins.append((max(0, a - MIN_SHOT), a + n + MIN_SHOT))
    gates = []
    for s in shots:
        if s.get("world") and s["world"].get("line") in lines:
            a, n = int(s["a"]), int(s["n"])
            k1, k2 = gate_fracs(n, shot_tail(s))
            gates += [(a + int(n * k1),) * 2, (a + int(n * k2),) * 2]
    return wins, gates


def screen_spec(wins: list[tuple[int, int]], gates: list[tuple[int, int]]) -> str:
    return ",".join(f"{a}-{b}" for a, b in sorted(set(wins) | set(gates)))


def screen_fails(path: list[dict], shots: list[dict], owners: list[int], wins: list[tuple[int, int]]) -> list[dict]:
    """the camera-path fails of a screened path (rows of the frames campath.mjs was asked for) that are about the owners' shots: look-alikes they are part of, a short picture / blocked lens in their windows"""
    own = set(owners)
    out = []
    for f in similar_shots(path, shots):
        m = f["detail"].split("looks like shot ")
        pj = int(m[1].split(":")[0]) if len(m) > 1 else -1
        if f["shot"] in own or pj in own:
            out.append(f)
    by = {int(r["f"]): r for r in path}
    for a, b in wins:
        run = [by[f] for f in range(a, b + 1) if f in by]
        out += _motion_fails(run, MIN_SHOT, CUT_M, GAP_M, GAP_RUN)
    seen, res = set(), []
    for f in out:
        k = (f["rule"], f.get("shot"), f.get("frame"))
        if k not in seen:
            seen.add(k)
            res.append(f)
    return res


def yaws_usable(rows: list[dict], shots: list[dict]) -> bool:
    """Dec 16: the screen's own sanity check. The yaw of the gate frames must be THERE for the world shots and must not be one constant (a campath without yaw / a frozen camera would call every pair a look-alike at 0 deg): False = the screen has no believable data"""
    ys = [float(r["yaw"]) for r in rows if r.get("yaw") is not None]
    n_world = sum(1 for s in shots if s.get("world"))
    if n_world and not ys:
        return False
    return not (len(ys) >= 4 and max(ys) - min(ys) < 1e-4)


def screen(props: dict, owners: list[int], timeout: int = 600) -> list[dict] | None:
    """judge a candidate plan on the camera path BEFORE any still is rendered: the fails (rule, shot, frame, detail) about the shots in `owners`, [] = nothing seen, None = the screen could not run (the caller renders the candidate as before).
    One node run over only the frames that matter (campath.mjs `a-b,c-d`), the gate's verdict still decides"""
    import tempfile
    shots = (props.get("ah") or {}).get("shots") or []
    wins, gates = screen_frames(shots, owners)
    if not wins:
        return []
    with tempfile.TemporaryDirectory(prefix="campath_screen_") as d:
        pj = Path(d) / "props.json"
        pj.write_text(json.dumps(props), encoding="utf-8")

        def rows(spec: str, tag: str):
            oj = Path(d) / f"out_{tag}.json"
            try:
                from .quality_gates import node_cmd
                r = subprocess.run([*node_cmd(), "scripts/campath.mjs", str(pj), str(oj), spec], cwd=ROOT / "toon", capture_output=True, text=True, timeout=timeout, env=os.environ.copy())
                return json.loads(oj.read_text(encoding="utf-8")) if r.returncode == 0 and oj.exists() else None
            except Exception:  # noqa: BLE001
                return None

        g = rows(screen_spec([], gates), "g")      # stage 1: the gate frames alone (~2 s): the look-alike is what the search chases, most candidates end here
        if g is None or not yaws_usable(g, shots):
            return None
        fails = screen_fails(g, shots, owners, [])
        if fails:
            return fails
        full = rows(screen_spec(wins, gates), "w")      # stage 2: + the owners' windows for a camera cut / a lens against a wall
        return None if full is None else screen_fails(full, shots, owners, wins)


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
    return analyse(json.loads(Path(out_json).read_text(encoding="utf-8")), shots=(props.get("ah") or {}).get("shots") or [])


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
