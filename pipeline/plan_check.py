"""Pre-render plan check (Dec 10): runs ONLY the planner for a script, renders nothing, and says what the library is missing.

  python -m pipeline.plan_check content/scripts/NNN-slug.json --style build|live|world|hands [--strict] [--json]

Per line it prints the chosen act, place and objects. It FLAGS (exit 1):
  unknown_place / unknown_object / unknown_act   a toon tag (or a planned shot) names something the library does not have
  act_not_approved                               an act with code that is neither in acts/approved.json nor a build-format act
                                                 (objects: not a 3D object, library model or product)
  no_colours / no_place                          the script's person or company has no brand colours / no place (brand.hq or a place per line)
  planner_error                                  the planner itself refused the script (its message says why)
  hands: no_hand_act / no_hand_model             hands.hands_missing(step, object) says the verb or object has no act / model   (style-s4 branch only)
  world: missing_picture                         world_format.missing_parts: a picture word or brand prop with no part          (style-s3 branch only)
--strict also fails a BRAND THAT WAS NEVER CALIBRATED (uncalibrated: no measured room palette in room_fit.json / no insert window + flat share for a product it shows: `python -m pipeline.room_fit calibrate <stem>`, `python -m pipeline.insert_fit calibrate`) and a line that got no act at all ("no_act"); without it that is only a note (many build / live lines are pose-only on purpose).
A style whose planner is not on this branch (world_format / hands) is SKIPPED with a message, exit 0 for that part: the module is imported dynamically.
Exit code: 0 nothing missing, 1 something missing, 2 bad input.  Free, ~2 s, no GPU, no voice, no network.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import re
import sys
from pathlib import Path

STYLES = ("build", "live", "world", "hands")
HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def _approved_acts() -> set:
    try:
        from . import ah_actions
        return set(ah_actions.approved_acts())
    except Exception:  # noqa: BLE001
        return set()


def _defined_acts() -> set:
    """every act the renderer has code for (acts/*.ts: `const name: ActDef`)"""
    out: set = set()
    for f in (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/acts").glob("*.ts"):
        with contextlib.suppress(OSError):
            txt = f.read_text(encoding="utf-8")
            out |= set(re.findall(r"\bconst (\w+): ActDef", txt)) | set(re.findall(r"^(?:BUILD|EVERYDAY|DAILY)\.(\w+) = ", txt, re.M))      # (door_wave is `BUILD.door_wave = {...}`)
    return out


def _pieces() -> set:
    """build-room pieces that are not 3D objects (name_sign, mini_town, theme_park, workbench ...): buildroom.ts + room_kits.py"""
    root, out = Path(__file__).resolve().parent.parent, set()
    with contextlib.suppress(OSError):
        out |= set(re.findall(r'pc\.name === "(\w+)"', (root / "toon/src/videos/afterhour/buildroom.ts").read_text(encoding="utf-8")))
    with contextlib.suppress(OSError):
        out |= set(re.findall(r'"[^"]+", "(\w+)", "(?:wall|floor)"', (root / "pipeline/room_kits.py").read_text(encoding="utf-8")))
    return out


def _products() -> set:
    """product + food names (products.ts PRODUCTS, food.ts FOODS): build-room objects that are not in things3d"""
    out, root = set(), Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour"
    for fn, var in (("products.ts", "PRODUCTS"), ("products2.ts", "PRODUCTS2"), ("food.ts", "FOODS")):
        with contextlib.suppress(OSError):
            m = re.search(r"export const " + var + r" = \[(.*?)\]", (root / fn).read_text(encoding="utf-8"), re.S)
            out |= set(re.findall(r'"([a-z0-9_]+)"', m.group(1))) if m else set()
    return out


def _optional(name: str):
    """import pipeline.<name> if this branch has it, else None (a style's planner may live only on its own branch)"""
    try:
        return importlib.import_module(f"pipeline.{name}")
    except ModuleNotFoundError as e:
        if e.name and e.name.endswith(name):
            return None
        raise


def _tag_names(entry: dict) -> tuple[list, list]:
    """(object names, place names) one toon dict asks for"""
    things = [t if isinstance(t, str) else (t or {}).get("name") for t in (entry.get("things") or [])]
    things += [(a or {}).get("name") if isinstance(a, dict) else a for a in (entry.get("add") or [])]
    return [t for t in things if t], [p for p in (entry.get("place"), entry.get("set")) if p]


def check_script(script: dict, plan: dict, shots: list, style: str) -> dict:
    from . import toon
    sets, things, prods = set(toon.AH_ALL_SETS), set(toon.AH_ALL_THINGS), _products() | _pieces()
    defined = _defined_acts()
    acts = _approved_acts() | set(getattr(toon, "BUILD_PLAN_ACTS", getattr(toon, "BUILD_USE_ACTS", ())))      # usable: approved (acts/approved.json) or a build-format act (room acts + the door acts)
    place_ok = sets | set(getattr(toon, "AH_SET", {}) or {}) | set(getattr(toon, "PLACE_NAMES", ()) or ())
    thing_ok = things | prods | set(getattr(toon, "AH_THING", {}) or {})
    miss, notes, lines = [], [], []

    # 1. what the script asks for
    for si, sc in enumerate(script.get("scenes", [])):
        for k, e in enumerate(sc.get("toon") or []):
            ts, ps = _tag_names(e)
            for t in ts:
                if t not in thing_ok:
                    miss.append(dict(kind="unknown_object", name=t, where=f"scene {si} line {k}"))
            for p in ps:
                if p not in place_ok:
                    miss.append(dict(kind="unknown_place", name=p, where=f"scene {si} line {k}"))
            a = e.get("act")
            if a and style in ("build", "live") and a not in acts:
                miss.append(dict(kind="unknown_act" if a not in defined else "act_not_approved", name=a, where=f"scene {si} line {k}",
                                 why="no code in acts/*.ts" if a not in defined else "coded but not in acts/approved.json"))
    # 2. the person / company
    b = script.get("brand") if isinstance(script.get("brand"), dict) else {}
    if isinstance(script.get("brand"), str):          # some scripts store the dict as its repr
        with contextlib.suppress(Exception):
            import ast
            b = ast.literal_eval(script["brand"])
    who = b.get("name") or script.get("company") or script.get("slug")
    cols = [c for c in (b.get("colors") or []) if isinstance(c, str) and HEX.match(c)]
    if not cols:
        miss.append(dict(kind="no_colours", name=who, why="brand.colors has no hex colour"))
    if not (b.get("hq") or any(e.get("place") for sc in script.get("scenes", []) for e in (sc.get("toon") or []))):
        miss.append(dict(kind="no_place", name=who, why="no brand.hq and no toon place"))
    # 3. what the planner chose per line
    for c in plan.get("scenes", []):
        ss = [s for s in shots if c["a"] <= s["a"] < c["a"] + c["n"]]
        ks = [k for k in dict.fromkeys((s.get("act") or {}).get("kind") for s in ss) if k]
        th = sorted({t.get("name") for s in ss for t in s.get("things", []) if t.get("name")})
        pl = sorted({s.get("set") for s in ss if s.get("set")})
        row = dict(line=c.get("line", "")[:80], act=ks, place=pl, objects=th)
        lines.append(row)
        for t in th:
            if t not in thing_ok and t not in prods and not str(t).startswith(("prod_", "text:")):
                miss.append(dict(kind="unknown_object", name=t, where=row["line"][:40]))
        for k in ks:
            if style in ("build", "live") and k not in acts and not k.startswith("hand_"):
                miss.append(dict(kind="unknown_act" if k not in defined else "act_not_approved", name=k, where=row["line"][:40], why="not approved"))
        if not ks:
            notes.append(dict(kind="no_act", where=row["line"][:60]))
    if style == "build":      # Dec 10: the plan-time tables (measured room palette, insert windows + flat share) exist for this brand: an uncalibrated brand plans blind (no same_zone / product_generic / object_cut knowledge)
        from . import insert_fit, room_fit
        for m in room_fit.missing(shots) + insert_fit.missing(shots):
            miss.append(dict(kind="uncalibrated", name=m.split(":")[0], why=m, calib=True))
    return dict(lines=lines, missing=miss, notes=notes)


def check_hands(script: dict) -> tuple[list, str | None]:
    h = _optional("hands")
    if h is None or not hasattr(h, "hands_missing"):
        return [], "hands planner (pipeline/hands.py) is not on this branch: skipped"
    out = []
    for si, sc in enumerate(script.get("scenes", [])):
        for k, e in enumerate(sc.get("toon") or []):
            if "step" in e or "hands" in e:
                why = h.hands_missing(e.get("step"), e.get("hands"))
                if why:
                    out.append(dict(kind="no_hand_act" if why.startswith("no act") else "no_hand_model", name=f"{e.get('step')}/{e.get('hands')}", where=f"scene {si} line {k}", why=why))
            else:
                out.append(dict(kind="no_hand_act", name="-", where=f"scene {si} line {k}", why="toon dict has no step / hands tag"))
    return out, None


def check_world(script: dict) -> tuple[list, str | None]:
    w = _optional("world_format")
    if w is None or not hasattr(w, "missing_parts"):
        return [], "world planner (pipeline/world_format.py) is not on this branch: skipped"
    out = [dict(kind="missing_picture", name=n, where="brand.props") for n in w.missing_parts(script)]
    for si, sc in enumerate(script.get("scenes", [])):
        for k, e in enumerate(sc.get("toon") or []):
            if not e.get("picture"):
                out.append(dict(kind="missing_picture", name="-", where=f"scene {si} line {k}", why="toon dict has no picture tag"))
    return out, None


def run(path: str, style: str, strict: bool = False, calibrate: bool = False) -> dict:
    script = json.loads(Path(path).read_text(encoding="utf-8"))
    from . import toon
    if calibrate and style == "build":      # Dec 12 (B21): measure the brand's room / insert products first (a render; never skips the `uncalibrated` check, it makes it pass honestly)
        from . import calibrate_auto
        with contextlib.redirect_stdout(io.StringIO()):
            sh0 = toon.ah_shots(toon.make_plan(script, None), search=False)
        calibrate_auto.ensure(path, sh0)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            plan = toon.make_plan(script, None)
            shots = toon.ah_shots(plan, search=False)
    except (ValueError, KeyError, AssertionError) as e:      # the planner refuses a plan it cannot draw (e.g. an idle act in a build room): that is a missing piece too
        return dict(lines=[], missing=[dict(kind="planner_error", name=type(e).__name__, why=str(e)[:300])], notes=[], skipped=[], style=style, script=str(path), ok=False)
    res = check_script(script, plan, shots, style)
    if plan.get("build"):      # Dec 10: the gate's plan rules for a BUILD reel (hero_idle_act: no idle / unknown act, no act the probe never judges; hero_act_line; carry_far) run before any render
        from . import quality_gates as qg
        res["missing"] += [dict(kind=f["rule"], name=f"shot {f['shot']}", why=str(f["detail"])[:300]) for f in qg.check_hero_acts(shots, plan.get("scenes") or [])]
    skipped = []
    extra, why = (check_hands(script) if style == "hands" else check_world(script) if style == "world" else ([], None))
    res["missing"] += extra
    if why:
        skipped.append(why)
    if not strict:      # Dec 10: calibration is REQUIRED in --strict (the Saturday routine runs it strict); a quick run only says so
        res["notes"] += [dict(kind=m["kind"], where=m.get("why", "")) for m in res["missing"] if m.get("calib")]
        res["missing"] = [m for m in res["missing"] if not m.get("calib")]
    if strict:
        res["missing"] += res["notes"]
    res["skipped"], res["style"], res["script"] = skipped, style, str(path)
    res["ok"] = not res["missing"]
    return res


def report(res: dict) -> str:
    out = [f"# plan check: {res['script']} style={res['style']}"]
    for r in res["lines"]:
        out.append(f"- {r['line']} | act={','.join(r['act']) or '-'} | place={','.join(r['place']) or '-'} | objects={','.join(r['objects']) or '-'}")
    for m in res["missing"]:
        out.append(f"MISSING {m['kind']}: {m.get('name')} ({m.get('where', '')}) {m.get('why', '')}".rstrip())
    for n in res["notes"]:
        if n not in res["missing"]:
            out.append(f"note {n['kind']}: {n['where']}")
    for s in res["skipped"]:
        out.append(f"SKIPPED: {s}")
    out.append("RESULT: " + ("ok, nothing missing" if res["ok"] else f"{len(res['missing'])} missing"))
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("script")
    ap.add_argument("--style", choices=STYLES, default="build")
    ap.add_argument("--strict", action="store_true", help="a line with no act also fails")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--calibrate", action="store_true", help="BUILD: measure an uncalibrated brand (room_fit / insert_fit, renders) before checking")
    a = ap.parse_args(argv)
    try:
        res = run(a.script, a.style, a.strict, a.calibrate)
    except (OSError, ValueError, KeyError) as e:
        print(f"bad input {a.script}: {e}")
        return 2
    print(json.dumps(res, indent=1) if a.json else report(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
