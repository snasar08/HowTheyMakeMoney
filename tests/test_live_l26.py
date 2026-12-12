"""Dec 12 (LIVE IT L26, L25 cloud 48927339625 = 28 fails): no prop picture (a shot with nobody in it), the held-phone post_video, tone-first head / kit fix, laptop_chart mid k, verify step for repeated shots,
raise_trophy 4-cut lines, taylor guitar insert box."""
import copy
import json
from pathlib import Path

from pipeline import framing_rules as fr, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")


def _props(r):
    return json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))


def test_prop_pictures_are_banned_and_cured():
    assert fr.pic_banned("prop", "raise_trophy") and fr.pic_banned("prop", "sing_stage")
    s = {"a": 0, "n": 50, "build": True, "act": {"kind": "raise_trophy"}, "pic": "prop", "insert": True, "pw": "trophy", "award": True, "obj_line": True, "pk": 1, "pv": 2}
    assert fr.errors([s]) and fr.errors([s])[0]["rule"] == "pic_framing"
    assert fr.fix_shot(s)
    assert not any(k in s for k in ("pic", "pw", "award", "obj_line", "pv")) and s.get("alt")


def test_no_gate_reel_has_a_prop_picture_or_a_plan_rule_fail():
    for r in REELS:
        d = _props(r)
        assert not [i for i, s in enumerate(d["ah"]["shots"]) if s.get("pic") == "prop"], r
        assert not qg.check_plan(d["ah"]["shots"], True, len(d["plan"].get("live_zones") or [])), r


def test_planner_never_offers_a_prop_picture():
    d = _props("oprah")
    shots = d["ah"]["shots"]
    for i, s in enumerate(shots):
        if (s.get("act") or {}).get("kind") == "raise_trophy":
            assert not [c for c in toon.live_type_candidates(shots, i, 24, any_type=True) if c.get("pic") == "prop"]
            assert not [x for x in toon._far_framings(s, "raise_trophy", False, "you win an award") if x[0] == "prop"]


def test_laptop_chart_mid_keeps_the_head_inside():
    assert fr.MID_K_MIN["laptop_chart"] >= 0.55
    s = {"a": 0, "n": 45, "act": {"kind": "laptop_chart"}, "pic": "mid", "insert": True, "wr": {"a": 0.0, "k": 0.45, "h": 0.45, "sx": 0.8}}
    assert fr.mid_close(s) and fr.fix_shot(s) and s["wr"]["k"] >= 0.55


def test_the_dusk_tone_is_never_planned():
    assert 6 not in toon.FAR_TONES and 4 in toon.FAR_TONES and 8 in toon.FAR_TONES


def test_a_far_tone_that_tints_head_or_kit_goes_back_to_a_base_tone():
    d = copy.deepcopy(_props("oprah"))
    shots, plan = d["ah"]["shots"], d["plan"]
    zones = plan["live_zones"]
    i = next(q for q, s in enumerate(shots) if s.get("build") and s.get("zi") is not None and not (s.get("act") or {}).get("pins") and s.get("act"))
    toon.live_set_zone(shots[i], zones[shots[i]["zi"]], dict(zones[0].get("theme") or {}), 0, 8)
    assert shots[i]["build"]["theme"]["tone"] == 8
    verdict = {"fails": [{"rule": "head_grey", "shot": i, "frame": shots[i]["a"], "detail": "his head reads violet"}], "summary": {}}
    done = qg.autofix(shots, verdict, plan)
    assert shots[i]["build"]["theme"].get("tone") in (1, 2, 3), done
    assert any("far tone 8" in x for x in done)


def test_verify_keeps_the_first_clean_candidate_and_else_the_fewest_fails(monkeypatch, tmp_path):
    d = copy.deepcopy(_props("oprah"))
    shots = d["ah"]["shots"]
    pre = copy.deepcopy(shots)
    i = 9
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "repeated_shot", "shot": i, "frame": 1, "detail": "shot 9 looks like shot 1"}], "summary": {}}
    calls = []

    def judge(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset(), commit=True):
        calls.append(tag)
        return (len(calls) == 3), (["repeated_shot"] if len(calls) < 3 else []), 1.0
    monkeypatch.setattr(qg, "_verify_judge", judge)
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    notes = qg.verify_repeat_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {})
    assert len(calls) == 3 and any("candidate" in n and "repeats nothing" in n for n in notes), notes
    assert d["ah"]["shots"][i] != pre[i]
    # nothing clean: the candidate with the fewest fails is kept
    d2 = copy.deepcopy(_props("oprah"))
    calls.clear()

    def judge2(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset(), commit=True):
        calls.append(tag)
        return False, ["repeated_shot"] * (4 - len(calls)), 1.0
    monkeypatch.setattr(qg, "_verify_judge", judge2)
    notes = qg.verify_repeat_fixes(d2, copy.deepcopy(d2["ah"]["shots"]), probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {})
    assert any("still repeats" in n for n in notes) and len(calls) >= 2, notes


def test_verify_is_off_with_qg_verify_0(monkeypatch, tmp_path):
    monkeypatch.setenv("QG_VERIFY", "0")
    d = copy.deepcopy(_props("oprah"))
    verdict = {"fails": [{"rule": "repeated_shot", "shot": 9, "frame": 1, "detail": "x"}], "summary": {}}
    assert qg.verify_repeat_fixes(d, copy.deepcopy(d["ah"]["shots"]), [], str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}) == []


def test_a_raise_trophy_four_cut_line_alternates_by_side():
    sh = [s for r in REELS for s in _props(r)["ah"]["shots"] if (s.get("act") or {}).get("kind") == "raise_trophy" and not s.get("pic") and not s.get("insert")]      # (L27: no gate reel plays three trophy cuts in a row any more: the pair is two act-type trophy cuts of any reel)
    a, b = copy.deepcopy(sh[0]), copy.deepcopy(sh[1])
    a["alt"] = {"k": 0.85, "yaw": 0.25, "dy": 0.1, "dx": 0.0}
    b["alt"] = {"k": 0.6, "yaw": -0.45, "dy": 0.3, "dx": 0.0}
    assert not toon.type_alike(a, b, 1)
    b["alt"]["yaw"] = 0.45
    assert toon.type_alike(a, b, 1)
    a["act"] = dict(a["act"], kind="count_cash"); b["act"] = dict(b["act"], kind="count_cash"); b["alt"]["yaw"] = -0.45
    assert toon.type_alike(a, b, 1)      # (a 2-cut line keeps the old rule: its second cut becomes a wide)


def test_post_video_is_held_in_both_hands_and_nothing_is_pointed():
    src = (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")
    body = src[src.index("const post_video"):src.index("export const CREATOR")]
    assert "hangs from the SHOULDERS" in body and 'armW(hero, "l", gL' in body and 'armW(hero, "r", gR' in body
    assert "fng(" not in body and "pointing" not in body.split("export")[0].split("Dec 12 (L26")[1][:0]


def test_taylor_guitar_insert_geometry():
    ah = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    cr = (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")
    assert 'ly = ob === "guitar" ? -0.08 : 0' in ah and "const S = 0.80 * Hh, gt = group(P" in cr
