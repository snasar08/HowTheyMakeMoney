"""Deliver a finished video.

UPLOAD_MODE:
  release  - (default) attach the MP4 to a GitHub Release in this repo, with the
             title/description ready to copy. GitHub notifies your phone; you
             upload it in the YouTube app (~1 min). Use this until YouTube
             approves your API audit, because unaudited API uploads are locked
             to private by YouTube.
  youtube  - upload straight to YouTube via the Data API, scheduled with
             publishAt. Needs YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN
             secrets and an audited Google Cloud project to go public.
  buffer   - make the release (so the MP4 has a stable public URL), then schedule it on the
             YouTube channel through Buffer's GraphQL API (https://api.buffer.com, free plan)
             at its POST_SLOTS time. Needs the BUFFER_API_KEY secret and a PUBLIC repo,
             because Buffer fetches the video from that URL when the post goes out. If Buffer
             fails for any reason it falls back to the release with a ::warning::.
  none     - render only (testing).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo(os.environ.get("CHANNEL_TZ", "America/New_York"))
# Daily posting times (local). One slot per video rendered in a run.
SLOTS = [s.strip() for s in os.environ.get("POST_SLOTS", "12:00,19:00").split(",") if s.strip()]
# Nothing is rendered or delivered by the nightly run before this date (New York).
POST_START = dt.date.fromisoformat(os.environ.get("POST_START") or "2026-10-27")
BUFFER_API = "https://api.buffer.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "snasar08/HowTheyMakeMoney")


def posting_started(now: dt.datetime | None = None) -> bool:
    return (now or dt.datetime.now(TZ)).date() >= POST_START


MAX_PER_DAY = int(os.environ.get("MAX_PER_DAY", "2"))
# Sam, Nov 19: on a day a long-form film posts (pipeline.films, every 3 days), only 1 Short + the film.
FILM_DAY_SHORTS = int(os.environ.get("FILM_DAY_SHORTS", "1"))


def film_days(now: dt.datetime | None = None) -> set[dt.date]:
    try:
        from . import films
        return films.film_days(now or dt.datetime.now(TZ))
    except Exception as exc:  # noqa: BLE001  (never block Shorts over the film queue)
        print(f"::warning title=film days::{exc!r}")
        return set()


def day_cap(day: dt.date, fdays: set[dt.date]) -> int:
    """Shorts allowed on this New York date: MAX_PER_DAY, or FILM_DAY_SHORTS on a film day."""
    return min(MAX_PER_DAY, FILM_DAY_SHORTS) if day in fdays else MAX_PER_DAY
# Buffer free plan, Nov 19 2026: at most 2 YouTube posts in any rolling 24 h (status.buffer.com), else
# the post fails with "daily posting limit". Slots are nudged later in NUDGE_MIN steps (up to NUDGE_MAX_MIN)
# so no 24 h window ever holds more than ROLLING_MAX posts. Nov 21 (Sam: "post throughout the day"): no margin;
# a 24.25 h window can never fit 2 posts a day, so it pushed both into the evening, 15 min apart.
ROLLING_MAX = int(os.environ.get("ROLLING_MAX", "2"))
# Nov 24: Buffer free plan = 2 YouTube posts per rolling 24 h, and Buffer publishes a little late, so a post
# exactly 24 h after the one two back failed ("daily posting limit"). Keep 15 min of margin past 24 h.
ROLLING_WIN = dt.timedelta(hours=float(os.environ.get("ROLLING_H", "24.25")))
NUDGE_MIN = int(os.environ.get("NUDGE_MIN", "15"))
NUDGE_MAX_MIN = int(os.environ.get("NUDGE_MAX_MIN", "120"))
SAME_DAY_GAP = dt.timedelta(hours=float(os.environ.get("SAME_DAY_GAP_H", "4")))


def rolling_ok(t: dt.datetime, others) -> bool:
    """True if adding a post at t keeps every ROLLING_WIN window at <= ROLLING_MAX posts."""
    near = sorted([x for x in others if abs(x - t) < ROLLING_WIN] + [t])
    return all(sum(1 for y in near if p <= y < p + ROLLING_WIN) <= ROLLING_MAX for p in near)


# render only for open slots this far ahead; the evening run fills tomorrow, the backup run tops up
HORIZON_H = float(os.environ.get("SLOT_HORIZON_H", "36"))


def taken_slots(scripts: list[dict]) -> dict[dt.datetime, str]:
    """Slots already holding a post: {local time: script id}, from the delivered records the
    nightly commits (each carries its Buffer post id and post_at)."""
    out = {}
    for s in scripts:
        d = s.get("delivered") or {}
        if d.get("post_at") and d.get("buffer_status") != "deleted":
            out[dt.datetime.fromisoformat(d["post_at"]).astimezone(TZ)] = s.get("id", "?")
    return out


def publish_slots(n: int, now: dt.datetime | None = None, taken=None, horizon_h: float | None = None
                  ) -> list[dt.datetime]:
    """Up to n free posting times: never sooner than MIN_LEAD_MIN (default 20) minutes from now,
    never a slot that already has a post, never more than MAX_PER_DAY posts on one day (1 on a film day). A slot
    that has passed (late run) simply isn't offered; the next free slot is used instead."""
    now = now or dt.datetime.now(TZ)
    taken = taken or {}
    lead = dt.timedelta(minutes=int(os.environ.get("MIN_LEAD_MIN", "20")))
    end = now + dt.timedelta(hours=horizon_h) if horizon_h else None
    fdays = film_days(now)
    per_day: dict[dt.date, int] = {}
    for t in taken:
        per_day[t.date()] = per_day.get(t.date(), 0) + 1
    out, day = [], max(now.date(), POST_START)
    while len(out) < n:
        if end and dt.datetime.combine(day, dt.time(0, 0), TZ) > end:
            break
        for s in SLOTS:
            hh, mm = map(int, s.split(":"))
            base = dt.datetime.combine(day, dt.time(hh, mm), TZ)
            if len(out) >= n:
                continue
            if per_day.get(day, 0) >= day_cap(day, fdays):
                break
            t = None
            for k in range(0, NUDGE_MAX_MIN + 1, NUDGE_MIN):
                c = base + dt.timedelta(minutes=k)
                if c <= now + lead or c in taken or (end and c > end) or c.date() != day:
                    continue
                if any(x.date() == day and abs(x - c) < SAME_DAY_GAP for x in list(taken) + out):
                    continue   # Nov 21, Sam: spread through the day, never two posts minutes apart
                if rolling_ok(c, list(taken) + out):
                    t = c
                    break
            if t is None:
                continue
            out.append(t)
            per_day[day] = per_day.get(day, 0) + 1
        day += dt.timedelta(days=1)
    return out


