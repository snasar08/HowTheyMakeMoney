"""Stills gate for a CODED reel (Dec 17 pilot): the same blocking render gates as ci/run_gate.py, on the coded composition.
Renders the two gate frames of every shot (quality_gates.gate_fracs) with the shared render probe, runs quality_gates.full_verdict
(probe rules + face / dark / caption / environment / SSIM repeat) and the like_other_short check against EVERY reel of the look ledger,
and (Dec 18) the pre-render rules of ci/coded_review.py (shot list, repeats, captions, badge timing, doubled numbers).
usage: python ci/coded_gate.py <CompositionId> <props.json> <out_prefix> <name>      -> <prefix>gates.json, <prefix>look.json, <prefix>sheet.jpg; exit 0 always (read gates.json ok)"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import coded_reel, look_ledger as ll, quality_gates as qg  # noqa: E402
import coded_review  # noqa: E402  (ci/coded_review.py: Dec 18 self-review rules, content/CODED_REEL_GUIDE.md)


def sheet(prefix: str, frames: list[int], out: str, cols: int = 8) -> int:
    from PIL import Image, ImageDraw
    ims = [(f, Image.open(f"{prefix}{f}.jpg").convert("RGB")) for f in frames if Path(f"{prefix}{f}.jpg").exists()]
    if not ims:
        return 0
    w, h = 216, 384
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * w, rows * h), "white")
    for i, (f, im) in enumerate(ims):
        t = im.resize((w, h))
        ImageDraw.Draw(t).text((6, 6), str(f), fill=(255, 0, 0))
        sh.paste(t, ((i % cols) * w, (i // cols) * h))
    sh.save(out, quality=85)
    return len(ims)


def main() -> int:
    comp, props, prefix, name = sys.argv[1:5]
    props, prefix = str(Path(props).resolve()), str(Path(prefix).resolve()) + ("/" if prefix.endswith("/") else "")
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    pj = json.loads(Path(props).read_text(encoding="utf-8"))
    pj["probe"] = True
    pj["noWords"] = True      # word captions are an overlay band on every frame (as the WORLD path burns them in after the stills gate): the pixel gates judge the picture, the label pill stays
    look_props = {"plan": pj.pop("plan", {})}      # the look fingerprint reads plan.scenes (the world names); the render props stay free of "plan" (HtmmShort reads it)
    pp, lp = f"{prefix}props_probe.json", f"{prefix}props_look.json"
    Path(pp).write_text(json.dumps(pj), encoding="utf-8")
    Path(lp).write_text(json.dumps(look_props), encoding="utf-8")
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        coded_reel.main(["stills", "--props", props])
    frames = [int(x) for x in buf.getvalue().strip().split(",") if x]
    only = os.environ.get("CODED_FRAMES")
    if only:
        frames = [int(x) for x in only.split(",")]
    env = {**os.environ, "GL": os.environ.get("GL", "swangle")}
    subprocess.run([*qg.node_cmd(), "scripts/stills.mjs", comp, prefix, ",".join(map(str, frames)), os.environ.get("CODED_SCALE", "0.4"), pp], cwd=ROOT / "toon", env=env, check=False)
    probes = qg.load(f"{prefix}probe.json") if Path(f"{prefix}probe.json").exists() else []
    v = qg.full_verdict(probes, prefix, [])
    n = sheet(prefix, frames, f"{prefix}sheet.jpg")
    if n < len(frames) or not probes:
        v["ok"] = False
        v["fails"] = [{"rule": "render_failed", "stills": n, "expected": len(frames), "probe": len(probes)}] + list(v["fails"])
    fp, lk = ll.check_reel(lp, prefix, frames, name, "coded", ledger=[], others=ll.recent(None))
    if lk:
        v["ok"] = False
        v["fails"] = list(v["fails"]) + lk
    v.setdefault("summary", {})["like_other_short"] = len(lk)
    # Dec 18 (UPS review): shot list, pose/prop repeats, caption breaks, badge timing, doubled numbers, face under the caption. All blocking.
    try:
        pre = coded_review.pre_render(json.loads(Path(props).read_text(encoding="utf-8")), probes)
    except Exception as e:  # noqa: BLE001
        pre = [{"rule": "coded_review_failed", "why": repr(e)}]
    if pre:
        v["ok"] = False
        v["fails"] = list(v["fails"]) + pre
    v["summary"]["coded_review"] = len(pre)
    v["frames"] = frames
    Path(f"{prefix}gates.json").write_text(json.dumps(v, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"ok": v["ok"], "stills": n, "fails": v["fails"][:40]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
