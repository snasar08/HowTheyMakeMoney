"""Dec 10 framing slot allocator (HANDS-ON mids): every hero-visible shot gets its OWN head slot, computed analytically, and the camera is DRIVEN to it.

WHY. same_framing = his head centre within 10% (of the 2-wide NDC frame, x and y) AND its size within 10% of any of the previous 3 mids'. Every mid camera of the library (MID_VIEWS) shows his head near the same
place (|x| 0.40 after Ah.tsx's sideways pan, y 0.22, r 0.27), so choosing among the cameras (the planner, the autofix, shot_search's variants) only ever swapped one framing for its twin and most shots stayed unresolved (tea21: 5 left, hands2d: 8).
HOW. The head slot is (cx, cy, r): his head circle in NDC (r = half the head's height). Distinct slots differ by more than WIN x margin on ANY axis (the gate's own windows, widened by MARGIN). A slot is reached from any camera by two moves that
Ah.tsx zoomV already draws for hands shots: arg.dolly (the camera scales about its look point: head size) and arg.pan (the whole camera slides by a world vector: head x and y). head_frame (hands.py) predicts the head for a (view, side,
dolly, pan) with the SAME maths as the gate's probe (tea13: planner = measured); `solve` inverts it. `allocate` walks the mids in order and gives each the slot farthest from the earlier ones (hard: > MARGIN against the 3 mids the gate
compares). The slot is stored in arg.slot (predicted box) so a render can be checked against it (`check_predicted`: the probe's measured head vs the prediction).
    framing_slots.assign_mid_slots(shots)      # ah_hands end: sets arg.dolly / arg.pan / arg.cam (+ view) of every mid
    framing_slots.candidates(view_pool, hs, earlier_boxes, k)   # shot_search: k feasible (view, slot, dolly, pan) spanning different slots, best first
"""
from __future__ import annotations

import math

ASP = 1080 / 1920
WIN = (0.20, 0.20, 0.10)       # the gate's windows: |dx| <= 0.20 and |dy| <= 0.20 (10% of the 2-wide frame) and |dr| <= 10% of the bigger r = the same picture of him
MARGIN = 1.25                  # a slot must clear every window by this factor (shot_search's own framing margin: quality_gates.FRAME_* x 1.25)
LOOKBACK = 3                   # the gate compares a mid with the 3 mids before it
CELL_LOOK = 4                  # Dec 11 (H13): the pixel rule's near-repeats: two mids in the same framing CELL (|head x|, head y, head r: the grid below, mirrored sides folded, TABLE CLASS IGNORED) within 4 mids of each other. Measured on the previews of the 6 cloud reels (H11 + H12 final plans, 292 mid pairs): every SSIM > 0.40 pair has the same head height tier (19 of 19; 0 of 160 pairs with another height reach 0.27); same cell within 4 mids = 16 pairs, 6 of them > 0.40 (comp_dist alone calls them apart when the table class differs, the 32x57 grayscale does not)
R_TIERS = (0.21, 0.24)    # Dec 11 (H11, the owner's eye on cocoa230: a giant head over the work): two head radius tiers, none above 0.24 (was 0.275 too); >= 12.5% apart; 0.205 = the planner's hero_far floor (HERO_UP_PLAN 0.27 / 1.321), 0.28 = HEAD_R_PLAN
X_MAG = (0.14, 0.40)           # |head x| on his own side (the work lies toward the middle: a head dragged to the far side would push it out of the frame)
Y_TIERS = (0.08, 0.34)         # head centre height (0.34 + 0.275 stays under the 0.8 top margin)
DOLLY = (0.65, 1.6)            # camera distance factor about its look point
PAN_MAX = 0.9                  # Ah.tsx's own pan allowance (metres)
X_LIM = 0.84                   # the far edge of the head box stays inside this: Ah.tsx's LIM (0.88) never has to pan it back
Y_TOP = 0.80
PRED_TOL = (0.06, 0.06, 0.04)  # check_predicted: how far the probe's measured head may sit from the prediction


THROW_X = (0.14, 0.40)         # Dec 12 (H22): a throw's result is a NEAR wide (the flight beside him): his head sits at these |x| (the flight runs to the right of him), at these heights, and in the same two size tiers (hero_far floor)
THROW_Y = (0.05, 0.32)


