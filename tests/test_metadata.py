"""YouTube description + tags (pipeline/metadata.py): limits, chapters, no invented numbers, #shorts, 500-char tag cap."""
import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import metadata as M  # noqa: E402
from pipeline import publish as P  # noqa: E402
from pipeline import yt_upload as Y  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = sorted((ROOT / "content" / "scripts").glob("*.json"))
FILMS = sorted((ROOT / "content" / "films2d").glob("[0-9]*.json"))


def setUpModule():  # photo credits download from Wikimedia: never in tests
    mock.patch.object(M, "_credits", return_value=[]).start()


def tearDownModule():
    mock.patch.stopall()


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def strip_noise(desc: str) -> str:
    """Drop what is not content: hashtags, the channel handle, chapter timestamps, cited source rows."""
    out = []
    for ln in desc.splitlines():
        if ln.startswith("#") or (ln.startswith("- ") and "http" in ln) or re.match(r"^\d+:\d\d(:\d\d)? ", ln):
            continue
        out.append(ln)
    return "\n".join(out)


def tag_cost(tags):
    return sum(len(t) + (2 if " " in t else 0) + 1 for t in tags)


class Shorts(unittest.TestCase):
    def test_every_script(self):
        self.assertGreater(len(SCRIPTS), 50)
        for p in SCRIPTS:
            d = load(p)
            desc, tags = M.description(d), M.tags(d)
            with self.subTest(p.name):
                self.assertLessEqual(len(desc.encode("utf-8")), 4900)
                self.assertTrue(desc.rstrip().splitlines()[-1].startswith("#shorts "), "hashtag line, #shorts first")
                hs = desc.rstrip().splitlines()[-1].split()
                self.assertTrue(3 <= len(hs) <= 5, hs)
                self.assertIn("shorts", [t.lower() for t in tags])
                self.assertLessEqual(tag_cost(tags), 500)
                self.assertEqual(len(tags), len({t.lower() for t in tags}))
                self.assertNotIn("<", desc)
                self.assertNotRegex(strip_noise(desc), r"https?://")
                self.assertIn(M.AI_SHORT, desc)

    def test_hook_has_the_subject_early(self):
        for p in SCRIPTS:
            d = load(p)
            subj = M.subject(d).lower()
            first = M.description(d).splitlines()[0][:100].lower()
            with self.subTest(p.name):
                self.assertTrue(subj in first or subj.split()[-1] in first, (subj, first))

    def test_no_invented_numbers(self):
        for p in SCRIPTS:
            d = load(p)
            known = M.norm_numbers(json.dumps(d, ensure_ascii=False))
            desc = M.description(d)
            body = "\n".join(ln for ln in strip_noise(desc).splitlines() if not ln.startswith("Photos:"))
            with self.subTest(p.name):
                self.assertFalse(M.norm_numbers(body) - known, M.norm_numbers(body) - known)

    def test_writer_disclosures_survive(self):
        for p in SCRIPTS:
            d = load(p)
            for para in re.split(r"\n\s*\n", d["description"])[1:]:
                if para.startswith(("Our math", "This is a made-up")) or "made-up" in para:
                    with self.subTest(p.name):
                        self.assertIn(para.strip()[:60], M.description(d))

    def test_tag_cap_on_a_huge_tag_list(self):
        d = {"format": "famous", "company": "X", "title": "t", "scenes": [], "tags": [f"topic number {i} word" for i in range(80)]}
        self.assertLessEqual(tag_cost(M.tags(d)), 500)

    def test_credits_kept(self):
        d = load(SCRIPTS[0])
        with mock.patch.object(M, "_credits", return_value=["Jane Doe, CC BY 4.0, via Wikimedia Commons (https://commons.wikimedia.org/x)"]):
            self.assertIn("Photos: Jane Doe", M.description(d))

    def test_body_matches_flag(self):
        d = load(SCRIPTS[0])
        b = Y.video_body(d, dt.datetime(2026, 12, 11, 17, tzinfo=dt.timezone.utc))
        self.assertEqual(b["status"]["containsSyntheticMedia"], M.synthetic(d))
        self.assertEqual(M.synthetic(d), M.AI_SHORT in b["snippet"]["description"])
        self.assertEqual(b["snippet"]["title"], d["title"][:100])  # titles unchanged
        self.assertEqual(b["snippet"]["tags"], M.tags(d))
        self.assertEqual(P.youtube_text(d), M.description(d)[:4900])  # Buffer fallback uses the same text


class Films(unittest.TestCase):
    def test_every_film(self):
        self.assertTrue(FILMS)
        for p in FILMS:
            f = load(p)
            desc, tags = M.film_description(f), M.tags(f, "film")
            with self.subTest(p.name):
                self.assertLessEqual(len(desc.encode("utf-8")), 4900)
                self.assertNotIn("#shorts", desc)
                self.assertLessEqual(tag_cost(tags), 500)
                self.assertNotRegex(strip_noise(desc), r"https?://")
                known = M.norm_numbers(json.dumps(f, ensure_ascii=False))
                self.assertFalse(M.norm_numbers(strip_noise(desc)) - known)
                self.assertEqual(desc.splitlines()[0][: len(M.film_logline(f))], M.film_logline(f))
                self.assertIn(M.AI_FILM, desc)

    def test_chapters_valid(self):
        for p in FILMS:
            f = load(p)
            ch = M.chapters(f)
            with self.subTest(p.name):
                self.assertGreaterEqual(len(ch), 3)
                self.assertEqual(ch[0][0], 0)
                total = sum(b["s"] for b in f["beats"])
                times = [t for t, _ in ch] + [total]
                for a, b in zip(times, times[1:]):
                    self.assertGreaterEqual(b - a, 10)
                self.assertTrue(all(ttl for _, ttl in ch))
                self.assertIn("\n0:00 ", M.film_description(f))

    def test_chapters_fallback_and_short_film(self):
        beats = [{"s": 5.0, "set": "x"} for _ in range(18)]  # 90 s, no marks at all
        ch = M.chapters({"beats": beats})
        self.assertGreaterEqual(len(ch), 3)
        self.assertEqual(ch[0][0], 0)
        self.assertEqual(M.chapters({"beats": beats[:5]}), [])  # 25 s: YouTube cannot do 3 x 10 s

    def test_custom_chapters(self):
        beats = [{"s": 5.0, "set": "x"} for _ in range(18)]
        ch = M.chapters({"beats": beats, "chapters": [{"beat": 0, "title": "Start"}, {"beat": 4, "title": "Middle"}, {"beat": 10, "title": "End"}]})
        self.assertEqual([c[1] for c in ch], ["Start", "Middle", "End"])
        self.assertEqual([c[0] for c in ch], [0, 20.0, 50.0])

    def test_film_body_uses_metadata(self):
        f = load(FILMS[0])
        b = Y.video_body(f, None, Y.FILM_CATEGORY)
        self.assertEqual(b["snippet"]["description"], M.film_description(f))
        self.assertEqual(b["snippet"]["categoryId"], Y.FILM_CATEGORY)


if __name__ == "__main__":
    unittest.main()
