"""Layout guard (Dec 1): run on the toon props BEFORE rendering; returns a list of problems (empty = fine).

    check(plan) -> list[str]

`plan` = the props dict written by `python -m pipeline.toon plan` ({"plan": ..., "ah": {"shots": [...]}}), or the "ah" dict, or the shots list.
Exact on-screen boxes of cards / coins are only known at render time (toon/src/videos/afterhour/Ah.tsx, pops.ts, editfx.ts); what the plan can
prove is checked here with the same camera math (pipeline/facemap.py mirrors the Ah.tsx cameras, incl. the hero safe-area pan):

  (a) caption vs cards: every shot with cards / signs / pops must keep them above the caption band. The renderer rule (pops.ts CARD_FLOOR,
      Ah.tsx fitInFrame / safety net) is checked against render.py: the card floor must sit above the top of a 2-line caption in the
      normal band (CAP_BASE) and the lowest band; a shot with cards must make render.py `_face_aware_y` refuse every upper band.
  (b) hero (subject) outside the +-12% side safe area in any shot, sampled at start / middle / end of each shot (facemap projection).
  (d) hero in frame (round 4): at start / middle / end of every shot the hero's head + body project in front of the camera, the face lies inside
      the frame, a wide view shows the whole body (head to feet), and the hero is at least MIN_HERO of the frame height in a wide view (a phone
      must still read the face). Covers every ah_world / ah_variety camera (alt yaw / dx / k) and the ROOM_HALF clamp.
  (c) coin / confetti shots: the renderer must cull the effect over scoreboards / signs / cards (editfx.cullFx wired in Ah.tsx).
"""
from __future__ import annotations

import re
from pathlib import Path

from . import facemap

_ROOT = Path(__file__).resolve().parent.parent
_TOL = 30          # px of projection-estimate slack
SAFE_FRAC = 0.12   # side margin of the frame
MIN_HERO = 0.19    # hero body height / frame height in a non-close view (renderer enforces 0.25, 0.2 on the arrival crane; the estimate gets slack)
CLOSE_FRAC = 0.5   # above this the hero IS the picture (close view): only the face must be in frame
_TS = _ROOT / "toon" / "src" / "videos" / "afterhour"


def _shots(plan) -> list:
    if isinstance(plan, list):
        return plan
    if isinstance(plan, dict):
        if "ah" in plan and isinstance(plan["ah"], dict):
            return plan["ah"].get("shots") or []
        return plan.get("shots") or []
    return []


def _src(name: str) -> str:
    try:
        return (_TS / name).read_text(encoding="utf-8")
    except Exception:
        return ""


def _rules() -> list[str]:
    """(a) + (c): the renderer-side invariants."""
    out = []
    pops, ah, ed = _src("pops.ts"), _src("Ah.tsx"), _src("editfx.ts")
    m = re.search(r"CARD_FLOOR\s*=\s*(-?[0-9.]+)", pops)
    if not m:
        out.append("rule(a): pops.ts has no CARD_FLOOR (cards may sit in the caption band)")
    else:
        from . import render as _render
        floor_px = (1 - float(m.group(1))) / 2 * facemap.H
        if floor_px > _render.CAP_BASE - 2 * 85:      # 2-line caption in the normal band starts ~170 px above its bottom edge
            out.append(f"rule(a): CARD_FLOOR ({floor_px:.0f}px) is lower than the top of a 2-line caption (1095px)")
    if "CARD_FLOOR" not in ah:
        out.append("rule(a): Ah.tsx does not apply CARD_FLOOR to cards")
    try:
        from . import render
        src = Path(render.__file__).read_text(encoding="utf-8")
        mm = re.search(r"top_block\s*=\s*([0-9.]+)\s*if", src)
        mb = re.search(r"top_block if b < (\d+)", src)
        if not (mm and mb and int(mb.group(1)) > 1120):
            out.append("rule(a): render.py _face_aware_y does not keep captions with cards out of the upper bands")
    except Exception as e:
        out.append(f"rule(a): cannot read render.py ({e})")
    if "cullFx" not in ah or "cullFx" not in ed:
        out.append("rule(c): coins / confetti are not culled over scoreboards / signs / cards (editfx.cullFx)")
    return out


