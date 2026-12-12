"""Dec 11 (LIVE IT L17, cloud 48810300977): nothing covers her face (map pins, mention pops, the guitar neck, the lifted trophy) and slap_card never goes idle."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def _t(rel: str) -> str:
    return (SRC / rel).read_text(encoding="utf-8")


def test_point_map_pins_stay_clear_of_the_head():
    s = _t("acts/build.ts")
    m = re.search(r"const rx = 0\.9 \* ax - ([0-9.]+);", s)
    assert m and float(m.group(1)) >= 0.7      # head radius 0.48 + pin 0.115 + margin, at the nearest hand position (0.1 * ax + off)
    pts = re.search(r"const PTS: V3\[\] = \[(.*?)\];", s).group(1)
    assert all(float(y) <= 1.6 for y in re.findall(r"\[[0-9.]+, ([0-9.]+), -0\.28\]", pts))      # on the map, below the head


def test_mention_pops_dodge_the_face_as_one_group():
    s = _t("Ah.tsx")
    assert "for (const pp of b.pops)" in s and "faceNdc(hero, cam as THREE.PerspectiveCamera)" in s
    assert "worldToLocal" in s      # a pop group is scaled / turned: its shift is made in world space


def test_slap_card_travels_from_the_slap_on():
    s = _t("acts/live.ts")
    assert "const T1 = 0.9, T2 = 1.7, T3 = T2 + 0.4, PERC = 0.9;" in s and "const EXTRA = 8" in s      # L21: no fist pump, no idle: after the slap he slaps one more card every 0.9 s, the body keeping abreast of the slot


def test_trophy_rises_beside_the_head_and_guitar_neck_stays_low():
    assert "up = new Vec(hx + 0.95, 1.7, 0.4)" in _t("acts/live.ts")      # L28: it rises beside the head (0.95 m to the side), never through the face / above the frame
    c = _t("acts/creator.ts")
    assert "mount.rotation.z = 0.16;" in c and "mount.rotation.z = 0.16 + 0.03 * st;" in c


def test_guitar_insert_is_a_side_view():
    c = _t("acts/creator.ts")
    m = re.search(r"GYAW = ([0-9.]+)", c)
    assert m and float(m.group(1)) >= 1.1
