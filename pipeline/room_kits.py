"""Dec 3 BUILD format: simple writer words -> a piece that really renders + the act that uses it.

The writer says "desk" or "soda machine"; resolve(word, kit) returns {"name", "at_kind", "act"} using only names that
exist in toon/src/videos/afterhour (things3d / world / kits). Unknown words never raise: closest word, else the kit's default.
"""
import difflib
import re

BUILD_ACTS = ["type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "hand_disc", "high_five", "push_button", "cut_ribbon", "cash_cart", "sand_wood", "mould_bricks", "staff_in"]
EVERYDAY = ["hand_over", "pay_counter", "toss_drawer", "phone_scroll", "open_door", "empty_pockets", "shop_browse"]

# word -> (piece name, "floor" | "wall", act). Pieces: things3d/world names or kits.ts k_<pack>_<piece>.
KITS: dict[str, dict[str, tuple[str, str, str]]] = {
    "game_studio": {
        "desk": ("desk", "floor", "type_code"), "computer": ("pcmonitor", "floor", "type_code"),
        "monitor": ("monitor", "floor", "type_code"), "console": ("console", "floor", "type_code"),
        "arcade": ("k_arcade_arcade_machine", "floor", "push_button"), "map": ("chart", "wall", "point_map"),
        "mocap": ("flatscreen", "wall", "mocap_suit"), "counter": ("kitchencounter", "floor", "hand_disc"),
        "box": ("wood_box_large", "floor", "carry_box"), "trophy shelf": ("trophy", "floor", "push_button"),
        "sales screen": ("flatscreen", "wall", "point_map"),
    },
    "restaurant": {
        "counter": ("kitchencounter", "floor", "push_button"), "register": ("k_shop_cash_register_self", "floor", "push_button"),
        "bread": ("k_shop_display_bread", "floor", "hand_disc"), "soda machine": ("k_arcade_vending_machine", "floor", "push_button"),
        "fridge": ("k_shop_freezers_standing", "floor", "hand_disc"), "box": ("wood_box_large", "floor", "carry_box"),
        "menu": ("flatscreen", "wall", "point_map"), "sales screen": ("chart", "wall", "point_map"),
    },
    "store": {
        "register": ("k_shop_cash_register_self", "floor", "push_button"), "shelf": ("k_shop_shelf_end", "floor", "hand_disc"),
        "cart": ("k_shop_shopping_cart", "floor", "cash_cart"), "freezer": ("k_shop_freezers_standing", "floor", "hand_disc"),
        "counter": ("kitchencounter", "floor", "push_button"), "box": ("wood_box_large", "floor", "carry_box"),
        "sales screen": ("chart", "wall", "point_map"), "map": ("chart", "wall", "point_map"),
    },
    "factory": {
        "robot arm": ("k_fac_robot_arm_a", "floor", "push_button"), "machine": ("mould_machine", "floor", "mould_bricks"), "moulding": ("mould_machine", "floor", "mould_bricks"), "factory": ("mould_machine", "floor", "mould_bricks"),
        "box": ("k_fac_box_large", "floor", "carry_box"), "screen": ("k_fac_screen_hanging_wide", "wall", "point_map"),
        "desk": ("desk", "floor", "type_code"), "map": ("chart", "wall", "point_map"),
        "counter": ("kitchencounter", "floor", "hand_disc"),
    },
    "sports_team": {
        "trophy": ("trophy", "floor", "push_button"), "trophy shelf": ("trophy", "floor", "push_button"),
        "statue": ("k_arena_statue", "floor", "push_button"), "banner": ("k_arena_banner", "wall", "point_map"),
        "hoop": ("k_arcade_basketball_game", "floor", "push_button"), "map": ("chart", "wall", "point_map"),
        "desk": ("desk", "floor", "type_code"), "box": ("wood_box_large", "floor", "carry_box"),
    },
    "tech_company": {
        "desk": ("desk", "floor", "type_code"), "computer": ("pcmonitor", "floor", "type_code"),
        "monitor": ("monitor", "floor", "type_code"), "console": ("console", "floor", "type_code"),
        "screen": ("flatscreen", "wall", "point_map"), "robot": ("k_fac_robot_arm_a", "floor", "push_button"),
        "chart": ("chart", "wall", "point_map"), "box": ("wood_box_large", "floor", "carry_box"),
        "counter": ("kitchencounter", "floor", "hand_disc"),
    },
}
DEFAULT_WORD = {"game_studio": "desk", "restaurant": "counter", "store": "register", "factory": "machine",
                "sports_team": "trophy", "tech_company": "desk"}
for _t in KITS.values():      # every company can start in a workshop (Dec 4: 222 LEGO's carpenter sat at a computer typing code)
    for _w in ("workbench", "carpenter", "workshop", "woodwork"):
        _t.setdefault(_w, ("workbench", "floor", "sand_wood"))
    for _w in ("machine", "moulding", "molding", "mold machine"):
        _t.setdefault(_w, ("mould_machine", "floor", "mould_bricks"))
    for _w in ("designers", "staff", "employees", "workers", "engineers", "team"):      # a head-count line brings the people IN (walk in, sit, get a sketch)
        _t.setdefault(_w, ("desk", "floor", "staff_in"))

# Dec 4: LINE NOUN -> the piece(s) that must be on screen when the line names it. A line that names one of these things with a generic desk / computer picked is a lint error
# (plan check: lint.lint_build). (regex on the sentence, regex on the piece names that satisfy it, the kit word to use)
LINE_NOUNS = [
    (r"\b(carpenter|carpenters|woodworker|woodwork\w*|workshop|sawmill|sawing|sanding)\b", r"workbench", "workbench", "sand_wood"),
    (r"\b(robots?|robot arms?)\b", r"robot_arm|robot", "robot arm", None),
    (r"\b(roller ?coasters?|rides?)\b", r"rollercoaster|coaster", "coaster", None),
    (r"\b(machines?|moulding|molding|assembly line|conveyor)\b", r"mould_machine|conveyor", "mould machine", "mould_bricks"),
    (r"\b(designers|staff|employees|engineers|workers|developers)\b", r"\b$^", "designers", "staff_in"),     # a head-count line: the people walk in, sit at desks
]
GENERIC_PIECES = re.compile(r"^(desk|pcmonitor|monitor|computer|laptop|console|kitchencounter|k_shop_.*|k_fac_screen.*)$")


def line_noun_errors(sentence: str, adds: list, act: str | None = None) -> list[str]:
    """[] when every noun the line names that has a piece / act in LINE_NOUNS is on screen: its piece among the beat's adds, or its act. A generic desk / screen is not enough."""
    out = []
    names = [str(a.get("name") if isinstance(a, dict) else a) for a in adds]
    for rx, ok, word, ok_act in LINE_NOUNS:
        m = re.search(rx, sentence, re.I)
        if not m or (ok_act and act == ok_act) or any(re.search(ok, n) for n in names):
            continue
        if not names or any(GENERIC_PIECES.match(n) for n in names) or ok_act:
            out.append(f"the line names {m.group(0)!r} but the picture adds {names or 'nothing'} with act {act!r}: use room_kits.resolve({word!r}) (piece + act {ok_act or 'that fits'})")
    return out


ALL_ACTS = set(BUILD_ACTS) | set(EVERYDAY)


def _norm(w: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(w).lower())).strip()


