"""The voice the style gate planned with = the voice the post path renders with (Dec 13, script 281: gate plan total 681 frames, practice post run 49180269519 total 822).

Cause: the gate (ci/run_gate.py) had NO voice: its props came from `pipeline.toon plan` without a recorded plan, so scene lengths were ESTIMATED from the words (681), while the post path voiced the Short (Gemini, one whole-Short read, Whisper
word timings; the read differs every run) and got the real lengths (822). Same voice setting both sides; the gate just never heard one.
Now the gate job (style-gate.yml, reel key "voice": "<script id>") voices the Short, records the plan from that voice, plans + gates on those timings, and publishes the EXACT voice cache files it used:
  <reel dir>/voice/<file>  +  <prefix>voice_manifest.json {id, script_sha256, files {name: sha256}}  to gate-results/<branch>/<run id>/<reel>/.
The post path (world-post.yml voice job) does NOT voice: `python -m pipeline.gate_voice load --id 281` fetches those files for the run id in content/world_gate_clean.json, checks every hash + the script hash and writes them to the voice cache.
Missing / changed script / hash mismatch = exit 1, the voice job fails, nothing renders or posts.
  python -m pipeline.gate_voice save --id 281 --prefix gate_out/g_      (gate job, after the gate)
  python -m pipeline.gate_voice load --id 281 [--run RUN]               (post job)"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_REF = "origin/gate-results"
MANIFEST = "voice_manifest.json"


def _script(sid: str) -> tuple[Path, dict]:
    sp = next(iter((ROOT / "content" / "scripts").glob(f"{sid}-*.json")), None) or next(iter((ROOT / "content" / "scripts").glob(f"{sid}.json")), None)
    if sp is None:
        raise FileNotFoundError(f"no script {sid}")
    return sp, json.loads(sp.read_text(encoding="utf-8"))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def cache_dir() -> Path:
    # same path as tts.VOICE_CACHE, without importing tts (numpy etc. are not installed in the bare voice/load job)
    return Path(os.environ.get("HTMM_CACHE", ".cache")) / "voice"


def save(sid: str, prefix: str, cache: Path | None = None) -> dict:
    """copy every file of the (fresh) voice cache next to the gate verdict + the manifest that hashes them"""
    from . import gate_plan
    cache = cache or cache_dir()
    _, script = _script(sid)
    out = Path(prefix).parent / "voice"
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for f in sorted(cache.glob("*")):
        if f.is_file() and f.suffix in (".wav", ".json", ".mp3") and not f.name.startswith("report-"):
            b = f.read_bytes()
            (out / f.name).write_bytes(b)
            files[f.name] = _sha(b)
    if not any(n.endswith(".wav") for n in files):
        raise RuntimeError(f"no voice audio in {cache}: nothing to publish")
    man = {"id": str(sid), "slug": _script(sid)[0].stem, "script_sha256": gate_plan.script_hash(script), "files": files}
    Path(f"{prefix}{MANIFEST}").write_text(json.dumps(man, indent=1), encoding="utf-8")
    return man


def _git(*a: str, text: bool = True):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=text, check=True, timeout=300)
    return r.stdout


def load(sid: str, run_id: str | None = None, cache: Path | None = None, ref: str = RESULTS_REF, fetch: bool = True) -> tuple[bool, str]:
    """(ok, why): write the gate run's exact voice files to the cache, hash-checked; never voices anything"""
    from . import gate_plan
    cache = cache or cache_dir()
    try:
        if not run_id:
            run_id = str(json.loads((ROOT / "content" / "world_gate_clean.json").read_text(encoding="utf-8")).get(str(sid)) or "")
        if not run_id:
            return False, "no gate run id recorded in content/world_gate_clean.json"
        _, script = _script(sid)
        if fetch:
            _git("fetch", "-q", "--depth=1", "origin", "+gate-results:refs/remotes/origin/gate-results")
        names = [n for n in _git("ls-tree", "-r", "--name-only", ref).splitlines() if f"/{run_id}/" in n and n.endswith(MANIFEST)]
        for n in names:
            man = json.loads(_git("show", f"{ref}:{n}"))
            if str(man.get("id")) != str(sid):
                continue
            if man.get("script_sha256") != gate_plan.script_hash(script):
                return False, "the script changed since the gate run (hash differs): re-run the style gate"
            base = n.rsplit("/", 1)[0] + "/voice/"
            got = {}
            for name, h in man["files"].items():
                b = _git("show", f"{ref}:{base}{name}", text=False)
                if _sha(b) != h:
                    return False, f"voice file {name} does not match its recorded hash"
                got[name] = b
            if not any(k.endswith(".wav") for k in got):
                return False, "the gate run's voice has no audio"
            cache.mkdir(parents=True, exist_ok=True)
            for name, b in got.items():
                (cache / name).write_bytes(b)
            return True, f"{len(got)} voice files from gate run {run_id}"
        return False, f"gate run {run_id} published no voice for script {sid} (no {MANIFEST} on gate-results: the run predates voice saving - re-run the style gate)"
    except Exception as e:  # noqa: BLE001
        return False, f"voice load crashed: {e!r}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["save", "load"])
    ap.add_argument("--id", required=True)
    ap.add_argument("--prefix", default="gate_out/g_")
    ap.add_argument("--run")
    a = ap.parse_args(argv)
    if a.cmd == "save":
        m = save(a.id, a.prefix)
        print(f"[gate_voice] saved {len(m['files'])} files for {m['slug']}")
        return 0
    ok, why = load(a.id, a.run)
    print(f"[gate_voice] {'loaded' if ok else 'REFUSED'}: {why}")
    if not ok:
        print(f"::error title=gated voice::{why} - nothing renders or posts")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
