"""Long-form film queue: which film is next, is one due, thumbnail, release text, upload, mark delivered.

Queue = content/films2d/NNN-slug.json (top level only; subfolders such as content/films2d/test/ are never queued).
Film json keys used here: "status" (draft | ready | delivered), "title", "description", "tags", "posted_at" (set on delivery).
Ids >= 900 are internal test / reference films and are skipped FOREVER (INTERNAL_MIN, hard-coded on purpose).
Cadence (Sam, Dec 10): 3 films a week, fixed days Monday / Wednesday / Friday (FILM_WEEKDAYS) at 17:00 America/New_York.
A film is due when today (New York date) is one of those days and no film was delivered yet today. A run that is late the same
day still posts, at now + 15 min; a missed day is not made up (the next film day takes the next film).

  python -m pipeline.films due [--dry] [--file F] [--force]   print + write GITHUB_OUTPUT: go, file, id, publish_at
  python -m pipeline.films thumb film.mp4 thumb.jpg           1280x720 JPEG from a frame of the film
  python -m pipeline.films notes film.json notes.md           release body (title + description)
  python -m pipeline.films upload film.json film.mp4 thumb.jpg PUBLISH_AT_ISO   FILM_UPLOAD=youtube only; never raises
  python -m pipeline.films mark film.json PUBLISH_AT_ISO [release_url] [youtube_url] [thumb_set true|false]
  python -m pipeline.films thumbfix [--dry]                   retry thumbnails.set for delivered films whose "thumb_set" is false (stats.yml)

Thumbnails (Sam, Dec 10: "maybe the most important thing"): the designed thumbnail content/films2d/NNN-slug-thumb.jpg is made and
checked by pipeline.thumb_check before a film is "ready", and films.yml verifies it again (blocking). With FILM_UPLOAD=youtube the
upload sets it right after the video; if thumbnails.set fails the film json gets "thumb_set": false and `thumbfix` (stats.yml,
daily) retries until it works, so a film never keeps the wrong frame silently.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
FILMS = ROOT / "content" / "films2d"
TZ = ZoneInfo(os.environ.get("CHANNEL_TZ", "America/New_York"))
FILM_WEEKDAYS = (0, 2, 4)  # Monday, Wednesday, Friday (date.weekday())
PUBLISH_HOUR = 17          # 17:00 New York time
RUN_LATE_UTC = 16          # films.yml runs 13:00 UTC; after 16:00 UTC the next run is tomorrow
INTERNAL_MIN = 900         # ids 900+ never post (internal / reference films)
TEST_FILM = "content/films2d/test/tiny.json"
# Sam, Nov 20: films paused until the YouTube API audit is approved (no hand uploads / hand thumbnails).
# While this file exists: no film is due, no film day (Shorts stay 2 a day), the Saturday routine writes no films.
PAUSE_FILE = FILMS / "PAUSED"


def paused() -> bool:
    return PAUSE_FILE.exists()


def film_id(path: str | Path) -> int | None:
    m = re.match(r"(\d+)", Path(path).name)
    return int(m.group(1)) if m else None


def queue(folder: Path = FILMS) -> list[tuple[int, Path, dict]]:
    """[(id, path, film)] for real films only: top-level NNN-*.json, id < 900, sorted by id."""
    out = []
    for p in sorted(folder.glob("*.json")):
        n = film_id(p)
        if n is None or n >= INTERNAL_MIN:
            continue
        try:
            out.append((n, p, json.loads(p.read_text(encoding="utf-8"))))
        except Exception as exc:
            print(f"::warning title=film queue::{p.name} unreadable ({exc!r})")
    return sorted(out, key=lambda t: t[0])


def _parse(ts: str) -> dt.datetime:
    d = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def last_posted(items) -> dt.datetime | None:
    stamps = []
    for n, p, f in items:
        if f.get("status") == "delivered" and f.get("posted_at"):
            try:
                stamps.append(_parse(f["posted_at"]))
            except ValueError:
                print(f"::warning title=film queue::{p.name} has a bad posted_at")
    return max(stamps) if stamps else None


def delivered_days(items) -> set[dt.date]:
    out = set()
    for n, p, f in items:
        if f.get("status") == "delivered" and f.get("posted_at"):
            try:
                out.add(_parse(f["posted_at"]).astimezone(TZ).date())
            except ValueError:
                pass
    return out


def is_film_weekday(d: dt.date) -> bool:
    return d.weekday() in FILM_WEEKDAYS


def is_due(items, now: dt.datetime) -> bool:
    """True when today (New York) is a film day (Mon/Wed/Fri) and no film was delivered today yet."""
    today = now.astimezone(TZ).date()
    return is_film_weekday(today) and today not in delivered_days(items)


def next_ready(items):
    for n, p, f in items:
        if f.get("status") == "ready":
            return n, p, f
    return None


def film_days(now: dt.datetime, items=None, ahead: int = 3) -> set[dt.date]:
    """New York dates that have (or will have) a long-form film: days a film was delivered, plus the next film days
    (Mon/Wed/Fri) for the ready films, one per ready film (at most `ahead`), starting with the next films.yml run.
    Shorts use this (Sam, Nov 19): 2 Shorts a day, but only 1 Short on a film day."""
    if items is None:
        if paused():
            return set()
        items = queue()
    out = delivered_days(items)
    ready = [x for x in items if x[2].get("status") == "ready"][:ahead]
    if ready:
        # date of the next films.yml run (13:00 UTC; counted as missed 3 h later): that's when a due film goes out
        u = now.astimezone(dt.timezone.utc)
        d = u.date() + dt.timedelta(days=1 if u.hour >= RUN_LATE_UTC else 0)
        for _ in ready:
            while not is_film_weekday(d) or d in out:
                d += dt.timedelta(days=1)
            out.add(d)
    return out


def publish_at(now: dt.datetime) -> dt.datetime:
    """17:00 New York on today's date; if that is already (nearly) past, now + 15 min (YouTube needs a future time)."""
    local = now.astimezone(TZ)
    t = local.replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0)
    if t <= local + dt.timedelta(minutes=10):
        t = local + dt.timedelta(minutes=15)
    return t.astimezone(dt.timezone.utc)