def _release(video: Path, script: dict, when: dt.datetime) -> dict:
    tag = f"short-{script['id']}-{script['slug']}"
    notes = (
        f"**Post on YouTube around {when.strftime('%a %b %d, %I:%M %p %Z')}**\n\n"
        f"**Title** (copy):\n```\n{script['title']}\n```\n"
        f"**Description** (copy):\n```\n{script['description']}\n```\n"
        "In the YouTube app: + → Upload a video → pick this MP4 → paste title and description. "
        "Under 'Altered or synthetic content' choose Yes (AI images and AI voice)."
    )
    subprocess.run(["gh", "release", "delete", tag, "--yes", "--cleanup-tag"],
                   capture_output=True)
    subprocess.run(["gh", "release", "create", tag, str(video),
                    "--title", f"Ready to post: {script['company']} — {script['title']}",
                    "--notes", notes], check=True)
    url = subprocess.run(["gh", "release", "view", tag, "--json", "url", "-q", ".url"],
                         capture_output=True, text=True).stdout.strip()
    asset = f"https://github.com/{REPO}/releases/download/{tag}/{video.name}"
    return {"mode": "release", "release": url, "asset_url": asset, "post_at": when.isoformat()}


# ---- Buffer (docs: developers.buffer.com — GraphQL, Bearer key, createPost/deletePost)
class BufferError(RuntimeError):
    pass


