"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
usage: python ci/run_gate.py [ci/gate_job.json]"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import quality_gates as qg  # noqa: E402


def sheet(prefix: str, frames: list[int], out: str) -> int:
    from PIL import Image
    got = [f for f in frames if Path(f"{prefix}{f}.jpg").exists()]
    if not got:
        return 0
    w, h = 170, 302
    rows = (len(got) + 7) // 8
    sh = Image.new("RGB", (w * 8, h * rows), (20, 20, 20))
    for i, f in enumerate(got):
        sh.paste(Image.open(f"{prefix}{f}.jpg").convert("RGB").resize((w, h)), ((i % 8) * w, (i // 8) * h))
    sh.save(out, quality=88)
    return len(got)


def main() -> int:
    job_file = sys.argv[1] if len(sys.argv) > 1 else "ci/gate_job.json"
    try:
        job = json.loads(Path(job_file).read_text(encoding="utf-8"))
        props, prefix = job["props"], job["prefix"]
        assert Path(props).is_file(), f"props file not found: {props}"
        props, prefix = str(Path(props).resolve()), str(Path(prefix).resolve()) + ("/" if prefix.endswith("/") else "")      # stills.mjs runs in toon/: relative paths would not resolve
        shots = json.loads(Path(props).read_text(encoding="utf-8"))["ah"]["shots"]
    except Exception as e:  # noqa: BLE001
        print(f"bad job file {job_file}: {e}")
        return 2
    frames = job.get("frames", "auto")
    if frames == "auto":      # two frames per shot (25% and 60%), the same set the local gate runs use
        frames = ",".join(str(s["a"] + int(s["n"] * k)) for s in shots for k in (0.25, 0.6))
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)))
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
