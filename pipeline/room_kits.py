"""Dec 3 BUILD format: simple writer words -> a piece that really renders + the act that uses it.

The writer says "desk" or "soda machine"; resolve(word, kit) returns {"name", "at_kind", "act"} using only names that
exist in toon/src/videos/afterhour (things3d / world / kits). Unknown words never raise: closest word, else the kit's default.
"""
import difflib
import re

BUILD_ACTS = ["type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "hand_disc", "high_five", "push_button", "cut_ribbon", "cash_cart"]
EVERYDAY = ["hand_over", "pay_counter", "toss_drawer", "phone_scroll", "open_door", "empty_pockets", "shop_browse"]

# word -> (piece name, "floor" | "wall", act). Pieces: things3d/world names or kits.ts k_<pack>_<piece>.
KITS: dict[str, dict[str, tuple[str, str, str]]] = {
    "game_studio": {
        "desk": ("desk", "floor", "type_code"), "computer": ("pcmonitor", "floor", "type_code"),
        "monitor": ("monitor", "floor", "type_code"), "console": ("console", "floor", "type_code"),
        "arcade": ("k_arcade_arcade_machine", "floor", "watch_counter"), "map": ("chart", "wall", "point_map"),
        "mocap": ("flatscreen", "wall", "mocap_suit"), "counter": ("kitchencounter", "floor", "hand_disc"),
        "box": ("wood_box_large", "floor", "carry_box"), "trophy shelf": ("trophy", "floor", "watch_counter"),
        "sales screen": ("flatscreen", "wall", "watch_counter"),
    },
    "restaurant": {
        "counter": ("kitchencounter", "floor", "pay_counter"), "register": ("k_shop_cash_register_self", "floor", "pay_counter"),
        "bread": ("k_shop_display_bread", "floor", "shop_browse"), "soda machine": ("k_arcade_vending_machine", "floor", "pay_counter"),
        "fridge": ("k_shop_freezers_standing", "floor", "shop_browse"), "box": ("wood_box_large", "floor", "carry_box"),
        "menu": ("flatscreen", "wall", "point_map"), "sales screen": ("chart", "wall", "watch_counter"),
    },
    "store": {
        "register": ("k_shop_cash_register_self", "floor", "pay_counter"), "shelf": ("k_shop_shelf_end", "floor", "shop_browse"),
        "cart": ("k_shop_shopping_cart", "floor", "shop_browse"), "freezer": ("k_shop_freezers_standing", "floor", "shop_browse"),
        "counter": ("kitchencounter", "floor", "hand_over"), "box": ("wood_box_large", "floor", "carry_box"),
        "sales screen": ("chart", "wall", "watch_counter"), "map": ("chart", "wall", "point_map"),
    },
    "factory": {
        "robot arm": ("k_fac_robot_arm_a", "floor", "watch_counter"), "machine": ("k_fac_machine", "floor", "watch_counter"),
        "box": ("k_fac_box_large", "floor", "carry_box"), "screen": ("k_fac_screen_hanging_wide", "wall", "watch_counter"),
        "desk": ("desk", "floor", "type_code"), "map": ("chart", "wall", "point_map"),
        "counter": ("kitchencounter", "floor", "hand_over"),
    },
    "sports_team": {
        "trophy": ("trophy", "floor", "watch_counter"), "trophy shelf": ("trophy", "floor", "watch_counter"),
        "statue": ("k_arena_statue", "floor", "watch_counter"), "banner": ("k_arena_banner", "wall", "point_map"),
        "hoop": ("k_arcade_basketball_game", "floor", "watch_counter"), "map": ("chart", "wall", "point_map"),
        "desk": ("desk", "floor", "type_code"), "box": ("wood_box_large", "floor", "carry_box"),
    },
    "tech_company": {
        "desk": ("desk", "floor", "type_code"), "computer": ("pcmonitor", "floor", "type_code"),
        "monitor": ("monitor", "floor", "type_code"), "console": ("console", "floor", "type_code"),
        "screen": ("flatscreen", "wall", "watch_counter"), "robot": ("k_fac_robot_arm_a", "floor", "watch_counter"),
        "chart": ("chart", "wall", "point_map"), "box": ("wood_box_large", "floor", "carry_box"),
        "counter": ("kitchencounter", "floor", "hand_disc"),
    },
}
DEFAULT_WORD = {"game_studio": "desk", "restaurant": "counter", "store": "register", "factory": "machine",
                "sports_team": "trophy", "tech_company": "desk"}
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