def slot_grid(hs: int, kind: str | None = None) -> list:
    if kind == "throw":
        return [(hs * x, y, r) for r in R_TIERS for x in THROW_X for y in THROW_Y]
    return [(hs * x, y, r) for r in R_TIERS for x in X_MAG for y in Y_TIERS]


def dist(a: tuple, b: tuple) -> float:
    """how far apart two head boxes are in units of the gate's windows: > 1 = the gate calls them different pictures (it needs only ONE axis out of its window)"""
    return max(abs(a[0] - b[0]) / WIN[0], abs(a[1] - b[1]) / WIN[1], abs(a[2] - b[2]) / max(a[2], b[2], 1e-6) / WIN[2])


def same(a: tuple, b: tuple, margin: float = 1.0) -> bool:
    return dist(a, b) <= margin


def cell(box: tuple) -> tuple:
    """the framing-grid cell of a head box: (|x|, y, r), mirrored sides folded"""
    return (round(abs(box[0]), 2), round(box[1], 2), round(box[2], 2))


def solve(view: str, hs: int, slot: tuple) -> dict | None:
    """The (dolly, pan) that put his head box at `slot` for this camera and side, or None when the slot is out of reach (dolly / pan out of range, head box past the frame margins)."""
    from . import hands
    cx_t, cy_t, r_t = slot
    lo, hi = DOLLY
    fr = lambda k: hands.head_frame(view, hs, k)[2]
    if not (fr(hi) <= r_t <= fr(lo)) or fr(lo) <= 0:
        return None
    for _ in range(40):                       # r falls as the camera backs off: bisect the dolly
        mid = (lo + hi) / 2
        if fr(mid) > r_t:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2
    pan = [0.0, 0.0, 0.0]
    th = math.tan(math.radians(hands.HEAD_FOV / 2))
    for _ in range(6):                        # slide the camera by a right / up vector until the head centre sits on the slot
        cx, cy, r, z, rt, up = hands.head_frame(view, hs, k, pan)
        if r <= 0:
            return None
        dr, du = (cx - cx_t) * z * th * ASP, (cy - cy_t) * z * th
        if abs(dr) < 1e-4 and abs(du) < 1e-4:
            break
        pan = [pan[i] + dr * rt[i] + du * up[i] for i in range(3)]
    cx, cy, r = hands.head_raw(view, hs, k, pan)
    if abs(cx - cx_t) > 0.02 or abs(cy - cy_t) > 0.02 or abs(r - r_t) > 0.01:
        return None
    if math.sqrt(sum(p * p for p in pan)) > PAN_MAX or abs(cx) + r / ASP > X_LIM or cy + r > Y_TOP:
        return None
    return {"dolly": round(k, 4), "pan": [round(p, 4) for p in pan], "box": (round(cx, 3), round(cy, 3), round(r, 3))}


_CACHE: dict = {}


def _face_ok(view: str, hs: int, sol: dict) -> bool:
    """Dec 10 (tea22): the dolly + pan that reach a slot also turn the camera round him: a slot whose camera sees the back of his head (angle > hands.FACE_PLAN_MAX) is not reachable"""
    from . import hands
    return hands.face_reads(view, hs, sol["dolly"], sol["pan"]) and hands.table_far(view, hs, sol["dolly"], sol["pan"])      # Dec 11 (H8): and not nearer than 1.4 m to the table's slab (its front edge is a near_intrusion band)


def reach(view: str, hs: int, kind: str | None = None) -> list:
    """every slot this camera + side can be driven to: [(slot, solution)]"""
    key = (view, hs, kind)
    if key not in _CACHE:
        _CACHE[key] = [(s, sol) for s in slot_grid(hs, kind) for sol in [solve(view, hs, s)] if sol and _face_ok(view, hs, sol)]
    return _CACHE[key]


def _same_cam(a: str, b: str) -> bool:
    """the same camera, a mirrored copy of it included (hands.cam_base)"""
    from . import hands
    return hands.cam_base(a) == hands.cam_base(b)