def resolve(word: str, kit: str = "game_studio") -> dict:
    """Never raises. Exact word, then a word contained in the phrase, then closest spelling, then the kit default."""
    table = KITS.get(_norm(kit).replace(" ", "_")) or KITS["game_studio"]
    w = _norm(word)
    key = w if w in table else None
    if key is None:
        key = next((k for k in sorted(table, key=len, reverse=True) if k in w or (w and w in k)), None)
    if key is None:
        m = difflib.get_close_matches(w, list(table), n=1, cutoff=0.5)
        key = m[0] if m else DEFAULT_WORD.get(_norm(kit).replace(" ", "_"), next(iter(table)))
        if key not in table:
            key = next(iter(table))
    name, kind, act = table[key]
    return {"name": name, "at_kind": kind, "act": act, "word": key}


def spots(adds: list[str]) -> list[str]:
    """Spots for a list of at_kinds, in order: floor pieces p1.. , wall pieces wall1..wall4 (wraps)."""
    f = w = 0
    out = []
    for k in adds:
        if k == "wall":
            w += 1
            out.append(f"wall{(w - 1) % 4 + 1}")
        else:
            f += 1
            out.append(f"p{(f - 1) % 12 + 1}")
    return out


def add_for(word: str, kit: str, at: str) -> tuple[dict, str]:
    """-> ({"name","at"} for the toon direction's "add" list, act kind)."""
    r = resolve(word, kit)
    return {"name": r["name"], "at": at}, r["act"]
