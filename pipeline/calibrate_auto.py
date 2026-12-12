"""Dec 12 (B21): AUTOMATIC calibration of a new BUILD brand. A reel whose room was never measured (pipeline/room_fit.json) or whose insert product was never measured (pipeline/insert_fit.json)
fails plan_check --strict and the gate rule `uncalibrated` (and plans blind). That check is NEVER skipped: instead the job measures what is missing, with the same renderer, then plans again with the new tables.
  ensure(script, shots, deadline) -> report: room_fit.calibrate(<script stem>) for an unmeasured room; insert_fit calibrate + refine + flat for the unmeasured insert products (a stale table = every product again).
  A phase that does not fit before `deadline` (epoch seconds) is NOT started: the reel then fails `uncalibrated` honestly, with the report saying why.
Used by ci/run_gate.py (cloud job: the measured tables are copied to <prefix>room_fit.json / <prefix>insert_fit.json / <prefix>calib.json = the job output, so they can be committed to the branch and the next run starts calibrated)
and `python -m pipeline.plan_check <script> --strict --calibrate` (the Saturday routine). CLI: python -m pipeline.calibrate_auto content/scripts/<stem>.json"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import time
from pathlib import Path

ROOM_S = 48 * 14.0      # one still per framing slot (room_fit.calibrate), ~13 s a still on the cloud runner
INSERT_S_PER_KIND = 36 * 14.0      # insert_fit: 5 compositions x 3 probe frames, the refine pass (about as many) and the flat pass (10 stills)


ACT_S = 3 * 14.0      # act_motion: ONE still per act row and camera (probe `scan` re-poses the hero at every 0.1 s of the act clock), 2 cameras, + the bundle


def missing_acts(shots: list) -> list:
    """Dec 12 (B22, subway240: eat_bite / hang_sign / point_map were never measured, so the planner could not start them where they MOVE: idle 8): the act rows (act_motion.key) of the reel's hero shots the table lacks"""
    from . import act_motion
    tab = act_motion.load()
    out: list = []
    for s in shots:
        a = s.get("act") or {}
        k = a.get("kind")
        if not k or k in ("open_door", "door_wave") or not s.get("build") or not s.get("chars") or (s.get("cam") and not a.get("pins")):
            continue
        kk = act_motion.key(s)
        if kk and kk not in tab and kk not in out:
            out.append(kk)
    return out


def needed(shots: list) -> dict:
    from . import insert_fit, room_fit
    return {"rooms": room_fit.missing_keys(shots), "inserts": insert_fit.missing_keys(shots), "acts": missing_acts(shots)}


