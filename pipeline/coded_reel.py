"""Coded reel (pilot, Dec 17): one hand-coded Short (toon/src/videos/coded/<id>/) rendered with the channel's voice, captions and music, gated, posted.

  python -m pipeline.coded_reel props  --id 300 --out props.json [--fake]   timing props for the Remotion composition (real voice from the flow cache; --fake = estimated timings for local stills)
  python -m pipeline.coded_reel audio  --id 300 --out mix.wav --info info.json   voice + music bed (ducked) -> wav; audio + clarity checks -> info (for run.gate)
  python -m pipeline.coded_reel mux    --video silent.mp4 --audio mix.wav --out final.mp4
  python -m pipeline.coded_reel stills --props props.json                     probe frames: the gate frames of every shot (quality_gates.gate_fracs)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
GAP = 0.16          # silence between two lines (s)
LEAD = 0.25         # silence before the first word
TAIL = 0.9          # hold after the last word


PROBLEM_MAX = 4     # Dec 18 (Sam: "a reel fails if too many problems"): 4+ small problems = fail. Both posted reels (UPS, Dunesday) scored 3.
                    # Never raise it. The weekly review (content/CODED_REEL_WEEKLY.md) lowers it to 3 once a week of reels all score <= 2.


def problem_points(rv: dict | None, scan: list | None, eyes_r: dict | None) -> list[str]:
    """the small problems of one render, one string each (see the PROBLEM_MAX note in main)."""
    out = [f"warn {w.get('rule')}: {w.get('why')}" for w in (rv or {}).get("warn", [])]
    out += [f"scan: {x}" for x in (scan or [])]
    seen: list[str] = []
    for e in (eyes_r or {}).get("problems") or []:
        key = re.sub(r"[^a-z ]", "", str(e).lower())
        key = " ".join(w for w in key.split() if w not in ("frame", "frames", "in", "at", "the", "a"))[:40]
        if key and key not in seen:
            seen.append(key)
            out.append(f"eyes: {e}")
        if len(seen) >= 3:
            break
    try:
        sys.path.insert(0, str(ROOT / "ci"))
        import coded_review as cr
        src = cr.src_dir()
        kp = (src / "known_problems.json") if src else None
        if kp and kp.exists():
            out += [f"known: {x}" for x in json.loads(kp.read_text(encoding="utf-8"))]
    except Exception as e:  # noqa: BLE001
        out.append(f"known_problems.json unreadable ({e!r})")
    return out


def shot_counts(nlines: int) -> list[int]:
    """shots per spoken line of the reel named in ci/coded_reel.json: counted from its shots.json ("line" of every shot, 0-based);
    the UPS pilot's table when there is none (Dec 18, Dunesday: the counts were hard-coded for UPS)."""
    try:
        name = json.loads((ROOT / "ci" / "coded_reel.json").read_text(encoding="utf-8")).get("name")
        d = json.loads((ROOT / "toon" / "src" / "videos" / "coded" / str(name) / "shots.json").read_text(encoding="utf-8"))
        sh = d.get("shots") if isinstance(d, dict) else d
        c = [0] * nlines
        for x in sh:
            c[int(x["line"])] += 1
        if all(c):
            return c
    except Exception:  # noqa: BLE001
        pass
    return [2, 2, 2, 2, 3, 2, 2, 2, 2][:nlines] + [2] * max(0, nlines - 9)


def script_for(sid: str) -> tuple[Path, dict]:
    p = next((ROOT / "content" / "scripts").glob(f"{sid}-*.json"))
    return p, json.loads(p.read_text(encoding="utf-8"))


def voiced_lines(script: dict):
    """[(line text, audio float32 at tts.SAMPLE_RATE, [(word, start, end)])] from the flow cache the voice job wrote (Gemini Puck, the channel voice)."""
    from . import tts
    out = []
    for sc in script["scenes"]:
        line = tts.speakable(sc["narration"])
        if not tts.flow_ready(line):
            raise RuntimeError(f"no voice for: {line[:60]} (run python -m pipeline.voice_prepass first)")
        a, words = tts.flow_load(line)
        out.append((sc["narration"], a, words))
    return out