def buffer_gql(query: str, variables: dict | None = None, retries: int = 3) -> dict:
    key = os.environ.get("BUFFER_API_KEY")
    if not key:
        raise BufferError("BUFFER_API_KEY is not set")
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    for attempt in range(retries):
        req = urllib.request.Request(BUFFER_API, data=body, method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
            "User-Agent": "HowTheyMakeMoney-shorts-bot"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt + 1 < retries:  # rate limited; Retry-After is seconds
                time.sleep(min(int(exc.headers.get("Retry-After", "30")), 120))
                continue
            raise BufferError(f"HTTP {exc.code}: {exc.read()[:300]!r}") from None
        if data.get("errors"):
            raise BufferError(f"GraphQL errors: {json.dumps(data['errors'])[:500]}")
        return data["data"]
    raise BufferError("rate limited")


_channel_cache: dict = {}


def buffer_channel() -> tuple[str, str]:
    """(organizationId, channelId) of the connected YouTube channel, looked up through the API."""
    if not _channel_cache:
        orgs = buffer_gql("query { account { organizations { id } } }")["account"]["organizations"]
        for org in orgs:
            chans = buffer_gql("query($o: OrganizationId!) { channels(input: {organizationId: $o}) "
                               "{ id name service } }", {"o": org["id"]})["channels"]
            for ch in chans:
                if str(ch["service"]).lower() == "youtube":
                    _channel_cache.update(org=org["id"], channel=ch["id"], name=ch["name"])
                    break
            if _channel_cache:
                break
        if not _channel_cache:
            raise BufferError("no YouTube channel connected in Buffer")
    return _channel_cache["org"], _channel_cache["channel"]


def public_ok(url: str, tries: int = 7) -> bool:
    """Buffer needs an unauthenticated URL (it fetches at publish time). A just-uploaded release
    asset can 404 for a few seconds (Oct 30: the 1 PM launch failed on exactly that), so retry
    for ~90 s before giving up."""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "curl/8"})
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(5 + 5 * k)
    return False


def youtube_text(script: dict) -> str:
    """Buffer's YouTube input has no tags field, so tags ride along as hashtags."""
    tags = " ".join("#" + "".join(ch for ch in t.title() if ch.isalnum()) for t in script.get("tags", [])[:5])
    desc = script["description"].strip()
    try:  # free-license photos of real people need their credit line (pipeline/photos.py)
        from .photos import credits
        cr = credits(script)
    except Exception:
        cr = []
    if cr and "Wikimedia Commons" not in desc:
        desc += "\n\nPhotos: " + "; ".join(cr)
    return (desc + ("\n\n" + tags if tags and tags not in desc else ""))[:4900]


THUMB_OFFSET_MS = int(os.environ.get("THUMB_OFFSET_MS", "40"))

CREATE_POST = """
mutation($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt status } }
    ... on MutationError { message }
  }
}"""


def post_input(video_url: str, script: dict, when: dt.datetime, privacy: str | None = None) -> dict:
    _, channel = buffer_channel()
    youtube = {"title": script["title"][:100], "categoryId": "27",  # Education
               "madeForKids": False, "isAiGenerated": True, "notifySubscribers": True}
    if privacy:
        youtube["privacy"] = privacy
    inp = {
        "channelId": channel,
        "text": youtube_text(script),
        "schedulingType": "automatic",
        "mode": "customScheduled",
        "dueAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        # Nov 15: YouTube picked a frame ~40% in as every Short's thumbnail (health.md: 22 of 22 "other frame").
        # Buffer has no custom-image field but takes metadata.thumbnailOffset (ms): 40 ms = our title cover.
        "assets": [{"video": {"url": video_url, "metadata": {"title": script["title"][:100],
                                                             "thumbnailOffset": THUMB_OFFSET_MS}}}],
        "metadata": {"youtube": youtube},
    }
    return inp


def buffer_schedule(video_url: str, script: dict, when: dt.datetime, privacy: str | None = None) -> dict:
    inp = post_input(video_url, script, when, privacy)
    res = buffer_gql(CREATE_POST, {"input": inp})["createPost"]
    if "post" not in res:
        raise BufferError(f"createPost: {res.get('message')}")
    return res["post"]