def ensure(script_path: str, shots: list, deadline: float | None = None, out_prefix: str | None = None) -> dict:
    """measure what the reel's shots need and the tables lack; returns {"ran": bool, "rooms": [...], "inserts": [...], "skipped": [...], "seconds": s}. Never raises for a failed render: the gate rule says `uncalibrated`"""
    from . import insert_fit, room_fit
    t0 = time.time()
    need = needed(shots)
    rep: dict = {"ran": False, "need": need, "rooms": [], "inserts": [], "acts": [], "skipped": []}
    ins_keys = list(need["inserts"]["unmeasured"]) + [k for k in need["inserts"]["noflat"] if k not in need["inserts"]["unmeasured"]]
    if need["inserts"]["stale"]:
        ins_keys = list(insert_fit.KINDS)
    if not need["rooms"] and not ins_keys and not need["acts"]:
        return rep
    saved = {k: os.environ.get(k) for k in ("SHOT_SEARCH", "PLAN_PIX")}
    os.environ["SHOT_SEARCH"] = "0"      # (calibration shots are templates: no plan-time render search)
    os.environ["PLAN_PIX"] = "0"
    try:
        stem = Path(script_path).stem
        fits = lambda s: deadline is None or time.time() + s <= deadline      # noqa: E731
        if need["rooms"]:
            if not fits(ROOM_S):
                rep["skipped"].append(f"room {need['rooms']}: {ROOM_S:.0f} s needed, {max(0, (deadline or 0) - time.time()):.0f} s left")
            else:
                try:
                    with contextlib.redirect_stdout(sys.stderr):
                        room_fit.calibrate(stem, props_dir=f"{out_prefix}room_fit_out" if out_prefix else "room_fit_out")
                    room_fit._cache.clear()
                    rep["rooms"] = need["rooms"]
                except BaseException as e:  # noqa: BLE001  (SystemExit: "no standing room shot to measure the room with")
                    rep["skipped"].append(f"room {need['rooms']}: calibration failed: {type(e).__name__}: {str(e)[:200]}")
        if ins_keys:
            cost = INSERT_S_PER_KIND * len(ins_keys)
            if not fits(cost):
                rep["skipped"].append(f"insert {ins_keys}: {cost:.0f} s needed, {max(0, (deadline or 0) - time.time()):.0f} s left")
            else:
                try:
                    kinds = tuple(ins_keys)
                    pd = f"{out_prefix}insert_fit_out" if out_prefix else "insert_fit_out"
                    with contextlib.redirect_stdout(sys.stderr):
                        insert_fit.calibrate(kinds, props_dir=pd)
                        insert_fit.calibrate(kinds, insert_fit.COMPS, ks=insert_fit.refine_ks(only=kinds), props_dir=pd)
                        insert_fit.calibrate_flat(kinds, props_dir=pd)
                    rep["inserts"] = ins_keys
                except BaseException as e:  # noqa: BLE001
                    rep["skipped"].append(f"insert {ins_keys}: calibration failed: {type(e).__name__}: {str(e)[:200]}")
        if need["acts"]:      # (after the rooms / inserts: the act rows are measured on the brand's own props, with the tables it needs)
            cost = ACT_S * len(need["acts"])
            if not fits(cost):
                rep["skipped"].append(f"acts {need['acts']}: {cost:.0f} s needed, {max(0, (deadline or 0) - time.time()):.0f} s left")
            else:
                try:
                    from . import act_motion, toon
                    d = json.loads((Path(__file__).resolve().parent.parent / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))
                    plan = toon.make_plan(d)
                    with contextlib.redirect_stdout(io.StringIO()):
                        base = toon.ah_shots(plan, search=False)
                    outd = Path(f"{out_prefix}act_motion_out" if out_prefix else "act_motion_out")
                    outd.mkdir(parents=True, exist_ok=True)
                    pj = outd / "template.json"
                    with contextlib.redirect_stdout(sys.stderr):
                        for row in need["acts"]:
                            pj.write_text(json.dumps({"plan": plan, "ah": {"shots": base}}), encoding="utf-8")      # Dec 12 (B23): act_motion.calibrate OVERWRITES the file with its scan shots, so row 2 (hang_sign, point_map) found no example shot in it: B22 measured eat_bite only. The template is rewritten for every row
                            act_motion.calibrate([str(pj)], props_dir=str(outd), only=row)
                    act_motion._cache.clear()
                    rep["acts"] = need["acts"]
                except BaseException as e:  # noqa: BLE001
                    rep["skipped"].append(f"acts {need['acts']}: calibration failed: {type(e).__name__}: {str(e)[:200]}")
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    rep["ran"] = bool(rep["rooms"] or rep["inserts"] or rep["acts"])
    rep["seconds"] = round(time.time() - t0)
    rep["left"] = needed(shots)
    if out_prefix:      # the job output: the measured tables (commit them to the branch and the next run starts calibrated)
        import shutil
        for f in ("room_fit.json", "insert_fit.json", "act_motion.json"):
            with contextlib.suppress(OSError):
                shutil.copyfile(Path(__file__).with_name(f), f"{out_prefix}{f}")
        Path(f"{out_prefix}calib.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    return rep


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print(__doc__)
        return 2
    from . import toon
    d = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    with contextlib.redirect_stdout(io.StringIO()):
        shots = toon.ah_shots(toon.make_plan(d), search=False)
    rep = ensure(a[0], shots)
    print(json.dumps(rep, indent=1, default=str))
    return 0 if not (rep["left"]["rooms"] or rep["left"]["acts"] or rep["left"]["inserts"]["unmeasured"] or rep["left"]["inserts"]["noflat"] or rep["left"]["inserts"]["stale"]) else 1


if __name__ == "__main__":
    sys.exit(main())
