"""Look ledger (Dec 13, Sam: no Short may look like another Short; YouTube flags repetitive content). STYLE-NEUTRAL: numpy + PIL only, every style's gate can import it unchanged.

repeated_shot / similar_shot compare the shots of ONE reel. This compares a reel with the OTHER reels (the last N in content/look_ledger.json + the other reels of the same job):

    fp = fingerprint(props_dict, probe_list, {frame: "path/to/still.jpg"}, name="skittles", style="world")
    fails = like_other_short(fp, [other fingerprints...])       # -> [{"rule": "like_other_short", "other": "tabasco", "scores": {...}, "detail": "..."}]
    ledger_add(fp) / ledger_save(...)                           # committed ledger content/look_ledger.json (last KEEP per style)

Fingerprint (small, JSON): stage (set / stage kind: shape, hq, centre prop, body, land marks, deco, details), zones (backdrop zone per line), sets (scene set / place per line), props (prop kinds seen), acts (act per line, from the probe), cams (shot size class + camera move per line),
thumbs (6 key frames, 24x42 grey, base64). Brand colours / text are NOT in the fingerprint: a recoloured copy of the same stage is the very thing to catch.
Compare (score 0..1 per part): stage, zones, props, acts, cams, thumbs; `score` = weighted mean. A reel is "like" another one when ANY of the rules in RULES trips (thresholds below were chosen from the WORLD reels, see tests / the report)."""
from __future__ import annotations

import base64
import json
from pathlib import Path

LEDGER_PATH = Path(__file__).resolve().parent.parent / "content" / "look_ledger.json"
KEEP = 12                 # reels kept per style in the ledger = "the last N reels" a new reel is judged against
TW, TH = 24, 42           # thumb size (9:16 grey)
NTHUMB = 6
WEIGHTS = {"stage": 1.0, "zones": 1.0, "props": 1.0, "acts": 1.5, "cams": 1.0, "thumbs": 2.0}
# like_other_short fires when ANY of these trips (a part >= its limit, or all the listed parts >= their limits together). Data: see C:/yt/look-ledger-data (report), WORLD W55 / W56 reels.
RULES = (
    {"name": "score", "all": {"score": 0.45}},
    {"name": "same_stage_same_acts", "all": {"stage": 0.75, "acts": 0.45}},
    {"name": "same_frames", "all": {"thumbs": 0.80}},
)


def _jac(a, b) -> float:
    a, b = set(a or []), set(b or [])
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def _seq(a, b) -> float:
    """half positional match, half multiset overlap of two ordered lists (1.0 = same order and same content)"""
    a, b = list(a or []), list(b or [])
    if not a or not b:
        return 0.0      # nothing to compare is no evidence of a likeness
    n = max(len(a), len(b))
    pos = sum(1 for x, y in zip(a, b) if x == y) / n
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    bag = sum((ca & cb).values()) / n
    return 0.5 * pos + 0.5 * bag


def _theme(props: dict) -> dict:
    for s in (props.get("ah") or {}).get("shots") or []:
        t = (((s.get("world") or {}).get("full") or {}).get("theme"))
        if t:
            return t
    return (props.get("plan") or {}).get("world_theme") or {}


def _lines(props: dict) -> list[dict]:
    for s in (props.get("ah") or {}).get("shots") or []:
        ls = ((s.get("world") or {}).get("full") or {}).get("lines")
        if ls:
            return ls
    return []


def thumb(path) -> str:
    """24x42 grey thumb, base64 (1008 bytes -> 1.3 KB)"""
    from PIL import Image
    im = Image.open(path).convert("L").resize((TW, TH), Image.BILINEAR)
    return base64.b64encode(im.tobytes()).decode("ascii")


def _arr(b64: str):
    import numpy as np
    return np.frombuffer(base64.b64decode(b64), dtype=np.uint8).astype("float64").reshape(TH, TW)


def pick_frames(frames: list[int], n: int = NTHUMB) -> list[int]:
    fs = sorted(frames)
    if len(fs) <= n:
        return fs
    return [fs[round(i * (len(fs) - 1) / (n - 1))] for i in range(n)]


def _cam(s: dict) -> str:
    """shot size class of a shot. A WORLD shot is always view "ws" (the renderer composes it from its part's composition), so its class is the REAL composition: kind / camera height / size (Dec 13 w59)"""
    w = s.get("world")
    if w:
        q = next((p for p in (w.get("full") or {}).get("parts", []) if p.get("a") == s.get("a")), None)
        c = (q or {}).get("comp")
        if q and c:
            return f"{q.get('kind')}/{c.get('h')}/{c.get('size')}"
    return f"{s.get('view')}"


def fingerprint(props: dict, probe: list[dict] | None, stills: dict[int, str] | None, name: str = "", style: str = "") -> dict:
    """props = the gate props json (plan + ah), probe = <prefix>probe.json (acts), stills = {frame: jpg path} of the gate stills"""
    th = _theme(props)
    lines = _lines(props)
    scenes = (props.get("plan") or {}).get("scenes") or []
    shots = (props.get("ah") or {}).get("shots") or []
    acts, seen = [], set()
    for r in sorted(probe or [], key=lambda r: (r.get("line", r.get("shot", 0)) or 0, r.get("f", 0))):
        k = r.get("line", r.get("shot"))
        if r.get("act") and k not in seen:
            seen.add(k)
            acts.append(str(r["act"]))
    pics = [str(l.get("pic")) for l in lines if l.get("pic")]
    th_props = [th.get("prop"), th.get("center")] + list(th.get("decor") or [])
    fp = {
        "name": name, "style": style,
        "stage": {"shape": th.get("shape"), "hq": th.get("hq"), "center": th.get("center"), "body": th.get("body"), "land": sorted(th.get("land") or []), "deco": sorted(th.get("deco") or []), "details": sorted(th.get("details") or []), "tod": th.get("tod")},
        "zones": [str(l.get("bd")) for l in lines if l.get("bd")],
        "sets": [str(s.get("set") or s.get("place")) for s in scenes if (s.get("set") or s.get("place"))],
        "props": sorted({p for p in pics + [str(x) for x in th_props if x] if p}),
        "acts": acts,
        "cams": [_cam(s) for s in shots] + [str(l.get("move")) for l in lines if l.get("move")],
        "thumbs": [],
    }
    if stills:
        fp["thumbs"] = [thumb(stills[f]) for f in pick_frames(list(stills)) if Path(stills[f]).exists()]
    return fp


