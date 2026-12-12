"""Dec 11 WORLD w25: the work happens WHERE HIS HANDS ARE. Source checks (the geometry itself was measured with a node harness: place / pickup / carry hand gaps <= 0.23 hero units for donut / can / brick / console / candy at four azimuths)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
CHAR = (ROOT / "toon/src/videos/afterhour/char.ts").read_text(encoding="utf-8")


def test_crate_and_tower_stand_where_the_hands_land():
    assert "const SPOT_PLACE = 2.1, SPOT_PICK = 1.8;" in SRC and "const workSpots = " in SRC
    assert SRC.count("workSpots(A, B, phi)") >= 2      # workStackAt + the stack piece
    assert "const workStackAt = " in SRC and "workStackAt(g, th, phi, A, B)" in SRC      # the pile (load_truck) works a crate + tower too, its wall is in the pad's frame


def test_place_pose_reaches_the_top_of_the_tower():
    assert "reach?: number" in SRC and "withReach(last," in SRC and "s.hero.root.userData.reachY = h.reach" in SRC
    assert 'root.userData.reachY' in CHAR and "PLACE_B0" in CHAR      # the rig bends the knees / leans down to a low tower; undefined = the old shoulder-high push
    assert 'hq.pose === "place" && (hq.reach ?? 9) < 1.0' in SRC      # a bent place keeps the lens at head height like a pickup
