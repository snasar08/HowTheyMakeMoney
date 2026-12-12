"""Dec 12 (LIVE IT L28, L27 cloud 48943935866 = 37 fails with the honest probe): the acts the gate calls idle do real, SEEN hand work; the partner solve keeps a move only when it adds no near pair; the cash insert is not one flat colour."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def test_raise_trophy_works_beside_the_head_inside_the_frame():
    t = (SRC / "acts" / "live.ts").read_text(encoding="utf-8")
    a = t[t.index("const raise_trophy: ActDef"):t.index("// ================================================================ Dec 4 procedural parts")]
    assert "up = new Vec(hx + 0.95, 1.7, 0.4)" in a and "1.55 + 0.25 * Math.sin((u - 0.8) * 10)" in a      # shaken beside his head, never above y 1.8 (the frame top)
    assert "fistAt" in a and "pol = new Vec(hx + 0.2, 1.05, 0.55)" in a      # the free fist pumps; the polish is in front of the chest where both hands reach
    assert "2.55" not in a.split("const A = 0.6")[1]      # nothing goes above the frame any more


def test_cash_insert_peels_one_note_at_a_time_on_a_non_green_backdrop():
    t = (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")
    a = t[t.index("export function cashInsert"):]
    assert "flyer" in a and "const PER = 0.5" in a and 'mat: "#26365a"' in a and "mat: grn" not in a


def test_partner_move_is_undone_when_it_adds_a_near_pair():
    s = (ROOT / "pipeline" / "shot_search.py").read_text(encoding="utf-8")
    assert 'len(rep.get("near") or []) > pre[1]' in s
