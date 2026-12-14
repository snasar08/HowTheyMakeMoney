"""The plan the style gate accepted = the plan the post path renders (Dec 13, script 281: gate-clean run 49123656941, but the post run re-planned / re-searched the shots and failed similar_shot / repeated_shot / a 16-frame shot).

ci/run_gate.py saves, next to the gate verdict, the FINAL props the stills were rendered from (<prefix>gate_props.json, after the plan + shot search) and <prefix>gate_plan_meta.json
(script sha256 without its status fields, props sha256, shot / scene counts). The workflow publishes both to gate-results/<branch>/<run id>/<reel>/.
`python -m pipeline.gate_plan pin --id 281 --props tp/<slug>.json --report tp/pin/pin.json` (world-post.yml, toonplan job, after `pipeline.toon plan`): fetches that file for the run id in content/world_gate_clean.json,
checks the script is unchanged (hash) and that the fresh plan has the same scene timings (the voice), and REPLACES the freshly planned props with the gated ones. Missing / changed / retimed = refuse (report ok=false, the fresh props are deleted), nothing renders or posts."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOLATILE = {"status", "needs_fix", "delivered", "posted"}   # fields the pipeline itself rewrites after a run: not part of the script's identity
RESULTS_REF = "origin/gate-results"


def script_hash(script: dict) -> str:
    s = {k: v for k, v in script.items() if k not in VOLATILE}
    return hashlib.sha256(json.dumps(s, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def scene_timing(props: dict) -> list[list[int]]:
    return [[int(s.get("si", i)), int(s.get("a", 0)), int(s.get("n", 0))] for i, s in enumerate((props.get("plan") or {}).get("scenes") or [])]


def write_meta(props_path: str | Path, prefix: str) -> dict:
    """called by ci/run_gate.py after the gate: save the final props + the meta that ties them to the script"""
    raw = Path(props_path).read_bytes()
    props = json.loads(raw.decode("utf-8"))
    slug = (props.get("plan") or {}).get("slug")
    sp = ROOT / "content" / "scripts" / f"{slug}.json"
    meta = {"slug": slug, "props_sha256": hashlib.sha256(raw).hexdigest(), "shots": len((props.get("ah") or {}).get("shots") or []),
            "total": (props.get("plan") or {}).get("total"), "timing": scene_timing(props),
            "script_sha256": script_hash(json.loads(sp.read_text(encoding="utf-8"))) if slug and sp.exists() else None}
    Path(f"{prefix}gate_props.json").write_bytes(raw)
    Path(f"{prefix}gate_plan_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True, timeout=300).stdout


def fetch_saved(slug: str, run_id: str, ref: str = RESULTS_REF, fetch: bool = True) -> tuple[dict, str] | tuple[None, str]:
    """(meta, props text) of the gate run `run_id` for this slug from the gate-results branch, or (None, why)"""
    try:
        if fetch:
            _git("fetch", "-q", "--depth=1", "origin", "+gate-results:refs/remotes/origin/gate-results")
        names = [n for n in _git("ls-tree", "-r", "--name-only", ref).splitlines() if f"/{run_id}/" in n and n.endswith("gate_plan_meta.json")]
    except Exception as e:  # noqa: BLE001
        return None, f"gate-results unreadable ({e!r})"
    for n in names:
        try:
            meta = json.loads(_git("show", f"{ref}:{n}"))
        except Exception:  # noqa: BLE001
            continue
        if meta.get("slug") == slug:
            return meta, _git("show", f"{ref}:{n.replace('gate_plan_meta.json', 'gate_props.json')}")
    return None, f"gate run {run_id} saved no plan for {slug} (no gate_plan_meta.json / gate_props.json on gate-results: the run predates plan saving - re-run the style gate)"


def check(meta: dict | None, props_text: str, script: dict, fresh: dict | None) -> str | None:
    """None when the saved plan may be rendered, else why not"""
    if not meta:
        return props_text
    if meta.get("props_sha256") != hashlib.sha256(props_text.encode("utf-8")).hexdigest():
        return "saved props do not match their recorded hash"
    if not meta.get("script_sha256") or meta["script_sha256"] != script_hash(script):
        return "the script changed since the gate run (hash differs): re-run the style gate"
    if fresh is not None and scene_timing(fresh) != meta.get("timing"):
        return f"scene timings of today's voice differ from the gated plan (total {(fresh.get('plan') or {}).get('total')} vs {meta.get('total')}): re-run the style gate"
    return None


def pin(sid: str, props_out: Path, report: Path, clean: dict | None = None) -> int:
    SCRIPTS = ROOT / "content" / "scripts"
    clean = clean if clean is not None else json.loads((ROOT / "content" / "world_gate_clean.json").read_text(encoding="utf-8"))
    sp = next(iter(SCRIPTS.glob(f"{sid}-*.json")), None) or next(iter(SCRIPTS.glob(f"{sid}.json")), None)
    rep: dict = {"id": sid, "ok": False}
    report.parent.mkdir(parents=True, exist_ok=True)
    try:
        run_id = str(clean.get(str(sid)) or "")
        script = json.loads(sp.read_text(encoding="utf-8"))
        rep["run"] = run_id
        fresh = json.loads(props_out.read_text(encoding="utf-8")) if props_out.exists() else None
        meta, txt = fetch_saved(sp.stem, run_id) if run_id else (None, "no gate run id recorded in content/world_gate_clean.json")
        why = check(meta, txt, script, fresh)
        if why is None:
            props_out.write_text(txt, encoding="utf-8")
            rep.update(ok=True, props_sha256=meta["props_sha256"], shots=meta["shots"], total=meta["total"])
        else:
            rep["why"] = why
            props_out.unlink(missing_ok=True)      # nothing renders from a re-planned reel
    except Exception as e:  # noqa: BLE001
        rep["why"] = f"pin crashed: {e!r}"
        props_out.unlink(missing_ok=True)
    report.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(f"[gate_plan] {json.dumps(rep)}")
    return 0 if rep["ok"] else 1


def pin_blocker(report: Path | str | None) -> str | None:
    """for world_post.run: why the gated plan is not in use (None = pinned ok). No report at all = blocked too."""
    try:
        r = json.loads(Path(report).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return "gated plan: no pin report (the post path did not load the plan the style gate accepted) - not posted"
    return None if r.get("ok") else f"gated plan not used: {r.get('why')} - not posted"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pin"])
    ap.add_argument("--id", required=True)
    ap.add_argument("--props", required=True)
    ap.add_argument("--report", required=True)
    a = ap.parse_args(argv)
    return pin(a.id, Path(a.props), Path(a.report))


if __name__ == "__main__":
    sys.exit(main())