def buffer_post(post_id: str) -> dict:
    return buffer_gql("query($i: PostId!) { post(input: {id: $i}) { id status dueAt } }", {"i": post_id})["post"]


def buffer_delete(post_id: str) -> None:
    res = buffer_gql("mutation($i: PostId!) { deletePost(input: {id: $i}) "
                     "{ ... on DeletePostSuccess { id } ... on MutationError { message } } }",
                     {"i": post_id})["deletePost"]
    if "id" not in res:
        raise BufferError(f"deletePost: {res.get('message')}")


def _buffer(video: Path, script: dict, when: dt.datetime) -> dict:
    rel = _release(video, script, when)  # the release is both the media host and the fallback
    try:
        if not public_ok(rel["asset_url"]):
            raise BufferError(f"video URL isn't public ({rel['asset_url']}) — is the repo public?")
        post = buffer_schedule(rel["asset_url"], script, when)
        check = buffer_post(post["id"])  # confirm it is really queued
        print(f"[publish] Buffer scheduled {script['id']} for {when:%a %H:%M %Z}: post {post['id']} "
              f"status={check.get('status')}")
        return {**rel, "mode": "buffer", "buffer_post": post["id"], "buffer_status": check.get("status")}
    except Exception as exc:
        err = scrub_error(f"{type(exc).__name__}: {exc}")
        print(f"::warning title=Buffer failed for {script['id']}::{err} — left as a GitHub Release "
              f"to post by hand")
        return {**rel, "buffer_error": err}


_SECRET_RES = [
    re.compile(r"(?i)(authorization|bearer|api[_-]?key|token|secret|password)(\"?\s*[:=]?\s*\"?)(bearer\s+)?[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?:gh[pousr]_|github_pat_|sk-|AIza|ya29\.)[A-Za-z0-9_.-]{8,}"),
    re.compile(r"[A-Za-z0-9_-]{32,}"),   # any long opaque blob
]


def scrub_error(text: str, limit: int = 600) -> str:
    """Error text safe to commit to a public repo: anything key/token-like is masked, and the env's own
    BUFFER_API_KEY value (if set) is removed outright."""
    text = str(text)
    key = os.environ.get("BUFFER_API_KEY")
    if key:
        text = text.replace(key, "[redacted]")
    for rx in _SECRET_RES:
        text = rx.sub(lambda m: (m.group(1) + m.group(2) + "[redacted]") if m.re is _SECRET_RES[0] else "[redacted]", text)
    return text[:limit]


HEAL_MIN_LEAD = dt.timedelta(minutes=20)
BUFFER_QUEUE_LIMIT = 10   # Buffer free plan: 10 scheduled posts per channel


def count_queued(scripts: list[dict], now: dt.datetime | None = None) -> int:
    """Future posts already booked on Buffer according to our records."""
    now = now or dt.datetime.now(dt.timezone.utc)
    n = 0
    for s in scripts:
        d = s.get("delivered") or {}
        if d.get("mode") == "buffer" and d.get("buffer_post") and d.get("post_at"):
            if dt.datetime.fromisoformat(d["post_at"]) > now:
                n += 1
    return n


def log_queue(scripts: list[dict], now: dt.datetime | None = None) -> int:
    n = count_queued(scripts, now)
    print(f"[publish] Buffer queue (from records): {n} future post(s) scheduled "
          f"(free plan allows {BUFFER_QUEUE_LIMIT} per channel)")
    if n >= BUFFER_QUEUE_LIMIT - 1:
        print(f"::warning title=Buffer queue near its limit::{n} future posts scheduled; the free plan "
              f"allows {BUFFER_QUEUE_LIMIT}, further createPost calls may be rejected")
    return n


