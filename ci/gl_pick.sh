#!/usr/bin/env bash
# Dec 13: pick the software GL for the render steps of a job (appends to $GITHUB_ENV). Default llvmpipe-egl (Mesa llvmpipe through ANGLE-EGL, SSIM 0.997 vs swangle, ~1.5x faster: gl-proof run on style-s3-gl);
# a 1-still probe under xvfb: when it renders nothing (or a near-empty jpg) the job falls back to swangle. RENDER_SLOTS = min(4, cpu count).
# usage: bash ci/gl_pick.sh        (run from the repo root, after `npm install` in toon/)
N=$(nproc); S=$(( N < 4 ? N : 4 ))
GLX=swangle
export LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS=$N EGL_PLATFORM=surfaceless
FR=$(python3 - <<'PY'
import json
s = json.load(open("ci/gate_props/maersk.json"))["ah"]["shots"]
print(s[4]["a"] + s[4]["n"] // 2)
PY
)
rm -rf gl_probe; mkdir -p gl_probe
T0=$(date +%s)
( cd toon && GL=llvmpipe-egl timeout 300 xvfb-run -a -s "-screen 0 1280x1024x24" node scripts/stills.mjs AhShort ../gl_probe/p_ "$FR" 0.5 ../ci/gate_props/maersk.json ) 2>&1 | grep -v "THREE.Clock" | tail -3
SZ=$(stat -c %s gl_probe/p_*.jpg 2>/dev/null | sort -n | tail -1); SZ=${SZ:-0}
if [ "$SZ" -gt 8000 ]; then GLX=llvmpipe-egl; fi
echo "[gl_pick] probe jpg ${SZ} bytes in $(( $(date +%s) - T0 )) s -> GL=$GLX, RENDER_SLOTS=$S, cpus=$N"
{
  echo "GL=$GLX"; echo "RENDER_SLOTS=$S"; echo "EGL_PLATFORM=surfaceless"
  if [ "$GLX" != swangle ]; then echo "LIBGL_ALWAYS_SOFTWARE=1"; echo "GALLIUM_DRIVER=llvmpipe"; echo "LP_NUM_THREADS=$N"; fi
} >> "${GITHUB_ENV:-/dev/null}"
