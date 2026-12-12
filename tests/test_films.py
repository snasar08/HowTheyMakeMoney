"""Checks for the film queue / cadence logic: python -m unittest tests.test_films (or python tests/test_films.py)"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import films as F  # noqa: E402

UTC = dt.timezone.utc
_unpause = None
_noscript = None


def setUpModule():  # the real repo may be paused (content/films2d/PAUSED); the logic tests run unpaused
    global _unpause
    from unittest import mock
    _unpause = mock.patch.object(F, "paused", return_value=False)
    _unpause.start()
    global _noscript   # the script check (angle / reveal / template moves) has its own tests: tests/test_film_check.py
    _noscript = mock.patch.object(F, "script_problems", return_value=[])
    _noscript.start()


def tearDownModule():
    _unpause.stop()
    _noscript.stop()


def T(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


def item(n, status, posted=None):
    f = {"status": status}
    if posted:
        f["posted_at"] = posted
    return (n, Path(f"content/films2d/{n:03d}-x.json"), f)


# Dec 2026 calendar (New York): Mon 7, Tue 8, Wed 9, Thu 10, Fri 11, Sat 12, Sun 13, Mon 14, Wed 16
class Due(unittest.TestCase):
    """Sam, Dec 10: one film every 3 days at 17:00 New York."""

    def test_every_3_days(self):
        self.assertEqual(F.FILM_EVERY_DAYS, 3)
        it = [item(1, "delivered", "2026-12-07T22:00:00Z"), item(2, "ready")]    # Mon 17:00 ET
        self.assertFalse(F.is_due(it, T("2026-12-08T18:00")))    # Tue: 1 day
        self.assertFalse(F.is_due(it, T("2026-12-09T18:00")))    # Wed: 2 days
        self.assertTrue(F.is_due(it, T("2026-12-10T18:00")))     # Thu: 3 days
        self.assertTrue(F.is_due(it, T("2026-12-11T18:00")))     # a missed day still posts the next day

    def test_first_film_is_due_at_once(self):
        self.assertTrue(F.is_due([item(1, "ready")], T("2026-12-08T18:00")))

    def test_not_due_twice_on_the_same_day(self):
        it = [item(1, "delivered", "2026-12-07T22:00:00Z"), item(2, "ready")]
        self.assertFalse(F.is_due(it, T("2026-12-08T00:30")))    # Mon 19:30 ET, a late backup run
        self.assertFalse(F.is_due(it, T("2026-12-07T21:00")))

    def test_day_is_new_york_not_utc(self):
        it = [item(1, "delivered", "2026-12-07T22:00:00Z"), item(2, "ready")]
        self.assertFalse(F.is_due(it, T("2026-12-10T03:00")))    # Wed 22:00 ET = Thu 03:00 UTC: still 2 days
        self.assertTrue(F.is_due(it, T("2026-12-10T13:00")))     # Thu 08:00 ET

    def test_draft_and_posted_at_ignored_unless_delivered(self):
        it = [item(1, "draft", "2026-12-07T22:00:00Z")]
        self.assertTrue(F.is_due(it, T("2026-12-07T23:00")))

    def test_late_run_same_day_posts_in_15_minutes(self):
        now = T("2026-12-09T23:30")                              # Wed 18:30 ET, 17:00 already gone
        self.assertTrue(F.is_due([item(1, "ready")], now))
        self.assertEqual(F.publish_at(now), now + dt.timedelta(minutes=15))
        self.assertEqual(F.publish_at(T("2026-12-09T18:00")).strftime("%H:%M"), "22:00")    # on time: 17:00 ET


class Pick(unittest.TestCase):
    def test_lowest_ready_wins_and_900_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for name, st in [("003-c.json", "ready"), ("002-b.json", "ready"), ("001-a.json", "delivered"),
                             ("900-internal.json", "ready"), ("950-x.json", "ready"), ("notes.json", "ready")]:
                (d / name).write_text(json.dumps({"status": st}))
            (d / "test").mkdir()
            (d / "test" / "000-sub.json").write_text(json.dumps({"status": "ready"}))
            q = F.queue(d)
            self.assertEqual([n for n, _, _ in q], [1, 2, 3])
            self.assertEqual(F.next_ready(q)[0], 2)

    def test_decide_flow(self):
        now = T("2026-12-10T13:00")                                          # Thursday, 3 days after Monday
        q = [item(1, "delivered", "2026-12-07T22:00:00Z"), item(2, "ready")]
        self.assertTrue(F.decide(q, now)["go"])
        self.assertEqual(F.decide(q, now)["id"], "002-x")
        self.assertEqual(F.decide(q, now)["publish_at"], "2026-12-10T22:00:00Z")
        self.assertFalse(F.decide(q, T("2026-12-09T13:00"))["go"])           # Wednesday: only 2 days
        self.assertTrue(F.decide(q, T("2026-12-09T13:00"), force=True)["go"])
        self.assertFalse(F.decide([item(1, "delivered", "2026-12-07T22:00:00Z")], now)["go"])   # due, nothing ready
        d = F.decide(q, T("2026-12-09T13:00"), dry=True)                     # dry ignores cadence
        self.assertTrue(d["go"])
        self.assertFalse(F.decide([], now, file="content/films2d/900-x.json")["go"])         # internal never
        self.assertFalse(F.decide([], now, dry=True, file="content/films2d/900-x.json")["go"])

    def test_real_queue_has_no_internal(self):
        for n, p, f in F.queue():
            self.assertLess(n, 900)


class Time(unittest.TestCase):
    def test_publish_17_et(self):
        p = F.publish_at(T("2026-11-23T13:00"))          # winter: ET = UTC-5
        self.assertEqual(p.strftime("%H:%M"), "22:00")
        p = F.publish_at(T("2026-07-10T13:00"))          # summer: ET = UTC-4
        self.assertEqual(p.strftime("%H:%M"), "21:00")

    def test_late_run_gets_a_future_time(self):
        now = T("2026-11-23T23:30")                       # 18:30 ET, 17:00 already gone
        self.assertGreater(F.publish_at(now), now)

    def test_mark(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "001-x.json"
            p.write_text(json.dumps({"title": "T", "status": "ready"}))
            F.mark(p, "2026-11-23T22:00:00Z", "https://r")
            j = json.loads(p.read_text())
            self.assertEqual((j["status"], j["posted_at"], j["release"]), ("delivered", "2026-11-23T22:00:00Z", "https://r"))


class Upload(unittest.TestCase):
    def test_film_body_is_long_form(self):
        from pipeline import yt_upload as Y
        b = Y.video_body({"title": "A film", "description": "d", "tags": ["a"]}, T("2026-11-23T22:00"), Y.FILM_CATEGORY)
        self.assertEqual(b["snippet"]["categoryId"], "1")
        self.assertNotIn("shorts", json.dumps(b).lower())
        self.assertEqual(b["status"]["privacyStatus"], "private")
        self.assertEqual(b["status"]["publishAt"], "2026-11-23T22:00:00Z")
        self.assertIs(b["status"]["selfDeclaredMadeForKids"], False)
        self.assertIs(b["status"]["containsSyntheticMedia"], True)
        self.assertEqual(Y.video_body({"title": "s", "description": "d"}, None)["snippet"]["categoryId"], "27")  # Shorts unchanged

    def test_upload_never_raises(self):
        import os
        os.environ.pop("YTC_CLIENT_ID", None)
        os.environ["FILM_UPLOAD"] = "youtube"
        self.assertIsNone(F.upload(Path("nope.json"), Path("nope.mp4"), Path("nope.jpg"), "2026-11-23T22:00:00Z"))


class ThumbRetry(unittest.TestCase):
    """thumbnail failure must be retried, never silently missing (Dec 10)"""

    def test_mark_records_thumb_set(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "101-x.json"
            p.write_text(json.dumps({"title": "T", "status": "ready"}))
            F.mark(p, "2026-12-09T22:00:00Z", "https://r", "https://youtu.be/abcdefghijk", False)
            j = json.loads(p.read_text())
            self.assertIs(j["thumb_set"], False)
            F.mark(p, "2026-12-09T22:00:00Z", "https://r", "https://youtu.be/abcdefghijk", True)
            self.assertIs(json.loads(p.read_text())["thumb_set"], True)
            p.write_text(json.dumps({"status": "ready"}))
            F.mark(p, "2026-12-09T22:00:00Z", "https://r")           # release only: no thumb_set key
            self.assertNotIn("thumb_set", json.loads(p.read_text()))

    def test_todo_only_delivered_youtube_films_with_thumb_set_false(self):
        def it(n, **kw):
            return (n, Path(f"content/films2d/{n}-x.json"), {"status": "delivered", **kw})
        items = [it(101, youtube="https://youtu.be/abcdefghijk", thumb_set=False),
                 it(102, youtube="https://youtu.be/abcdefghijk", thumb_set=True),
                 it(103, thumb_set=False),                                   # not on YouTube (release only)
                 it(104, youtube="https://youtu.be/abcdefghijk"),            # old film, flag unknown
                 (105, Path("105-x.json"), {"status": "ready", "youtube": "https://youtu.be/abcdefghijk", "thumb_set": False})]
        self.assertEqual([n for n, _, _ in F.thumb_todo(items)], [101])

    def test_video_id(self):
        self.assertEqual(F.video_id("https://youtu.be/abcdefghijk"), "abcdefghijk")
        self.assertEqual(F.video_id("https://www.youtube.com/watch?v=abcdefghijk"), "abcdefghijk")
        self.assertEqual(F.video_id(""), "")

    def test_upload_command_reports_thumb_set(self):
        from unittest import mock
        import os
        out = Path(tempfile.mkdtemp()) / "gh_out"
        for res, want in [({"url": "https://youtu.be/x", "thumbnail": True}, "true"), ({"url": "https://youtu.be/x", "thumbnail": False}, "false"),
                          ({"url": "https://youtu.be/x"}, "false"), (None, "false")]:
            with mock.patch.object(F, "upload", return_value=res), mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(out)}):
                F.main(["upload", "a.json", "a.mp4", "a.jpg", "2026-12-09T22:00:00Z"])
            self.assertIn(f"thumb_set={want}", out.read_text().splitlines())
            out.write_text("")


class FilmDayShorts(unittest.TestCase):
    """Film days are Mon / Wed / Fri; since Dec 10 (Sam) they keep 2 Shorts plus the film."""
    D = dt.date

    def test_days_every_3_after_last(self):
        items = [item(101, "delivered", "2026-12-07T22:00:00Z"), item(102, "ready"), item(103, "ready"), item(104, "ready")]
        self.assertEqual(F.film_days(T("2026-12-08T12:00:00"), items),
                         {self.D(2026, 12, 7), self.D(2026, 12, 10), self.D(2026, 12, 13), self.D(2026, 12, 16)})

    def test_first_film_is_the_next_run(self):
        self.assertEqual(F.film_days(T("2026-12-09T09:00:00"), [item(101, "ready")]), {self.D(2026, 12, 9)})
        # after today's run window (16:00 UTC) the first film goes tomorrow
        self.assertEqual(F.film_days(T("2026-12-09T17:00:00"), [item(101, "ready")]), {self.D(2026, 12, 10)})

    def test_a_delivered_day_is_not_counted_twice(self):
        items = [item(101, "delivered", "2026-12-09T22:00:00Z"), item(102, "ready")]
        self.assertEqual(F.film_days(T("2026-12-09T20:00:00"), items), {self.D(2026, 12, 9), self.D(2026, 12, 12)})

    def test_no_ready_film_no_film_day(self):
        self.assertEqual(F.film_days(T("2026-12-09T09:00:00"), [item(101, "draft")]), set())

    def test_two_shorts_on_film_day(self):
        """Sam, Dec 10: 2 Shorts every day plus the film (was 1 Short on a film day since Nov 19)."""
        from unittest import mock
        from zoneinfo import ZoneInfo
        from pipeline import publish as P
        ny = ZoneInfo("America/New_York")
        with mock.patch.object(P, "film_days", return_value={self.D(2026, 11, 21)}):
            got = P.publish_slots(5, now=dt.datetime(2026, 11, 20, 1, 0, tzinfo=ny))
        days = [t.date() for t in got]
        self.assertEqual(days.count(self.D(2026, 11, 20)), 2)
        self.assertEqual(days.count(self.D(2026, 11, 21)), 2)


class Paused(unittest.TestCase):
    def test_paused_never_goes_and_no_film_days(self):
        from unittest import mock
        with mock.patch.object(F, "paused", return_value=True):
            self.assertFalse(F.decide([item(101, "ready")], T("2026-11-20T13:00:00"))["go"])
            self.assertFalse(F.decide([item(101, "ready")], T("2026-11-20T13:00:00"), force=True)["go"])
            self.assertEqual(F.film_days(T("2026-11-20T13:00:00")), set())


if __name__ == "__main__":
    unittest.main()