def _zncc(a, b) -> float:
    import numpy as np
    a = a - a.mean(); b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-9 else 0.0


def thumb_sim(a: dict, b: dict) -> float:
    """mean over a's key frames of the best zero-mean correlation with any key frame of b (same picture layout = high, even when recoloured)"""
    ta, tb = [_arr(x) for x in a.get("thumbs") or []], [_arr(x) for x in b.get("thumbs") or []]
    if not ta or not tb:
        return 0.0
    best = [max(_zncc(x, y) for y in tb) for x in ta]
    best2 = [max(_zncc(y, x) for x in ta) for y in tb]
    return max(0.0, 0.5 * (sum(best) / len(best) + sum(best2) / len(best2)))


def compare(a: dict, b: dict) -> dict:
    sa, sb = a.get("stage") or {}, b.get("stage") or {}
    stage = (float(sa.get("shape") == sb.get("shape")) + float(sa.get("hq") == sb.get("hq")) + float(sa.get("center") == sb.get("center")) + float(sa.get("body") == sb.get("body")) + _jac(sa.get("land"), sb.get("land")) + _jac(sa.get("deco"), sb.get("deco")) + _jac(sa.get("details"), sb.get("details"))) / 7
    zones = 0.5 * _seq(a.get("zones"), b.get("zones")) + 0.5 * _seq(a.get("sets"), b.get("sets"))
    s = {"stage": stage, "zones": zones, "props": _jac(a.get("props"), b.get("props")), "acts": _seq(a.get("acts"), b.get("acts")), "cams": _seq(a.get("cams"), b.get("cams")), "thumbs": thumb_sim(a, b)}
    use = {k: w for k, w in WEIGHTS.items() if k != "thumbs" or (a.get("thumbs") and b.get("thumbs"))}
    s["score"] = sum(s[k] * w for k, w in use.items()) / sum(use.values())
    return {k: round(v, 3) for k, v in s.items()}


def tripped(s: dict) -> list[str]:
    return [r["name"] for r in RULES if all(s.get(k, 0) >= v for k, v in r["all"].items())]


def like_other_short(fp: dict, others: list[dict]) -> list[dict]:
    """blocking rule: one fail per earlier / other reel this one is too close to (never itself, same name skipped)"""
    out = []
    for o in others:
        if not o or o.get("name") == fp.get("name"):
            continue
        s = compare(fp, o)
        t = tripped(s)
        if t:
            out.append({"rule": "like_other_short", "other": o.get("name"), "scores": s, "tripped": t, "detail": f"looks like the Short '{o.get('name')}' ({', '.join(t)}): " + ", ".join(f"{k} {v}" for k, v in s.items())})
    return out


def ledger_load(path=None) -> list[dict]:
    p = Path(path or LEDGER_PATH)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []


def ledger_add(fp: dict, ledger: list[dict] | None = None) -> list[dict]:
    """replace an entry of the same name, append, keep the last KEEP of this style"""
    led = [e for e in (ledger_load() if ledger is None else ledger) if e.get("name") != fp.get("name") or e.get("style") != fp.get("style")] + [fp]
    same = [e for e in led if e.get("style") == fp.get("style")]
    drop = same[:-KEEP] if len(same) > KEEP else []
    return [e for e in led if not any(e is d for d in drop)]


def ledger_save(led: list[dict], path=None) -> None:
    Path(path or LEDGER_PATH).write_text(json.dumps(led, separators=(",", ":")), encoding="utf-8")


def recent(style: str | None = None, ledger: list[dict] | None = None) -> list[dict]:
    """the last KEEP reels of a style (all styles when style is None)"""
    led = ledger_load() if ledger is None else ledger
    led = [e for e in led if style is None or e.get("style") == style]
    return led[-KEEP:]


def check_reel(props_path, prefix: str, frames: list[int], name: str, style: str = "world", ledger: list[dict] | None = None, others: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """the gate-path call (ci/run_gate.py): fingerprint the reel from its props + <prefix>probe.json + the gate stills <prefix><f>.jpg, write <prefix>look.json, return (fingerprint, like_other_short fails) against the committed ledger (last KEEP of the style) + `others`"""
    props = json.loads(Path(props_path).read_text(encoding="utf-8"))
    try:
        probe = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        probe = []
    stills = {f: f"{prefix}{f}.jpg" for f in frames if Path(f"{prefix}{f}.jpg").exists()}
    fp = fingerprint(props, probe, stills, name, style)
    Path(f"{prefix}look.json").write_text(json.dumps(fp, separators=(",", ":")), encoding="utf-8")
    return fp, like_other_short(fp, recent(style, ledger) + list(others or []))


if __name__ == "__main__":      # python -m pipeline.look_ledger add <look.json> ...   (after a reel PASSED: record it in content/look_ledger.json)
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "add":
        led = ledger_load()
        for f in sys.argv[2:]:
            led = ledger_add(json.loads(Path(f).read_text(encoding="utf-8")), led)
        ledger_save(led)
        print(f"ledger: {len(led)} reels")
