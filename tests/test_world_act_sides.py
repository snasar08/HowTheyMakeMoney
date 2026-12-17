"""Dec 17 WORLD act sides (pf6): from the 3rd act of a line on he works from another side of the thing (spam 12-14, barbie 13-15, bigmac 14-17, billy 14: similar_shot on the 3rd / 4th act of a 3-4 act line,
the camera stays on the front half of his facing and that facing barely changes inside a line, so three acts >= 25 deg apart did not fit in ~50 deg). Source checks + the rotation math.
Measured locally on stills: spam acts 12 / 13 / 14 camera yaw -6 / -38 / +26 deg (was 3 deg apart for 12 / 14)."""
import math
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
YAW_APART = 0.436      # quality_gates.YAW_APART (25 deg)


def test_act_rotation_table_gives_each_act_a_new_window():
    assert "const ACT_ROT = [0, 0, 1.75, -1.75]" in SRC
    rot = [0, 0, 1.75, -1.75]
    # the gate compares act n with acts n-1 and n-2: the 3rd / 4th act never share a side with either
    for n in range(2, 4):
        for j in (n - 1, n - 2):
            d = abs((rot[n] - rot[j] + math.pi) % (2 * math.pi) - math.pi) if rot[n] != rot[j] else 0
            assert rot[n] == rot[j] or d > 2 * 0.6 + YAW_APART


def test_rotation_turns_position_and_facing_together():
    for R in (1.75, -1.75):
        for f in (0.3, 2.0, -1.2):
            x, z = math.sin(f), math.cos(f)      # a hero's facing direction at the work spot
            xr, zr = x * math.cos(R) + z * math.sin(R), -x * math.sin(R) + z * math.cos(R)      # the THREE rotation about +y, as heroAt applies to pos
            assert abs(xr - math.sin(f + R)) < 1e-9 and abs(zr - math.cos(f + R)) < 1e-9      # == face + R


def test_only_work_scenes_with_three_acts_rotate_and_the_named_thing_stays():
    assert "acts.length < 3 || !objs.length) continue;" in SRC
    assert "pc.g.children.filter((o) => !pc.main.includes(o))" in SRC and "(pc.tools ?? [])" in SRC
    assert "pc.heroAt = (t, tl, phi, ho, tr) =>" in SRC and "face: h.face + R" in SRC


def test_camera_planning_sees_the_side_of_the_part_it_shoots():
    assert "const shotAt0 = " in SRC and "const shotAt = (f: number, best: number, noRef = false)" in SRC
    assert "setRig(best, R); try { return shotAt0(f, best, noRef); } finally { setRig(best, R0); }" in SRC
    # the lateral lean smoothing across +-0.45 s keeps the shot's own side
    assert "ln.ho ?? 6, tl); lat +=" in SRC
    # the render loop turns the tools before it poses the hero
    assert "(setRig(i, rotAt[i](tl)), s.piece.heroAt)(" in SRC


def test_scenery_turns_with_him_and_the_fit_samples_keep_one_side():
    """Dec 17 pf6 round 2: spam 14 (the parked truck stayed while he and the lens turned: 100% covered by a BoxGeometry) and billy 13 (the fit's last sample sat on the NEXT act's frame, whose side is 200 deg away:
    the union of his path was twice as wide, hero_off_frame / face_cut / head_edge)."""
    # scenery (not the named thing) is part of the rig
    assert "...pc.g.children.filter((o) => !pc.main.includes(o))" in SRC
    # the HQ building and the pad's decor turn too (spam 14: the lens, turned -100 deg, stood inside the HQ building left at its place)
    assert "deco: [hq]" in SRC and ".concat(stations[li].deco ?? [])" in SRC
    # every hero sample over a part's window (its end is the next part's first frame, another side) passes tm, the middle of the shot, as the side-selecting time
    lo, hi = SRC.index("const shotAt0 = "), SRC.index("const shotAt = (f: number")
    body = SRC[lo:hi]
    plain = "stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6)"
    assert body.count(plain) <= 3      # only the samples of OTHER parts (their own frames) and the lean smoothing (which passes tl) may stay plain
    assert body.count(plain[:-1] + ", tm)") >= 6
