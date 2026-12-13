"""Plan guard (Dec 1): problems in a toon plan that the machine must catch BEFORE rendering.

check(plan) -> list[str]; `plan` is the JSON `python -m pipeline.toon plan` writes ({"plan": ..., "ah": {"shots": [...]}}).
  (a) the same word / number shown as two or more cards / pops of one shot (198: "1989" twice)
  (b) the end comment card shown anywhere but the end (outro) shots, or an outro shot that is not at the tail
  (c) a prop (thing) the shot's line never mentions (outside an act that holds it), or one floating at head height (091 globe)
plan_for_script(script) builds such a plan the way the real render does (with an outro tail)."""
from __future__ import annotations
import re

FLOAT_Y = 1.3          # a prop placed higher than this (spot units, head ~ 1.55) floats at head height unless it is a hung sign / screen


def _norm(t) -> str:
    return re.sub(r"[^a-z0-9$]+", "", str(t or "").lower())


def plan_for_script(script: dict) -> dict:
    """make_plan + ah_shots with a synthetic recording so the outro tail exists (the real render always has one)."""
    from . import toon
    frames, a = {}, 0
    sc = [(i, s) for i, s in enumerate(script.get("scenes", [])) if s.get("visual", {}).get("type") == "lowpoly"]
    for k, (i, s) in enumerate(sc):
        n = int((len(str(s.get("narration", "")).split()) / 2.6 + 0.6) * 30) + (270 if k == len(sc) - 1 else 0)
        for f in range(a, a + n):
            frames[f"{i}_{f}"] = 1
        a += n
    plan = toon.make_plan(script, {"frames": frames})
    return {"plan": plan, "ah": {"shots": toon.ah_shots(plan)}}


_MONEY_RX = re.compile(r"\$|\b(?:dollars?|paid|pays?|earn\w*|worth|cash|salary|bucks|million|billion)\b", re.I)
_MONEY_THINGS = {"cash", "cashstack", "coins", "goldbar", "trophy", "moneybag"}


def _said(toon, nm: str, line: str, sc: dict, carry: set) -> bool:
    """the line names the prop (word, alias, library word), the script spelled it out for this sentence, or it is the money stand-in of a money line"""
    if toon.ah_thing_said(nm, line, carry) or nm in toon.ah_words_to_models(line):
        return True
    spelled = {toon.AH_THING.get(str(x)) or str(x) for x in list(sc.get("things") or []) + list(sc.get("props") or [])}
    if nm in spelled:
        return True
    if sc.get("action") not in (None, "", "stand", "idle"):
        return True
    return nm in _MONEY_THINGS and bool(_MONEY_RX.search(line))


def check(plan: dict) -> list:
    from . import toon
    shots = (plan.get("ah") or {}).get("shots") or []
    scenes = (plan.get("plan") or {}).get("scenes") or []
    out: list = []
    seen_outro = False
    prev_things: set = set()
    for i, s in enumerate(shots):
        tag = f"shot {i} (frame {s.get('a')})"
        # (a) one mention = one card
        keys: list = [("card", _norm(c.get("text"))) for c in s.get("cards") or []] + \
                     [("pop", _norm(p.get("text") or p.get("model"))) for p in s.get("pops") or []]
        cnt: dict = {}
        for _k, key in keys:
            if key:
                cnt[key] = cnt.get(key, 0) + 1
        out += [f"{tag}: '{k}' shown {n}x at once" for k, n in cnt.items() if n > 1]
        # (b) the end comment card only in the outro, and the outro is the tail
        for c in list(s.get("cards") or []) + list(s.get("pops") or []):
            if "comment" in str(c.get("text", "")).lower() and not s.get("outro"):
                out.append(f"{tag}: comment card outside the end shot")
        if s.get("outro"):
            seen_outro = True
            if s.get("set") == "space" and not any(x.get("set") == "space" and not x.get("outro") for x in shots):
                out.append(f"{tag}: end shot in the space set (a big Earth floats beside the head) though the story never goes there")
        elif seen_outro:
            out.append(f"{tag}: a body shot after the end shots")
        # (c) props
        sc = next((e for e in scenes if e["a"] <= s["a"] < e["a"] + e["n"]), None)
        line = str((sc or {}).get("text") or (sc or {}).get("line") or "")
        for t in s.get("things") or []:
            nm = str(t.get("name"))
            at = t.get("at")
            if isinstance(at, (list, tuple)) and len(at) > 1 and at[1] > FLOAT_Y and not t.get("fg") and nm not in ("sign", "tv", "screen", "scoreboard"):
                out.append(f"{tag}: prop {nm} floats at head height (y={at[1]})")
            if t.get("motif") and i == len(shots) - 1:
                continue                                    # Dec 12 p4: the planted motif called back in the LAST view (ah_motif) is the one prop allowed there
            if s.get("outro"):
                out.append(f"{tag}: prop {nm} in an end shot")
            elif not s.get("act") and sc is not None and not _said(toon, nm, line, sc, prev_things):
                out.append(f"{tag}: prop {nm} not in the line '{line[:40]}'")
        prev_things = {str(t.get("name")) for t in s.get("things") or []}
    return out