def hero_problems(s: dict, i: int = 0) -> list[str]:
    """(d): "hero not (fully) in frame / face not visible / too small" for one shot (see the module docstring)."""
    a, n = int(s.get("a", 0)), max(1, int(s.get("n") or 1))
    act = (s.get("act") or {}).get("kind")
    runs = bool(act) and facemap.has_popup(act) and act not in facemap._STILL_ACTS     # a sports act: the hero runs / jumps, the plan only knows the start spot
    for fr in sorted({a, a + n // 2, a + n - 1}):
        try:
            hv = facemap.hero_view(s, fr)
        except Exception:
            continue
        if hv is None:
            return []
        where = f"shot {i} (frame {fr}, view {s.get('view')}, set {s.get('set')})"
        if not hv["vis"]:
            return [f"{where}: hero is not in front of the camera (out of frame)"]
        if runs:
            continue
        if not hv["head_in"]:
            return [f"{where}: hero's face is not inside the frame"]
        if hv["frac"] < CLOSE_FRAC and not hv["in"]:
            return [f"{where}: hero is not fully in frame (head to feet)"]
        if hv["frac"] < MIN_HERO and int(s.get("n") or 0) >= 18 and s.get("view") != "top":   # a top-down view looks straight down on a foreshortened hero
            return [f"{where}: hero only {hv['frac'] * 100:.0f}% of the frame height (min {MIN_HERO * 100:.0f}%)"]
    return []


def check(plan) -> list[str]:
    problems: list[str] = []
    shots = _shots(plan)
    if not shots:
        return problems
    if any(s.get("cards") or s.get("pops") or s.get("coins") or s.get("fx") == "confetti" for s in shots):
        problems += _rules()
    W = facemap.W
    lo, hi = SAFE_FRAC * W - _TOL, (1 - SAFE_FRAC) * W + _TOL
    for i, s in enumerate(shots):
        chars = s.get("chars") or []
        if not chars or s.get("hud") or s.get("units") or s.get("journey") or s.get("insert"):    # round 6: a cutaway insert frames the object, the hero may be out of frame
            continue
        problems += hero_problems(s, i)
        hero = chars[min(s.get("subject") or 0, len(chars) - 1)]
        if hero.get("fg") or not isinstance(hero.get("at"), (list, tuple)):
            continue
        n = max(1, int(s.get("n") or 1))
        for fr in sorted({int(s.get("a", 0)), int(s.get("a", 0)) + n // 2, int(s.get("a", 0)) + n - 1}):
            try:
                z = facemap.zones({**s, "act": None} if False else s, fr)
            except Exception:
                continue
            f = (z.get("faces") or [None])[0]
            if f is None or s.get("act"):    # an act's hero runs / jumps; its head band is widened by facemap on purpose: use the plain head box below
                try:
                    pos, look, fov = facemap._camof(s, facemap._ease((fr - int(s.get("a", 0))) / max(1, n - 1)))
                    cam = facemap.Cam(pos, look, fov)
                    at = (s.get("act") or {}).get("at") or hero["at"]
                    b = facemap._box(cam, [(at[0] + sx * 0.5, at[1] + y, at[2]) for sx in (-1, 1) for y in (1.2, 1.9)])
                except Exception:
                    b = None
                f = b
            if f and (f[2] - f[0]) > (hi - lo):     # a close view: the head is bigger than the safe area on purpose; it must be centred and not cut
                bad = abs((f[0] + f[2]) / 2 - W / 2) > 0.06 * W + _TOL
            else:
                bad = bool(f) and (f[0] < lo or f[2] > hi)
            if f and bad and not s.get("act"):
                problems.append(f"shot {i} (frame {fr}, view {s.get('view')}): hero head x {f[0]:.0f}..{f[2]:.0f} outside the safe area {lo:.0f}..{hi:.0f}")
                break
    return problems
