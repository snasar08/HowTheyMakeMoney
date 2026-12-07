"""Measure every hands act's step object from the REAL rendered meshes (toon/src/videos/afterhour/probe.ts reports the world bounds of the visible object meshes at scale 1,
per frame) and write content/footprints.json: {kind: {"med": [x, y, z], "max": [x, y, z]}}. pipeline/hands.py frames inserts from these numbers (med = a typical state for the
15% size rule, max = the 90th percentile state (a transient gem / lid flap is not the frame) for the never-touch-the-edge rule): closed / open / poured states are all in the samples.

    python -m pipeline.footprint render <plan.json> <prefix>     # stills at 3 moments of every shot (probe on)
    python -m pipeline.footprint collect <out.json> <plan.json> <prefix> [<plan.json> <prefix> ...]
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path


def sample_frames(plan: dict) -> list[int]:
    return sorted({int(s["a"] + s["n"] * q) for s in plan["ah"]["shots"] for q in (0.2, 0.5, 0.8)})


def _q(v: list, q: float) -> float:
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def collect(pairs: list[tuple[str, str]], merge: dict | None = None) -> dict:
    per: dict[str, list[list[float]]] = {}
    for plan_path, prefix in pairs:
        plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
        shots = plan["ah"]["shots"]
        try:
            probes = json.loads(Path(prefix + "probe.json").read_text(encoding="utf-8"))
        except OSError:
            continue
        for p in probes:
            o = p.get("obj") or {}
            sz = o.get("wsize")
            sh = p.get("shot")
            if not sz or sh is None or not 0 <= sh < len(shots) or max(sz) < 0.02:
                continue
            kind = str((shots[sh].get("act") or {}).get("kind") or "").replace("hand_", "").replace("_mid", "")
            if kind:
                per.setdefault(kind, []).append(sz)
    out = dict(merge or {})
    for kind, rows in per.items():
        out[kind] = {"med": [round(statistics.median(r[i] for r in rows), 3) for i in range(3)], "max": [round(_q([r[i] for r in rows], 0.9), 3) for i in range(3)], "n": len(rows)}
    return out


def main(argv: list[str]) -> int:
    if argv and argv[0] == "render":
        from . import hands_gate
        plan = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        hands_gate.render(Path(argv[1]), argv[2], sample_frames(plan))
        return 0
    if argv and argv[0] == "collect":
        out, rest = Path(argv[1]), argv[2:]
        old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
        res = collect([(rest[i], rest[i + 1]) for i in range(0, len(rest), 2)], old)
        out.write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
        print(json.dumps(res))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
