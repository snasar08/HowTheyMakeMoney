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


def test_act_rotation_steps_clear_of_the_named_thing():
    """Dec 17 pf6 round 3 (barbie 11: the reference tower stood between his turned work spot and every lens, 83% behind a BoxGeometry; billy 5: the turned spot lay inside the truck's cab, 72%):
    the named thing stays while he turns, so the 3rd / 4th act angle is the first of the candidates whose spots stand outside the thing's footprint and whose front window it does not block."""
    assert "const actRot = ACT_ROT.slice();" in SRC
    assert "const CAND = [1.75, -1.75, ...[1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8].flatMap((r) => [r, -r])];" in SRC
    assert "return k < 0 ? 0 : actRot[k % actRot.length]; };" in SRC
    # the stock angle is kept whenever it is clear (the soft path-width term is off for that test): only a blocked / inside default searches
    assert "if (base3 > 0) { actRot[2] = pick(2, [0]); if (acts.length > 3) actRot[3] = pick(3, [0, actRot[2]]); }" in SRC
    assert "score(2, ACT_ROT[2], false)" in SRC and "if (blockedBy(X, Z, 1, 0, 0, 1.2)) sc += 10;" in SRC


def test_candidate_angles_keep_the_acts_apart():
    # every candidate is > 1.2 rad from the 1st / 2nd act's 0 (pick's ok(): the gate wants >= 25 deg + the front window's width) and a 4th-act partner > 1.2 rad from the 3rd always exists
    cand = [1.75, -1.75] + [s * r / 10 for r in range(13, 29) for s in (1, -1)]
    wrap = lambda a: math.atan2(math.sin(a), math.cos(a))
    ok = [r for r in cand if abs(r) > 1.2]
    assert len(ok) == len(cand)
    for r3 in cand:
        assert any(abs(wrap(r4 - r3)) > 1.2 for r4 in cand)


def _seg_hits_box(x, z, dx, dz, ln, box, pad):
    """the python twin of worldpic.ts blockedBy (slab test in the XZ plane)"""
    t0, t1 = 0.0, ln
    for o, d, lo, hi in ((x, dx, box[0] - pad, box[2] + pad), (z, dz, box[1] - pad, box[3] + pad)):
        if abs(d) < 1e-9:
            if o < lo or o > hi:
                return False
        else:
            a, c = (lo - o) / d, (hi - o) / d
            t0, t1 = max(t0, min(a, c)), min(t1, max(a, c))
            if t0 > t1:
                return False
    return True


def test_footprint_and_window_tests_on_the_two_pf6_cases():
    truck = (-11.8, -2.8, 9.6, 2.8)      # billy 5: the truck, his turned spot (8.9, 0.6) at the cab's end
    assert _seg_hits_box(8.9, 0.6, 1, 0, 0, truck, 1.2)      # inside the footprint
    assert not _seg_hits_box(-2.2, 8.65, 1, 0, 0, truck, 1.2)      # his stock spot is in front of it
    tower = (4.0, -12.0, 10.0, -6.0)      # barbie 11: the reference tower at (7, -9); his spot (2.4, -4.7) faces -z (3.17 rad)
    f = 3.17
    assert any(_seg_hits_box(2.4, -4.7, math.sin(f + d), math.cos(f + d), 14.5, tower, 0.3) for d in (-0.5, -0.25, 0, 0.25, 0.5))
    assert not any(_seg_hits_box(-3.9, 3.56, math.sin(-1.44 + d), math.cos(-1.44 + d), 14.5, tower, 0.3) for d in (-0.5, 0, 0.5))
