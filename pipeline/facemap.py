"""Face-aware caption placement (Dec 1, best-shorts #5).

The toon plan (the "ah" shot list) knows where every character stands and which camera filmed it, so the caption
can be kept off faces and off the hands / held props. This module re-projects the heads (and the hands zone) of
a shot through the same camera presets Ah.tsx uses (VIEWS + the transforms applied to them, the ordinary slow
push-in / truck, the Dec 1 `alt` swing, `zoomV`) with a plain pinhole camera (fov 40 deg, 1080x1920).

It is an estimate: acts move the hero around and Ah.tsx dollies back to keep the head in frame, so act shots
use a wide head band. Used by render.py `_caption_y`: only to choose between caption bands, never to hide one.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

W, H = 1080, 1920
FPS = 30
_ASP = W / H

_V = {  # name: (from, to, look)  -- base presets of Ah.tsx VIEWS (before the transforms below)
    "ws": ((0, 2.6, 11), (0, 2.4, 9.8), (0, 1.2, 0)),
    "wide": ((0, 2.0, 8.5), (0, 2.0, 7.6), (0, 1.6, 0)),
    "ms": ((0.2, 1.5, 4.4), (0.15, 1.5, 3.9), (0, 1.3, 0)),
    "hook": ((0.1, 1.95, 6.0), (0.1, 1.9, 4.9), (0, 1.95, 0)),
    "cu": ((0.3, 1.55, 2.6), (0.25, 1.55, 2.3), (0, 1.45, 0)),
    "face": ((0.35, 1.45, 2.7), (0.3, 1.45, 2.4), (0, 1.38, 0)),
    "low": ((0.8, 0.6, 3.6), (0.7, 0.6, 3.2), (0, 1.4, 0)),
    "wideL": ((-3.4, 2.1, 8.0), (-3.0, 2.0, 7.2), (0, 1.6, 0)),
    "wideR": ((3.4, 2.1, 8.0), (3.0, 2.0, 7.2), (0, 1.6, 0)),
    "hi": ((0.5, 4.2, 8.6), (0.5, 3.9, 7.8), (0, 1.0, 0)),
    "msL": ((-1.7, 1.5, 4.1), (-1.5, 1.5, 3.7), (0, 1.3, 0)),
    "msR": ((1.7, 1.5, 4.1), (1.5, 1.5, 3.7), (0, 1.3, 0)),
    "act": ((1.4, 2.2, 11.2), (1.4, 2.2, 10.4), (1.4, 2.0, 0)),
    "acts": ((0.9, 2.4, 13.2), (0.9, 2.4, 12.4), (0.9, 2.1, 0)),
    "actl": ((0.25, 2.2, 10.2), (0.25, 2.2, 9.5), (0.25, 2.0, 0)),
    "actw": ((0.1, 1.95, 11.4), (0.1, 1.95, 10.6), (0.1, 1.8, 0)),
    "actd": ((0.5, 2.2, 10.2), (0.5, 2.2, 9.5), (0.5, 2.0, 0)),
    "actc": ((0, 1.9, 9.4), (0, 1.9, 8.7), (0, 1.8, 0)),
    "actm": ((0.8, 1.5, 7.4), (0.8, 1.5, 6.8), (0.75, 1.2, 0)),
    "acttd": ((1.2, 1.45, 6.0), (1.2, 1.45, 5.5), (1.15, 1.1, 0)),
    "actb": ((0.8, 1.15, 8.4), (0.8, 1.15, 7.8), (0.8, 0.95, 0)),
    "actsing": ((0.5, 1.95, 5.4), (0.5, 1.9, 4.9), (0.1, 1.65, 0)),
    "actf": ((0.45, 1.6, 6.3), (0.4, 1.6, 5.8), (0.35, 1.4, 0)),
    "actcode": ((0.3, 1.6, 5.2), (0.3, 1.6, 4.7), (0.2, 1.4, 0)),
    "actt": ((0.3, 2.0, 8.0), (0.3, 2.0, 7.4), (0.3, 1.9, 0)),
}
_EXTRA = {  # camera round (final values)
    "worm": ((1.3, 0.3, 6.0), (1.1, 0.35, 5.5), (0, 1.05, 0)),
    "thirdL": ((1.8, 1.3, 6.6), (1.6, 1.3, 6.1), (0.42, 1.15, 0)),
    "thirdR": ((-1.8, 1.3, 6.6), (-1.6, 1.3, 6.1), (-0.42, 1.15, 0)),
    "hi2": ((1.8, 4.4, 6.2), (1.6, 4.1, 5.7), (0.1, 1.0, 0)),
    "ots": ((3.0, 1.5, 8.2), (2.8, 1.5, 7.6), (-0.5, 1.2, 0)),
    "top": ((0.2, 7.4, 1.5), (0.2, 6.8, 1.3), (0, 0.9, 0.15)),
    "wideLow": ((3.6, 0.7, 9.4), (3.2, 0.75, 8.6), (0, 1.3, 0)),
}
_ACT_CLOSER = {"acts": (1.0, -0.12), "act": (1.0, -0.25), "actl": (1.0, -0.25), "actw": (1.0, -0.2), "actd": (1.0, -0.25), "actc": (1.0, -0.2),
               "actm": (1.0, -0.08), "actb": (1.0, -0.05), "actsing": (1.0, -0.05), "actf": (1.0, -0.05),
               "actcode": (1.0, 0.0), "actt": (1.0, -0.2)}
_BARE_ACTS = {"arms_wide_big", "point_up_sign", "jaw_drop_step", "shrug_small", "empty_pockets", "sing_stage"}   # gestures: no prop in the hands
_STILL_ACTS = {"trophy_lift"}   # popup acts where the hero stays on the spot (the trophy goes up, the head does not travel): no wide head band
_NO_TRUCK = {"worm", "thirdL", "thirdR", "hi2", "ots", "wideLow", "top"}
# Dec 1 world look camera (mirror of Ah.tsx FAR_FOV / MID_FOV / FAR_OFF / moveOf / arrival crane)
_FAR_FOV = {"ws", "wide", "wideL", "wideR", "wideLow", "hi", "hi2"}
_MID_FOV = {"ms", "msL", "msR", "thirdL", "thirdR", "ots", "low", "worm"}
_FAR_OFF, _FAR_OFF_M = {"ws", "wide", "wideL", "wideR", "hi"}, 0.6
_MOVE_SKIP = {"face", "cu", "hook", "low", "worm", "top"}
_ARR_K, _ARR_LIFT, _ARR_FRAC, _ARR_MAXD = 0.75, 2.0, 0.55, 11.5
# Dec 1 world look round 4: enclosed rooms. A camera that swings / pulls out sideways ended up behind the side wall (198 bathroom: only a wall
# in frame). |camera x| is clamped to the inner side of the walls (mirror of Ah.tsx ROOM_HALF; tests/test_guard_layout.py keeps them equal).
ROOM_HALF = {"arcade": 6.6, "bathroom": 4.2, "garage": 3.9, "classroom": 5.6, "office": 5.1, "diner": 4.6, "lab": 5.1, "gym": 7.6, "studio": 7.6, "mansion": 7.1, "store": 6.6, "boardroom": 5.2, "buildroom": 7.4}


def _ordinary(s: dict) -> bool:
    return not (s.get("act") or s.get("hud") or s.get("units") or s.get("journey") or s.get("cam"))


def fov_of(s: dict) -> float:
    v = s.get("view")
    if v == "face":
        return 38
    if not _ordinary(s):
        return 44 if s.get("act") else 40
    return 54 if v in _FAR_FOV else 46 if v in _MID_FOV else 40


def move_of(s: dict) -> str:
    if (s.get("view") or "") in _MOVE_SKIP:
        return "push"
    h = (int(s.get("a", 0)) * 7 + 3) % 10
    return "push" if (h < 5 or h == 9) else "pull" if h < 7 else "crane"


def _lerp(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


def _build() -> dict:
    V = {n: [tuple(map(float, f)), tuple(map(float, t)), tuple(map(float, lk))] for n, (f, t, lk) in _V.items()}

    def pull(n, k, dy, move_look_first=False):
        f, t, lk = V[n]
        c = lambda p: (lk[0] + (p[0] - lk[0]) * k, lk[1] + (p[1] - lk[1]) * k + (dy if move_look_first else 0), lk[2] + (p[2] - lk[2]) * k)
        V[n] = [c(f), c(t), (lk[0], lk[1] + dy, lk[2])]
    for n, (k, dy) in _ACT_CLOSER.items():
        pull(n, k, dy, True)
    for n, v in V.items():           # ordinary views travel 1.5x as far
        if not n.startswith("act"):
            v[1] = _lerp(v[0], v[1], 1.5)
    for n in ("ms", "msL", "msR", "wide", "wideL", "wideR", "cu", "face"):   # lower camera
        f, t, lk = V[n]
        V[n] = [(f[0], f[1] - 0.3, f[2]), (t[0], t[1] - 0.3, t[2]), lk]
    for n, k in (("ws", 0.8), ("wide", 0.78), ("wideL", 0.8), ("wideR", 0.8)):  # Dec 1 best1 #6: pulled in, aimed lower
        pull(n, k, -0.18, False)
    for n, (f, t, lk) in _EXTRA.items():
        V[n] = [tuple(map(float, f)), tuple(map(float, t)), tuple(map(float, lk))]
    return V


VIEWS = _build()
_ROOT = Path(__file__).resolve().parent.parent
_ACT_VIEW: dict | None = None
_DESK_ACTS = {"count_cash"}   # defined in sports*.ts but the hero stays at the desk and there is no popup at the top
_ACT_SPORT: set = set()      # act kinds defined in acts/sports*.ts: they pop a text ("GOAL!", "TOUCHDOWN!") near the top of the frame


def act_view(kind: str) -> str | None:
    """The camera preset an act brings along (ActDef.view in toon/.../acts/*.ts)."""
    global _ACT_VIEW
    if _ACT_VIEW is None:
        _ACT_VIEW = {}
        for p in (_ROOT / "toon" / "src" / "videos" / "afterhour" / "acts").glob("*.ts"):
            try:
                for m in re.finditer(r"const (\w+): ActDef = \{ pose: \"\w+\", view: \"(\w+)\"", p.read_text(encoding="utf-8")):
                    _ACT_VIEW[m.group(1)] = m.group(2)
                    if p.stem.startswith("sports"):
                        _ACT_SPORT.add(m.group(1))
            except Exception:
                pass
    return _ACT_VIEW.get(kind)


def has_popup(kind: str) -> bool:
    act_view(kind)
    return kind in _ACT_SPORT and kind not in _DESK_ACTS


def _zoomv(V, act):
    if not act or not (act.get("zoom") or act.get("side")):
        return V
    f, t, lk = V
    d0 = math.hypot(f[0] - lk[0], f[2] - lk[2])
    k = act.get("zoom") or 1
    if k < 1 and d0 * k < 3.8:
        k = 1.3 if d0 < 3.8 else 3.8 / d0
    sd = act.get("side") or 0
    c = lambda p: (lk[0] + (p[0] - lk[0]) * k + sd, lk[1] + (p[1] - lk[1]) * k, lk[2] + (p[2] - lk[2]) * k)
    return [c(f), c(t), lk]


def _ease(u):
    x = max(0.0, min(1.0, u))
    return 0.35 * x + 0.65 * x * x * (3 - 2 * x)


class Cam:
    def __init__(self, pos, look, fov):
        self.pos = pos
        fw = [look[i] - pos[i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in fw)) or 1.0
        self.fw = [x / n for x in fw]
        up0 = (0.0, 1.0, 0.0)
        rt = (self.fw[1] * up0[2] - self.fw[2] * up0[1], self.fw[2] * up0[0] - self.fw[0] * up0[2], self.fw[0] * up0[1] - self.fw[1] * up0[0])
        rn = math.sqrt(sum(x * x for x in rt)) or 1.0
        self.rt = [x / rn for x in rt]
        self.up = [self.rt[1] * self.fw[2] - self.rt[2] * self.fw[1], self.rt[2] * self.fw[0] - self.rt[0] * self.fw[2], self.rt[0] * self.fw[1] - self.rt[1] * self.fw[0]]
        self.tf = math.tan(math.radians(fov) / 2)

    def project(self, p):
        d = [p[i] - self.pos[i] for i in range(3)]
        z = sum(d[i] * self.fw[i] for i in range(3))
        if z < 0.2:
            return None
        x = sum(d[i] * self.rt[i] for i in range(3)) / z / (self.tf * _ASP)
        y = sum(d[i] * self.up[i] for i in range(3)) / z / self.tf
        return ((x + 1) / 2 * W, (1 - y) / 2 * H)


def _camof(s: dict, u: float):
    """(pos, look, fov) of shot s at eased progress u (mirrors Ah.tsx camOf; the act dolly-back guard is not modelled)."""
    chars = s.get("chars") or []
    subj = chars[s.get("subject") or 0] if chars else None
    act = s.get("act")
    sp = (act or {}).get("at") or (subj.get("at") if subj else None) or [0, 0, 0]
    if not isinstance(sp, (list, tuple)):
        sp = [0, 0, 0]
    height = float(((subj or {}).get("look") or {}).get("height") or 1)
    hy = 1.55 + (height - 1) * 1.55
    sit = bool(subj and subj.get("pose") == "sit")
    root_y = max(0.0, sp[1] - 0.55) if sit else sp[1]
    drop = root_y + (0 if sit else hy - 1.55)
    name = s.get("view") or "ms"
    if act:
        name = act_view(act.get("kind", "")) or name
    cam = s.get("cam")
    if cam:
        V = [tuple(cam["from"]), tuple(cam.get("to") or cam["from"]), tuple(cam["look"])]
    else:
        V = VIEWS.get(name) or VIEWS["ms"]
    V = _zoomv(V, act)
    off = (lambda p: tuple(p)) if cam else (lambda p: (p[0] + sp[0], p[1] + drop, p[2] + sp[2]))
    pos, look = off(_lerp(V[0], V[1], u)), off(V[2])
    if not cam and not act and not s.get("hud") and "units" not in s and "journey" not in s:
        d = 0.55 * u + 0.45 * (1 - (1 - u) ** 3)
        direc = 1 if ((int(s.get("a", 0)) >> 1) & 1) else -1
        dx, dz = look[0] - pos[0], look[2] - pos[2]
        L = math.hypot(dx, dz) or 1
        rx, rz = dz / L, -dx / L
        side = 0 if (s.get("view") in _NO_TRUCK) else direc * 1.0 * (d - 0.5)
        mv = move_of(s)
        q = max(0.0, 1 - u / _ARR_FRAC) ** 2 if (s.get("arr") and int(s.get("n", 0)) >= 36) else 0.0
        k = 0.72 + 0.3 * d if mv == "pull" else 1 - 0.1 * d if mv == "crane" else 1 - 0.3 * d
        lift = 1.3 * (d - 0.3) if mv == "crane" else 0.0
        k += _ARR_K * q
        lift += _ARR_LIFT * q
        if q > 0:
            dist = math.hypot(look[0] - pos[0], look[2] - pos[2])
            if dist * k > _ARR_MAXD:
                k = max(1 - 0.3 * d, _ARR_MAXD / dist)
        fo = direc * _FAR_OFF_M if (s.get("view") in _FAR_OFF) else 0.0
        pos = (look[0] - (look[0] - pos[0]) * k + rx * (side + fo), look[1] - (look[1] - pos[1]) * k + lift, look[2] - (look[2] - pos[2]) * k + rz * (side + fo))
        look = (look[0] + rx * (side * 0.5 + fo), look[1], look[2] + rz * (side * 0.5 + fo))
    elif s.get("arr") and act and int(s.get("n", 0)) >= 36 and not cam:
        q = max(0.0, 1 - u / _ARR_FRAC) ** 2
        dist = math.hypot(look[0] - pos[0], look[2] - pos[2]) or 1.0
        k = min(1 + _ARR_K * q, max(1.0, _ARR_MAXD / dist))
        pos = (look[0] - (look[0] - pos[0]) * k, look[1] - (look[1] - pos[1]) * k + _ARR_LIFT * q, look[2] - (look[2] - pos[2]) * k)
    al = s.get("alt")
    if al:
        dx, dz = pos[0] - look[0], pos[2] - look[2]
        co, sn = math.cos(al["yaw"]), math.sin(al["yaw"])
        pos = (look[0] + (dx * co + dz * sn) * al["k"] + al.get("dx", 0), pos[1] + (pos[1] - look[1]) * (al["k"] - 1) + al["dy"], look[2] + (-dx * sn + dz * co) * al["k"])
        look = (look[0] + al.get("dx", 0), look[1], look[2])
    rh = ROOM_HALF.get(s.get("set") or "")
    if rh and not cam and abs(pos[0]) > rh:
        pos = (math.copysign(rh, pos[0]),) + tuple(pos[1:])
    hud = s.get("hud")
    fov = fov_of(s)
    if hud and hud.get("shift"):
        d = math.dist(pos, look)
        dy = hud["shift"] * 2 * d * math.tan(math.radians(fov) / 2)
        pos = (pos[0], pos[1] + dy, pos[2]); look = (look[0], look[1] + dy, look[2])
    if subj and not subj.get("fg") and "units" not in s and "journey" not in s:
        runs = bool(act) and has_popup(act.get("kind", "")) and act.get("kind") not in _STILL_ACTS
        if not cam and not hud and not runs and s.get("view") != "top":
            pos = _min_size(pos, look, fov, sp, root_y, hy if not sit else 1.15, MIN_HERO_ARR if (s.get("arr") and int(s.get("n", 0)) >= 36) else MIN_HERO_RENDER)
        if s.get("set") == "buildroom" and not cam and not hud:      # Dec 9: the build room's own lens (Ah.tsx camOf -> buildroom.frameFix): the hero is dollied to alt.fr of the frame height at chest height, the floor pitched small
            fr = float((al or {}).get("fr") or ACT_FR.get((act or {}).get("kind"), 0.42))
            rx, rz = root_of(s, sp)
            pos, look = frame_fix(pos, look, fov, (rx, root_y, rz), hy if not sit else 1.15, fr, (al or {}).get("camY"), 1.6 if fr > 0.5 else 2.1)
        if act and s.get("set") == "buildroom" and not cam and not s.get("insert"):      # Ah.tsx: an act shot's head (mouth + 0.8 m, +-0.5 m) stays in frame: the lens backs off along its look ray 7 % at a time
            my = root_y + (1.15 if sit else hy) - 0.1
            rx, rz = mouth_of(s, sp)
            mp = [(rx, my + 0.8, rz), (rx + 0.5, my + 0.2, rz), (rx - 0.5, my + 0.2, rz), (rx, my - 0.14, rz)]
            for _ in range(14):
                if not any((lambda q: abs(q[0]) > 0.9 or q[1] > 0.86 or q[1] < -0.9 or q[2] <= 0)(_ndc(pos, look, fov, p)) for p in mp):
                    break
                pos = tuple(look[i] + (pos[i] - look[i]) * 1.07 for i in range(3))
        if s.get("set") == "buildroom" and act and not cam:      # Ah.tsx: the safe-area pan works on his real MOUTH (+-0.5 m at mouth height + 0.1) and root (+-0.4 m at 0.3 m), the lens-guard above has already run
            my = root_y + (1.15 if sit else hy) - 0.1
            mx, mz = mouth_of(s, sp)
            rx, rz = root_of(s, sp)
            pos, look = _hero_pan(pos, look, fov, sp, root_y, hy if not sit else 1.15, pts=[(mx - 0.5, my + 0.1, mz), (mx + 0.5, my + 0.1, mz), (rx - 0.4, root_y + 0.3, rz), (rx + 0.4, root_y + 0.3, rz)], at=(mx, my, mz))
        else:
            pos, look = _hero_pan(pos, look, fov, sp, root_y, hy if not sit else 1.15)
    return pos, look, fov


ACT_FR = {"mocap_suit": 0.4, "type_code": 0.42, "point_map": 0.42, "carry_box": 0.42, "carry_in": 0.42, "watch_counter": 0.42, "hand_disc": 0.45, "high_five": 0.4, "push_button": 0.42, "cut_ribbon": 0.4, "cash_cart": 0.4, "sand_wood": 0.42, "mould_bricks": 0.42,
          "staff_in": 0.42, "eat_bite": 0.42, "hang_sign": 0.42, "place_model": 0.42, "show_product": 0.42, "play_game": 0.42}   # mirror of buildroom.ts ACT_FR
# where each build-room act puts the hero's root relative to heroAt (x, y, z), from the first hero.root.position.set of each act in acts/build.ts (a walking act: where it ends)
ACT_ROOT = {"type_code": (-0.55, -0.1, 0.0), "point_map": (-0.5, 0.0, 0.1), "watch_counter": (-0.6, 0.0, 0.2), "hand_disc": (-0.35, 0.0, 0.3), "high_five": (-0.55, 0.0, 0.0), "push_button": (-0.35, 0.0, 0.2), "sand_wood": (-0.35, 0.0, 0.35),
            "mould_bricks": (-0.4, 0.0, 0.35), "show_product": (-0.35, 0.0, 0.35), "play_game": (-0.35, 0.0, 0.45),
            "hang_sign": (-0.45, 0.0, 0.15), "place_model": (-0.45, 0.0, 0.35), "cut_ribbon": (0.0, 0.0, 0.5), "staff_in": (-0.45, 0.0, 0.5), "cash_cart": (-0.5, 0.0, 0.0)}      # Dec 10 (IKEA cloud: same_framing on 4 pairs of place_model / cash_cart / sand_wood shots, the planner placed them at heroAt): acts/build.ts hero.root.position of the rest


def root_of(s: dict, sp) -> tuple[float, float]:
    """(x, z) of the hero's root in the build room: heroAt + the act's own offset (the lens frames HIM, not the spot)"""
    o = ACT_ROOT.get((s.get("act") or {}).get("kind"), (0.0, 0.0, 0.0)) if s.get("set") == "buildroom" else (0.0, 0.0, 0.0)
    return sp[0] + o[0], sp[2] + o[2]


# the hero's facing (root.rotation.y, rad) in each build-room act (acts/build.ts); show_product turns him 0.45 rad TOWARD the product's side = away from the camera: -0.45 for a camera on his right (alt.yaw >= 0), +0.45 on his left
ACT_FACE = {"type_code": 0.5, "point_map": 0.55, "watch_counter": 0.5, "hand_disc": 0.5, "push_button": 0.55, "sand_wood": 0.5, "mould_bricks": 0.5, "eat_bite": 0.6, "hang_sign": 0.5, "place_model": 0.55, "staff_in": 0.6, "cut_ribbon": 0.35, "play_game": 0.3, "cash_cart": 0.65, "high_five": 0.5}      # Dec 10 (cloud 48588032593: back_only on cash_cart / high_five shots, the planner had no model for them): cash_cart faces 0.75 -> 0.6 rad (Dec 10: steering the cart three-quarter to the lens, was PI / 2 - 0.6 .. -0.2 = a back to the far side), high_five PI / 2 - 0.2 -> 0.7 rad; the probed frames sit at its middle
MOUTH_FWD = 0.4      # how far in front of his root (along his facing) hero.mouth() sits: fitted on the Nintendo tt52 / tt53 probes (tests/test_framing.py)


def facing_of(s: dict) -> float:
    """root.rotation.y of the hero in this shot's act"""
    kind = (s.get("act") or {}).get("kind")
    if kind == "place_model":      # Dec 12 (B17, ikea230 shot 13: modelled head x -0.49, measured -0.34 = r 0.142 vs 0.130 = hero_small): acts/build.ts place_model turns him 0.55 rad towards the table, which stands on the side AWAY from the camera (sd = -1 for yaw >= 0), like show_product
        return 0.55 * (-1 if float((s.get("alt") or {}).get("yaw") or 0.0) >= 0 else 1)
    if kind == "type_code":      # Dec 12 (B22): acts/build.ts type_code seats desk + monitor on the side AWAY from the camera (sd = -1 for yaw >= 0), he turns 0.5 rad to it
        return 0.5 * (-1 if float((s.get("alt") or {}).get("yaw") or 0.0) >= 0 else 1)
    if kind in ("show_product", "play_game"):      # (play_game: RY = 0.3 * sd in acts/build.ts, the same side rule; a constant +0.3 put him 0.6 rad off for a camera on his right)
        return (0.45 if kind == "show_product" else 0.3) * (-1 if float((s.get("alt") or {}).get("yaw") or 0.0) >= 0 else 1)
    if kind == "carry_in":      # acts/build.ts carry_in: while he carries the piece in (first cut of its line) he shuffles sideways towards its side, turned 0.95 rad (CAP) to the lens; a later cut (the piece is already there) has him facing the lens
        b = s.get("build") or {}
        pcs, add = b.get("pieces") or [], int(b.get("add", -1))
        if not (0 <= add < len(pcs)):
            return 0.0
        import re
        m = re.match(r"p(\d+)$", str(pcs[add].get("at") or ""))
        return 0.95 * (1 if not m or int(m.group(1)) % 2 == 1 else -1)
    return ACT_FACE.get(kind, 0.0)


def mouth_of(s: dict, sp) -> tuple[float, float]:
    """(x, z) of hero.mouth(): his root + MOUTH_FWD along his facing (the lens-guard and the safe-area pan in Ah.tsx work on the MOUTH, not the root)"""
    rx, rz = root_of(s, sp)
    f = facing_of(s)
    return rx + MOUTH_FWD * math.sin(f), rz + MOUTH_FWD * math.cos(f)


FEET_NDC = -0.58      # buildroom.ts: the floor below the hero's feet is at most a quarter of the frame


def _ndc(pos, look, fov, p):
    """(x, y, depth) of world point p for a camera at pos looking at look (three.js PerspectiveCamera, aspect 1080 / 1920)"""
    cam = Cam(pos, look, fov)
    d = [p[i] - pos[i] for i in range(3)]
    z = sum(d[i] * cam.fw[i] for i in range(3))
    if z < 1e-6:
        return 9.0, 9.0, z
    return sum(d[i] * cam.rt[i] for i in range(3)) / z / (cam.tf * _ASP), sum(d[i] * cam.up[i] for i in range(3)) / z / cam.tf, z


def _pitch_look(cam, look_xz, hero, fov):
    """buildroom.ts pitchLook: pitch the lens (look y) so the hero's feet land at FEET_NDC"""
    lo, hi = -1.0, 4.0
    for _ in range(14):
        m = (lo + hi) / 2
        if _ndc(cam, (look_xz[0], m, look_xz[1]), fov, hero)[1] > FEET_NDC:
            lo = m
        else:
            hi = m
    return (look_xz[0], (lo + hi) / 2, look_xz[1])


FR_FLOOR = 0.34      # buildroom.ts FR_FLOOR (Dec 11, B10): no room lens leaves the hero under this share of the frame (nintendo229 shot 10: a speck at the end of a long room)


def frame_fix(pos, look, fov, hero, hy, fr, cam_y=None, min_d=2.1):
    """Mirror of buildroom.ts frameFix: dolly along the lens -> hero ray until the hero (feet to head + 0.4) is `fr` of the frame height, lens at chest height (or a fixed cam_y), then pitch so the floor stays small"""
    fr = max(fr, FR_FLOOR)
    head = hero[1] + hy + 0.4
    mid = hero[1] + (head - hero[1]) * 0.5
    p = (pos[0], hero[1] + cam_y if cam_y is not None else min(pos[1], hero[1] + 1.55), pos[2])
    for _ in range(14):
        lk = _pitch_look(p, (look[0], look[2]), hero, fov)
        top, bot = _ndc(p, lk, fov, (hero[0], head, hero[2])), _ndc(p, lk, fov, hero)
        frac = abs(top[1] - bot[1]) / 2
        if top[2] <= 0.1 or frac >= fr or frac < 0.01:
            break
        kk = max(0.8, frac / fr)
        dx, dz = p[0] - hero[0], p[2] - hero[2]
        if math.hypot(dx, dz) < min_d:
            break
        p = (hero[0] + dx * kk, hero[1] + cam_y if cam_y is not None else mid + (p[1] - mid) * kk, hero[2] + dz * kk)
    lk = look
    for bl in (0.5, 0.3, 0.0):      # keep the hero near the middle: props beside him come second
        lx = (hero[0] + (look[0] - hero[0]) * bl, hero[2] + (look[2] - hero[2]) * bl)
        lk = _pitch_look(p, lx, hero, fov)
        if abs(_ndc(p, lk, fov, (hero[0], hero[1] + 1, hero[2]))[0]) <= 0.5:
            break
    return p, lk


MIN_HERO_RENDER, MIN_HERO_ARR = 0.25, 0.2   # Ah.tsx MIN_HERO / MIN_HERO_ARR: the hero (feet to hair top) is never smaller than this fraction of the frame height (round 4); 0.2 on the arrival crane


def _min_size(pos, look, fov, sp, root_y, hy, target=MIN_HERO_RENDER):
    """Mirror of the Ah.tsx minimum hero size: dolly along the camera -> hero ray (the hero keeps his picture position) until he is MIN_HERO_RENDER tall."""
    cam = Cam(pos, look, fov)
    top, bot = cam.project((sp[0], root_y + hy + 0.45, sp[2])), cam.project((sp[0], root_y, sp[2]))
    if top is None or bot is None:
        return pos
    frac = abs(bot[1] - top[1]) / H
    if frac >= target or frac < 0.01:
        return pos
    k = max(0.5, frac / target)
    c = (sp[0], root_y + (hy + 0.45) / 2, sp[2])
    return tuple(c[i] + (pos[i] - c[i]) * k for i in range(3))


HERO_SAFE = 0.76   # NDC: the hero (head width + body) stays inside the 12% side margins (Ah.tsx: camera pan after the final pose)


def _hero_pan(pos, look, fov, sp, root_y, hy, pts=None, at=None):
    """Mirror of the Ah.tsx hero safe-area pan (Dec 1, 184 hockey: the hero stood at the right frame edge in far views)."""
    cam = Cam(pos, look, fov)
    pts = pts or [(sp[0] - 0.5, root_y + hy - 0.2, sp[2]), (sp[0] + 0.5, root_y + hy - 0.2, sp[2]), (sp[0] - 0.4, root_y + 0.3, sp[2]), (sp[0] + 0.4, root_y + 0.3, sp[2])]
    xs = []
    for p in pts:
        q = cam.project(p)
        if q:
            xs.append(q[0] / W * 2 - 1)
    if not xs:
        return pos, look
    if max(xs) - min(xs) >= 2 * HERO_SAFE:      # too big to fit the margins (a close hook / face view): centre him instead
        dx = -(max(xs) + min(xs)) / 2
        if abs(dx) < 0.03:
            return pos, look
    else:
        dx = HERO_SAFE - max(xs) if max(xs) > HERO_SAFE else (-HERO_SAFE - min(xs) if min(xs) < -HERO_SAFE else 0.0)
    if not dx:
        return pos, look
    dd = sum(((at or sp)[i] - pos[i]) * cam.fw[i] for i in range(3))
    sh = -dx * dd * cam.tf * _ASP
    return (tuple(pos[i] + cam.rt[i] * sh for i in range(3)), tuple(look[i] + cam.rt[i] * sh for i in range(3)))


def _box(cam: Cam, pts):
    xs, ys = [], []
    for p in pts:
        q = cam.project(p)
        if q is None:
            return None
        xs.append(q[0]); ys.append(q[1])
    return (min(xs), min(ys), max(xs), max(ys))


def _overlay_boxes(s: dict) -> list:
    """2D overlays of the POV format (toon/src/videos/afterhour/pov.tsx, Ah.tsx UnitLabel) as fixed pixel boxes: the math-card stack
    (x 210..870, y 285 down to the bottom the plan's hud.ndc keeps props under) and the unit-row label card (top 1180, ~110 px tall, centred)."""
    out = []
    try:
        hud = s.get("hud")
        if isinstance(hud, dict) and isinstance(hud.get("ndc"), (int, float)):
            out.append((210.0, 285.0, 870.0, max(300.0, (1 - float(hud["ndc"])) * 960.0)))
        u = s.get("units")
        if isinstance(u, dict) and u.get("label"):
            w = min(960.0, 68.0 + 31.0 * len(str(u["label"])))
            out.append(((W - w) / 2, 1170.0, (W + w) / 2, 1295.0))
    except Exception:
        pass
    return out


def zones(s: dict, frame: int) -> dict:
    """Pixel boxes (x0, y0, x1, y1) in the 1080x1920 frame for shot s at global frame `frame`:
    {"faces": [...], "hands": [...]}. Faces = every head (chin included); hands = the hero's arm / held-prop zone."""
    out = {"faces": [], "hands": [], "things": [], "cards": []}
    out["cards"].extend(_overlay_boxes(s))      # POV: the math-card stack (top) and the yellow unit label (y ~1180-1290) are 2D overlays
    chars = s.get("chars") or []
    if not chars or s.get("units") or s.get("journey"):
        return out
    n = max(1, int(s.get("n") or 1))
    u = _ease((frame - int(s.get("a", 0))) / max(1, n - 1))
    pos, look, fov = _camof(s, u)
    cam = Cam(pos, look, fov)
    act = s.get("act")
    for i, c in enumerate(chars):
        if c.get("fg"):
            continue
        at = c.get("at")
        if not isinstance(at, (list, tuple)):
            continue
        sc = float(c.get("scale") or 1)
        height = float((c.get("look") or {}).get("height") or 1)
        sit = c.get("pose") == "sit"
        rx, ry, rz = at[0], (max(0.0, at[1] - 0.55) if sit else at[1]), at[2]
        if i == (s.get("subject") or 0) and act and act.get("at"):
            rx, ry, rz = act["at"]
        hy = ry + (1.55 + (height - 1) * 1.55) * sc
        if sit:
            hy = ry + 1.15 * sc
        hw = 0.5 * sc
        # head + neck: ear to ear, hair to chin (+ a margin the caption's own outline needs)
        # Dec 1 R3: measured on stills (192/193/198 close views): the old +-0.5 m box (corners at z +-hw) hung ~170 px below the real chin,
        # which made the normal band 1265 look "covered" in most shots. Now chin at hy-0.3, hair top at hy+0.45, flat in z.
        b = _box(cam, [(rx + sx * hw, hy + sy, rz) for sx in (-1, 1) for sy in (-0.3 * sc, 0.45 * sc)])
        if b:
            out["faces"].append(b)
        if i == (s.get("subject") or 0):
            # arms and what they hold: shoulders to hips, plus the shot's held things (cash stack, ball, contract)
            top = ry + (1.25 + (height - 1) * 1.55) * sc
            bot = ry + (0.55 + (height - 1) * 1.1) * sc
            bh = _box(cam, [(rx + sx * 0.62 * sc, y, rz + sz * 0.3) for sx in (-1, 1) for y in (bot, top) for sz in (-1, 1)])
            # Dec 1 R3: the arms zone only matters when the hands hold something (a thing of the shot, or an act with a prop): a bare
            # gesture (arms wide, pointing up, shrug, jaw drop, empty pockets) leaves the torso free for a caption (the normal look)
            # (a plain shot's held things have their own box below; an act without a prop has nothing in the hands)
            bare = (not act) or act.get("kind") in _BARE_ACTS
            if bh and not bare:
                out["hands"].append(bh)
    for t in s.get("things") or []:
        if t.get("fg"):
            continue
        at = t.get("at")
        if isinstance(at, (list, tuple)) and len(at) == 3 and 0.2 < at[1] < 1.6:
            r = max(0.22, float(t.get("fit") or 0.4) * 0.6)
            bt = _box(cam, [(at[0] + sx * r, at[1] + sy * r, at[2]) for sx in (-1, 1) for sy in (-1, 1)])
            if bt:
                out["things"].append(bt)
    # Cards: Ah.tsx layoutCards moves them at render time (T-MOBILE sat ~1 m left of its plan spot), so the plan's "at" is only a first
    # guess. Dec 1 R2: project the guess anyway but trust it only for its height: a full-width band at the card's projected y (+- a
    # card height and 0.35 m), so a caption never lands on a card that floats at head height or above (139 count_cash: T-MOBILE).
    if not s.get("hud"):
        dist = math.dist(pos, look) or 1.0
        ppm = H / (2 * dist * math.tan(math.radians(fov) / 2))
        for c in s.get("cards") or []:
            at = c.get("at")
            if isinstance(at, (list, tuple)) and len(at) == 3 and at[1] >= 1.8:
                q = cam.project((at[0] + (act["at"][0] if act and act.get("at") else 0), at[1], at[2]))
                if q:
                    hw = max(0.5, float(c.get("w") or 0.8)) * ppm
                    hh = 0.3 * float(c.get("w") or 0.8) * ppm + 0.35 * ppm
                    out["cards"].append((60.0, max(0.0, q[1] - hh), W - 60.0, min(float(H), q[1] + hh)))
    if act and has_popup(act.get("kind", "")):   # the act's own popup ("TOUCHDOWN!") sits above the head, where a high caption goes
        out["cards"].append((140.0, 150.0, 940.0, 650.0))
    if act and has_popup(act.get("kind", "")) and act.get("kind") not in _STILL_ACTS:   # the hero runs / jumps / swings: the head can be anywhere along its path -> a wide head band
        widened = []
        for b in out["faces"][:1]:
            hh = (b[3] - b[1])
            widened.append((60, b[1] - 0.5 * hh, W - 60, b[3] + 0.5 * hh))
        out["faces"] = widened + out["faces"][1:]
    elif act and act.get("kind") == "count_cash":
        # Dec 1 R2: measured on 139 stills: the box (hy +-0.5 m) is ~90 px too low at the chin and the hero hardly moves: no growth
        # (the grown box reached y 1541 and pushed the caption off the free bottom band onto the T-MOBILE card).
        # "CHA-CHING!" (sports3.ts) pops at act time > 2.97 s, just under the chin / over the cash stack (y ~1380-1510)
        t_act = float(act.get("off") or 0) + (frame - int(s.get("a", 0))) / FPS
        if t_act > 2.95:
            out["cards"].append((60.0, 1400.0, 1020.0, 1540.0))
    elif act:   # a desk act (sign, handshake...): the hero stays put, only the head bobs a little
        grown = []
        for b in out["faces"][:1]:
            hh = (b[3] - b[1])
            grown.append((b[0] - 0.05 * hh, b[1] - 0.08 * hh, b[2] + 0.05 * hh, b[3] + 0.05 * hh))   # R3: was 0.1 / 0.15 (the chin box already has a margin)
        out["faces"] = grown + out["faces"][1:]
    return out


W_FACE, W_THING, W_HANDS, W_CARD = 6.0, 0.15, 0.08, 3.0


def band_cost(boxes: dict, y: int, x0: float, x1: float, h: int = 78) -> float:
    """Overlap cost of a caption rectangle (x0..x1, y-h..y) with the zones: a face costs 6x, a held thing 0.6x, the body / arms zone only 0.08x (a caption over the torso is the normal look), a popup 3x, per 1000 px^2."""
    cy0, cy1 = y - h, y + 14
    cost = 0.0
    for key, wgt in (("faces", W_FACE), ("things", W_THING), ("hands", W_HANDS), ("cards", W_CARD)):
        for (a, b, c, d) in boxes.get(key, []):
            ox = min(x1, c) - max(x0, a)
            oy = min(cy1, d) - max(cy0, b)
            if ox > 0 and oy > 0:
                cost += wgt * ox * oy / 1000.0
    return cost


def hero_view(s: dict, frame: int, allow_hud: bool = False) -> dict | None:
    """Where the hero (subject) really is in the picture at global `frame`: {"vis": all of head + feet project in front of the camera,
    "in": the whole body (head top .. feet, ear to ear) lies inside the frame, "head_in": the head box lies inside the frame, "frac": body height as a
    fraction of the frame height (the minimum-size rule), "head": head box}. None when the shot has no hero to judge (POV rigs, units, glued-to-lens)."""
    chars = s.get("chars") or []
    if not chars or s.get("units") or s.get("journey") or (s.get("hud") and not allow_hud):
        return None
    hero = chars[min(s.get("subject") or 0, len(chars) - 1)]
    if hero.get("fg") or not isinstance(hero.get("at"), (list, tuple)):
        return None
    n = max(1, int(s.get("n") or 1))
    u = _ease((frame - int(s.get("a", 0))) / max(1, n - 1))
    pos, look, fov = _camof(s, u)
    cam = Cam(pos, look, fov)
    at = (s.get("act") or {}).get("at") or hero["at"]
    sc = float(hero.get("scale") or 1)
    height = float((hero.get("look") or {}).get("height") or 1)
    sit = hero.get("pose") == "sit"
    ry = max(0.0, at[1] - 0.55) if sit else at[1]
    hy = ry + ((1.15 if sit else 1.55 + (height - 1) * 1.55) * sc)
    top, bot = hy + 0.45 * sc, ry
    pts = [(at[0] + sx * 0.35 * sc, y, at[2]) for sx in (-1, 1) for y in (top, bot)]
    qs = [cam.project(p) for p in pts]
    if any(q is None for q in qs):
        return {"vis": False, "in": False, "head_in": False, "frac": 0.0, "head": None}
    ys = [q[1] for q in qs]
    xs = [q[0] for q in qs]
    hb = _box(cam, [(at[0] + sx * 0.5 * sc, hy + sy, at[2]) for sx in (-1, 1) for sy in (-0.3 * sc, 0.45 * sc)])
    hc = cam.project((at[0], hy, at[2]))             # the face centre (mouth level): a close view crops hair and ears on purpose, never the face
    tol = 0.03
    head_in = bool(hc) and 0.05 * W <= hc[0] <= 0.95 * W and 0.04 * H <= hc[1] <= 0.96 * H
    body_in = min(xs) >= -tol * W and max(xs) <= (1 + tol) * W and min(ys) >= -tol * H and max(ys) <= (1 + 0.1) * H   # feet may sit under the caption band edge
    return {"vis": True, "in": body_in, "head_in": head_in, "frac": (max(ys) - min(ys)) / H, "head": hb, "body": (min(xs), min(ys), max(xs), max(ys))}


# ---- Dec 1 world look round 5: "no picture twice" ----
PIC_SIZE_RATIO, PIC_BEARING, PIC_PITCH = 1.45, 38.0, 16.0   # two views of one place differ clearly when ANY of: hero size x1.45, camera 38 deg round the hero, camera pitch 16 deg


def pic_sig(s: dict, allow_hud: bool = False):
    """(hero frame fraction, bearing deg of the camera round the hero, pitch deg) at the middle of the shot, or None when the shot has no ordinary hero
    (POV rigs, units, glued-to-lens)."""
    n = max(1, int(s.get("n") or 1))
    fr = int(s.get("a", 0)) + n // 2
    try:
        hv = hero_view(s, fr, allow_hud)
    except Exception:
        return None
    if hv is None:
        return None
    chars = s.get("chars") or []
    hero = chars[min(s.get("subject") or 0, len(chars) - 1)]
    at = (s.get("act") or {}).get("at") or hero["at"]
    pos, look, fov = _camof(s, _ease((fr - int(s.get("a", 0))) / max(1, n - 1)))
    dx, dz = pos[0] - at[0], pos[2] - at[2]
    return (hv["frac"], math.degrees(math.atan2(dx, dz)), math.degrees(math.atan2(pos[1] - (at[1] + 1.2), math.hypot(dx, dz) or 1e-6))
            )


def pic_distinct(a, b) -> bool:
    """True when two picture signatures (pic_sig) are clearly different pictures: another size, another side / angle, or another height."""
    if a is None or b is None:
        return True
    big, small = max(a[0], b[0]), max(1e-3, min(a[0], b[0]))
    dB = abs((a[1] - b[1] + 180) % 360 - 180)
    return big / small >= PIC_SIZE_RATIO or dB >= PIC_BEARING or abs(a[2] - b[2]) >= PIC_PITCH
