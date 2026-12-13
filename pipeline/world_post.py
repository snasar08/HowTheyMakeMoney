"""WORLD post path (Dec 13, Sam paused the old-look Shorts): one WORLD Short a day, rendered in full and posted only when EVERY gate passes.

    python -m pipeline.world_post plan --out ids.txt [--id 279] [--dry]     which script is due (one id; nothing when no slot is open / none due)
    python -m pipeline.world_post run --id 279 [--dry]                      render the mp4 (the old pipeline's voice / captions / music / mux, Renderer), gate it, upload

Used by .github/workflows/world-post.yml (plan -> voice -> lpplan -> toonplan -> 20 toon shards + the stills gate -> make). The stills gate (ci/run_gate.py on the SAME props the shards render:
the blocking render gates + like_other_short against content/look_ledger.json) runs in its own job; `run` reads its verdict from WORLD_GATE_DIR (g_gates.json + g_look.json).
`run` posts ONLY when: the plan the toon shards drew is exactly the one the style gate accepted (pipeline/gate_plan.py pin report; missing / changed script / retimed = nothing renders), the mp4 rendered, the old pipeline's mp4 gate + guards pass, the stills gate is ok (no like_other_short), and UPLOAD_MODE=youtube (never in --dry).
Anything else: the script goes to needs_fix with the reasons (the stills verdict stays in the results), nothing is posted.
Slot: the existing slot logic (pipeline.publish.publish_slots; the workflow sets POST_SLOTS=12:00, MAX_PER_DAY=1). Upload: pipeline.yt_upload.upload_short (private + publishAt, AI disclosure, tags)."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

from . import look_ledger as ll
from .publish import HORIZON_H, TZ, posting_started, publish_slots, taken_slots

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "content" / "scripts"
OUT = ROOT / "out"
STATUSES = tuple(s for s in os.environ.get("WORLD_STATUS", "ready,draft").split(",") if s)


CLEAN = ROOT / "content" / "world_gate_clean.json"   # {"<script id>": "<cloud style-gate run id>"}: scripts whose last style run was gate-clean (add an id once its run is clean)


def gate_clean_ids(path: Path | None = None) -> set[str]:
    try:
        return {str(k) for k in json.loads((path or CLEAN).read_text(encoding="utf-8"))}
    except Exception:  # noqa: BLE001
        return set()


def eligible(path: Path, s: dict, clean: set[str] | None = None) -> str | None:
    """None when the script may be picked; else why not. Needs the CURRENT world lint (skeleton + arc rules) with no errors AND a gate-clean last style run. Skipped scripts keep their status (never needs_fix)."""
    from .lint import lint
    sid = path.stem.split("-")[0]
    if sid not in (gate_clean_ids() if clean is None else clean):
        return "no gate-clean style run recorded"
    try:
        err, _ = lint(s)
    except Exception as e:  # noqa: BLE001
        return f"lint crashed ({e!r})"
    return f"fails the current world lint: {err[0]}" if err else None


def due(statuses=STATUSES, scripts_dir: Path | None = None, clean: set[str] | None = None) -> list[Path]:
    """WORLD scripts waiting to post: format world, a status in `statuses` (ready first, then by id), never delivered / needs_fix."""
    rows = []
    for p in sorted((scripts_dir or SCRIPTS).glob("*.json")):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if s.get("format") != "world" or s.get("status") not in statuses or s.get("delivered"):
            continue
        if eligible(p, s, clean):
            continue
        rows.append((statuses.index(s["status"]), p.name, p))
    return [r[2] for r in sorted(rows)]


def _all_scripts() -> list[dict]:
    out = []
    for p in SCRIPTS.glob("*.json"):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass
    return out


def open_slot(now: dt.datetime | None = None, dry: bool = False) -> dt.datetime | None:
    """the next free posting slot (existing logic: POST_SLOTS / MAX_PER_DAY / rolling limits / HORIZON_H), or None"""
    slots = publish_slots(1, now=now, taken=taken_slots(_all_scripts()), horizon_h=None if dry else HORIZON_H)
    return slots[0] if slots else None


def plan(args) -> int:
    if not args.dry and not args.id and not posting_started():
        print("[world_post] posting has not started; nothing to do")
        return 0
    queue = [p for p in SCRIPTS.glob(f"{args.id}*.json")] if args.id else due()
    if not queue:
        print("[world_post] no WORLD script is due")
        return 1
    if not args.dry and not args.id and open_slot() is None:
        print("[world_post] every slot in the next hours already has a post; nothing to do")
        return 0
    ids = [queue[0].stem.split("-")[0]]
    if args.out:
        Path(args.out).write_text("\n".join(ids) + "\n")
    print(f"[world_post] plan: {[queue[0].stem]}")
    return 0


def _ffprobe_seconds(video: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], capture_output=True, text=True, timeout=60)
        return round(float(r.stdout.strip()), 2)
    except Exception:  # noqa: BLE001
        return None


def stills_verdict(gate_dir: Path | None) -> tuple[list[str], dict]:
    """(blockers, summary) from the stills gate job's folder (g_gates.json + g_look.json): a missing verdict, a failing one or a missing ledger check all BLOCK"""
    if not gate_dir:
        return ["stills gate: no verdict folder (WORLD_GATE_DIR) - not posted"], {}
    d = Path(gate_dir)
    gj = next(iter(sorted(d.glob("*gates.json"))), None)
    if gj is None:
        return ["stills gate: no g_gates.json (the gate job did not finish) - not posted"], {}
    try:
        g = json.loads(gj.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return [f"stills gate: g_gates.json unreadable ({e!r})"], {}
    out = []
    if not next(iter(sorted(d.glob("*look.json"))), None):
        out.append("like_other_short: no look fingerprint (ledger check did not run) - not posted")
    if not g.get("ok"):
        fails = g.get("fails") or []
        rules = {}
        for f in fails:
            rules.setdefault(str(f.get("rule")), []).append(f)
        out += [f"stills gate {r}: {len(v)} fail(s)" + (f" ({v[0].get('detail')})" if r == "like_other_short" and v[0].get("detail") else "") for r, v in sorted(rules.items())] or ["stills gate: not ok"]
    return out, {"ok": bool(g.get("ok")), "summary": g.get("summary"), "fails": (g.get("fails") or [])[:20]}


def run(args) -> int:
    from . import run as old
    from .render import NewLookMissing, render_script

    cands = list(SCRIPTS.glob(f"{args.id}*.json"))
    if not cands:
        print(f"::error::no script {args.id}")
        return 1
    path = cands[0]
    script = json.loads(path.read_text(encoding="utf-8"))
    video = OUT / f"{path.stem}.mp4"
    dry = bool(args.dry)
    mode = "none" if dry else os.environ.get("UPLOAD_MODE", "none")
    res_dir = Path(os.environ.get("WORLD_RESULT_DIR") or ROOT / "world_post_out")
    res_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"id": path.stem, "dry": dry, "upload_mode": mode, "started": dt.datetime.now(dt.timezone.utc).isoformat()}
    blockers: list[str] = []
    info: dict = {}
    from . import gate_plan
    pin_why = gate_plan.pin_blocker(os.environ.get("WORLD_PIN_REPORT"))      # Dec 13: the render shards drew the plan the style gate accepted (pipeline/gate_plan.py); no pin = nothing posts
    if pin_why:
        summary.update(rendered=False, posted=False, blockers=[pin_why], note="the gated plan could not be used: nothing rendered, nothing posted, the script keeps its status")
        (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        print(f"::error title={path.stem} blocked::{pin_why}")
        return 0
    try:
        info = render_script(path, video)
        summary.update(rendered=True, render_seconds=info.get("seconds"), mp4_bytes=video.stat().st_size, mp4_seconds=_ffprobe_seconds(video))
        print(f"[world_post] rendered {video.name}: {info.get('seconds')}s, {summary['mp4_bytes']} bytes")
        for issue in info.get("audio_issues", []):
            print(f"::warning title={path.stem} audio::{issue}")
        if info.get("audio_issues") and os.environ.get("AUDIO_CHECK") == "strict":
            blockers.append(f"audio check: {len(info['audio_issues'])} issue(s)")
        blockers += old.gate(script, info) + old.guards(script, video)
        try:   # a vision model looks at the finished Short (warn-only unless EYES=strict), as in the old path
            from . import eyes
            seen = eyes.look(video, script)
            blockers += eyes.report(path.stem, seen)
            if seen:
                info["eyes"] = {k: seen.get(k) for k in ("score", "problems", "best_fix", "model", "acts")}
        except Exception as e:  # noqa: BLE001
            print(f"::warning title=eyes::{e!r}")
        try:
            from . import scenesheet
            info["scene_scan"] = scenesheet.scan_report(path.stem, video)
        except Exception as e:  # noqa: BLE001
            print(f"::warning title=scene scan::{e!r}")
    except NewLookMissing as e:
        summary["rendered"] = False
        blockers.append(f"{e} (not posted)")
    except Exception as e:  # noqa: BLE001  nothing renders -> nothing posts; the script stays as it is
        traceback.print_exc()
        summary.update(rendered=False, error=repr(e))
        (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        print(f"::error title={path.stem}::render crashed: {e!r}")
        return 1
    gb, gs = stills_verdict(os.environ.get("WORLD_GATE_DIR"))
    blockers += gb
    summary["stills_gate"] = gs
    summary["blockers"] = blockers
    gd = os.environ.get("WORLD_GATE_DIR")
    for f in ("g_gates.json", "g_look.json", "g_sheet.jpg", "gate_run.log"):
        try:
            if gd and (Path(gd) / f).exists():
                (res_dir / f).write_bytes((Path(gd) / f).read_bytes())
        except OSError:
            pass
    if video.exists():
        try:
            old.save_cover(video, res_dir / "cover.jpg")
            if info.get("scene_mids"):
                old.contact_sheet(video, info["scene_mids"], res_dir / "reel_sheet.jpg")
        except Exception as e:  # noqa: BLE001
            print(f"::warning title=sheet::{e!r}")
    when = open_slot(dry=dry)
    summary["slot"] = when.isoformat() if when else None
    if blockers:
        summary["posted"] = False
        (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        if not dry:
            script["status"] = "needs_fix"
            script["needs_fix"] = blockers
            path.write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"::error title={path.stem} blocked::not posted - {'; '.join(blockers)}")
        return 0
    if dry or mode != "youtube":
        summary["posted"] = False
        summary["note"] = "all gates passed; " + ("dry run: nothing uploaded" if dry else f"UPLOAD_MODE={mode}: nothing uploaded")
        (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        print(f"[world_post] {summary['note']}; would post at {summary['slot']}")
        return 0
    if when is None:
        summary["posted"] = False
        summary["note"] = "all gates passed but no open slot: stays as it is"
        (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        print(f"[world_post] {summary['note']}")
        return 0
    from . import publish, yt_upload
    old.save_cover(video, ROOT / "analytics" / "covers" / f"{path.stem}.jpg")
    up = yt_upload.upload_short(video, script, when)
    if up:
        result = {"mode": "youtube", "post_at": when.isoformat(), **up}
    else:
        print("::warning::YouTube upload failed; saving as a release instead")
        result = publish._release(video, script, when)
    script["status"] = "delivered"
    script["delivered"] = {**result, "rendered_at": dt.datetime.now(dt.timezone.utc).isoformat(), "seconds": info.get("seconds"), "style": "world",
                           **({"eyes": info["eyes"]} if info.get("eyes") else {}), **({"scene_scan": info["scene_scan"]} if info.get("scene_scan") else {})}
    path.write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:      # the reel is out: it joins the look ledger (content/look_ledger.json, committed by the workflow)
        fp = json.loads(next(iter(sorted(Path(gd).glob("*look.json")))).read_text(encoding="utf-8"))
        fp["name"] = path.stem.split("-", 1)[-1] if fp.get("name") in (None, "") else fp["name"]
        ll.ledger_save(ll.ledger_add(fp))
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=ledger::could not add the reel to the look ledger: {e!r}")
    summary.update(posted=True, result={k: v for k, v in result.items() if k != "token"})
    (res_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(f"[world_post] delivered {path.stem}: {result}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--id")
    p.add_argument("--dry", action="store_true")
    p.add_argument("--out")
    r = sub.add_parser("run")
    r.add_argument("--id", required=True)
    r.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    return plan(a) if a.cmd == "plan" else run(a)


if __name__ == "__main__":
    sys.exit(main())
