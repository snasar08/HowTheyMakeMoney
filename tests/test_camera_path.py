"""Dec 15 (post 49671457290, billy 281: guard_frames 'short shot 13 frames at 453-465', every gated still clean): the dense camera-path gate (pipeline/camera_path.py + toon/scripts/campath.ts)
and the renderer fix it pins (worldpic.ts: a lens against a rig box of ANY pad is covered; when no swing in the front half clears it, a second pass to 72 degrees may)."""
import json
import unittest
from pathlib import Path

from pipeline import camera_path as cp
from pipeline import guard_frames as G

ROOT = Path(__file__).resolve().parent.parent
WP = (ROOT / "toon" / "src" / "videos" / "afterhour" / "worldpic.ts").read_text(encoding="utf-8")


def path(n, jumps=(), gaps=None):
    """n frames of a camera standing still, a 40 m jump at every frame of `jumps`; gaps {frame: metres to the first mesh on the view}"""
    out, x = [], 0.0
    for f in range(n):
        if f in jumps:
            x += 40.0
        out.append({"f": f, "shot": 0, "from": [x, 5.0, 0.0], "look": [x + 5, 4.0, -20.0], "gap": (gaps or {}).get(f, 30.0)})
    return out


class CutsCloserThanMinShot(unittest.TestCase):
    def test_the_billy_case_two_cuts_13_frames_apart(self):
        f = cp.analyse(path(120, jumps=(40, 53)))
        self.assertEqual([x["rule"] for x in f], ["camera_short_shot"])
        self.assertEqual(f[0]["frame"], 40)

    def test_cuts_far_apart_are_clean(self):
        self.assertEqual(cp.analyse(path(200, jumps=(60, 120))), [])

    def test_exactly_min_shot_is_clean_one_less_is_not(self):
        self.assertEqual(cp.analyse(path(120, jumps=(40, 40 + G.MIN_SHOT))), [])
        self.assertEqual(len(cp.analyse(path(120, jumps=(40, 39 + G.MIN_SHOT)))), 1)

    def test_clip_edges_do_not_count(self):
        self.assertEqual(cp.analyse(path(60, jumps=(10,))), [])      # a 10-frame first picture and a 50-frame second one
        self.assertEqual(cp.analyse(path(60, jumps=(50,))), [])

    def test_threshold_is_the_guards(self):
        self.assertEqual(cp.MIN_SHOT, G.MIN_SHOT)
        self.assertEqual(G.MIN_SHOT, 20)

    def test_a_walking_camera_is_not_a_cut(self):
        p = path(100)
        for r in p:
            r["from"][0] = r["f"] * 0.4
        self.assertEqual(cp.analyse(p), [])


class LensAgainstAWall(unittest.TestCase):
    def test_ten_frames_against_a_box_fail(self):
        f = cp.analyse(path(100, gaps={k: 0.6 for k in range(30, 40)}))
        self.assertEqual([x["rule"] for x in f], ["lens_blocked"])
        self.assertEqual(f[0]["frame"], 30)

    def test_a_two_frame_brush_is_not_a_wall(self):
        self.assertEqual(cp.analyse(path(100, gaps={30: 0.4, 31: 0.4})), [])

    def test_a_run_at_the_end_counts(self):
        self.assertEqual(len(cp.analyse(path(100, gaps={k: 1.0 for k in range(95, 100)}))), 1)

    def test_clear_view_is_clean(self):
        self.assertEqual(cp.analyse(path(100, gaps={k: 2.0 for k in range(30, 60)})), [])