def comp_min(box: tuple, el: float, cls: str, earlier_c: list | None, view: str | None = None) -> float:
    """Dec 11 (tea24): how far (repeat_check.comp_dist units, capped at 2) this head box + camera height + table class is from EVERY earlier mid's (the gate's mirror-folded composition rule).
    earlier_c rows may carry the camera as a 6th element: against an earlier mid of the SAME camera the table class does not tell two pictures apart (cloud 48765821223 lemonade229 shot 18 vs 13: the same high camera + head slot on a round vs a rect table, grayscale SSIM 0.52)"""
    from .repeat_check import comp_dist
    out = 2.0
    for c in (earlier_c or []):
        c5 = tuple(c[:5])
        if view is not None and len(c) > 5 and c[5] == view:
            c5 = (*c5[:4], cls)
        out = min(out, min(comp_dist((box[0], box[1], box[2], el, cls), c5), 2.0))
    return out


def score(box: tuple, near: list, earlier: list, used: dict | None = None, slot=None, sol: dict | None = None, comp: float = 2.0) -> tuple:
    """higher is better: (clears EVERY earlier mid's composition by the margin, clears the 3 compared mids by the margin, distance to the nearest of them, distance to the nearest of ALL earlier mids (both capped: past 2 windows more distance buys nothing), fewer uses of this slot, the smaller camera move)"""
    dn = min([dist(box, b) for b in near] or [9.0])
    da = min([dist(box, b) for b in earlier] or [9.0])
    mv = (abs(sol["dolly"] - 1.0) + math.sqrt(sum(p * p for p in sol["pan"]))) if sol else 0.0
    cl = all(cell(box) != cell(b) for b in earlier[-CELL_LOOK:])      # H13: not the same framing cell as one of the last CELL_LOOK mids (table class ignored: the pixel rule does not see it)
    return (comp > MARGIN, dn > MARGIN, cl, round(min(dn, 2.0), 1), round(min(da, 2.0), 1), round(min(comp, 2.0), 1), -(used or {}).get(slot, 0), -mv)


def _type_ok(view: str, hs: int, sol: dict, prev_t: tuple | None) -> bool:
    """Dec 11 (H6): the mid is a different TYPE of picture (height / size / angle, hands.types_apart) from the mid before it"""
    from . import hands
    return prev_t is None or hands.types_apart(prev_t, hands.type_of(view, hs, sol["dolly"], sol["pan"], sol["box"][2]))


def choose(views: list, hs: int, earlier: list, after: list | None = None, used: dict | None = None, avoid: set | None = None, cls: str | None = None, earlier_c: list | None = None, prev_t: tuple | None = None, kind: str | None = None) -> dict | None:
    """The best (view, slot) for a mid on side hs. views = cameras in the planner's order (the first that clears the margin on every compared neighbour wins); earlier = the head boxes of the mids before it (in order);
    after = the boxes of the 3 mids that FOLLOW it (already planned: the gate compares those against this one too). -> {"view", "slot", "dolly", "pan", "box"}"""
    from . import hands
    near = list(earlier[-LOOKBACK:]) + list(after or [])
    best, best_s = None, None
    for v in views:
        for slot, sol in reach(v, hs, kind):
            if avoid and (v, slot) in avoid:
                continue
            el = hands.cam_elev_at(v, hs, sol["dolly"], sol["pan"]) if cls else 0.0      # H18: the height the gate measures (dolly + pan move the camera), not the nominal one
            if prev_t is not None and not _type_ok(v, hs, sol, prev_t):
                continue
            sc = score(sol["box"], near, earlier, used, slot, sol, comp_min(sol["box"], el, cls, earlier_c, v) if cls else 2.0)
            if best_s is None or sc > best_s:
                best, best_s = {"view": v, "slot": slot, **sol}, sc
        if best is not None and best_s[0] and best_s[1] and best_s[2] and best_s[4] >= 1.0:
            break                                            # this camera already gives a slot unlike every earlier mid (framing and composition)
    return best


def candidates(views: list, hs: int, earlier: list, k: int, after: list | None = None, avoid: set | None = None, used: dict | None = None, kind: str | None = None) -> list:
    """up to k feasible choices that span DIFFERENT slots (best first, each slot once, cameras varied)"""
    near = list(earlier[-LOOKBACK:]) + list(after or [])
    pool = []
    for v in views:
        for slot, sol in reach(v, hs, kind):
            if avoid and (v, slot) in avoid:
                continue
            pool.append((score(sol["box"], near, earlier, used, slot, sol), v, slot, sol))
    pool.sort(key=lambda x: x[0], reverse=True)
    out, seen_slots, seen_v = [], set(), {}
    for sc, v, slot, sol in pool:
        if slot in seen_slots or not sc[1]:
            continue
        if seen_v.get(v, 0) >= 2 and len(out) + 1 < k and len({x["view"] for x in out}) < len(views):
            continue
        seen_slots.add(slot)
        seen_v[v] = seen_v.get(v, 0) + 1
        out.append({"view": v, "slot": slot, **sol})
        if len(out) >= k:
            break
    return out