def _rel(p: Path) -> str:
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def _go(p: Path, now: dt.datetime, why: str) -> dict:
    return {"go": True, "file": _rel(p), "id": p.stem, "publish_at": publish_at(now).strftime("%Y-%m-%dT%H:%M:%SZ"), "why": why}


def decide(items, now: dt.datetime, dry: bool = False, file: str = "", force: bool = False) -> dict:
    """The 'due?' step. Returns {go, file, id, publish_at, why}."""
    if file:
        p = Path(file) if Path(file).is_absolute() else ROOT / file
        n = film_id(p)
        if n is not None and n >= INTERNAL_MIN:
            return {"go": False, "why": f"{p.name}: ids {INTERNAL_MIN}+ are internal and never render here"}
        return _go(p, now, "explicit file")
    if paused() and not dry:
        return {"go": False, "why": f"films paused ({_rel(PAUSE_FILE)})"}
    if dry and not force:
        pick = next_ready(items)
        if pick:
            return _go(pick[1], now, "dry run of the next ready film")
        return _go(ROOT / TEST_FILM, now, "dry run, no ready film: test film")
    if not force and not is_due(items, now):
        today = now.astimezone(TZ).date()
        why = "a film already went out today" if today in delivered_days(items) else f"{today:%A} is not a film day (Mon/Wed/Fri)"
        return {"go": False, "why": why}
    pick = next_ready(items)
    if not pick:
        return {"go": False, "why": "due, but no film with status ready"}
    return _go(pick[1], now, "due")


def thumb(mp4: str, out: str, at: float | None = None) -> None:
    """1280x720 JPEG (< 2 MB) from a frame of the film, at ~35 % of its length (past the opening, before the end card)."""
    if at is None:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                           capture_output=True, text=True)
        try:
            at = max(0.0, float(r.stdout.strip()) * 0.35)
        except ValueError:
            at = 3.0
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", mp4, "-frames:v", "1",
                    "-vf", "scale=1280:720", "-q:v", "3", out], check=True)


# Same easy shape for every film (Sam, Nov 19: "a description which is easy to all of them"): the film's own
# "description" is just its story in 1-2 plain sentences; these lines are added the same way every time.
DESC_END = ("A new silent story every Monday, Wednesday and Friday. Subscribe so you don't miss the next one.\n"
            "Short money stories every day: @HowTheyMakeMoneyDaily\n\n"
            "#animation #shortfilm #money")


def description(film: dict) -> str:
    story = film.get("description", "").strip()
    return f"{story}\n\n{DESC_END}" if story else DESC_END


def notes(film: dict) -> str:
    return f"# {film.get('title', '')}\n\n{description(film)}\n\nTags: {', '.join(film.get('tags', []))}\n"


def mark(path: Path, posted: str, release_url: str = "", youtube_url: str = "", thumb_set: bool | None = None) -> None:
    f = json.loads(path.read_text(encoding="utf-8"))
    f["status"] = "delivered"
    f["posted_at"] = posted
    if release_url:
        f["release"] = release_url
    if youtube_url:
        f["youtube"] = youtube_url
        if thumb_set is not None:
            f["thumb_set"] = bool(thumb_set)   # false = thumbfix retries it
    path.write_text(json.dumps(f, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def video_id(url: str) -> str:
    m = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]{6,})", url or "")
    return m.group(1) if m else ""


