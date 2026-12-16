"""Dec 12 WORLD w38 (w37 run 48968224806: similar_shot / head_edge / face_cut / the Moon line). Source checks of worldpic.ts + the python cuts."""
import json
from pathlib import Path

from pipeline import toon, world_format as wf

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_moon_line_has_at_most_one_act_so_no_two_moon_cameras_can_look_alike():
    s = json.loads(next((ROOT / "content/scripts").glob("235-world-*.json")).read_text(encoding="utf-8"))
    plan = toon.make_plan(s)
    lines = wf.world_lines(plan)
    parts = wf.world_parts(plan["scenes"], lines, plan["world_theme"].get("prop", "brick"))
    for i, ln in enumerate(lines):
        if ln.get("tilt") and ln["pic"] == "thing:moon":
            ks = [q["kind"] for q in parts if q["line"] == i]
            assert ks == ["wide", "act"], ks


def test_similar_shot_is_judged_like_the_gate_and_the_fit_may_back_off_further():
    assert "gateFrames(q, hasNext" in SRC and "allocateAngles(parts, AIM)" in SRC and "AIM = 28 * PI / 180" in SRC      # Dec 16: the gate's two frames, every same-class pair within 2 shots (angleAlloc.gatePairs), a 28 degree aim over the gate's 25 (replaces the greedy per-act sweep)
    assert "d0 * 1.4" in SRC and "d0 * 1.1" not in SRC


def test_moon_cameras_turn_the_sky_moon_to_the_lens_and_the_tower_beam_is_aimed_at_it():
    assert "dome.position.set(from[0], from[1], from[2]); dome.rotation.y = bm - MOON_BEARING" in SRC and "dome.rotation.y = 0;" in SRC and "moonLn" in SRC      # the dome travels with the camera: whichever way a Moon shot looks, the Moon stands in the frame
    assert "stn.piece.aimTo?.(bm)" in SRC and "setFromUnitVectors" in SRC.split("const aimTo = ")[1][:600]
    j = SRC.index("const moonPart")
    assert "main: [tw.g, ...(skyMoon" in SRC[j: j + 4000]      # the payoff of the Moon line is the beam + the Moon disc