def apply(shot: dict, ch: dict) -> None:
    """write a choice into a mid shot: camera (view + hero-relative arg.cam, the shot's own dolly / pan the way Ah.tsx zoomV draws them) and the predicted box"""
    from . import facemap
    a = shot["act"]
    arg = a["arg"]
    v = ch["view"]
    f, t, lk = facemap.VIEWS[v]
    k, pn = ch["dolly"], ch["pan"]
    mv = lambda p: [lk[i] + (p[i] - lk[i]) * k + pn[i] for i in range(3)]
    arg.update(view=v, cam=[mv(f), mv(t), [lk[i] + pn[i] for i in range(3)]], dolly=k, pan=list(pn), slot=[round(x, 3) for x in ch["box"]])
    shot["view"] = v


def mids_of(shots: list) -> list:
    """the shots that show him as a mid (the gate's same_framing rows): hand_*_mid except a throw's wide result"""
    out = []
    for i, s in enumerate(shots):
        a = s.get("act") or {}
        k = str(a.get("kind") or "")
        arg = a.get("arg") or {}
        if k.startswith("hand_") and k.endswith("_mid") and not k.startswith("hand_throw") and arg.get("hs") is not None and arg.get("view"):
            out.append(i)
    return out


def throws_of(shots: list) -> list:
    """the shots that show a throw's result (hand_throw_mid: the near wide with the flight)"""
    return [i for i, s in enumerate(shots) if str((s.get("act") or {}).get("kind") or "") == "hand_throw_mid" and (s["act"].get("arg") is not None)]


def assign_throw_slots(shots: list) -> list:
    """Dec 12 (H22, paperplane226: hero_far 18, same_framing 6, repeated_shot 7 on the 11 wide results of a throw): a throw's result is a NEAR wide (hands.WIDE_VIEWS, he is >= 27% of the frame, the flight's first 2 m beside him) and,
    like every mid, it takes its OWN head slot: the allocator walks the throws in order and gives each the (camera, slot) farthest from the hero shots before it (every mid and throw, the gate's same_framing rows) and the 3 that follow it, driven by arg.dolly / arg.pan.
    Run after the mids are placed. Returns [(shot, old view, new view)]."""
    from . import hands
    rows = [i for i, s in enumerate(shots) if str((s.get("act") or {}).get("kind") or "").startswith(hands.ACT_PREFIX) and str(s["act"]["kind"]).endswith("_mid") and (s["act"].get("arg") or {}).get("view")]
    def box(j: int) -> tuple:
        a = shots[j]["act"]["arg"]
        return tuple(a["slot"]) if a.get("slot") else hands.head_box(a["view"], int(a.get("hs", -1)), a.get("dolly") or 1.0, a.get("pan"))
    def comp(j: int) -> tuple:      # the gate's composition row of a hero shot (head box, camera height, table class, camera): a throw's table class is "wide" (the range has one table look)
        a = shots[j]["act"]["arg"]
        b = box(j)
        return (*b, hands.cam_elev_at(a["view"], int(a.get("hs", -1)), a.get("dolly") or 1.0, a.get("pan")), "wide" if str(shots[j]["act"]["kind"]) == "hand_throw_mid" else _table_class(a), a["view"])
    changed, used = [], {}
    for i in throws_of(shots):
        if i not in rows:
            continue
        n = rows.index(i)
        arg = shots[i]["act"]["arg"]
        view0 = arg["view"]
        pool = [view0] + [v for v in hands.WIDE_VIEWS if v != view0]
        pool = [v for v in pool if v in hands.WIDE_VIEWS]
        ch = choose(pool, -1, [box(j) for j in rows[:n]], [box(j) for j in rows[n + 1:n + 1 + LOOKBACK]], used=used, kind="throw", cls="wide", earlier_c=[comp(j) for j in rows[:n]])
        if ch is None:
            continue
        if ch["view"] != view0:
            changed.append((i, view0, ch["view"]))
        apply(shots[i], ch)
        used[ch["slot"]] = used.get(ch["slot"], 0) + 1
    return changed


