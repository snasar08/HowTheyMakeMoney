"""usage: gl_compare.py <dirA> <dirB> <out.json>  -> per still max abs diff, mean abs diff, SSIM (grayscale, 8x8 uniform windows) between same-named jpgs"""
import sys, json, glob, os
import numpy as np
from PIL import Image
def ssim(a, b, w=8):
    a = a.astype(np.float64); b = b.astype(np.float64)
    H, W = (a.shape[0] // w) * w, (a.shape[1] // w) * w
    def blk(x): return x[:H, :W].reshape(H // w, w, W // w, w).transpose(0, 2, 1, 3).reshape(H // w, W // w, -1)
    A, B = blk(a), blk(b)
    ma, mb = A.mean(-1), B.mean(-1); va, vb = A.var(-1), B.var(-1); cov = ((A - ma[..., None]) * (B - mb[..., None])).mean(-1)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float((((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))).mean())
da, db, out = sys.argv[1:4]
res = {}
for fa in sorted(glob.glob(os.path.join(da, "*.jpg"))):
    n = os.path.basename(fa); fb = os.path.join(db, n)
    if not os.path.exists(fb): continue
    A = Image.open(fa).convert("RGB"); B = Image.open(fb).convert("RGB")
    a, b = np.asarray(A).astype(int), np.asarray(B).astype(int)
    d = np.abs(a - b)
    res[n] = {"max_abs": int(d.max()), "mean_abs": round(float(d.mean()), 4), "ssim": round(ssim(np.asarray(A.convert("L")), np.asarray(B.convert("L"))), 5), "pct_px_diff_gt16": round(float((d.max(-1) > 16).mean() * 100), 3)}
json.dump(res, open(out, "w"), indent=1); print(json.dumps(res, indent=1))