def thumb_todo(items) -> list[tuple[int, Path, dict]]:
    """delivered films that are on YouTube but whose thumbnail was not set (thumb_set false)"""
    return [(n, p, f) for n, p, f in items
            if f.get("status") == "delivered" and video_id(f.get("youtube", "")) and f.get("thumb_set") is False]


def thumbfix(dry: bool = False) -> int:
    """retry thumbnails.set for films whose upload could not set it. Never raises; failures stay thumb_set false (retried next run)."""
    jobs = thumb_todo(queue())
    print(f"[films] {len(jobs)} film thumbnails to retry")
    if not jobs or dry:
        for n, p, f in jobs:
            print(f"  {p.name} {video_id(f['youtube'])}")
        return 0
    try:
        from . import yt_upload
        from .comment_replies import token
        access = token()
    except Exception as exc:
        print(f"::warning title=film thumbnails::login failed ({exc!r}); will retry")
        return 0
    if not access:
        print("::notice title=film thumbnails::YTC_* secrets not set; nothing retried")
        return 0
    for n, p, f in jobs:
        img = p.with_name(p.stem + "-thumb.jpg")
        if not img.exists():
            print(f"::warning title=film thumbnails::{img.name} missing: a film must not go without its designed thumbnail")
            continue
        try:
            yt_upload.set_thumb(video_id(f["youtube"]), img, access)
        except Exception as exc:
            print(f"::warning title=film thumbnails::{p.name}: {exc!r}; will retry")
            continue
        f["thumb_set"] = True
        p.write_text(json.dumps(f, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[films] thumbnail set for {p.name}")
    return 0


def upload(film_path: Path, mp4: Path, thumb_img: Path, posted: str) -> dict | None:
    """FILM_UPLOAD=youtube: private + publishAt via pipeline.yt_upload. Anything else / any failure: None + a warning
    (the release already exists; Sam uploads from there). Never raises."""
    try:
        if os.environ.get("FILM_UPLOAD", "release") != "youtube":
            print("[films] FILM_UPLOAD is not 'youtube': the release is the result")
            return None
        from . import yt_upload
        film = json.loads(film_path.read_text(encoding="utf-8"))
        film.setdefault("id", film_path.stem)
        film["description"] = description(film)
        res = yt_upload.upload_film(mp4, film, _parse(posted), thumb_img)
        if res is None:
            print(f"::warning title=film upload::YouTube upload failed: Sam must upload {mp4.name} from the release by hand")
        return res
    except Exception as exc:
        print(f"::warning title=film upload::{exc!r}: Sam must upload the film from the release by hand")
        return None


def _gh_out(d: dict) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    lines = "".join(f"{k}={v}\n" for k, v in d.items() if "\n" not in str(v))
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(lines)


def main(a: list[str]) -> int:
    if not a:
        print(__doc__)
        return 0
    cmd = a[0]
    if cmd == "due":
        env = os.environ
        dry = "--dry" in a or env.get("FILM_DRY") == "true"
        force = "--force" in a or env.get("FILM_FORCE") == "true"
        file = a[a.index("--file") + 1] if "--file" in a else env.get("FILM_FILE", "")
        now = _parse(env["FILM_NOW"]) if env.get("FILM_NOW") else dt.datetime.now(dt.timezone.utc)
        d = decide(queue(), now, dry, file, force)
        print(json.dumps(d))
        _gh_out({**d, "go": "true" if d["go"] else "false"})
        return 0
    if cmd == "thumb":
        thumb(a[1], a[2])
        return 0
    if cmd == "notes":
        Path(a[2]).write_text(notes(json.loads(Path(a[1]).read_text(encoding="utf-8"))), encoding="utf-8")
        return 0
    if cmd == "upload":
        res = upload(Path(a[1]), Path(a[2]), Path(a[3]), a[4])
        print("RESULT", json.dumps(res))
        # thumb_set: true only when thumbnails.set worked; false (or no thumbnail passed) makes `thumbfix` retry it
        _gh_out({"yt_url": (res or {}).get("url", ""), "thumb_set": "true" if (res or {}).get("thumbnail") else "false"})
        return 0
    if cmd == "mark":
        ts = a[5].lower() if len(a) > 5 and a[5] else ""
        mark(Path(a[1]), a[2], a[3] if len(a) > 3 else "", a[4] if len(a) > 4 else "", None if ts == "" else ts == "true")
        return 0
    if cmd == "thumbfix":
        return thumbfix("--dry" in a)
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