def _table_class(arg: dict) -> str:
    from . import hands
    return hands.LAY_CLASS.get(arg.get("lay"), "rect")


def assign_mid_slots(shots: list) -> list:
    """The allocator pass: walk the mids in order; each takes the slot farthest from the earlier mids (its own camera first, another camera of its side when none of its slots clears the margin). Returns [(shot, old view, new view)] for the cameras it changed.
    Dec 11 (tea24: five mids at the green counter in profile, same angle + size): the slot must also differ from EVERY earlier mid in the gate's mirror-folded composition (repeat_check.comp_dist: head box, camera height, table class); when no camera + slot of this table class does, the
    mid takes another table class of its place (round / L / counter front) that has one."""
    from . import hands
    changed, boxes, used, comps = [], [], {}, []
    prev_t = None
    mids = mids_of(shots)
    for n, i in enumerate(mids):
        s = shots[i]
        arg = s["act"]["arg"]
        hs = int(arg["hs"])
        kind = str(s["act"]["kind"])[len(hands.ACT_PREFIX):-4]
        view0 = arg["view"]
        pool = [view0] + [v for v in hands.mid_cands(hs, [], (), kind) if v != view0]
        spot = str(arg.get("spot") or "table")
        pool = [v for v in pool if v == view0 or hands.spot_ok(spot, v)]
        if kind == "pour":
            pool = [v for v in pool if v == view0 or hands.pour_side_ok(v)]
        cls = _table_class(arg)
        ch = choose(pool, hs, boxes, used=used, cls=cls, earlier_c=comps, prev_t=prev_t) or choose(pool, hs, boxes, used=used, cls=cls, earlier_c=comps)
        if ch is not None and comp_min(ch["box"], hands.cam_elev_at(ch["view"], hs, ch["dolly"], ch["pan"]), cls, comps, ch["view"]) <= MARGIN:
            keys = {hands.mid_key(x["act"]["arg"]) for x in (shots[j] for j in mids[:n])}
            for lay, strict in [(x, True) for x in (1, 2, 0)] + [(x, False) for x in (1, 2, 0)]:      # another table class: first one whose (place, class, side) key no earlier mid has, then any
                c2 = hands.LAY_CLASS[lay]
                if c2 == cls or (strict and (arg.get("spot"), c2, hs) in keys):
                    continue
                alt = choose(pool, hs, boxes, used=used, cls=c2, earlier_c=comps, prev_t=prev_t) or choose(pool, hs, boxes, used=used, cls=c2, earlier_c=comps)
                if alt is not None and comp_min(alt["box"], hands.cam_elev_at(alt["view"], hs, alt["dolly"], alt["pan"]), c2, comps, alt["view"]) > MARGIN:
                    ch, cls = alt, c2
                    arg["lay"] = lay
                    break
        if ch is None:
            boxes.append(hands.head_box(view0, hs, arg.get("dolly") or 1.0, arg.get("pan")))
            comps.append((*boxes[-1], hands.cam_elev_at(view0, hs, arg.get("dolly") or 1.0, arg.get("pan")), _table_class(arg), view0))
            continue
        if ch["view"] != view0:
            changed.append((i, view0, ch["view"]))
        apply(s, ch)
        prev_t = hands.type_of(ch["view"], hs, ch["dolly"], ch["pan"], ch["box"][2])
        boxes.append(ch["box"])
        comps.append((*ch["box"], hands.cam_elev_at(ch["view"], hs, ch["dolly"], ch["pan"]), cls, ch["view"]))
        used[ch["slot"]] = used.get(ch["slot"], 0) + 1
    return changed


