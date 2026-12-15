"""Dec 15: the post-time checks of the WORLD post (pipeline/run.gate + guards on the finished mp4) that the style gate can run WITHOUT rendering the mp4, so a gate-clean reel is post-clean.

Practice post 49541667209 (script 281) rendered but was blocked by "one-breath run of 9.52s" and "guard_frames: short shot" while the style gate (stills only) was clean. These checks run in the gate's voice step
(same cache, same env as the render): the REAL scene timeline the render will mux (Renderer.prepare on the cached voice) is built and
  (1) audio: audio_check on the assembled voice, blocking on exactly the post's rules (run.gate: longest breath > 8 s, clipping > 5 %, no word timings),
  (2) timeline: every scene of the gated plan (props plan.scenes n) must be as long as the real scene (the post muxes plate j of scene i at the real time of scene i; a scene that is shorter / longer than its plan cuts the camera flight
      at the scene end / freezes the last plate, and puts a cut where the guard_frames "short shot" was found).
  python -m pipeline.post_checks --id 281 --props ci/gate_props/billy.json --out gate_out/g_post_checks.json
Result {ok, fails:[{rule, detail}], scenes_real, scenes_plan, longest_breath}; ci/run_gate.py merges the fails into the reel's verdict (blocking)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
BREATH_BLOCK = 8.0          # pipeline/run.gate: longest_breath > 8 holds the post
PLAN_PAD = 4                # frames: toon.py pads every scene's recorded range by +-2 (plates for a frame one tick off either end), so a plan scene is 2-3 frames LONGER than the real one by design (cloud run 49547367604: 2-3 on every scene of all 6 reels)


def audio_fails(info: dict) -> list[dict]:
    """the audio blockers of pipeline/run.gate, from audio_check's stats (kept in step with run.gate)"""
    out = []
    if (info.get("longest_breath") or 0) > BREATH_BLOCK:
        out.append({"rule": "one_breath", "detail": f"one-breath run of {info['longest_breath']}s (the post holds anything over {BREATH_BLOCK:g}s)"})
    if (info.get("clipped_pct") or 0) > 0.05:
        out.append({"rule": "audio_clipping", "detail": f"audio clipping {info['clipped_pct']}%"})
    return out


def timeline_fails(real: list[int], plan: list[int]) -> list[dict]:
    """real = frames of each scene as the render muxes it; plan = n of each scene of the gated props"""
    out = []
    if len(real) != len(plan):
        return [{"rule": "plan_timeline", "detail": f"{len(real)} scenes in the voice, {len(plan)} in the gated plan"}]
    for i, (r, p) in enumerate(zip(real, plan)):
        if not 0 <= p - r <= PLAN_PAD:      # real LONGER than the plan = plates missing (the last picture freezes); far shorter = the plan is not this voice
            out.append({"rule": "plan_timeline", "detail": f"scene {i}: {r} frames in the render, {p} in the gated plan (cuts / camera flights land at the wrong frames: guard_frames 'short shot')"})
    return out


def real_timeline(script: dict):
    """-> (scene frames [int], audio_check stats): Renderer.prepare on the cached voice (never voices: a cache miss raises), assembled as Renderer.render does"""
    import numpy as np
    from . import audio_check, music, tts
    from .render import Renderer
    r = Renderer(script, load_images=False)
    scenes = r.prepare()
    sr = tts.SAMPLE_RATE
    audio = np.concatenate([np.pad(sc.audio, (0, int(round(sc.duration * sr)) - len(sc.audio))) for sc in scenes])
    starts = np.cumsum([0] + [sc.duration for sc in scenes])
    voice = audio.copy()
    if music.MUSIC_GAIN > 0:
        bed = music.bed(len(audio) / sr, sr, seed=script.get("slug") or script.get("company", ""), mood=script.get("format"))
        bed = np.pad(bed, (0, max(0, len(audio) - len(bed))))[: len(audio)]
        audio = audio + music.duck(bed, audio, sr) * music.MUSIC_GAIN
    issues, stats = audio_check.check(scenes, starts, r.joins, voice, audio, sr)
    return [int(round(sc.duration * FPS)) for sc in scenes], int(math.ceil(len(audio) / sr * FPS)), issues, stats


def run(sid: str, props: str | None) -> dict:
    sp = next(iter((ROOT / "content" / "scripts").glob(f"{sid}-*.json")), None) or ROOT / "content" / "scripts" / f"{sid}.json"
    script = json.loads(sp.read_text(encoding="utf-8"))
    rep: dict = {"id": str(sid), "fails": []}
    real, total, issues, stats = real_timeline(script)
    rep.update(scenes_real=real, total_real=total, longest_breath=stats.get("longest_breath"), audio_issues=issues)
    rep["fails"] += audio_fails(stats)
    if props:
        plan = (json.loads(Path(props).read_text(encoding="utf-8")).get("plan") or {})
        pn = [int(s.get("n", 0)) for s in plan.get("scenes") or []]
        rep.update(scenes_plan=pn, total_plan=plan.get("total"))
        rep["fails"] += timeline_fails(real, pn)
    rep["ok"] = not rep["fails"]
    return rep


def merge(prefix: str, job: dict, v: dict) -> list[dict]:
    """ci/run_gate.py: fold <prefix>post_checks.json into the verdict of a reel that has a "voice" key (a voiced reel without the file FAILS: gate-clean must mean post-clean). Returns the fails added."""
    if not job.get("voice"):
        return []
    f = Path(f"{prefix}post_checks.json")
    try:
        rep = json.loads(f.read_text(encoding="utf-8"))
        add = [{"rule": x["rule"], "shot": None, "frame": None, "detail": x["detail"]} for x in rep.get("fails") or []]
    except Exception as e:  # noqa: BLE001
        add = [{"rule": "post_checks_missing", "shot": None, "frame": None, "detail": f"{f.name} not readable ({type(e).__name__}): the post-time checks did not run"}]
    if add:
        v["ok"] = False
        v["fails"] = list(v.get("fails") or []) + add
        v.setdefault("summary", {})["post_checks"] = len(add)
        gp = Path(f"{prefix}gates.json")
        g = json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {}
        if isinstance(g, dict):
            g["ok"] = False
            g["fails"] = v["fails"]
            g.setdefault("summary", {})["post_checks"] = len(add)
            gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
    return add


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--props")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    try:
        rep = run(a.id, a.props)
    except Exception as e:  # noqa: BLE001
        rep = {"id": a.id, "ok": False, "fails": [{"rule": "post_checks_crashed", "detail": f"{type(e).__name__}: {e}"}]}
    Path(a.out).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("[post_checks]", json.dumps({k: rep.get(k) for k in ("ok", "scenes_real", "scenes_plan", "total_real", "total_plan", "longest_breath", "fails")}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
