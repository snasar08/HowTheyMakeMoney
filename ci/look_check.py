"""Cross-reel look check of one gate job (Dec 13): `python ci/look_check.py <dir with one folder per reel, each holding g_look.json + g_gates.json> [out dir] [folder-name prefix to strip]`.
Every reel is judged against every OTHER reel of the job (the matrix jobs render in parallel and cannot see each other, so this runs once after them); a pair that is too alike fails BOTH (blocking rule like_other_short).
Writes <reel>/g_gates.json (ok=false + the fails added, summary.like_other_short) and <out>/look_pairs.json (the pairwise score table). Exit 0 always."""
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import look_ledger as ll  # noqa: E402


def main() -> int:
    root = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else root
    strip = sys.argv[3] if len(sys.argv) > 3 else ""      # artifact folders are named <strip><reel name>
    fps = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        f = next(iter(sorted(d.glob("*look.json"))), None)
        if f:
            fps[d.name[len(strip):] if strip and d.name.startswith(strip) else d.name] = (d, json.loads(f.read_text(encoding="utf-8")))
    table = []
    new = {n: [] for n in fps}
    for a, b in itertools.combinations(fps, 2):
        s = ll.compare(fps[a][1], fps[b][1])
        t = ll.tripped(s)
        table.append({"a": a, "b": b, **s, "tripped": t})
        if t:
            for x, y in ((a, b), (b, a)):
                if any(f.get("other") == y for f in new[x]):
                    continue
                new[x].append({"rule": "like_other_short", "other": y, "scores": s, "tripped": t, "detail": f"looks like the Short '{y}' in the same job ({', '.join(t)}): " + ", ".join(f"{k} {v}" for k, v in s.items())})
    for n, fl in new.items():
        gp = next(iter(sorted(fps[n][0].glob("*gates.json"))), None)
        if gp and fl:
            g = json.loads(gp.read_text(encoding="utf-8"))
            have = {f.get("other") for f in g.get("fails") or [] if f.get("rule") == "like_other_short"}      # already judged against the ledger inside the gate job
            fl = [f for f in fl if f["other"] not in have]
            if not fl:
                continue
            g["ok"] = False
            g["fails"] = list(g.get("fails") or []) + fl
            g.setdefault("summary", {})["like_other_short"] = g.get("summary", {}).get("like_other_short", 0) + len(fl)
            gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
    out.mkdir(parents=True, exist_ok=True)
    (out / "look_pairs.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    print(f"[look_check] {len(fps)} reels, {sum(1 for t in table if t['tripped'])}/{len(table)} pairs too alike")
    return 0


if __name__ == "__main__":
    sys.exit(main())