CELL_WIDE = (7, 6, 5)          # Dec 11 (H14, lemonade229 11 vs 3 / 12 vs 1, SSIM 0.48 / 0.59: the same framing cell 6-8 mids apart; 8 cells for 11 mids): the allocator first asks for NO shared cell within 7 mids (every window of 8 mids uses all 8 cells), then 6, then 5; the plan rule stays at CELL_LOOK
# H18: CELL_EL stays on the camera's NOMINAL height tier (hands.cam_elev(view): V -4, K 3, Y 8, U 12, F 19, the labels it was measured on). With the height the gate measures (hands.cam_elev_at: dolly + pan move the camera) 11 mids need 12 deg apart per shared cell and no
# assignment exists (cocoa230 / lemonade229 plan 10 mids = 16 shots): the planner cannot judge the picture, so a shared cell between near tiers is left to the stages that RENDER it (plan_pix repair, shot search, the verified autofix: gate SSIM on real frames); comp_dist (the gate's own rule) uses the measured height.
CELL_EL = 12.0                 # Dec 11 (H17): 11 mids over 8 head cells force some shared cell. Measured on 21 cloud reel sheets (H10-H16, 70 same-cell mid pairs, the gate's own 32x57 SSIM): station, table class, lens side and camera did NOT separate them (spot same / different: mean 0.28 / 0.24, max 0.58 / 0.59; mirrored side: max 0.58) but the camera's HEIGHT did: same cell + camera heights < 9 deg apart = 0.36-0.59 (3 of 3 shared-cell failures of H16: 5 vs 16 cocoa -4/-4, lemonade 1 vs 12 -4/3, 4 vs 16 -4/3), >= 12 deg apart = 0.0-0.36 (the current cameras V -4, K 3, Y 8, U 12, F 19: 27 pairs, none above 0.36 of the 0.45 limit; 8 vs 19 = 11 deg read 0.48). So a shared head cell is allowed at ANY distance only between cameras >= CELL_EL deg apart (the repeat key is (cell, camera height tier), not the cell alone)
NODE_LIMIT = 4000              # assign_global: search nodes (each filters every later mid's options: forward checking + smallest-domain-first) before it gives up (the greedy pass stays)


def _options(shots: list, i: int) -> list:
    """every (camera, head slot, table class) a mid may take: [(cost, view, slot, solution, lay, class, elevation)], the least change first (its own camera + table layout, then another layout, then another camera of its side)"""
    from . import hands
    s = shots[i]
    arg = s["act"]["arg"]
    hs = int(arg["hs"])
    kind = str(s["act"]["kind"])[len(hands.ACT_PREFIX):-4]
    view0 = arg.get("view")
    spot = str(arg.get("spot") or "table")
    pool = [view0] + [v for v in hands.mid_cands(hs, [], (), kind) if v != view0]
    pool = [v for v in pool if v == view0 or hands.spot_ok(spot, v)]
    if kind == "pour":
        pool = [v for v in pool if v == view0 or hands.pour_side_ok(v)]
    lay0 = arg.get("lay")
    lays = [lay0] + [x for x in (1, 2, 0) if x != lay0 and hands.LAY_CLASS[x] != hands.LAY_CLASS.get(lay0)]
    out = []
    for vi, v in enumerate(pool):
        for slot, sol in reach(v, hs):
            el = hands.cam_elev_at(v, hs, sol["dolly"], sol["pan"])      # H18: measured height (dolly + pan), not nominal
            for li, lay in enumerate(lays):
                out.append(((vi, li, abs(sol["dolly"] - 1.0) + math.sqrt(sum(p * p for p in sol["pan"]))), v, slot, sol, lay, hands.LAY_CLASS[lay], el))
    out.sort(key=lambda o: o[0])
    return out


SIZE_APART = 0.12             # H21: two head radii at least this far apart (of the bigger one) are two size tiers (R_TIERS 0.21 / 0.24 = 12.5%)


def pair_apart(oa: tuple, ob: tuple) -> bool:
    """H21: two options (an _options row each) are far enough apart for a pair the gate MEASURED as one picture: another size tier, or cameras CELL_EL deg apart in measured height, or another table class on another camera (mirror and head side ignored: the gate folds the head box and the pixels do not tell a mirrored room apart)"""
    ra, rb = oa[3]["box"][2], ob[3]["box"][2]
    if abs(ra - rb) / max(ra, rb, 1e-6) >= SIZE_APART or abs(oa[6] - ob[6]) >= CELL_EL:
        return True
    return oa[5] != ob[5] and not _same_cam(oa[1], ob[1])