def heal_release_posts(paths: list[Path], now: dt.datetime | None = None) -> int:
    """Retry Buffer for records that fell back to a GitHub Release while their slot is still ahead.
    Same release asset, SAME post_at; records that already have a buffer_post are never touched."""
    if os.environ.get("UPLOAD_MODE", "release") != "buffer":
        return 0
    now = now or dt.datetime.now(dt.timezone.utc)
    healed = 0
    for path in paths:
        try:
            script = json.loads(Path(path).read_text(encoding="utf-8"))
            d = script.get("delivered") or {}
            if d.get("mode") != "release" or d.get("buffer_post") or not d.get("asset_url") or not d.get("post_at"):
                continue
            when = dt.datetime.fromisoformat(d["post_at"])
            if when - now <= HEAL_MIN_LEAD:
                continue
            try:
                post = buffer_schedule(d["asset_url"], script, when)
                check = buffer_post(post["id"])
            except Exception as exc:  # noqa: BLE001
                err = scrub_error(f"{type(exc).__name__}: {exc}")
                print(f"::warning title=Buffer retry failed for {script['id']}::{err}")
                d["buffer_error"] = err
                Path(path).write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                continue
            d.pop("buffer_error", None)
            d.update(mode="buffer", buffer_post=post["id"], buffer_status=check.get("status"))
            Path(path).write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            healed += 1
            print(f"[publish] healed {script['id']}: now on Buffer as {post['id']} for {when.isoformat()}")
        except Exception as exc:  # noqa: BLE001
            print(f"::warning title=heal skipped {Path(path).stem}::{scrub_error(exc)}")
    return healed


def _youtube(video: Path, script: dict, when: dt.datetime) -> dict:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    status = {
        "privacyStatus": "private",
        "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,  # AI images + AI voice disclosure
    }
    body = {
        "snippet": {
            "title": script["title"][:100],
            "description": script["description"][:4900],
            "tags": script.get("tags", [])[:15],
            "categoryId": "27",  # Education
        },
        "status": status,
    }
    try:
        req = yt.videos().insert(part="snippet,status", body=body,
                                 media_body=MediaFileUpload(str(video), resumable=True,
                                                            mimetype="video/mp4"))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    except HttpError as exc:
        if "containsSyntheticMedia" in str(exc):
            status.pop("containsSyntheticMedia")
            return _youtube(video, script, when)
        raise
    return {"mode": "youtube", "video_id": resp["id"], "post_at": when.isoformat(),
            "url": f"https://youtube.com/shorts/{resp['id']}"}


def deliver(video: Path, script: dict, when: dt.datetime) -> dict:
    mode = os.environ.get("UPLOAD_MODE", "release")
    if mode == "buffer":
        return _buffer(video, script, when)
    if mode == "buffer_dry":  # full check, nothing posted: read-only channel lookup + the exact payload
        url = f"https://github.com/{REPO}/releases/download/short-{script['id']}-{script['slug']}/{video.name}"
        inp = post_input(url, script, when)
        size = video.stat().st_size
        problems = [p for p, bad in (("title over 100 chars", len(script["title"]) > 100),
                                     ("video over 256 MB", size > 256e6),
                                     ("no channel", not inp["channelId"])) if bad]
        out = {"mode": "buffer_dry", "channel": _channel_cache.get("name"), "post_at": when.isoformat(),
               "title": script["title"], "bytes": size, "problems": problems}
        if problems:
            raise BufferError(f"buffer dry run: {problems}")
        return out
    if mode == "youtube":
        # Dec 10 (Sam): direct upload through the tested path (pipeline.yt_upload: YTC_* login, cover thumbnail,
        # lock check). If it fails or YouTube locks it to private, fall back to Buffer so no post is lost.
        from . import yt_upload
        res = yt_upload.upload_short(video, script, when)
        if res and not res.get("locked"):
            return {"mode": "youtube", "video_id": res["video_id"], "url": res["url"],
                    "post_at": when.isoformat(), "thumbnail": res.get("thumbnail")}
        why = (res or {}).get("locked") or "upload failed"
        print(f"::warning title=YouTube upload {script.get('id')}::{why}; posting through Buffer instead")
        return _buffer(video, script, when)
    if mode == "release":
        return _release(video, script, when)
    return {"mode": "none", "path": str(video)}


if __name__ == "__main__":
    print(json.dumps([t.isoformat() for t in publish_slots(4)], indent=2))  # noqa
