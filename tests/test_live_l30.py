"""Dec 12 (LIVE IT L30, L29 cloud 48961989574 = 14 fails): verify re-judges the verdict + tries other ACTS, the exact act-time scan reaches 9 s and sees the seated work, layup / dribble head pitch, the mic insert never rests."""
import copy
import json
from pathlib import Path

from pipeline import framing_rules as fr, quality_gates as qg, scan_fix as sf, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def _props(r):
    return json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))


def test_act_candidates_swap_the_act_or_move_the_act_time():
    d = _props("oprah")
    sh = d["ah"]["shots"]
    zones, plan = d["plan"].get("live_zones") or [], d["plan"]
    i = 13      # sign_at_desk, a desk act in a room zone
    c = toon.live_act_candidates(sh, i, zones, str(plan.get("live_field") or ""), plan.get("live_sport"), 3, ("sign_at_desk",))
    assert c and all((x["act"]["kind"] != "sign_at_desk") and x["t0"] == 0 and x["zi"] == sh[i]["zi"] for x in c)
    assert sh[i]["act"]["kind"] == "sign_at_desk"      # (the plan itself is untouched)
    m = _props("messi")
    ms = m["ah"]["shots"]
    t = toon.live_act_candidates(ms, 4, m["plan"].get("live_zones") or [], "locker", "soccer", 3, ("soccer_dribble",))      # a pitch cut whose only sport act is the one it plays: another act TIME
    assert t and all(x["act"]["kind"] in ("kick", "header") for x in t)      # (Dec 12 L35: a set shot may play any approved act of his sport)
    assert all(x["act"]["kind"] in ("kick", "header") for x in toon.live_act_candidates(ms, 4, [], "locker", "soccer", 3, ()))      # (Dec 12 L35: other approved sport acts are offered for a SET shot)
    ins = copy.deepcopy(ms[4])
    ins["act"] = dict(ins["act"], pins=2)
    assert toon.live_act_candidates([ins], 0, [], "locker", "soccer", 3, ("soccer_dribble",)) == []      # a hand insert has its own repair


def test_rejudge_takes_the_verified_shots_out_of_the_verdict(tmp_path):
    prefix = str(tmp_path / "g_")
    (tmp_path / "g_probe.json").write_text(json.dumps([{"shot": 1, "f": 10, "old": 1}, {"shot": 2, "f": 30}]), encoding="utf-8")
    verdict = {"ok": False, "fails": [{"rule": "repeated_shot", "shot": 1}, {"rule": "idle", "shot": 1}, {"rule": "repeated_shot", "shot": 2}], "verified_fixed": [1]}
    qg._GOOD.clear()
    qg._GOOD[1] = [{"shot": 1, "f": 10, "new": 1}]
    qg._rejudge_verified(verdict, [], prefix)
    assert [(x["rule"], x["shot"]) for x in verdict["fails"]] == [("idle", 1), ("repeated_shot", 2)]      # (only its repeat is cured, other rules stay)
    assert len(verdict["fails_before_verify"]) == 3 and verdict["verified_fixed"] == [1]
    pr = json.loads((tmp_path / "g_probe.json").read_text(encoding="utf-8"))
    assert {"shot": 1, "f": 10, "new": 1} in pr and not any(p.get("old") for p in pr)
    assert json.loads((tmp_path / "g_gates.json").read_text(encoding="utf-8"))["verified_fixed"] == [1]
    qg._GOOD.clear()
    v2 = {"ok": False, "fails": [{"rule": "repeated_shot", "shot": 3}], "verified_fixed": [3]}
    qg._rejudge_verified(v2, [], prefix)      # (no clean probes kept for it: nothing is dropped)
    assert len(v2["fails"]) == 1


def test_scan_reaches_nine_seconds_and_sees_the_seated_work():
    assert sf.SCAN_TO >= 9.0 and sf.SCAN_N / 30 > sf.SCAN_TO
    pr = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "p.scanTo ?? 6.5" in pr and "w: ((): number" in pr
    assert "scanTo: (s as { scan_to?: number }).scan_to" in (SRC / "Ah.tsx").read_text(encoding="utf-8")
    rows = sf.rows_of([{"t": 3.0, "ip": 0, "w": 1}, {"t": 3.1, "ip": 0, "w": 0}])
    assert rows["3.0"]["w"] == 1 and rows["3.1"]["w"] == 0
    shot = {"n": 44, "t0": 0, "act": {"kind": "sign_at_desk"}}
    row = {f"{x / 10:.1f}": {"i": 0, "p": 0, "w": 1 if 29 <= x <= 33 else 0} for x in range(7, 91)}
    assert sf.clean(shot, row, 1.0) and not sf.clean(shot, row, 2.7)      # (a gate frame at 3.07 s: the paper is not seen)
    assert sf.clean(shot, {k: {"i": v["i"], "p": v["p"]} for k, v in row.items()}, 2.7)      # (rows measured before L30 carry no "w": nothing is judged)
    assert json.loads(sf.sig({"act": {"kind": "shoot"}}))[0] == sf.SIG_V      # (old rows, to 6.5 s, are signed differently: scanned again)


def test_a_late_take_is_judged_past_the_old_6_5_s_row():
    shot = {"n": 45, "t0": 168, "act": {"kind": "shoot"}}      # jokic 9: start 5.6 s, its last window ends at 7.07 s
    row = {f"{x / 10:.1f}": {"i": 1 if x >= 70 else 0, "p": 0} for x in range(7, 91)}
    assert not sf.clean(shot, row, 5.6)
    short = {k: v for k, v in row.items() if float(k) <= 6.5}
    assert sf.clean(shot, short, 5.6)      # (what the old 6.5 s row said: the tail value of the row)


def test_layup_and_dribble_bend_his_head():
    assert fr.SQ_ACT_PITCH["layup"] >= 21 and fr.SQ_ACT_PITCH["dribble"] >= 21
    s = {"pic": "mid", "wr": {"a": 0.5, "k": 0.58, "h": 0.7, "sx": -1.0}, "act": {"kind": "layup"}}
    assert fr.pic_pitch_el(s) > fr.TOP_DOWN_EFF      # (jokic 7: lens 23 deg above him + head 21 deg down = back_view)


def test_the_mic_insert_never_rests():
    src = (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")
    body = src[src.index("const S = 1.7 * Math.min(1, Hh / 0.9)"):src.index("export function cashInsert")]
    assert "Math.cos(t * 3.2)" in body and "mic.rotation.z = 0.15 * sw" in body