class Wiring(unittest.TestCase):
    def test_non_world_reels_are_skipped(self):
        self.assertFalse(cp.has_world({"ah": {"shots": [{"a": 0, "n": 10}]}}))
        self.assertTrue(cp.has_world({"ah": {"shots": [{"a": 0, "n": 10, "world": {"x": 1}}]}}))

    def test_merge_marks_the_verdict_and_gates_json(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            pre = f"{d}/g_"
            Path(f"{pre}gates.json").write_text(json.dumps({"ok": True, "fails": [], "summary": {}}))
            old = cp.run
            cp.run = lambda props, out, timeout=0: cp.analyse(path(120, jumps=(40, 53)))
            try:
                v = {"ok": True, "fails": [], "summary": {}}
                add = cp.merge(pre, "x.json", v)
            finally:
                cp.run = old
            self.assertEqual(len(add), 1)
            self.assertFalse(v["ok"])
            g = json.loads(Path(f"{pre}gates.json").read_text())
            self.assertFalse(g["ok"])
            self.assertEqual(g["fails"][0]["rule"], "camera_short_shot")

    def test_run_gate_calls_it_after_the_other_checks(self):
        s = (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")
        self.assertIn("camera_path as cp", s)
        self.assertLess(s.index("post_checks as pc"), s.index("camera_path as cp"))
        self.assertLess(s.index("camera_path as cp"), s.index("_t.cancel()"))

    def test_script_files_exist(self):
        for n in ("campath.mjs", "campath.ts", "campath_stub.ts"):
            self.assertTrue((ROOT / "toon" / "scripts" / n).is_file(), n)


class RendererFix(unittest.TestCase):
    def test_the_head_moments_are_untouched(self):
        self.assertIn("smp = [0.25, 0.6, 0.8].map(", WP)

    def test_lens_against_any_pad_rig_counts_as_covered(self):
        self.assertIn("const NEAR_LENS = 3.0", WP)
        self.assertIn("lensCovered", WP)
        self.assertIn("if (startCalc && lensCovered(fr)) return 1;", WP)
        self.assertIn("padGrps = stations.filter(", WP)      # the neighbour pads' rig, not only this pad's
        self.assertIn("START_SW", WP)      # judged at the part's first frame, the swing held for the whole part (no flicker)

    def test_second_swing_pass_only_when_the_lens_is_covered(self):
        self.assertIn("for (const faceLim of [0.85, 1.25])", WP)
        self.assertIn("if (faceLim > 0.85 && (!startCalc || best2 || !lensCovered(from))) break;", WP)
        self.assertIn("> faceLim) continue;", WP)
        self.assertNotIn("> 0.85) continue;", WP)

    def test_marginal_swing_is_not_taken(self):
        """billy 281 gate 49704484132: a swing that lessens the blocked count 5 -> 4 flipped on at frame 34 and whipped the lens 17 m (camera_short_shot with the plan cut at 40)"""
        self.assertIn("if (best2 && !(bestH < 2 || hit0 - bestH >= 3)) { best2 = null; bestSw = null; }", WP)

    def test_part_lens_swing_is_held_for_the_whole_part(self):
        """a lens that reaches a rig box (or its inside) only mid-part gets ONE swing for every frame of the part (LENS_SW), judged at samples 4 frames apart"""
        for t in ("const LENS_NEAR = 3.0, LENS_STEP = 4", "const LENS_SW = new Map", "const lensSwOf = (", "bb.containsPoint(o)", "if (!startCalc) { const li = lensSwOf(", "const clearSw = () => { START_SW.clear(); LENS_SW.clear(); };"):
            self.assertIn(t, WP)
        self.assertNotIn("START_SW.clear(); if", WP)      # every composition change clears both memos through clearSw

    def test_hidden_pad_is_no_wall(self):
        """billy 281 shot 9 'lens_blocked' was the box of a pad the camera had left (tick() hides it, the Raycaster ignores `visible`): campath.ts skips meshes under a hidden group"""
        s = (ROOT / "toon" / "scripts" / "campath.ts").read_text(encoding="utf-8")
        self.assertIn("if (q.visible === false) return false", s)

    def test_gate_thresholds_untouched(self):
        self.assertEqual(G.MIN_SHOT, 20)
        self.assertEqual(G.CUT_DIFF, 0.12)


if __name__ == "__main__":
    unittest.main()


def test_campath_stub_has_window_listeners_for_real_node():
    """cloud 49683654037: real node has no globalThis.addEventListener (deno does); remotion calls window.addEventListener at import, so the stub must define it"""
    from pathlib import Path
    s = (Path(__file__).resolve().parents[1] / "toon" / "scripts" / "campath_stub.ts").read_text(encoding="utf8")
    assert '"addEventListener"' in s and '"dispatchEvent"' in s


class SimilarShotOnThePath(unittest.TestCase):
    """Dec 16: quality_gates' similar_shot rule on the camera path (before any render): same line, same size class, camera yaw < YAW_APART at the two gate frames, an insert exempt"""

    @staticmethod
    def build(specs):
        """specs [(line, kind, yaw_deg)] -> (shots, path): 50-frame shots, one camera path entry a frame carrying the shot's kind / line / yaw"""
        import math
        shots, p = [], []
        for i, (ln, kind, yd) in enumerate(specs):
            shots.append({"a": i * 50, "n": 50, "world": {"line": ln, "full": {"lines": [{"a": 0}, {"a": 10 ** 6}]}}})
            for f in range(i * 50, i * 50 + 50):
                p.append({"f": f, "shot": i, "line": ln, "kind": kind, "yaw": math.radians(yd), "from": [0.0, 5, 0], "look": [0.0, 4, -20], "gap": 30.0})
        return shots, p

    def test_same_class_24_degrees_apart_fails_25_passes(self):
        from pipeline.quality_gates import YAW_APART
        self.assertAlmostEqual(YAW_APART * 57.2958, 25, delta=0.1)
        shots, p = self.build([(0, "act", 0), (0, "act", 24)])
        f = cp.analyse(p, shots=shots)
        self.assertEqual([x["rule"] for x in f], ["similar_shot"])
        self.assertEqual(f[0]["shot"], 1)
        shots, p = self.build([(0, "act", 0), (0, "act", 26)])
        self.assertEqual(cp.analyse(p, shots=shots), [])

    def test_the_previous_two_count_the_third_back_does_not(self):
        shots, p = self.build([(0, "act", 0), (0, "wide", 100), (0, "wide", 200), (0, "act", 10)])
        self.assertEqual(cp.analyse(p, shots=shots), [])      # the act 3 shots back is out of the window
        shots, p = self.build([(0, "act", 0), (0, "insert", 100), (0, "act", 10)])
        self.assertEqual([x["shot"] for x in cp.analyse(p, shots=shots)], [2])      # an insert between does not hide it

    def test_other_class_other_line_and_inserts_are_exempt(self):
        shots, p = self.build([(0, "act", 0), (0, "wide", 3), (1, "wide", 5), (1, "insert", 6), (1, "act", 6)])
        self.assertEqual(cp.analyse(p, shots=shots), [])

    def test_yaw_wraps(self):
        shots, p = self.build([(0, "wide", 175), (0, "wide", -170)])
        self.assertEqual(len(cp.analyse(p, shots=shots)), 1)      # 15 degrees through 180

    def test_run_passes_the_shots_and_campath_exports_the_gate_numbers(self):
        src = (ROOT / "pipeline" / "camera_path.py").read_text(encoding="utf-8")
        self.assertIn("shots=(props.get(\"ah\") or {}).get(\"shots\")", src)
        self.assertIn("from .quality_gates import YAW_APART", src)
        ts = (ROOT / "toon" / "scripts" / "campath.ts").read_text(encoding="utf-8")
        self.assertIn("kind: pr.kind", ts)
        self.assertIn("yaw: +pr.yaw", ts)


class PreRenderScreen(unittest.TestCase):
    """Dec 16: camera_path.screen_frames / screen_fails judge ONE candidate on the frames it can change (campath.mjs `a-b,c-d`)"""

    def test_frames_are_the_owners_windows_and_the_gate_frames_of_their_lines(self):
        shots, _ = SimilarShotOnThePath.build([(0, "act", 0), (0, "act", 40), (1, "act", 0), (1, "act", 90)])
        wins, gates = cp.screen_frames(shots, [3])
        self.assertEqual(wins, [(150 - cp.MIN_SHOT, 200 + cp.MIN_SHOT)])
        self.assertEqual(len(gates), 4)      # the 2 gate frames of shots 2 and 3 (line 1) only
        self.assertTrue(all(100 <= a < 200 for a, _ in gates))
        spec = cp.screen_spec(wins, gates)
        self.assertRegex(spec, r"^(\d+-\d+,)*\d+-\d+$")

    def test_a_look_alike_of_the_owner_is_a_fail_and_other_pairs_are_not(self):
        shots, p = SimilarShotOnThePath.build([(0, "act", 0), (0, "act", 10), (0, "act", 90), (0, "act", 200)])
        wins, gates = cp.screen_frames(shots, [1])
        rows = [r for r in p if any(a <= r["f"] <= b for a, b in wins + gates)]
        f = cp.screen_fails(rows, shots, [1], wins)
        self.assertEqual([(x["rule"], x["shot"]) for x in f], [("similar_shot", 1)])      
        self.assertEqual(cp.screen_fails(rows, shots, [3], cp.screen_frames(shots, [3])[0]), [])      # shot 3 is no look-alike: the 0 / 1 pair is not its

    def test_a_cut_inside_the_owner_window_is_a_short_shot_and_the_edges_are_exempt(self):
        rows = path(120, jumps=(40, 53))
        f = cp.screen_fails(rows, [], [0], [(0, 119)])
        self.assertEqual([x["rule"] for x in f], ["camera_short_shot"])
        self.assertEqual(cp.screen_fails(rows[:50], [], [0], [(0, 49)]), [])      # the window ends 9 frames after the second cut's partner: the last picture is exempt, like the clip edge

    def test_the_search_screens_every_candidate_before_it_renders(self):
        src = (ROOT / "pipeline" / "shot_search.py").read_text(encoding="utf-8")
        self.assertLess(src.index("cam_screen(cand, cur"), src.index("return render_cached(cand, fr"))


class ScreenRegressionsDec16(unittest.TestCase):
    """postfix 49847807345: barbie crashed on a temporal-dead-zone (lastCam used by lensSwOf before its const); rubiks / bigmac / maersk: the pre-render screen dropped every candidate"""

    def test_lastcam_is_declared_before_anything_can_call_shotat(self):
        decl = WP.index("const lastCam = new THREE.Vector3()")
        self.assertEqual(WP.count("lastCam = new THREE.Vector3()"), 1)
        for t in ("const lensSwOf = (", "const camAtRaw = ("):
            if t in WP:
                self.assertLess(decl, WP.index(t), t)
        i = WP.index("L.forEach((ln, i) => {\n    const q = stations[i].piece.q")      # the scale_order trim runs shotAt at build time
        self.assertLess(decl, i)

    def test_yaws_must_exist_and_vary_for_the_screen_to_count(self):
        shots = [{"world": {"line": 0}}]
        rows = [{"f": f, "yaw": 0.5 + 0.1 * f} for f in range(6)]
        self.assertTrue(cp.yaws_usable(rows, shots))
        self.assertFalse(cp.yaws_usable([{"f": f} for f in range(6)], shots))      # no yaw at all
        self.assertFalse(cp.yaws_usable([{"f": f, "yaw": 0.0} for f in range(6)], shots))      # one constant