def script_words(text: str, words) -> list[tuple[str, float]]:
    """caption words = the SCRIPT's own tokens, timed by the voice's word timings (Dec 18, Dunesday: Whisper heard "Doomsday" as
    "Dune's day" and "cost" as "costs", and the captions showed it). Tokens are matched in order (difflib); a script token Whisper
    split or misheard takes the time of the heard piece(s) it replaces; a token with no heard match is placed between its neighbours."""
    import difflib
    import re
    toks = text.split()
    heard = [(str(w[0]), float(w[1])) for w in words]
    if not toks or not heard:
        return heard
    nz = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())  # noqa: E731
    sm = difflib.SequenceMatcher(a=[nz(t) for t in toks], b=[nz(w) for w, _ in heard], autojunk=False)
    at: list[float | None] = [None] * len(toks)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                at[i1 + k] = heard[j1 + k][1]
        elif tag == "replace":
            t0 = heard[j1][1]
            t1 = heard[j2][1] if j2 < len(heard) else heard[j2 - 1][1] + 0.25
            for k in range(i2 - i1):
                at[i1 + k] = t0 + (t1 - t0) * k / (i2 - i1)
    for i in range(len(at)):      # unmatched script tokens: between the neighbours
        if at[i] is None:
            prev = next((at[j] for j in range(i - 1, -1, -1) if at[j] is not None), 0.0)
            nxt = next((at[j] for j in range(i + 1, len(at)) if at[j] is not None), None)
            at[i] = prev + 0.18 if nxt is None else (prev + nxt) / 2
    for i in range(1, len(at)):
        at[i] = max(at[i], at[i - 1] + 0.05)
    return [(t, round(float(a), 3)) for t, a in zip(toks, at)]


def props(args) -> int:
    _, s = script_for(args.id)
    lines, t = [], LEAD
    if args.fake:
        for sc in s["scenes"]:
            toks = sc["narration"].split()
            d = len(toks) / 2.9
            lines.append({"a": round(t * FPS), "n": round(d * FPS), "text": sc["narration"], "label": sc.get("label", ""),
                          "words": [{"w": w, "t": round(i * d / len(toks), 3)} for i, w in enumerate(toks)]})
            t += d + GAP
    else:
        from . import tts
        for text, a, words in voiced_lines(s):
            d = len(a) / tts.SAMPLE_RATE
            lines.append({"a": round(t * FPS), "n": round(d * FPS), "text": text, "label": s["scenes"][len(lines)].get("label", ""),
                          "words": [{"w": w, "t": tt} for w, tt in script_words(text, words)],
                          "heard": " ".join(str(w[0]) for w in words)})
            t += d + GAP
    frames = int(math.ceil((t - GAP + TAIL) * FPS))
    Path(args.out).write_text(json.dumps({"lines": lines, "frames": frames}, indent=1), encoding="utf-8")
    print(f"[coded] {len(lines)} lines, {frames} frames ({frames / FPS:.1f} s)")
    return 0


def audio(args) -> int:
    """the voice lines at their props times + the channel's synthesized music bed ducked under them; audio_check + clarity_check as render.py runs them"""
    import numpy as np
    import soundfile as sf
    from . import audio_check, clarity_check, music, tts
    _, s = script_for(args.id)
    sr = tts.SAMPLE_RATE
    pr = json.loads(Path(args.props).read_text(encoding="utf-8"))
    total = int(pr["frames"] / FPS * sr)
    voice = np.zeros(total, dtype=np.float32)
    vl = voiced_lines(s)

    class Sc:      # the minimal scene shape audio_check / clarity_check read
        def __init__(self, narration, a, words):
            self.narration, self.audio = narration, a
            from .render import Word
            self.words = [Word(str(w[0]), float(w[1]), float(w[2])) for w in words]
            self.duration = len(a) / sr
    scenes, starts = [], []
    for (text, a, words), ln in zip(vl, pr["lines"]):
        st = int(ln["a"] / FPS * sr)
        voice[st:st + len(a)] += a[: max(0, total - st)]
        scenes.append(Sc(text, a, words))
        starts.append(ln["a"] / FPS)
    for i, sc in enumerate(scenes):      # a scene lasts until the next line starts (the gap is part of it), as in render.py
        sc.duration = (starts[i + 1] if i + 1 < len(starts) else total / sr) - starts[i]
    mix = voice.copy()
    if music.MUSIC_GAIN > 0:
        bed = music.bed(total / sr, sr, seed=s.get("slug", "coded"), mood=s.get("format"))
        bed = np.pad(bed, (0, max(0, total - len(bed))))[:total]
        mix = mix + music.duck(bed, voice, sr) * music.MUSIC_GAIN
    st_arr = np.array(starts + [total / sr])
    issues, stats = audio_check.check(scenes, st_arr, [], voice, mix, sr)
    ci, cs = clarity_check.check(scenes, st_arr, mix, sr)
    issues += ci
    stats.update(cs)
    sf.write(args.out, np.clip(mix, -1, 1), sr)
    info = {"seconds": round(total / sr, 2), "timed_words": all(sc.words for sc in scenes), "images_ok": [], "blank_frames": [], **stats, "audio_issues": issues}
    Path(args.info).write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[coded] audio {info['seconds']} s, issues {issues}, clarity {stats.get('clarity')}")
    return 0


