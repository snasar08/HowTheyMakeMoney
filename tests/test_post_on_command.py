"""Dec 14 (Sam): no YouTube scheduled uploads. The run posts PUBLIC at the post time: no publishAt, privacy public.
Also pins the cron times of films.yml / world-post.yml."""
import datetime as dt
import re
import unittest
from pathlib import Path
from unittest import mock

from pipeline import films as F
from pipeline import yt_upload as Y

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = {"id": "x", "title": "T", "hook": "h", "lines": ["a"], "tags": []}


def crons(name):
    txt = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
    return re.findall(r'^\s*- cron: "([^"]+)"', txt, re.M), txt


class PublicBody(unittest.TestCase):
    def body(self, **kw):
        with mock.patch.object(Y, "_description", return_value="d"), mock.patch.object(Y, "_tags", return_value=[]), \
                mock.patch("pipeline.metadata.synthetic", return_value=True):
            return Y.video_body(SCRIPT, dt.datetime(2026, 12, 15, 22, tzinfo=dt.timezone.utc), **kw)

    def test_public_has_no_publish_at(self):
        st = self.body(public=True)["status"]
        self.assertEqual(st["privacyStatus"], "public")
        self.assertNotIn("publishAt", st)

    def test_film_upload_and_short_upload_send_public(self):
        sent = []
        def fake(video, body, tag, url, thumb):
            sent.append(body)
            return {"video_id": "v", "url": "u"}
        with mock.patch.object(Y, "_upload", fake), mock.patch.object(Y, "video_body", wraps=Y.video_body) as vb, \
                mock.patch.object(Y, "_description", return_value="d"), mock.patch.object(Y, "_tags", return_value=[]), \
                mock.patch("pipeline.metadata.synthetic", return_value=True):
            when = dt.datetime(2026, 12, 15, 22, tzinfo=dt.timezone.utc)
            Y.upload_film(Path("a.mp4"), SCRIPT, when, None, public=True)
            Y.upload_short(Path("a.mp4"), SCRIPT, when, thumbnail=False, public=True)
        self.assertEqual(len(sent), 2)
        for b in sent:
            self.assertEqual(b["status"]["privacyStatus"], "public")
            self.assertNotIn("publishAt", b["status"])

    def test_films_upload_goes_public_after_waiting(self):
        calls = {}
        with mock.patch.dict("os.environ", {"FILM_UPLOAD": "youtube"}), \
                mock.patch.object(Y, "wait_until", lambda w, *a: calls.setdefault("wait", w)), \
                mock.patch.object(Y, "upload_film", lambda *a, **k: calls.setdefault("kw", k) or {"url": "u"}), \
                mock.patch.object(Path, "read_text", return_value='{"title":"T"}'):
            F.upload(Path("f.json"), Path("f.mp4"), Path("t.jpg"), "2026-12-15T22:00:00Z")
        self.assertTrue(calls["kw"]["public"])
        self.assertEqual(calls["wait"], dt.datetime(2026, 12, 15, 22, tzinfo=dt.timezone.utc))

    def test_no_scheduling_left_in_posting_paths(self):
        for f in ("pipeline/films.py", "pipeline/world_post.py"):
            self.assertNotIn("publishAt", (ROOT / f).read_text(encoding="utf-8").replace("no publishAt", ""))

    def test_wait_until_past_returns_at_once(self):
        with mock.patch("time.sleep") as sl:
            self.assertEqual(Y.wait_until(dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)), 0)
            sl.assert_not_called()

    def test_post_now_env(self):
        now = dt.datetime(2026, 12, 15, 14, tzinfo=dt.timezone.utc)
        with mock.patch.dict("os.environ", {"FILM_POST": "now"}):
            self.assertEqual(F.publish_at(now), now)
        with mock.patch.dict("os.environ", {"FILM_POST": ""}):
            self.assertEqual(F.publish_at(now).strftime("%H:%M"), "22:00")


class Crons(unittest.TestCase):
    def test_films_crons(self):
        c, txt = crons("films.yml")
        self.assertEqual(c, ["0 19 * * *", "30 21 * * *", "30 0 * * *"])
        # main run starts at 19:00 UTC: before 17:00 ET both in winter (22:00 UTC) and summer (21:00 UTC), so it renders first
        self.assertLess(19, 21)
        # late backups: 21:30 UTC and 00:30 UTC are still the same New York day (day ends 04:59 UTC winter)
        self.assertEqual([int(x.split()[1]) for x in c[1:]], [21, 0])
        self.assertIn("post=now", txt)
        self.assertNotIn("private + publishAt 17:00", txt)

    def test_world_post_crons_unchanged_count(self):
        c, _ = crons("world-post.yml")
        self.assertEqual(c, ["0 13 * * *", "41 14 * * *"])   # still two runs, one Short a day at the 12:00 ET slot


if __name__ == "__main__":
    unittest.main()
