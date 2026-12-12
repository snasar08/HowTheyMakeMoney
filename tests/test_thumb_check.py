"""Checks for the film thumbnail rules: python -m unittest tests.test_thumb_check (synthetic pictures, no render needed)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import thumb_check as T  # noqa: E402

W, H = 1280, 720


def make(d: Path, name: str, frame: int, face=(300, 380, 120), text=(780, 40, 1240, 160), bg=120, over=False, pattern=0, obj=(780, 300, 1020, 540), bgc=None, skin=(230, 190, 150)):
    """normal / face / heads / obj stills of one fake candidate. face = (cx, cy, radius) of a hero head, text = words box (capital area),
    obj = story object box (blue square, white in the obj pass; None = no object), bgc = background colour (default grey), skin = the head colour."""
    n = Image.new("RGB", (W, H), bgc or (bg, bg, bg))
    dn = ImageDraw.Draw(n)
    for k in range(6):   # structure so two candidates can differ
        x = (k * 211 + pattern * 97) % W
        dn.rectangle((x, 300 + (k * 53 + pattern * 31) % 300, x + 90, 700), fill=(30 + 25 * k % 100, 60, 90 + pattern * 20))
    dn.rectangle((0, 0, 350, 240), fill=(20, 20, 20))      # dark corner: luma range
    dn.rectangle((900, 400, W, H), fill=(235, 235, 235))   # bright corner
    import numpy as np
    x0, y0, x1, y1 = text
    dn.rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 16), fill=(0, 0, 0))
    dn.rectangle((x0, y0, x1, y1), fill=(255, 255, 255))
    cx, cy, r = face
    hd = Image.new("L", (W, H), 0)
    ImageDraw.Draw(hd).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    n.paste(Image.new("RGB", (W, H), skin), mask=hd)
    if obj:
        ImageDraw.Draw(n).rectangle(obj, fill=(40, 140, 220))
    wd = Image.new("L", (W, H), 0)
    ImageDraw.Draw(wd).rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 16), fill=255)
    hz = np.asarray(hd) > 0
    wz = np.asarray(wd) > 0
    fa = np.zeros((H, W, 3), np.uint8)
    fa[..., 1] = hz * 255          # head green
    fa[..., 0] = wz * 255          # words red, additive (yellow where both)
    f = Image.fromarray(fa)
    ha = np.zeros((H, W, 3), np.uint8)
    ha[..., 1] = hz * 255
    h = Image.fromarray(ha)
    oa = np.zeros((H, W, 3), np.uint8)
    if obj:
        oa[obj[1]:obj[3], obj[0]:obj[2]] = 255
    for im, kind in ((n, "n"), (f, "f"), (h, "h"), (Image.fromarray(oa), "o")):
        im.save(d / f"{kind}{frame}.jpg", quality=95)


def th(words="GONE", expr="despair", things=1, **kw):
    return {"words": words, "red": [], "pos": "tr",
            "beat": {"set": "spot", "chars": [{"look": "nova", "expr": expr}, {"look": "voice"}],
                     "things": [{"name": "jar"}] * things}, **kw}


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = mock.patch.multiple(T, FILMS=self.tmp, REPORTS=self.tmp / "thumbs", COVERS=self.tmp / "covers")
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def run_one(self, **kw):
        make(self.tmp, "x", 0, **{k: v for k, v in kw.items() if k in ("face", "text", "bg", "over", "pattern", "obj", "bgc", "skin")})
        t = kw.get("th", th())
        c = T.analyze(self.tmp / "n0.jpg", self.tmp / "f0.jpg", self.tmp / "h0.jpg", t, self.tmp / "o0.jpg", kw.get("film"))
        return c

    def test_good_candidate_passes(self):
        c = self.run_one()
        self.assertEqual(c["fails"], [], c["metrics"])
        self.assertGreaterEqual(c["metrics"]["face"]["diam_px"], 220)

    def test_small_face_fails(self):
        self.assertIn("face_size", self.run_one(face=(300, 380, 50))["fails"])

    def test_centred_face_fails(self):
        self.assertIn("face_side", self.run_one(face=(640, 380, 120))["fails"])

    def test_cut_face_fails(self):
        self.assertIn("face_side", self.run_one(face=(110, 380, 120))["fails"])

    def test_small_words_fail(self):
        self.assertIn("text_size", self.run_one(text=(800, 60, 1200, 110))["fails"])

    def test_words_next_to_face_fail(self):
        c = self.run_one(face=(500, 380, 120), text=(560, 300, 1240, 420))
        self.assertIn("text_face", c["fails"])

    def test_four_words_fail(self):
        self.assertIn("words", self.run_one(th=th("A B C D"))["fails"])

    def test_sleepy_hero_fails_emotion(self):
        self.assertIn("emotion", self.run_one(th=th(expr="sleep"))["fails"])

    def test_no_object_and_three_objects_fail(self):
        self.assertIn("object", self.run_one(th=th(things=0))["fails"])
        self.assertIn("object", self.run_one(th=th(things=3))["fails"])

    def test_small_expressions_fail_only_big_ones_pass(self):
        for e in ("cry", "sad", "angry", "shock", "determined", "grin", "smile", "scared"):
            self.assertIn("emotion", self.run_one(th=th(expr=e))["fails"], e)
        for e in ("wow", "despair", "gasp"):
            self.assertNotIn("emotion", self.run_one(th=th(expr=e))["fails"], e)

    def test_hero_melting_into_the_ground_fails(self):
        c = self.run_one(bgc=(222, 186, 148))                       # skin on a skin-coloured ground
        self.assertIn("fig_ground", c["fails"])
        self.assertIn("hue_clash", self.run_one(bgc=(200, 120, 60), skin=(190, 110, 70))["fails"])   # brown hero on an orange sky
        self.assertNotIn("hue_clash", self.run_one(bgc=(30, 90, 130))["fails"])                      # teal ground

    def test_washed_skin_fails_skin_tone(self):
        film = {"cast": {"hero": {"skin": "#8c5a3a"}}}
        self.assertIn("skin_tone", self.run_one(film=film, skin=(240, 200, 160))["fails"])         # washed to cream
        self.assertNotIn("skin_tone", self.run_one(film=film, skin=(150, 98, 64), bgc=(30, 90, 130))["fails"])

    def test_small_or_cut_object_fails(self):
        self.assertIn("obj_size", self.run_one(obj=(780, 300, 840, 350))["fails"])
        self.assertIn("obj_size", self.run_one(obj=None)["fails"])
        self.assertIn("obj_edge", self.run_one(obj=(1100, 300, 1280, 540))["fails"])
        self.assertNotIn("obj_size", self.run_one()["fails"])

    def test_object_same_colour_as_ground_fails(self):
        self.assertIn("obj_contrast", self.run_one(bgc=(40, 140, 220))["fails"])

    def test_spoiler_props_and_words_fail(self):
        film = {"spoilers": {"things": [{"name": "jar", "v_min": 0.5}], "words": ["full"]}}
        t = th()
        t["beat"]["things"] = [{"name": "jar", "v": 1}]
        self.assertIn("spoiler", self.run_one(th=t, film=film)["fails"])
        t["beat"]["things"] = [{"name": "jar", "v": 0.1}]
        self.assertNotIn("spoiler", self.run_one(th=t, film=film)["fails"])
        self.assertIn("spoiler", self.run_one(th=th("IT IS FULL"), film=film)["fails"])

    def test_highlight_colour_and_count(self):
        self.assertIn("hl_count", self.run_one(th=th("ONE COIN", red=["ONE", "COIN"]))["fails"])
        warm = dict(bgc=(200, 120, 60))
        self.assertIn("hl_clash", self.run_one(th=th("ONE COIN", red=["COIN"], hl="#ff3a2a"), **warm)["fails"])   # red on an orange sky
        self.assertNotIn("hl_clash", self.run_one(th=th("ONE COIN", red=["COIN"], hl="#ffe21f"), bgc=(30, 60, 140))["fails"])

    def test_dark_picture_fails(self):
        self.assertIn("bright", self._dark())

    def _dark(self):
        make(self.tmp, "x", 0)
        im = Image.open(self.tmp / "n0.jpg").point(lambda v: v * 0.2)
        im.save(self.tmp / "n0.jpg")
        return T.analyze(self.tmp / "n0.jpg", self.tmp / "f0.jpg", self.tmp / "h0.jpg", th(), self.tmp / "o0.jpg")["fails"]

    def test_near_duplicate_of_another_film_and_of_a_short_cover(self):
        c = self.run_one()
        Image.open(self.tmp / "n0.jpg").save(self.tmp / "202-other-thumb.jpg")
        T.check_dups([c], "101-mine")
        self.assertIn("dup_film", c["fails"])
        c2 = self.run_one()
        (self.tmp / "202-other-thumb.jpg").unlink()
        (self.tmp / "covers").mkdir()
        Image.open(self.tmp / "n0.jpg").resize((1080, 1920)).save(self.tmp / "covers" / "9-short.jpg")   # a Short cover with the same picture in its centre band
        T.check_dups([c2], "101-mine")
        self.assertNotIn("dup_film", c2["fails"])

    def test_own_other_variants_are_not_duplicates_of_itself(self):
        c = self.run_one()
        Image.open(self.tmp / "n0.jpg").save(self.tmp / "101-mine-thumb-b.jpg")
        T.check_dups([c], "101-mine")
        self.assertNotIn("dup_film", c["fails"])

    def test_same_words_as_another_film_fail(self):
        (self.tmp / "thumbs").mkdir()
        (self.tmp / "thumbs" / "202-other.json").write_text(json.dumps({"picked_words": "GONE"}))
        c = self.run_one()
        T.check_dups([c], "101-mine", covers=[])
        self.assertIn("dup_film", c["fails"])

    def test_pick_writes_best_and_blocks_all_bad(self):
        film = {"thumbs": [th("GONE"), th("ONE COIN"), th("A B C D")]}
        fp = self.tmp / "101-mine.json"
        fp.write_text(json.dumps(film))
        make(self.tmp, "x", 0, pattern=0)
        make(self.tmp, "x", 30, pattern=3, face=(330, 400, 150))
        make(self.tmp, "x", 60, pattern=5)
        rep = T.pick(fp, str(self.tmp / "n"), str(self.tmp / "f"), str(self.tmp / "h"), str(self.tmp / "o"))
        self.assertTrue(rep["passed"])
        self.assertTrue((self.tmp / "101-mine-thumb.jpg").exists())
        self.assertTrue((self.tmp / "101-mine-thumb-b.jpg").exists() and (self.tmp / "101-mine-thumb-c.jpg").exists())
        self.assertEqual(rep["candidates"][-1]["words"], "A B C D")       # the 4-word one is the failing one
        ok, why = T.verify(fp)
        self.assertTrue(ok, why)
        (self.tmp / "101-mine-thumb.jpg").write_bytes(b"changed")           # changed after the check
        self.assertFalse(T.verify(fp)[0])

    def test_pick_with_nothing_passing_writes_no_thumbnail(self):
        film = {"thumbs": [th("A B C D")] * 3}
        fp = self.tmp / "101-mine.json"
        fp.write_text(json.dumps(film))
        for f in (0, 30, 60):
            make(self.tmp, "x", f)
        rep = T.pick(fp, str(self.tmp / "n"), str(self.tmp / "f"), str(self.tmp / "h"), str(self.tmp / "o"))
        self.assertFalse(rep["passed"])
        self.assertFalse((self.tmp / "101-mine-thumb.jpg").exists())
        self.assertFalse(T.verify(fp)[0])

    def test_verify_skips_internal_and_test_films(self):
        self.assertEqual(T.main(["verify", "content/films2d/test/tiny.json"]), 0)
        self.assertEqual(T.main(["verify", "content/films2d/900-x.json"]), 0)


if __name__ == "__main__":
    unittest.main()