def mux(args) -> int:
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", args.video, "-i", args.audio, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", args.out]
    subprocess.run(cmd, check=True)
    print(f"[coded] muxed {args.out}")
    return 0


def stills(args) -> int:
    """the frames the stills gate probes: every shot at the gate fractions (pipeline/quality_gates.gate_fracs), comma list on stdout"""
    sys.path.insert(0, str(ROOT))
    from .quality_gates import gate_fracs
    pr = json.loads(Path(args.props).read_text(encoding="utf-8"))
    lines = pr["lines"]
    counts = shot_counts(len(lines))
    out = []
    for i, ln in enumerate(lines):
        c = counts[i]
        end = lines[i + 1]["a"] if i + 1 < len(lines) else pr["frames"]
        a0 = 0 if i == 0 else ln["a"]
        span = end - a0
        for j in range(c):
            a, b = a0 + span * j // c, a0 + span * (j + 1) // c
            n = (pr["frames"] - a) if (i == len(lines) - 1 and j == c - 1) else b - a
            for fr in gate_fracs(n):
                out.append(a + min(n - 1, max(0, int(n * fr))))
    print(",".join(str(x) for x in sorted(set(out))))
    return 0


def make(args) -> int:
    """concat the shard parts, mux the mixed audio, run every blocking gate (run.gate on the audio info: clarity / breath / clipping / timed
    captions / blank frames; run.guards: guard_frames on the finished mp4; eyes: Gemini looks at every frame; the stills-gate verdict of
    ci/coded_gate.py: probe rules + pixel gates + like_other_short), write summary.json; upload PUBLIC only with --post and zero blockers."""
    import datetime as dt
    from . import run as old
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    path, script = script_for(args.id)
    parts = sorted(Path(args.parts).glob("part_*.mp4"), key=lambda p: int(p.stem.split("_")[1]))
    lst = out / "parts.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts), encoding="utf-8")
    silent = out / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)], check=True)
    video = out / f"{path.stem}.mp4"
    mux(argparse.Namespace(video=str(silent), audio=args.audio, out=str(video)))
    info = json.loads(Path(args.info).read_text(encoding="utf-8"))
    pr = json.loads(Path(args.props).read_text(encoding="utf-8"))
    want = pr["frames"]
    got = None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(silent)], capture_output=True, text=True, timeout=120)
        got = int(r.stdout.strip())
    except Exception:  # noqa: BLE001
        pass
    blockers: list[str] = []
    if got != want:
        blockers.append(f"render incomplete: {got} of {want} frames ({len(parts)} parts)")
    if info.get("clarity") is None:
        blockers.append("clarity not measured (Whisper missing): not posted")
    gs = {**script, "scenes": [{**sc, "visual": sc.get("visual") or {"type": "coded"}} for sc in script["scenes"]]}      # run.gate's chart-zone check reads scenes[].visual (a coded reel has no chart scenes)
    blockers += old.gate(gs, info) + old.guards(gs, video)
    if os.environ.get("AUDIO_CHECK") == "strict" and info.get("audio_issues"):
        blockers.append(f"audio check: {len(info['audio_issues'])} issue(s)")
    eyes_r = None
    rv = None
    try:
        from . import eyes
        eyes_r = eyes.look(video, script)
        blockers += eyes.report(path.stem, eyes_r)
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=eyes::{e!r}")
    scan = []
    try:
        from . import scenesheet
        scan = scenesheet.scan_report(path.stem, video)
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=scene scan::{e!r}")
    try:
        g = json.loads(Path(args.gates).read_text(encoding="utf-8"))
        if not g.get("ok"):
            rules: dict = {}
            for f in g.get("fails") or []:
                rules[str(f.get("rule"))] = rules.get(str(f.get("rule")), 0) + 1
            blockers += [f"stills gate {k}: {v} fail(s)" for k, v in sorted(rules.items())] or ["stills gate: not ok"]
    except Exception as e:  # noqa: BLE001
        blockers.append(f"stills gate: no verdict ({e!r}) - not posted")
    # Dec 18 (UPS review): the finished-video rules of ci/coded_review.py (dead stretches, rendered skin tones vs the shot list).
    # The pre-render rules already ran in ci/coded_gate.py (their fails are counted above). A crash here blocks: never post unreviewed.
    try:
        sys.path.insert(0, str(ROOT / "ci"))
        import coded_review as cr
        g_path = Path(args.gates)
        probe_p = g_path.with_name(g_path.name.replace("gates.json", "probe.json"))
        probe = json.loads(probe_p.read_text(encoding="utf-8")) if probe_p.exists() else []
        src = cr.src_dir()
        rv = cr.review(str(video), pr, probe, str(src) if src else None, cr.load_shots(src))
        (out / "review.json").write_text(json.dumps(rv, indent=1), encoding="utf-8")
        rules: dict = {}
        for x in rv["blocking"]:
            if x["rule"] in ("dead_stretch", "skin_tones", "skin_drift"):
                rules[x["rule"]] = rules.get(x["rule"], 0) + 1
        blockers += [f"coded review {k}: {v}" for k, v in sorted(rules.items())]
    except Exception as e:  # noqa: BLE001
        blockers.append(f"coded review: failed ({e!r}) - not posted")
    # Dec 18 (Sam): "a reel fails if too many problems". Small problems that do not block alone are counted; PROBLEM_MAX or more blocks.
    # 1 point each: coded review warns, scene-scan findings, Gemini eyes problems (near-duplicates merged, at most 3), and every line of
    # the reel's own known_problems.json (problems the routine saw by eye and left in). Weekly review: content/CODED_REEL_WEEKLY.md.
    problems = problem_points(rv, scan, eyes_r)
    if len(problems) >= PROBLEM_MAX:
        blockers.append(f"too many problems: {len(problems)} (limit {PROBLEM_MAX - 1}) - " + " | ".join(problems)[:600])
    try:
        old.save_cover(video, out / "cover.jpg")
        mids = []
        counts = shot_counts(len(pr["lines"]))
        for i, ln in enumerate(pr["lines"]):
            end = pr["lines"][i + 1]["a"] if i + 1 < len(pr["lines"]) else pr["frames"]
            a0 = 0 if i == 0 else ln["a"]
            for j in range(counts[i]):
                mids.append(round((a0 + (end - a0) * (j + 0.5) / counts[i]) / FPS, 2))
        old.contact_sheet(video, mids, out / "reel_sheet.jpg")
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=sheet::{e!r}")
    summary = {"id": path.stem, "frames": got, "seconds": info.get("seconds"), "clarity": info.get("clarity"), "audio_issues": info.get("audio_issues"),
               "eyes": {k: (eyes_r or {}).get(k) for k in ("score", "problems", "best_fix", "model")} if eyes_r else None, "scene_scan": scan,
               "problems": problems, "blockers": blockers, "posted": False, "at": dt.datetime.now(dt.timezone.utc).isoformat()}
    if not blockers and args.post:
        from . import yt_upload
        up = yt_upload.upload_short(video, script, None, public=True)      # PUBLIC now: no publishAt, no schedule; AI disclosure + tags come from yt_upload / metadata
        summary["posted"] = bool(up)
        summary["upload"] = {k: v for k, v in (up or {}).items() if k != "token"}
        if not up:
            summary["blockers"] = ["YouTube upload failed"]
    elif blockers:
        print(f"::error title={path.stem} blocked::not posted - {'; '.join(blockers)}")
    else:
        print("[coded] every gate passed; dry run: nothing uploaded")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=1, default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("props"); p.add_argument("--id", required=True); p.add_argument("--out", required=True); p.add_argument("--fake", action="store_true")
    a = sub.add_parser("audio"); a.add_argument("--id", required=True); a.add_argument("--props", required=True); a.add_argument("--out", required=True); a.add_argument("--info", required=True)
    m = sub.add_parser("mux"); m.add_argument("--video", required=True); m.add_argument("--audio", required=True); m.add_argument("--out", required=True)
    s = sub.add_parser("stills"); s.add_argument("--props", required=True)
    k = sub.add_parser("make")
    for x in ("--id", "--parts", "--audio", "--info", "--props", "--gates", "--out-dir"):
        k.add_argument(x, required=True)
    k.add_argument("--post", action="store_true")
    g = ap.parse_args(argv)
    return {"props": props, "audio": audio, "mux": mux, "stills": stills, "make": make}[g.cmd](g)


if __name__ == "__main__":
    sys.exit(main())
