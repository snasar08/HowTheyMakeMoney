"""HANDS preview gate: one still per shot, Gemini (free tier, key from the GEMINI_API_KEY env var only, never printed) says whether the picture shows what the step
sentence expects (the object clearly, filling a third of the frame, nothing in front of it). A mismatch swaps the camera (then the kit) and the shot is re-rendered.

    python -m pipeline.hands_gate <plan.json> <out_prefix> [--rounds 2]     -> writes <plan.json> (swaps applied) and <out_prefix>report.json, prints pass / fail per shot

There is no pipeline/expect.py in this tree, so expect_for() derives the expect sentence from the line's step / hands tags (the same words the writer gave).
Exit 0 = every shot passed, 1 = a shot still fails after the swaps, 2 = no key / no answer (NOT verified: the caller must say so).
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from . import hands, hands_look

API = "https://generativelanguage.googleapis.com/v1beta"
MODELS = [m for m in os.environ.get("EYES_MODELS", "gemini-3.1-flash-lite,gemini-3.5-flash-lite,gemini-2.5-flash-lite").split(",") if m]
TOON = Path(__file__).resolve().parent.parent / "toon"

EXPECT = {
    "tap": "a hand holding a bank card (or phone) against a payment terminal whose screen shows a green check mark",
    "stack": "hands stacking {obj} into a neat pile on the table",
    "pour": "a hand pouring {obj} from a container into a cup or bowl",
    "press": "a finger pressing the keys of a keypad / payment keypad, with a lit display",
    "hide": "a hand dropping {obj} into a pouch or box",
    "open": "hands opening a box or cash box with something inside",
    "fold": "hands folding a sheet of paper in half along a crease",
    "throw": "a paper plane in flight across a room, with a trail behind it, or landed far away beside a tape measure",
    "cook": "a sandwich frying in a skillet, golden, with melted cheese and a spatula",
    "write": "a hand with a pen writing on a receipt or paper",
    "decorate": "hands decorating a cupcake: a piping bag swirling pink frosting, sprinkles falling, or a cherry placed on top",
    "plant": "hands planting a seed in a terracotta pot: soil scooped in with a trowel, a seed dropped in, soil patted down, or a green sprout growing",
}


def expect_for(shot: dict) -> str:
    a = shot.get("act") or {}
    kind = str(a.get("kind") or "").replace(hands.ACT_PREFIX, "").replace("_mid", "")
    obj = str((a.get("arg") or {}).get("obj") or "the items")
    base = EXPECT.get(kind, "hands doing the step").format(obj=obj)
    if str(a.get("kind") or "").endswith("_mid"):
        return f"a wider shot of a person at a counter after the step is done: {base}; the whole head is visible"
    return f"{base}; the object fills at least a third of the frame and nothing is in front of the hands or the object"


def frames_of(plan: dict) -> list[int]:
    return [int(s["a"] + s["n"] * 0.55) for s in plan["ah"]["shots"]]


def render(plan_path: Path, prefix: str, frames: list[int]) -> None:
    env = dict(os.environ, GL=os.environ.get("GL", "angle"))
    subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, ",".join(str(f) for f in frames), "0.4", str(plan_path)], cwd=TOON, env=env, check=True)


def ask(img: Path, expect: str) -> dict | None:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    prompt = ("You check one frame of a vertical cartoon video. Expected: " + expect + ". Answer JSON only: "
              '{"match": true|false, "object_share": "under 15%"|"15-30%"|"30% or more", "blocked": true|false, "why": "one short sentence"}. '
              "match is true only if the expected object / action is clearly recognisable. blocked is true if something in the foreground covers the hands or the object.")
    body = {"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(img.read_bytes()).decode()}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}
    for m in MODELS:
        req = urllib.request.Request(f"{API}/models/{m}:generateContent", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.loads(r.read())
            t = "".join(p.get("text", "") for c in res.get("candidates", []) for p in c.get("content", {}).get("parts", []))
            return json.loads(t[t.find("{"):t.rfind("}") + 1])
        except (urllib.error.URLError, ValueError, KeyError):
            continue
    return None


def passed(r: dict | None, mid: bool) -> bool:
    if not r:
        return False
    if mid:
        return bool(r.get("match")) and not r.get("blocked")
    return bool(r.get("match")) and not r.get("blocked") and r.get("object_share") != "under 15%"


KIT_SWAP = {"checkout": "desk", "desk": "parcel", "parcel": "bar", "bar": "desk"}


def _relook(shots: list, i: int, tried: dict, only_if_over: bool = False) -> str | None:
    """Dec 10: re-pick an insert's (place, layout, surface, backdrop) with the CALIBRATED look (hands_look: the real renderer measured every place x surface x backdrop x side once): the candidate whose predicted histogram is farthest from every insert inside the repeat window,
    with the gate's own metric. only_if_over: only when the current look is predicted over the planner's target (after a camera swap, whose side / band changes the look). None = no calibration for this theme / nothing to do."""
    s = shots[i]
    a = s["act"]
    arg = a["arg"]
    lk_ = hands_look.Look(arg)
    if not lk_.ok or not arg.get("surf"):
        return None
    ins_j = [j for j, sh in enumerate(shots) if j != i and (sh.get("act") or {}).get("arg", {}).get("surf") and not str(sh["act"]["kind"]).endswith("_mid") and sh["view"] in hands.CLOSE_VIEWS + hands.CLOSE_LOW + hands.CLOSE_FALLBACK]
    others = [shots[j]["act"]["arg"] for j in ins_j]
    near_j = [j for j in ins_j if abs(j - i) < hands.INS_WINDOW]
    near_h = [lk_.look(shots[j]["view"], shots[j]["act"]["arg"].get("spot") or "table", shots[j]["act"]["arg"].get("surf") or "mat", shots[j]["act"]["arg"].get("bg")) for j in near_j]
    near_h = [h for h in near_h if h is not None]
    prev_same = any(abs(j - i) == 1 and str(shots[j]["act"]["kind"]) == str(a["kind"]) for j in ins_j)
    if only_if_over:
        cur = lk_.look(s["view"], arg.get("spot") or "table", arg.get("surf") or "mat", arg.get("bg"))
        if cur is None or max([hands_look.similarity(cur, q) for q in near_h] or [0.0]) <= (hands.PLAN_SETUP_ADJ if prev_same else hands.PLAN_SETUP_MAX):
            return None
    pal_ = []
    for o in others + [arg]:
        if o.get("bg") and o["bg"] not in pal_:
            pal_.append(o["bg"])
    su, bu = {}, {}
    for o in others:
        su[o.get("surf")] = su.get(o.get("surf"), 0) + 1
        bu[o.get("bg")] = bu.get(o.get("bg"), 0) + 1
    seen_k = [hands.ins_key(shots[j]["act"]["arg"], shots[j]["view"]) for j in ins_j]
    done_l = tried.setdefault(("look", i), set())
    pk = hands.pick_ins_look(lk_, s["view"], near_h, seen_k, [], [], su, bu, pal_, prev_same, exclude=tuple(done_l) + (() if only_if_over else ((arg.get("spot"), arg.get("surf"), arg.get("bg")),)))
    if not pk:
        return None
    sp, lay, sf, bg, ms = pk
    done_l.add((sp, sf, bg))
    arg["spot"], arg["lay"], arg["surf"] = sp, lay, sf
    a["at"] = list(hands.SPOT_AT[sp])
    if bg:
        arg["bg"] = bg
    else:
        arg.pop("bg", None)
    return f"calibrated look -> place {sp}, table {hands.LAY_CLASS[lay]}, surface {sf}, backdrop {bg} (predicted histogram intersection {ms:.2f} with the inserts inside the window)"


KIT_RULES = frozenset({"floating_prop", "obj_occluded"})      # the rules a place kit itself can cause


def swap(shots: list, i: int, tried: dict, rules: set | frozenset = frozenset()) -> str:
    """swap one failed shot (see _swap); an insert whose camera changed is then re-looked with the calibrated table (the look depends on the camera's band + side)"""
    v0 = shots[i]["view"]
    import copy
    snap = copy.deepcopy(shots[i])
    r = _swap(shots, i, tried, rules)
    if shots[i]["view"] != v0 and str(shots[i]["act"]["kind"]).endswith("_mid") and shots[i]["act"].get("arg", {}).get("hs") is not None:      # Dec 12 (H28, cupcake260 shot 12 -> actmidZ, fortune232 shot 13 -> actmidZr: no head slot reachable from the new camera, so the old dolly / pan were dropped and he stood in that camera's default frame = the same picture as an earlier mid): a swapped mid camera must reach a slot, the next camera tries when it cannot
        from . import framing_slots
        for _try in range(8):
            ch_ = framing_slots.reslot(shots, i, [shots[i]["view"]])
            if ch_:
                break
            keep = tried
            shots[i] = copy.deepcopy(snap)
            r = _swap(shots, i, keep, rules)
            if shots[i]["view"] == v0:
                break
        else:
            shots[i] = copy.deepcopy(snap)
            return "no camera reaches a head slot for this mid (kept: " + v0 + ")"
    if shots[i]["view"] != v0 and not str(shots[i]["act"]["kind"]).endswith("_mid"):
        r2 = _relook(shots, i, tried, only_if_over=True)
        if r2:
            r += " + " + r2
    return r


def _swap(shots: list, i: int, tried: dict, rules: set | frozenset = frozenset()) -> str:
    """Auto-swap for a failed shot: the next camera of its kind that the plan rules allow (not equal to its neighbours); the second failure swaps the kit as well."""
    s = shots[i]
    a = s["act"]
    mid = str(a["kind"]).endswith("_mid")
    pool = [v for v in hands._views_for(str(a["kind"]), mid, str((a.get("arg") or {}).get("sub") or "")) if hands.view_ok(v)]
    kind = str(a["kind"])[len(hands.ACT_PREFIX):]
    if mid and not str(a["kind"]).startswith("hand_throw") and a.get("arg", {}).get("hs") is not None:      # Dec 9: a mid's camera stays on the side of the table he stands on, facing his work, with a head box unlike the other mids'
        hs_ = int(a["arg"]["hs"])
        mids_ = [j for j, sh in enumerate(shots) if j != i and str(sh["act"]["kind"]).endswith("_mid") and sh["view"] in hands.MID_VIEWS]
        heads_ = [hands.head_box(shots[j]["view"], int((shots[j]["act"].get("arg") or {}).get("hs", -1))) for j in mids_]
        # Dec 10 (hands2b shot 5 / 10, same_framing): the gate compares a mid with the 3 mids BEFORE it; a swap must also keep the 3 mids AFTER it clear (the old [-3:] took the last three mids of the reel, not the neighbours)
        near_h = [hands.head_box(shots[j]["view"], int((shots[j]["act"].get("arg") or {}).get("hs", -1))) for j in [m for m in mids_ if m < i][-3:] + [m for m in mids_ if m > i][:3]]
        used_m = tuple(shots[j]["view"] for j in mids_)
        pool = [v for v in hands.mid_cands(hs_, heads_, used_m, kind, near_h) if hands.spot_ok(str(a['arg'].get('spot') or 'table'), v)] or hands.mid_cands(hs_, heads_, used_m, kind, near_h)
    near = {shots[j]["view"] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(shots)}
    arg = a["arg"]
    kind = str(a["kind"])[len(hands.ACT_PREFIX):]
    if mid and "repeated_other" in rules and "same_framing" not in rules and arg.get("slot") is not None and not kind.startswith("throw"):      # H32 (cupcake260 shot 13 vs 0 / 3, plant261 shot 1: SSIM mid repeats whose swaps only changed the table layout / place; every verify candidate was refused, none rendered): a mid that LOOKS like an earlier mid changes its camera + head slot first
        from . import framing_slots
        done_r = tried.setdefault(("slot", i), {(arg.get("view"), tuple(arg["slot"]))})
        ch = framing_slots.reslot(shots, i, [s["view"]] + [v for v in pool if v != s["view"]], avoid=done_r)
        if ch:
            done_r.add((ch["view"], tuple(ch["slot"])))
            return f"head slot -> {tuple(round(x, 2) for x in ch['slot'])} from {ch['view']} (a mid that looks like an earlier one: another camera + slot)"
    if mid and rules & {"same_framing", "back_view", "face_turned", "head_top"} and arg.get("slot") is not None and not kind.startswith("throw"):      # Dec 10: his head sits where it did in an earlier mid: another head SLOT (size tier x height x side), reached with dolly + pan from his own camera first; the camera swap below never cured it (every camera shows him at x 0.40, y 0.22, r 0.27)
        from . import framing_slots
        done_s = tried.setdefault(("slot", i), {(arg.get("view"), tuple(arg["slot"]))})
        ch = framing_slots.reslot(shots, i, [s["view"]] + [v for v in pool if v != s["view"]], avoid=done_s)
        if ch:
            done_s.add((ch["view"], tuple(ch["slot"])))
            return f"head slot -> {tuple(round(x, 2) for x in ch['slot'])} from {ch['view']} (dolly {ch['dolly']}, pan {[round(x, 2) for x in ch['pan']]})"
    if rules & {"person_cut_edge", "peek_head"} and not arg.get("noextra"):      # Dec 10 (hands3b shot 13: a bystander of the room cut by the frame edge in a mid): the hands format needs no bystanders; the room keeps its furniture, the people go from this shot
        arg["noextra"] = 1
        return "bystanders hidden (a person cut by the frame edge)"
    if "floating_prop" in rules and arg.get("spot") in hands.SPOT_AT:      # Dec 10 (hands2e shot 8: tins of the COUNTER spot hung in the air, three kit swaps never touched it): the dressing belongs to the place, so the place changes, not the kit
        done_p = tried.setdefault(("spot", i), {arg.get("spot")})
        for sp in hands.SPOT_AT:
            if sp not in done_p and hands.spot_ok(sp, s["view"]):
                done_p.add(sp)
                arg["spot"] = sp
                a["at"] = list(hands.SPOT_AT[sp])
                return f"place -> {sp} (a prop of the old place hung in the air)"
    if "repeated_picture" in rules and mid and arg.get("surf") and arg.get("hs") is not None:      # Dec 10 (tea13 shots 15 / 18): a repeated mid first changes what is around him (the table layout, then the place) before it changes camera
        hs_ = arg.get("hs")
        used = {(sh["act"]["arg"].get("spot"), hands.LAY_CLASS.get(sh["act"]["arg"].get("lay")), sh["act"]["arg"].get("hs")) for j, sh in enumerate(shots) if j != i and (sh.get("act") or {}).get("arg", {}).get("surf")}
        done0 = tried.setdefault(("lay", i), set())
        for lay in (1, 0, 2):
            if (arg.get("spot"), hands.LAY_CLASS[lay], hs_) not in used and (arg.get("spot"), lay) not in done0 and hands.LAY_CLASS[lay] != hands.LAY_CLASS.get(arg.get("lay")):
                done0.add((arg.get("spot"), lay))
                arg["lay"] = lay
                return f"table layout -> {hands.LAY_CLASS[lay]} (same place + table look + side as another mid)"
        for sp in hands.SPOT_AT:
            if sp != arg.get("spot") and hands.spot_ok(sp, s["view"]) and (sp, hands.LAY_CLASS.get(arg.get("lay")), hs_) not in used and (sp, "spot") not in done0:
                done0.add((sp, "spot"))
                arg["spot"] = sp
                a["at"] = list(hands.SPOT_AT[sp])
                return f"place -> {sp}"
    if "repeated_object" in rules and not mid and arg.get("sub") and str(a["kind"]).startswith("hand_") and not str(a["kind"]).startswith("hand_throw"):      # H33 (cold262 inserts 10 vs 6, 14 vs 8: "same object"; the surface / backdrop swaps never change the object): another hand step of this act whose object (hands_obj.sig, low-n margin) no other insert of the act shows
        from . import hands_obj
        bk = str(a["kind"])[len(hands.ACT_PREFIX):]
        done_o = tried.setdefault(("sub", i), {arg.get("sub")})
        others_ = [hands_obj.sig(bk, str(sh["act"]["arg"].get("sub") or ""), str(sh["act"]["arg"].get("pkg") or ""), hands.sig_target(bk, sh["act"]["arg"])) for j, sh in enumerate(shots) if j != i and str(sh["act"]["kind"]) == str(a["kind"]) and (sh["act"].get("arg") or {}).get("sub")]
        for sb in hands.SUBS.get(bk) or []:
            if sb in done_o:
                continue
            sg_ = hands_obj.sig(bk, sb, str(arg.get("pkg") or ""), hands.sig_target(bk, {**arg, "sub": sb}))
            if any(hands_obj.clash(sg_, q) for q in others_ if q):
                continue
            done_o.add(sb)
            arg["sub"] = sb
            return f"hand step -> {sb} (an insert that shows the same object as an earlier insert)"
    if "repeated_picture" in rules and "repeated_crop" not in rules and not mid and arg.get("surf") and s["view"] in hands.CLOSE_VIEWS + hands.CLOSE_LOW + hands.CLOSE_FALLBACK:      # Dec 10 (tea15 shots 13 / 14 vs 6): a repeated INSERT first changes what is around the object (the work surface, the backdrop colour, then the table layout and the place), then the camera
        ins_j = [j for j, sh in enumerate(shots) if j != i and (sh.get("act") or {}).get("arg", {}).get("surf") and not str(sh["act"]["kind"]).endswith("_mid") and sh["view"] in hands.CLOSE_VIEWS + hands.CLOSE_LOW + hands.CLOSE_FALLBACK]
        others = [shots[j]["act"]["arg"] for j in ins_j]
        near_j = [j for j in ins_j if abs(j - i) < hands.INS_WINDOW]                       # the inserts this one is compared with for its surround (SETUP_WINDOW)
        done0 = tried.setdefault(("ins", i), set())
        if "combo" not in done0 or hands_look.Look(arg).ok:
            # (the colour histogram of the whole frame, and the object crop, are dominated by the room + table + backdrop: change ALL of them in one repair, against the inserts within the window)
            done0.add("combo")
            did = []
            r_ = _relook(shots, i, tried)
            if r_:
                return r_
            used_s = {shots[j]["act"]["arg"].get("surf") for j in near_j} | {arg.get("surf")}
            free_s = [x for x in hands.SURFS if x not in used_s] or [x for x in hands.SURFS if x != arg.get("surf")]
            arg["surf"] = free_s[0]
            did.append(f"work surface -> {free_s[0]}")
            pal = []
            for o in others:
                if o.get("bg") and o["bg"] not in pal:
                    pal.append(o["bg"])
            nb = {shots[j]["act"]["arg"].get("bg") for j in near_j} | {arg.get("bg")} | {shots[j]["act"]["arg"].get("bg") for j in (i - 1, i + 1) if 0 <= j < len(shots) and shots[j]["act"].get("arg")}
            fb = [c for c in pal if c not in nb]
            if fb:
                arg["bg"] = fb[0]
                did.append(f"backdrop -> {fb[0]}")
            side = hands.cam_side(s["view"])
            used_k = {hands.ins_key(shots[j]["act"]["arg"], shots[j]["view"]) for j in ins_j}
            near_sp = {shots[j]["act"]["arg"].get("spot") for j in near_j}
            slots = [(sp, lay) for sp in hands.SPOT_AT for lay in (1, 2, 0, 3) if (sp, hands.LAY_CLASS[lay], side) not in used_k and (sp, lay) != (arg.get("spot"), arg.get("lay"))]
            slots.sort(key=lambda x: (x[0] in near_sp, x[0] == arg.get("spot"), hands.LAY_CLASS[x[1]] == hands.LAY_CLASS.get(arg.get("lay"))))
            if slots:
                arg["spot"], arg["lay"] = slots[0]
                a["at"] = list(hands.SPOT_AT[slots[0][0]])
                did.append(f"place -> {slots[0][0]}, table layout {hands.LAY_CLASS[slots[0][1]]}")
            return " + ".join(did) + " (a repeated insert: the surround changes, not only the camera)"
    if "repeated_crop" in rules and not mid and str(a["kind"]).startswith("hand_") and str(a["kind"])[len(hands.ACT_PREFIX):] in hands.INS_PHASE and arg.get("sub") != "glide":      # H40 (shake263 shot 12 vs 7, object-crop SSIM 0.50: a blend insert with no hand steps, 4 camera swaps all repeated the crop): the same act shown at ANOTHER PHASE is another pose / extent of the object, so another crop; tried before the camera
        bk_ = str(a["kind"])[len(hands.ACT_PREFIX):]
        ph_step, ph_n = hands.INS_PHASE[bk_]
        off0_ = float(hands.INS_OFF.get(bk_, 0.0))
        lim_ = max(off0_, 2.9 - float(s.get("n") or 30) / 30)
        done_p = tried.setdefault(("phase", i), {round(float(a.get("off") or 0), 3)})
        used_p = {round(float(sh["act"].get("off") or 0), 3) for j, sh in enumerate(shots) if j != i and str(sh["act"]["kind"]) == str(a["kind"])}
        for p_ in range(1, ph_n + 2):
            off_ = round(min(off0_ + ph_step * p_, lim_), 3)
            if off_ in done_p or off_ in used_p:
                continue
            done_p.add(off_)
            a["off"] = off_
            arg["t0"] = off_
            return f"insert phase -> {off_} s into the act (another pose of the object: another crop)"
    if "repeated_picture" in rules:
        # a picture that already appeared in the reel is never replaced by another earlier picture: take a (camera, mirror) pair NO other shot of the reel shows, views no shot uses first, then a mirrored view
        pool2 = list(pool)      # Dec 8: never a wide as the fallback for a repeated mid (tea6 shot 6: a tiny hero in a whole cafe); wide_hero_small gates any wide that is planned
        seen = {(sh["view"], int((sh["act"].get("arg") or {}).get("var", 0)) % 2) for j, sh in enumerate(shots) if j != i}
        seen_v = {v for v, _ in seen}
        done = tried.setdefault(i, {s["view"]})
        cur = (s["view"], int(arg.get("var", 0)) % 2)
        cands = [(v, m) for v in pool2 for m in (0, 1) if (v, m) not in seen and (v, m) != cur and (v, m) not in done and v not in near and v not in done]
        cands = cands or [(v, m) for v in pool2 for m in (0, 1) if (v, m) not in seen and (v, m) != cur and (v, m) not in done and v not in near]
        if cands:
            v, m = min(cands, key=lambda c: (c[0] in seen_v, c[0] in {sh["view"] for sh in shots}, pool2.index(c[0]), c[1]))
            done.add((v, m))
            s["view"] = v
            from . import facemap
            a["arg"] = dict(a["arg"], view=v, cam=[list(p_) for p_ in facemap.VIEWS[v]], var=m)
            extra = ""
            if not mid:
                ks, dl, _ok = hands.insert_setup(v, kind)
                a["arg"]["ks"] = ks
                a.pop("zoom", None)
                if a["arg"].get("surf"):      # Dec 10 (tea16): an insert repeated on the object's crop also gets a surface no insert in its place has
                    used_s = {sh2["act"]["arg"].get("surf") for j, sh2 in enumerate(shots) if j != i and (sh2.get("act") or {}).get("arg", {}).get("spot") == a["arg"].get("spot")}
                    free = [x for x in hands.SURFS if x not in used_s]
                    if free and a["arg"]["surf"] not in free:
                        a["arg"]["surf"] = free[0]
                        extra = f", work surface -> {free[0]}"
            return f"picture -> {v} mirror {m}{extra} (no other shot shows it)"
    # (no "scale the object up" step: the act fits its own scale + dolly + aim at build time, arg.ks is only a hint, so a scale bump never changed a frame: obj_small goes straight to a new camera)
    if not mid and rules & {"object_cut", "sleeve_over_object", "obj_small", "person_cut_edge"}:
        # the camera moves, never the minimum: orbit 20-40 degrees (the nearest insert camera to 30 degrees away that frames this object cleanly), toward the side the sleeves do not cover
        done = tried.setdefault(i, {s["view"]})
        az0 = hands.cam_az(s["view"])
        cands = [v for v in pool if v not in done and v not in near]
        def key(v: str):
            d = abs(((hands.cam_az(v) - az0 + 180) % 360) - 180)
            ks, dl, _ok = hands.insert_setup(v, kind)
            return (0 if 20 <= d <= 40 else 1, hands.insert_framing(v, kind, ks, dl)[1], abs(d - 30))
        if cands:
            v = min(cands, key=key)
            done.add(v)
            s["view"] = v
            from . import facemap
            ks, dl, _ok = hands.insert_setup(v, kind)
            a["arg"] = dict(a["arg"], view=v, cam=[list(p) for p in facemap.VIEWS[v]], ks=ks)
            a.pop("zoom", None)
            return f"camera -> {v} (orbit {abs(((hands.cam_az(v) - az0 + 180) % 360) - 180):.0f} deg)"
    done = tried.setdefault(i, {s["view"]})
    taken = {sh2["view"] for j, sh2 in enumerate(shots) if j != i and str(sh2["act"]["kind"]).startswith(str(a["kind"]))}      # per-script used-set: a camera another shot of this act already uses is the LAST resort
    if mid:
        taken |= {sh2["view"] for j, sh2 in enumerate(shots) if j != i and sh2["view"] in hands.MID_VIEWS}      # Dec 10 (tea13: a swap put shot 15 on shot 5's camera, SSIM 0.97): a mid camera ANY other mid already uses is the last resort, whatever the act
    cand = [v for v in pool if v not in near and v not in done]
    cand = [v for v in cand if v not in taken] + [v for v in cand if v in taken]
    if not cand and rules:      # Dec 10 (hands2e shot 4 work_hidden): a camera next to the neighbours beats changing the kit, which has nothing to do with his head over the work
        cand = [v for v in pool if v not in done]
    if cand:
        v = cand[0]
        done.add(v)
        s["view"] = v
        from . import facemap
        a["arg"] = dict(a["arg"], view=v, cam=[list(p) for p in facemap.VIEWS[v]])
        if not mid:
            ks, dl, _ok = hands.insert_setup(v, str(a["kind"])[len(hands.ACT_PREFIX):])
            a["arg"]["ks"] = ks
            a.pop("zoom", None)
        extra_ = ""
        if mid and v in taken:      # H27 (cupcake260 shot 13: the swap had to take shot 2's camera AND stayed on shot 2's place, SSIM 0.89): a mid camera another mid already uses stands at a place no mid shows it in
            used_sp = {str((sh2["act"].get("arg") or {}).get("spot") or "") for j, sh2 in enumerate(shots) if j != i and sh2["view"] == v and str(sh2["act"]["kind"]).endswith("_mid")}
            free_sp = [x for x in (hands.STEP_SPOTS.get(str(a["kind"])[len(hands.ACT_PREFIX):].replace("_mid", "")) or list(hands.SPOT_AT)) + list(hands.SPOT_AT) if x not in used_sp and hands.spot_ok(x, v)]
            if free_sp and str(a["arg"].get("spot") or "") in used_sp:
                a["arg"]["spot"] = free_sp[0]
                a["at"] = list(hands.SPOT_AT[free_sp[0]])
                a["arg"]["lay"] = (hands.LAYS.get(free_sp[0]) or [1])[0]
                extra_ = f" + place -> {free_sp[0]} (a camera another mid uses: the picture changes with the place)"
        return f"camera -> {v}{extra_}"
    if rules and not rules & KIT_RULES:      # Dec 10: a lever unrelated to the failing rule is never pulled (hands3e: person_cut_edge cycled the kit; hands2e: work_hidden cycled three kits)
        return "no lever left for " + ", ".join(sorted(rules)) + " (the kit is not the cause)"
    k = KIT_SWAP.get(a["arg"].get("kit", "desk"), "desk")
    a["arg"] = dict(a["arg"], kit=k)
    return f"kit -> {k}"


def main(argv: list[str]) -> int:
    """render (probe on) -> quality_gates.check_hands + thumbnail repeats -> Gemini per shot -> swap the failing shots' cameras / kit -> re-render those, up to --rounds."""
    from . import quality_gates as qg
    plan_path, prefix = Path(argv[0]), argv[1]
    rounds = int(argv[argv.index("--rounds") + 1]) if "--rounds" in argv else 2
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    shots = plan["ah"]["shots"]
    todo, report = list(range(len(shots))), {}
    for rd in range(rounds + 1):
        fr = frames_of(plan)
        render(plan_path, prefix, [fr[i] for i in todo])
        probe_fails = qg.check_hands(qg.load(f"{prefix}probe.json"), shots) + qg.thumb_repeats(prefix, shots, fr)
        bad: dict[int, list] = {}
        for f in probe_fails:
            bad.setdefault(f["shot"], []).append(f"{f['rule']}: {f['detail']}")
        again = set(bad)
        for i in todo:
            r = ask(Path(f"{prefix}{fr[i]}.jpg"), expect_for(shots[i]))
            ok = passed(r, str(shots[i]["act"]["kind"]).endswith("_mid")) and i not in bad
            report[i] = {"shot": i, "act": shots[i]["act"]["kind"], "view": shots[i]["view"], "kit": shots[i]["act"]["arg"].get("kit"), "pass": ok, "round": rd,
                         "probe": bad.get(i, []), "gemini": r}
            print(f"shot {i:2d} {shots[i]['act']['kind']:16s} {shots[i]['view']:9s} {'PASS' if ok else 'FAIL'}  probe={'; '.join(bad.get(i, [])) or 'ok'}  gemini={'n/a (no key)' if r is None else r.get('why', '')}", flush=True)
            if r and not passed(r, str(shots[i]["act"]["kind"]).endswith("_mid")):
                again.add(i)
        if not again or rd == rounds:
            break
        tried: dict = {}
        for i in sorted(again):
            report[i]["swap"] = swap(shots, i, tried)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        todo = sorted(again)
    Path(f"{prefix}report.json").write_text(json.dumps(list(report.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    nokey = all(v["gemini"] is None for v in report.values())
    if nokey:
        print("GEMINI GATE NOT RUN: no GEMINI_API_KEY here (the toon-test workflow runs it in the cloud); probe + thumbnail gates did run", flush=True)
    return 0 if all(v["pass"] for v in report.values()) else (2 if nokey and all(not v["probe"] for v in report.values()) else 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