def assign_global(shots: list, limit: int = NODE_LIMIT, cell_look: int | None = None, cell_el: float | None = CELL_EL, forbid=None, free=None, exclude=None) -> bool:
    """Dec 11 (cocoa230: the greedy allocator found 8 mids with no repeated composition, the library has ~10 for that reel): a constraint search over ALL mids at once (forward checking, smallest options first). Every mid takes a (camera, head slot, table class) such that
    against EVERY other mid the gate's composition rule holds (comp_dist + the margin; the same camera ignores the table class), against the 3 around it the same_framing windows hold, and no two mids share (place, table class, side). Returns True when every mid was placed
    (the shots are edited), False when the node limit was hit or no assignment exists (nothing is changed).
    cell_look (H14): how many mids apart two mids may NOT share a framing cell (default CELL_LOOK); CELL_WIDE asks for the widest the 8 cells allow.
    cell_el (H17): two mids of ANY distance apart may share a framing cell only when their cameras are at least this many degrees apart in height (CELL_EL); None = the H14 rule alone.
    forbid (H21): [(shot, shot)] pairs the render MEASURED as one picture: each pair must be pair_apart. free (H21): the shots allowed to move (None = all); every other mid keeps its camera, slot and table layout (when that is one of its options)."""
    cell_look = CELL_LOOK if cell_look is None else cell_look
    from .repeat_check import comp_dist
    mids = mids_of(shots)
    if len(mids) < 2:
        return True
    dom = [_options(shots, i) for i in mids]
    if exclude:      # H43 (shake263 shot 15, cloud 49110650505: the second pass of the windows landed on the 3 placements already rendered as repeats, the search is deterministic): (shot, view, slot, lay) placements already rendered as a repeat are not options again
        for n, i in enumerate(mids):
            dom[n] = [o for o in dom[n] if (i, o[1], tuple(round(x, 3) for x in o[3]["box"]), o[4]) not in exclude]
    if any(not o for o in dom):
        return False
    if free is not None:
        for n, i in enumerate(mids):
            if i in free:
                continue
            a_ = shots[i]["act"]["arg"]
            keep = [o for o in dom[n] if o[1] == a_.get("view") and o[4] == a_.get("lay") and [round(x, 3) for x in o[3]["box"]] == [round(x, 3) for x in (a_.get("slot") or [])]]
            if keep:
                dom[n] = keep[:1]
    pairs_ = {tuple(sorted(p)) for p in (forbid or [])}
    if pairs_:      # H40 (shake263 shot 15 vs 1 / 8: three plan-valid re-slots all still rendered as one picture, SSIM 0.45): the search takes the first placement that clears the planner's variety rule, which does not predict SSIM; a measured pair's options are tried in the order of MOST differing from its partner in the dimensions that move the pixels (camera side, camera height tier, head size tier, table class)
        from . import hands as hh
        for pa_, pb_ in pairs_:
            for x_, y_ in ((pa_, pb_), (pb_, pa_)):
                if x_ in mids and y_ in mids:
                    ay = shots[y_]["act"]["arg"]
                    try:
                        side_, el_, r_, cls_ = hh.cam_side(ay["view"]), hh.cam_elev_at(ay["view"], int(ay["hs"]), ay.get("dolly") or 1.0, ay.get("pan")), (ay.get("slot") or [0, 0, 0])[2], _table_class(ay)
                    except Exception:  # noqa: BLE001
                        continue

                    def dif_(o, side_=side_, el_=el_, r_=r_, cls_=cls_):
                        return (hh.cam_side(o[1]) != side_) + (abs(o[6] - el_) >= (cell_el or 10.0)) + (abs(o[3]["box"][2] - r_) / max(o[3]["box"][2], r_, 1e-6) >= SIZE_APART) + (o[5] != cls_)
                    nx_ = mids.index(x_)
                    dom[nx_] = sorted(dom[nx_], key=lambda o: -dif_(o))
    n_ = len(mids)
    spots = [str(shots[i]["act"]["arg"].get("spot") or "table") for i in mids]
    hss = [int(shots[i]["act"]["arg"]["hs"]) for i in mids]

    from . import hands as hands_
    _ty: dict = {}

    def tyo(n: int, o: tuple) -> tuple:
        k = (hss[n], o[1], o[3]["dolly"], tuple(o[3]["pan"]), o[3]["box"][2])
        if k not in _ty:
            _ty[k] = hands_.type_of(o[1], hss[n], o[3]["dolly"], o[3]["pan"], o[3]["box"][2])
        return _ty[k]

    def compat(na: int, oa: tuple, nb: int, ob: tuple) -> bool:
        ca = (oa[3]["box"][0], oa[3]["box"][1], oa[3]["box"][2], oa[6], oa[5])
        cb = (ob[3]["box"][0], ob[3]["box"][1], ob[3]["box"][2], ob[6], ob[5])
        if oa[1] == ob[1]:
            cb = (*cb[:4], oa[5])
        if comp_dist(ca, cb) <= MARGIN:
            return False
        if pairs_ and tuple(sorted((mids[na], mids[nb]))) in pairs_ and not pair_apart(oa, ob):      # H21: a pair the render measured as one picture
            return False
        if abs(na - nb) <= LOOKBACK and dist(oa[3]["box"], ob[3]["box"]) <= MARGIN:
            return False
        if cell_el is not None and abs(hands_.cam_elev(oa[1]) - hands_.cam_elev(ob[1])) < cell_el and cell(oa[3]["box"]) == cell(ob[3]["box"]):      # H17: a shared cell needs cameras of another height tier, at any distance
            return False
        if abs(na - nb) <= cell_look and cell(oa[3]["box"]) == cell(ob[3]["box"]):      # H13: the same framing cell within CELL_LOOK mids is one pixel picture, whatever the table
            return False
        if abs(na - nb) == 1 and not hands_.types_apart(tyo(na, oa), tyo(nb, ob)):      # Dec 11 (H6): consecutive mids are different TYPES of picture
            return False
        return (spots[na], oa[5], hss[na]) != (spots[nb], ob[5], hss[nb])

    nodes = [0]
    assigned: dict = {}

    def rec(doms: dict) -> bool:
        if not doms:
            return True
        n = min(doms, key=lambda k: (len(doms[k]), k))
        for o in doms[n]:
            nodes[0] += 1
            if nodes[0] > limit:
                return False
            rest = {m: [p for p in d if compat(n, o, m, p)] for m, d in doms.items() if m != n}
            if any(not d for d in rest.values()):
                continue
            assigned[n] = o
            if rec(rest):
                return True
            del assigned[n]
        return False

    if not rec({n: d for n, d in enumerate(dom)}):
        return False
    for n, i in enumerate(mids):
        _c, v, slot, sol, lay, cls, el = assigned[n]
        arg = shots[i]["act"]["arg"]
        arg["lay"] = lay
        apply(shots[i], {"view": v, "slot": slot, **sol})
    return True


