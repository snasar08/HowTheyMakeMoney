# Long-form films

Our own flat 2D animated films (16:9, ~2-4 min, silent, synthesized score), 3 a week: Monday, Wednesday, Friday at 17:00 New York.
Rendered by the `Film2D` composition (`toon/src/videos/film2d/`) via `pipeline/film2d.py` + `pipeline/score2d.py`.

Guide for writing films: [FILM_GUIDE.md](FILM_GUIDE.md).

## Queue
`content/films2d/NNN-slug.json` (top level only). Extra top-level keys next to the beats:
`"status"`: `draft` | `ready` | `delivered`, `"title"`, `"description"` (ONLY the story in 1-2 plain sentences: `pipeline.films.description` adds the same closing lines + hashtags to every film), `"tags"`; the workflow adds `"posted_at"`, `"release"`, `"youtube"` on delivery.
- Next film = lowest id with status `ready`. Ids **900 and up are internal and skipped forever** (hard-coded in `pipeline/films.py`).
- Subfolders (e.g. `content/films2d/test/`) are never queued. `test/tiny.json` is the 5 s pipeline test.
- Film format: see the docstring of `pipeline/film2d.py` and the header of `Film2D.tsx`. Check with `python -m pipeline.film2d table FILE` and `python -m pipeline.film2d audio FILE out.wav`.

## Paused (Sam, Nov 20)
While `content/films2d/PAUSED` exists nothing posts, no day is a film day (Shorts stay 2 a day) and the Saturday routine writes no films.
The YouTube API audit is approved (Dec 10: 100 uploads a day, thumbnails.set works). Films restart when PAUSED is deleted on main (the coordinator does that after Sam's OK) and FILM_UPLOAD=youtube is set (film + thumbnail upload by themselves).

## Cadence (Sam, Dec 10: 3 films a week)
Fixed days: **Monday, Wednesday, Friday at 17:00 America/New_York** (`pipeline.films.FILM_WEEKDAYS`). `.github/workflows/films.yml` runs at 13:00 UTC on those days
(plus two backups at 16:17 and 19:37 UTC, same day). Step "due?" (`python -m pipeline.films due`): due when today (New York date) is Mon/Wed/Fri and no film was delivered today.
A run that is late the same day still posts, at now + 15 min (YouTube needs a future time); a missed day is not made up, the next film day takes the next film.
Then it checks the thumbnail (`pipeline.thumb_check verify`, blocking), renders the next ready film on 20 machines, stitches the MP4, uses the designed thumbnail
`content/films2d/NNN-slug-thumb.jpg` (a frame of the film only when none exists, i.e. test films), runs `pipeline.scenesheet` (warn only; artifact `film-scenesheet`),
creates GitHub release `film-NNN` (MP4 + thumbnail, title/description/tags in the body), optionally uploads to YouTube, and commits `status: delivered` + `posted_at` to main.
Shorts on a film day (Sam, Nov 19): 2 Shorts every day, but on a day a film posts only 1 Short (12:00) + the film (17:00).
`pipeline.films.film_days` predicts those days from the queue (the next Mon/Wed/Fri for each ready film, up to 3); `pipeline.publish` (scheduling) and `pipeline.slot_audit` use it (`FILM_DAY_SHORTS`, default 2 since Dec 10: Sam wants 2 Shorts every day plus the film).
The Saturday routine writes 3 films a week (parts 2, 3 and 4, one each; ROUTINE.md step 9), so the queue never runs dry.

## Thumbnails
Every film has 3 designed candidates; `pipeline/thumb_check.py` scores them (blocking rules: readable at 168x94, face size / visibility, <= 3 words, no words over a face,
no near-duplicate of other films or Short covers), the best passing one becomes `NNN-slug-thumb.jpg` (others `-thumb-b.jpg`, `-thumb-c.jpg`), the report is `content/films2d/thumbs/NNN-slug.json`.
Rules and how to make them: [FILM_GUIDE.md](FILM_GUIDE.md) section 12.

## FILM_UPLOAD (repo variable, default `release`)
- `release`: the release is the result; Sam uploads the MP4 + thumbnail to YouTube by hand.
- `youtube`: also uploads via `pipeline/yt_upload.py` (`upload_film`): long-form (no #shorts), category 1 Film & Animation, not made for kids,
  `containsSyntheticMedia` true, private + `publishAt` 17:00 ET, the designed thumbnail set right after the video (`thumbnails.set`). Needs the YTC_* secrets (same as comments).
  If the thumbnail call fails the film json gets `"thumb_set": false` (with `"youtube"`) and `python -m pipeline.films thumbfix`, run daily by stats.yml, retries it until it works.
  Any failure prints `::warning::` and never fails the job; the release already exists.

## Dry run / testing
- Actions -> Films -> Run workflow with `dry` = true (optionally `file` = `content/films2d/test/tiny.json`), or push branch `films-dry`.
  Renders into prerelease `films-dry`; no upload, nothing marked delivered. `force` ignores the Mon/Wed/Fri cadence.
- Thumbnail round 2 (Dec 10): films 101 and 102 each have 3 of 3 candidates passing the new rules (emotion, skin tone, figure/ground, object size, spoiler); full pytest 447 passed (the known test_guard_cards script check excluded).
- `python -m unittest tests.test_films tests.test_thumb_check` checks the Mon/Wed/Fri due logic, the 900+ guard, publish time, the upload body, thumbnail retry and the thumbnail rules.
