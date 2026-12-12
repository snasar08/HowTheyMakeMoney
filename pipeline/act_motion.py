"""Dec 10 round 2 (LIVE cloud 48707446678: idle on taylor 17, jokic 1 / 9, oprah 2 although every act got a tail "celebration" last round): the gate's idle test is a fact of the act's own time line
(probe.ts: motion over 0.6 s < 0.18 m, OR body moved < 0.3 m and no hand within 0.5 m of any prop), so it is MEASURED once per act by the real renderer and read at PLAN time.

`python -m pipeline.act_motion calibrate <props.json> [...]` renders up to CAL_CAMS stills per act kind (example shots with different act cameras of that act from the props, 200 frames long, probe `scan`: the gate's own idle measure at every 0.1 s of act time) and
stores act_motion.json {kind: {"0.7": 0|1, ...}} (1 = the gate calls that act time idle). Planner pass `plan(shots)` + gate plan rule `act_idle_plan` (quality_gates.check_plan, shot_search.PLAN_RULES) + autofix `idle`:
every cut of a hero act starts (t0) where BOTH gate frames (25% / 60% of the cut) and their 0.1 s neighbours are not idle; a table with no entry for the act = no opinion (the rule never fires)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("act_motion.json")
FPS = 30
PROBE_AT = (0.25, 0.6)      # the LIVE gate's two frames of a shot (ci/run_gate.py "auto")
STEP = 0.1
SHOWS_HERO = ("wide", "mid", "face")
CAMS_TABLE = Path(__file__).with_name("act_motion_cams.json")
CAM_NEAR = 0.45      # a shot's act camera counts as a calibrated one when its (2 k, yaw, dx, dy) L1 distance is under this; farther = the OR of every calibrated camera of the act
PICS_TABLE = Path(__file__).with_name("act_motion_pics.json")
PIC_KINDS = ("wide", "mid", "face")
# Dec 11 (L23, L22 finding: mid-picture idles although the table said "moves"): the table was measured on ACT cameras only, but a wide / mid / face PICTURE cut is filmed by the picture camera (Ah.tsx picRig: nearer, tracked on his head, a face frame that is chest-up),
# so a hand the act camera sees can be outside the picture. The picture cameras are measured too: per act x picture kind, 2 real camera variants (the ones the planner uses most), the row is the OR of the variants, each time step = the gate's exact idle (probe.ts scan `ip`).
PIC_TEMPLATES = {"wide": [{"wr": {"a": -0.42, "k": 0.872, "h": 1.0, "sx": 0.0}, "pk": 0}, {"wr": {"a": 0.9, "k": 0.85, "h": 1.0, "sx": -0.5}, "pk": 1}],
                 "mid": [{"wr": {"a": 0.0, "k": 0.4, "h": 0.25, "sx": 0.0}, "pk": 0}, {"wr": {"a": 0.8, "k": 0.5, "h": 0.5, "sx": 1.0}, "pk": 1}],
                 "face": [{"fr": {"an": 0.3, "dk": 1.0, "sx": 0.0}, "pk": 0}, {"fr": {"an": -0.6, "dk": 1.3, "sx": 0.6}, "pk": 1}]}
_cache: dict = {}
_cams: dict = {}
_pics: dict = {}


def load() -> dict:
    if not _cache:
        try:
            _cache.update(json.loads(TABLE.read_text(encoding="utf-8")))
        except Exception:
            _cache.update({})
    return _cache


TRACKED = ("face", "mid")      # Dec 11 (L19): the picture kinds whose lens follows him (probe.ts `tracked`): table bit 2 = idle there, bit 1 = idle in a wide / act-camera cut


def cams() -> dict:
    if not _cams:
        try:
            _cams.update(json.loads(CAMS_TABLE.read_text(encoding="utf-8")))
        except Exception:
            _cams.update({})
    return _cams


def pics() -> dict:
    if not _pics:
        try:
            _pics.update(json.loads(PICS_TABLE.read_text(encoding="utf-8")))
        except Exception:
            _pics.update({})
    return _pics


PIC_DEAD_CLEAN = 0.4      # a picture kind whose measured row is clean (not idle) at less than this share of the act's time steps cannot hold a gate-clean cut: banned for the act


def pic_dead(kind: str, pic: str) -> bool:
    """Dec 12 (L32): the measured picture row of this act x picture kind says idle at most act times (both calibrated variants of the picture camera, OR-ed): a cut of that picture is an idle fail whatever its start (new-topic test 48974605009: tennis / code_screens faces)"""
    row = (pics().get(kind) or {}).get(pic)
    if not row:
        return False
    ks = [k for k in row if 0.7 - 1e-6 <= float(k) <= 6.5 + 1e-6]
    return bool(ks) and sum(1 for k in ks if not int(row[k]) & 1) / len(ks) < PIC_DEAD_CLEAN


def cam_key(shot: dict) -> list:
    a = shot.get("alt") or {}
    return [round(float(a.get("k", 1.0)), 2), round(float(a.get("yaw") or 0.0), 2), round(float(a.get("dx") or 0.0), 2), round(float(a.get("dy") or 0.0), 2)]


def row_for(kind: str, shot: dict | None) -> dict | None:
    """the measured row of this act seen from THIS shot's act camera (the nearest calibrated one: a hand overhead is out of a tight camera's picture = idle there, in a wide one it is seen); the OR row when no camera is near"""
    if shot and shot.get("_row"):      # Dec 11 (L25): the EXACT scan of this very camera (pipeline/scan_fix.py), kept only while the shot still has the camera it was scanned with
        from . import scan_fix
        if shot.get("_row_sig") == scan_fix.sig(shot):
            return {t: (3 if int(v["i"]) else 0) for t, v in shot["_row"].items()}
    rows = cams().get(kind) or []
    pr = (pics().get(kind) or {}).get(str((shot or {}).get("pic") or ""))
    if pr:      # Dec 11 (L23): this picture kind was measured with its own camera
        return pr
    if shot is not None and rows and shot.get("pic"):      # a picture cut (wide / mid / face) is filmed by the picture's own camera, not the act's: a time is idle when most of the act's calibrated cameras see it idle (bit by bit)
        out: dict = {}
        for t in rows[0]["row"]:
            for bit in (1, 2):
                if sum(1 for r in rows if int(r["row"].get(t, 0)) & bit) * 2 > len(rows):
                    out[t] = out.get(t, 0) | bit
            out.setdefault(t, 0)
        return out
    if shot is not None and rows:
        k = cam_key(shot)
        best = min(rows, key=lambda r: 2 * abs(r["cam"][0] - k[0]) + abs(r["cam"][1] - k[1]) + abs(r["cam"][2] - k[2]) + abs(r["cam"][3] - k[3]))
        if 2 * abs(best["cam"][0] - k[0]) + abs(best["cam"][1] - k[1]) + abs(best["cam"][2] - k[2]) + abs(best["cam"][3] - k[3]) < CAM_NEAR:
            return best["row"]
    return load().get(kind)


def idle_at(kind: str, t: float, margin: bool = True, pic: str | None = None, shot: dict | None = None) -> bool | None:
    """True when the gate would call the act idle at act time t (a neighbour 0.1 s either side counts too with margin), None = the act was never measured / t is outside the table.
    Dec 11 (L19): the table value is a bit mask (1 = idle in a wide / act-camera cut, 2 = idle in a tracked face / mid picture); `pic` picks the bit"""
    m = row_for(kind, shot)
    if not m:
        return None
    ks = sorted(float(k) for k in m)
    if not ks or t < ks[0] - 1e-6:
        return None
    if t > ks[-1] + 1e-6:      # past the scan: the act's tail value (the last sample)
        t = ks[-1]
    bit = 2 if pic in TRACKED else 1
    def at(x: float) -> int:
        j = min(ks, key=lambda q: abs(q - x))
        v = int(m[f"{j:.1f}"] if f"{j:.1f}" in m else m[str(j)])
        return 1 if v & bit else 0
    return any(at(t + d) for d in ((-STEP, 0.0, STEP) if margin else (0.0,)))


def start_of(shot: dict) -> float:
    return float((shot.get("act") or {}).get("off") or 0.0) + int(shot.get("t0") or 0) / FPS


def applies(shot: dict) -> bool:
    a = shot.get("act") or {}
    cut = not shot.get("insert") or shot.get("pic") in SHOWS_HERO      # Dec 11 (L8): a picture-cycle cut that shows him (wide / mid / face) plays the act's clock like a plain shot and is gated for idle too (jokic 10 / 11: shoot at 1.5 s / 3 s, arms hanging); a prop close-up (hero off the frame) is not
    return bool(shot.get("chars")) and bool(a.get("kind")) and not a.get("pins") and not shot.get("cam") and cut and (not shot.get("pic") or shot.get("pic") in SHOWS_HERO) and a["kind"] in load()


def frames_at(shot: dict, start: float) -> list:
    n = int(shot["n"])
    return [start + int(n * k) / FPS for k in PROBE_AT] + [start + (n - 1) / FPS]      # Dec 11 (L18, ported from BUILD B8): + the window that ENDS the cut (probe.ts judges it too: min of the frame's window and the cut's last 0.6 s)


def bad(shot: dict, start: float | None = None) -> bool:
    if not applies(shot):
        return False
    st = start_of(shot) if start is None else start
    from . import act_judge as _aj
    return any(idle_at(shot["act"]["kind"], t, pic=shot.get("pic"), shot=shot) for t in frames_at(shot, st)) or _aj.turn_bad(shot, st)      # (Dec 11 L9: a start where he spins with his back to the lens is no better than an idle one)


def fix(shot: dict, avoid: tuple = ()) -> bool:
    """start the take at the nearest act time where both gate frames are clear of idle (the cut replays that part of the act); True when the shot changed"""
    if not bad(shot):
        return False
    kind = shot["act"]["kind"]
    top = max(float(k) for k in load()[kind])
    around = start_of(shot)
    for st in sorted({round(x * STEP, 1) for x in range(0, int(top / STEP) + 1)}, key=lambda x: (abs(x - around), x)):
        if any(abs(st - v) < 0.45 for v in avoid) or bad(shot, st):
            continue
        a = dict(shot["act"])
        a.pop("off", None)
        shot["act"] = a
        shot["t0"] = max(0, int(round(st * FPS)))
        return True
    return False


def plan(shots: list) -> int:
    """planner pass: every cut of a hero act starts where the act measurably moves. Returns how many changed."""
    return sum(1 for s in shots if fix(s))


def errors(shots: list) -> list:
    return [{"rule": "act_idle_plan", "shot": i, "frame": s.get("a"), "detail": f"act {s['act']['kind']!r} measures idle at act time {[round(t, 2) for t in frames_at(s, start_of(s))]} s in a {s.get('pic') or 'act-camera'} cut (the gate's idle test): start the take at another act time (act_motion.fix)"}
            for i, s in enumerate(shots) if bad(s)]


# ---------------------------------------------------------------- calibrate (renders)

CAL_AT_KIND = {"sign_at_desk": 50, "slap_card": 50}      # Dec 11 (L23): the acts whose hero walks in from far away are scanned at frame 50 (L21: at frame 2 the picture camera is 1.4 m off him); every other act at CAL_AT
SEED_ARGS = {"laptop_chart": {"text": "$264M", "text2": "MONEY"}, "paint_banner": {"text": "41st", "text2": "NO. 1"}, "stamp_papers": {"text2": "SIGNED"}}
CAL_AT = int(os.environ.get("CAL_AT", "2"))      # Dec 11 (L21): the frame the scan is rendered at: the picture camera is framed on the hero AT THAT FRAME, so an act whose hero walks in from far away (sign_at_desk, slap_card) is measured with the camera 1.4 m off him at frame 2 (every hand outside the picture = idle all through). CAL_AT=50 for those
YAWS = (-0.45, -0.25, 0.0, 0.25, 0.45) if os.environ.get("CAL_YAWS", "on") != "off" else ()
CAL_CAMS = int(os.environ.get("CAL_CAMS", "6"))      # Dec 11 (L19): up to this many DIFFERENT act cameras per act are scanned and OR-ed (a hand seen from one side is behind his torso from the other: the gate's idle test counts only SEEN hands, so the table is idle when ANY camera the planner uses sees him idle)


def calibrate(props_files: list, scale: str = "0.2") -> dict:
    kinds: dict = {}
    only = {k for k in os.environ.get("ACT_KINDS", "").split(",") if k}      # ACT_KINDS=guitar,shoot: measure only these acts (the others keep their table rows)
    base = None
    for pf in props_files:
        pj = json.loads(Path(pf).read_text(encoding="utf-8"))
        for s in pj["ah"]["shots"]:
            a = s.get("act") or {}
            if s.get("chars") and a.get("kind") and not a.get("pins") and not s.get("cam") and not s.get("pic") and not s.get("insert") and (not only or a["kind"] in only):
                al = s.get("alt") or {}
                key = (round(float(al.get("k", 1.0)), 1), round(float(al.get("yaw", 0.0)), 1), round(float(al.get("dx", 0.0)), 1), round(float(al.get("dy", 0.0)), 1))
                cur = kinds.setdefault(a["kind"], [])
                if len(cur) < CAL_CAMS and key not in [c[0] for c in cur]:
                    cur.append((key, pf, s))
        base = base or pj
    for kind, cl in kinds.items():      # Dec 11 (L19): + synthetic cameras: the first real camera of the act swung to other yaws (the idle autofix / planner lever "another camera side"); skipped when a real camera is already that near
        _k0, pf0, s0 = cl[0]
        for yaw in YAWS:
            alt = {**(s0.get("alt") or {"k": 1.0, "dy": 0.0, "dx": 0.0}), "yaw": yaw}
            s1 = {**s0, "alt": alt}
            if all(abs(cam_key(c[2])[1] - yaw) > 0.12 or abs(cam_key(c[2])[0] - cam_key(s1)[0]) > 0.1 for c in cl):
                cl.append((None, pf0, s1))
    import copy
    mode = os.environ.get("CAL_PICS", "also")      # also (act cameras + picture cameras) | only (picture cameras, the act-camera rows stay) | off
    seeds = [k for k in ("stack_boxes", "laptop_chart", "paint_banner", "stamp_papers", "sort_records", "build_model") if k not in kinds and (not only or k in only)]
    seeds += [k for k in sorted(only) if k not in kinds and k not in seeds]      # Dec 12 (L32): ANY requested act no props use is scanned from the cameras the other acts use (the whole approved library, not only the 4 tuned reels)
    if seeds and base:      # Dec 11 (L23): an act no gate props use yet is scanned from the cameras the other acts use (distinct act cameras of the props)
        s_base = next(s for s in base["ah"]["shots"] if s.get("chars") and (s.get("act") or {}).get("kind") and not (s.get("act") or {}).get("pins") and not s.get("cam") and not s.get("pic") and not s.get("insert"))
        alts, seen_k = [], set()
        for pf in props_files:
            for s in json.loads(Path(pf).read_text(encoding="utf-8"))["ah"]["shots"]:
                if s.get("alt") and not s.get("pic") and not s.get("insert") and not s.get("cam"):
                    kk = (round(float(s["alt"].get("k", 1.0)), 1), round(float(s["alt"].get("yaw", 0.0)), 1))
                    if kk not in seen_k and len(alts) < CAL_CAMS:
                        seen_k.add(kk)
                        alts.append(s["alt"])
        for kind in seeds:
            cl = []
            for al in alts or [{"k": 0.85, "yaw": 0.0, "dy": 0.1, "dx": 0.0}]:
                s1 = copy.deepcopy(s_base)
                s1["act"] = {"kind": kind, "color": (s_base.get("act") or {}).get("color", "#2a6fd6"), **SEED_ARGS.get(kind, {})}
                s1["alt"] = dict(al)
                cl.append((None, props_files[0], s1))
            kinds[kind] = cl
    pj = copy.deepcopy(base)
    from . import framing_rules as _fr
    shots, frames, owner, okey = [], [], [], []
    for kind, cl in sorted(kinds.items()):
        at = CAL_AT_KIND.get(kind, CAL_AT)
        if mode != "only":
            for _key, pf, s in cl:
                c = copy.deepcopy(s)
                i = len(shots)
                c["a"], c["n"], c["t0"], c["cards"], c["scan"] = i * 200, 200, 0, [], True
                c["scan_to"] = float(os.environ.get("CAL_SCAN_TO", "6.5"))      # Dec 12 (L32)
                if os.environ.get("CAL_TRACE"):
                    c["trace"] = True
                c["act"] = {x: y for x, y in c["act"].items() if x != "off"}
                shots.append(c)
                frames.append(i * 200 + at)
                owner.append((kind, None))
                okey.append(cam_key(s))
        if mode == "off":
            continue
        for pic in PIC_KINDS:      # the picture cameras (L23): a face picture of an act that never gets one (PIC_NO_FACE) is not measured
            if _fr.pic_banned(pic, kind, static=True):
                continue
            for tpl in PIC_TEMPLATES[pic]:
                c = copy.deepcopy(cl[0][2])
                i = len(shots)
                c.pop("alt", None)
                c.update({"pic": pic, "insert": True, "hit": True, **copy.deepcopy(tpl)})
                c["a"], c["n"], c["t0"], c["cards"], c["scan"] = i * 200, 200, 0, [], True
                c["scan_to"] = float(os.environ.get("CAL_SCAN_TO", "6.5"))      # Dec 12 (L32)
                if os.environ.get("CAL_TRACE"):
                    c["trace"] = True
                c["act"] = {x: y for x, y in c["act"].items() if x not in ("off", "zoom", "side", "dim", "zoned")}
                shots.append(c)
                frames.append(i * 200 + at)
                owner.append((kind, pic))
                okey.append(None)
    pj["ah"]["shots"] = shots
    pj["plan"]["total"] = len(shots) * 200
    tmp = ROOT / "act_motion_calib"
    tmp.mkdir(exist_ok=True)
    props, prefix = tmp / "props.json", str(tmp / "c_")
    props.write_text(json.dumps(pj), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    from . import quality_gates as _qg      # Dec 12 (L33): the stills run over RENDER_SLOTS processes (the cloud job's ensure took 686 s for 4 acts on ONE process, a third of the job budget)
    _qg.stills_par(ROOT / "toon", env, prefix, ",".join(map(str, frames)), scale, str(props))
    probes = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    probes = probes if isinstance(probes, list) else probes.get("probes", [])
    return absorb(probes, owner, okey)


def absorb(probes: list, owner: list, okey: list) -> dict:
    """read the scans of one calibration run into act_motion.json (act cameras: bit 1 = wide / act-camera idle, bit 2 = tracked idle), act_motion_cams.json (per camera) and act_motion_pics.json (per picture kind: the OR of the variants' exact idle)"""
    table = load()
    fresh: dict = {}
    per_cam: dict = {}
    per_pic: dict = {}
    for p in probes:
        sc = p.get("scan")
        if not sc:
            continue
        kind, pic = owner[p["shot"]]
        if pic:
            row = per_pic.setdefault(kind, {}).setdefault(pic, {})
            for r in sc:
                k = f"{r['t']:.1f}"
                row[k] = row.get(k, 0) | (3 if int(r.get("ip", r["i"])) else 0)
            continue
        row = fresh.setdefault(kind, {})
        one: dict = {}
        for r in sc:
            k = f"{r['t']:.1f}"
            v = (1 if int(r["i"]) else 0) | (2 if int(r.get("it", r["i"])) else 0)
            row[k] = row.get(k, 0) | v
            one[k] = v
        per_cam.setdefault(kind, []).append({"cam": okey[p["shot"]], "row": one})
    if fresh:
        table.update(fresh)
        TABLE.write_text(json.dumps(table, indent=1, sort_keys=True), encoding="utf-8")
        ct = cams()
        ct.update(per_cam)
        CAMS_TABLE.write_text(json.dumps(ct, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    if per_pic:
        pt = pics()
        for kind, d in per_pic.items():
            pt.setdefault(kind, {}).update(d)
        PICS_TABLE.write_text(json.dumps(pt, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    return table


CAL_S_PER_ACT = 9 * 15.0 / max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))      # ensure(): 3 act cameras + 2 variants of each of 3 picture kinds = 9 stills an act, ~15 s a still (cloud, measured 170 s an act on ONE process, run 48982310001), RENDER_SLOTS stills at once


def hero_kinds(shots: list) -> list:
    """the hero act kinds of a reel's shots (what the idle rule is judged on)"""
    return sorted({(s.get("act") or {}).get("kind") for s in shots if s.get("chars") and (s.get("act") or {}).get("kind") and not (s.get("act") or {}).get("pins")} - {None})


def missing(shots: list) -> list:
    """Dec 12 (L32, new-topic test 48974605009: osaka / dolly / kelly = 61 idle frames, 38 of them on tennis / sign_contract / code_screens, acts act_motion had never measured): the hero acts of this reel with NO row in the table or no
    picture rows (a table without them has no opinion = the planner cannot avoid an idle window of a new person's act)"""
    t, pc = load(), pics()
    return [k for k in hero_kinds(shots) if k not in t or k not in pc]


def clear_caches() -> None:
    _cache.clear()
    _cams.clear()
    _pics.clear()


def ensure(props_file: str, deadline: float | None = None, out_prefix: str | None = None, cams_n: int = 3) -> dict:
    """measure the hero acts of this reel the tables lack, with the real renderer (the cloud gate job calls it first, like BUILD B21's calibrate_auto: a new person's acts are measured, never planned blind).
    An act that does not fit before `deadline` (epoch s) is skipped and reported; the tables are reloaded afterwards. Returns {"need": [...], "done": [...], "skipped": [...], "seconds": s}"""
    import time
    t0 = time.time()
    pj = json.loads(Path(props_file).read_text(encoding="utf-8"))
    need = missing(pj["ah"]["shots"])
    rep: dict = {"need": need, "done": [], "skipped": [], "seconds": 0}
    if not need:
        return rep
    take = []
    for k in need:
        if deadline is not None and t0 + CAL_S_PER_ACT * (len(take) + 1) > deadline:
            rep["skipped"].append(k)
        else:
            take.append(k)
    if take:
        saved = {k: os.environ.get(k) for k in ("ACT_KINDS", "CAL_CAMS", "CAL_YAWS", "CAL_PICS")}
        os.environ.update({"ACT_KINDS": ",".join(take), "CAL_CAMS": str(cams_n), "CAL_YAWS": "off", "CAL_PICS": "also"})
        try:
            calibrate([props_file])
            rep["done"] = take
        except BaseException as e:  # noqa: BLE001  (a failed render must not stop the gate: the act stays unmeasured)
            rep["skipped"] += take
            rep["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        clear_caches()
    rep["seconds"] = round(time.time() - t0)
    if out_prefix:      # the job output: the measured tables (commit them to the branch and the next run starts calibrated)
        import shutil
        for f in (TABLE, CAMS_TABLE, PICS_TABLE):
            try:
                shutil.copyfile(f, f"{out_prefix}{f.name}")
            except OSError:
                pass
        Path(f"{out_prefix}act_calib.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "ensure":
        print(json.dumps(ensure(sys.argv[2]), indent=1))
    elif len(sys.argv) > 2 and sys.argv[1] == "calibrate":
        t = calibrate(sys.argv[2:])
        print({k: "".join(str(v[x]) for x in sorted(v, key=float)) for k, v in t.items()})
    else:
        print(__doc__)