def check_predicted(shot: dict, probes: list) -> dict | None:
    """the rendered still against the prediction: the probe's measured head (cx, cy, r) vs arg.slot. -> {"err": (dx, dy, dr), "ok": bool} or None when there is nothing to compare"""
    arg = (shot.get("act") or {}).get("arg") or {}
    sl = arg.get("slot")
    hs = [p for p in probes if p.get("head") and not p.get("rig")]
    if not sl or not hs:
        return None
    h = hs[-1]["head"]
    err = (round(h["cx"] - sl[0], 3), round(h["cy"] - sl[1], 3), round(h["r"] - sl[2], 3))
    return {"err": err, "ok": all(abs(e) <= t for e, t in zip(err, PRED_TOL))}


def reslot(shots: list, i: int, views: list, avoid: set | None = None) -> dict | None:
    """Give mid i a (new) slot against the mids around it (the 3 before it, the 3 after it), from the first of `views` that clears the margin; applies it. None = no slot reachable: the shot's dolly / pan / slot are dropped (a stale dolly / pan of ANOTHER camera must never ride along)"""
    arg = shots[i]["act"]["arg"]
    mids = mids_of(shots)
    box = lambda j: tuple(shots[j]["act"]["arg"]["slot"]) if shots[j]["act"]["arg"].get("slot") else None
    earlier = [b for j in mids if j < i for b in [box(j)] if b]
    after = [b for j in mids if j > i for b in [box(j)] if b][:LOOKBACK]
    from . import hands
    comps = []      # Dec 12 (H28, cupcake260 shot 12 vs 2, shot 14 vs 11): the swapped shot also clears EVERY other mid's composition (the gate's mirror-folded comp_dist: head box, camera height, table class), not only the 3 mids each side
    for j in mids:
        if j != i and shots[j]["act"]["arg"].get("slot"):
            a_ = shots[j]["act"]["arg"]
            comps.append((*a_["slot"][:3], hands.cam_elev_at(a_["view"], int(a_["hs"]), a_.get("dolly") or 1.0, a_.get("pan")), _table_class(a_), a_["view"]))
    ch = choose(views, int(arg["hs"]), earlier, after, avoid=avoid, cls=_table_class(arg), earlier_c=comps)
    if ch is None:
        for q in ("dolly", "pan", "slot"):
            arg.pop(q, None)
        return None
    apply(shots[i], ch)
    return ch
