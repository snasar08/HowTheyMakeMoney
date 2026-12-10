"""One-off (Sam, Dec 10): post Short 099 straight to YouTube now and take it off Buffer.
Order is safe: upload first; remove the Buffer post ONLY if the upload is accepted and not locked to private."""
import datetime as dt, sys, urllib.request
from pathlib import Path
from pipeline import yt_upload as Y, publish as P

SID, BUF = "099", "6b1977d7a8fc8e54a056fb05"
script = Y.load_script(SID)
url = script["delivered"]["asset_url"]
mp4 = Path("short.mp4")
urllib.request.urlretrieve(url, mp4)
print(f"[post-now] downloaded {mp4.stat().st_size} bytes")
when = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=10)
res = Y.upload_short(mp4, script, when)
print("[post-now] result:", res)
if not res:
    print("::error title=post-now::upload failed; Buffer post left in place (9 PM still happens)")
    sys.exit(1)
if res.get("locked"):
    print(f"::error title=post-now::upload LOCKED private ({res['locked']}); Buffer post left in place")
    sys.exit(1)
try:
    P.buffer_delete(BUF)
    print(f"[post-now] Buffer post {BUF} deleted")
except Exception as exc:
    print(f"::error title=post-now::YouTube upload OK but Buffer delete failed: {P.scrub_error(str(exc))} -- remove it in Buffer by hand")
    sys.exit(1)
print(f"[post-now] DONE {res['url']} goes public at {when.isoformat()}")
