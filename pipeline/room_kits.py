"""Dec 3 BUILD format: simple writer words -> a piece that really renders + the act that uses it.

The writer says "desk" or "soda machine"; resolve(word, kit) returns {"name", "at_kind", "act"} using only names that
exist in toon/src/videos/afterhour (things3d / world / kits). Unknown words never raise: closest word, else the kit's default.
"""
import difflib
import re

BUILD_ACTS = ["type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "carry_in", "hand_disc", "high_five", "push_button", "cut_ribbon", "cash_cart", "sand_wood", "mould_bricks", "staff_in", "eat_bite", "hang_sign", "place_model", "show_product", "play_game"]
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
    (r"\b(name[sd]?|named|called|meaning|means|motto|slogan|stands? for)\b", r"name_sign", "name sign", "hang_sign"),     # naming / meaning / motto lines: a big sign with the words goes on the wall
    (r"\b(theme parks?|amusement parks?|parks|resorts?)\b", r"theme_park", "theme park", "place_model"),                 # parks: small park models (a ride, a castle) pop onto a table
    (r"\b(designers|staff|employees|engineers|workers|developers)\b", r"\b$^", "designers", "staff_in"),     # a head-count line: the people walk in, sit at desks
]
# Dec 3 (Costco round): FOOD / PRODUCT nouns. A line that names a food shows a real piece (a stand with a tray, the food and a drink) and the hero takes a bite (act eat_bite).
# FOOD_PARTS = the library (toon/src/videos/afterhour/food.ts FOODS; a test keeps them equal). A noun in PRODUCT_NOUNS whose part is NOT in FOOD_PARTS fails lint and the message names the missing part to build.
PRODUCT_PARTS = ["prod_deck", "prod_console", "prod_handheld", "prod_tablet", "prod_cartridge", "prod_fleet", "prod_car", "prod_phone", "prod_shoe"]     # toon/src/videos/afterhour/products.ts PRODUCTS + products2.ts PRODUCTS2 (a test keeps them equal)
# non-food products a line may name: strict (new scripts) = the line shows the piece and he shows it (show_product); a part not built yet is named in the error
COMPANY_AFTER = re.compile(r"\s+(compan(y|ies)|makers?|brands?|business(es)?|industry|empire|giants?|manufacturers?|firms?|market)(?!\w)", re.I)
PRODUCT_NOUNS2 = [
    (r"\b(playing cards?|decks? of cards)\b", "prod_deck"), (r"\b(consoles?|famicom|nes|entertainment system)\b", "prod_console"), (r"\b(game ?boys?|handhelds?)\b", "prod_handheld"),
    (r"\b(the switch|switch 2|nintendo switch|tablets?)\b", "prod_tablet"), (r"\b(games|cartridges?)\b", "prod_cartridge"),
    (r"\b(phones?|smartphones?|iphones?)\b", "prod_phone"), (r"\b(shoes?|sneakers?)\b", "prod_shoe"), (r"\b(cars?|vehicles?)\b", "prod_car"),
]
# Dec 10 (cloud 48588032593, IKEA: centerpiece "none" in a FURNITURE company's room; Spotify: centerpiece "product" = "phone" drew an EMPTY plinth, no prod_phone exists): library MODELS a brand's core product can be shown as on the centerpiece plinth (hq.ts: makeThing).
# A brand whose product maps to none of PRODUCT_PARTS / FOOD_PARTS / LIBRARY_PARTS has no centerpiece (lint says so). FURNITURE_RX = the words of a furniture / home-goods brand: its centerpiece must be a furniture model.
LIBRARY_NOUNS = [
    (r"\b(sofas?|couch(es)?)\b", "modernsofa"), (r"\b(bookcases?|bookshel(f|ves))\b", "bookshelf"), (r"\b(armchairs?|recliners?)\b", "armchair"),
    (r"\b(furniture|chairs?|home ?furnishings?)\b", "designchair"), (r"\b(beds?|mattress(es)?)\b", "doublebed"), (r"\b(dining tables?|tables?)\b", "diningtable"),
]
LIBRARY_PARTS = ["modernsofa", "bookshelf", "armchair", "designchair", "doublebed", "diningtable"]      # toon/src/videos/afterhour/hq.ts LIB_CENTER (a test keeps them equal)
FURNITURE_RX = re.compile(r"furniture|\bsofas?\b|\bcouch|bookshel|bookcase|mattress|home ?furnishing", re.I)
FOOD_PARTS = ["hot_dog", "burger", "pizza", "ice_cream", "coffee", "donut", "chicken", "fries", "soda", "cake", "sandwich", "cookie", "taco", "burrito", "bowl"]
PRODUCT_NOUNS = [
    (r"\b(hot ?dogs?|frankfurters?)\b", "hot_dog"), (r"\b(burgers?|cheeseburgers?|hamburgers?)\b", "burger"), (r"\b(pizzas?)\b", "pizza"),
    (r"\b(ice ?creams?)\b", "ice_cream"), (r"\b(coffees?|lattes?|espressos?|cappuccinos?|frappuccinos?)\b", "coffee"), (r"\b(donuts?|doughnuts?)\b", "donut"),
    (r"\b(rotisserie chickens?|fried chickens?|chicken)\b", "chicken"), (r"\b(fries|french fries|chips)\b", "fries"), (r"\b(sodas?|colas?|soft drinks?|milkshakes?)\b", "soda"),
    (r"\b(cakes?|cupcakes?)\b", "cake"), (r"\b(sandwich(es)?|sub sandwich(es)?)\b", "sandwich"), (r"\b(cookies?|brownies?)\b", "cookie"), (r"\b(tacos?)\b", "taco"), (r"\b(burritos?)\b(?! bowls?)", "burrito"), (r"\b(burrito bowls?|rice bowls?|bowls? of rice)\b", "bowl"),
    # nouns with NO library part yet: the lint lists the part to build (add it to food.ts FOODS + FOOD_PARTS)
    (r"\b(sushi)\b", "sushi"), (r"\b(popcorn)\b", "popcorn"), (r"\b(noodles?|ramen)\b", "noodles"), (r"\b(salad)\b", "salad"), (r"\b(pretzels?)\b", "pretzel"),
]
for _t in KITS.values():
    for _w, _p in (("hot dog", "hot_dog"), ("burger", "burger"), ("pizza", "pizza"), ("ice cream", "ice_cream"), ("coffee", "coffee"), ("donut", "donut"), ("chicken", "chicken"), ("fries", "fries"), ("soda", "soda"), ("cake", "cake"), ("sandwich", "sandwich"), ("cookie", "cookie"), ("taco", "taco"), ("burrito", "burrito"), ("burrito bowl", "bowl")):
        _t.setdefault(_w, (_p, "floor", "eat_bite"))
    for _w, _p in (("cards", "prod_deck"), ("deck", "prod_deck"), ("console", "prod_console"), ("consoles", "prod_console"), ("handheld", "prod_handheld"), ("tablet", "prod_tablet"), ("consoles sold", "prod_fleet"), ("cartridge", "prod_cartridge"), ("games", "prod_cartridge")):
        _t[_w] = (_p, "floor", "show_product")


def product_noun_errors(sentence: str, adds: list, act: str | None = None, strict: bool = False) -> list[str]:
    """Plan check: a food / product the line NAMES must be a real piece on screen and the hero must use it (eat_bite). A part missing from the library is named so it gets built."""
    out, names = [], [str(a.get("name") if isinstance(a, dict) else a) for a in adds]
    for rx, part in PRODUCT_NOUNS:
        m = re.search(rx, sentence, re.I)
        if not m:
            continue
        if part not in FOOD_PARTS:
            out.append(f"the line names {m.group(0)!r} but the library has no {part!r} piece: build it (toon/src/videos/afterhour/food.ts FOODS + room_kits.FOOD_PARTS) before this line can be planned")
        elif part not in names:
            out.append(f"the line names {m.group(0)!r} but the picture adds {names or 'nothing'}: add the {part!r} piece (room_kits.resolve({m.group(0).lower()!r})) and act 'eat_bite' (he takes a bite)")
        elif act != "eat_bite":
            out.append(f"the line names {m.group(0)!r} and adds {part!r} but the act is {act!r}: use 'eat_bite' so he picks it up and takes a bite")
    if strict:      # Dec 4 (Nintendo: nothing the brand makes was on screen): EVERY product noun gets a piece he holds and shows
        for rx, part in PRODUCT_NOUNS2:
            m = re.search(rx, sentence, re.I)
            if not m or COMPANY_AFTER.match(sentence[m.end():]):      # Dec 12 (B21, "the biggest electric car company ever"): a noun that only describes the COMPANY (car company, phone maker, shoe brand) is not a product the line shows
                continue
            if part not in PRODUCT_PARTS:
                out.append(f"the line names {m.group(0)!r} but the library has no {part!r} piece: build it (toon/src/videos/afterhour/products.ts PRODUCTS + room_kits.PRODUCT_PARTS) before this line can be planned")
            elif part not in names:
                out.append(f"the line names {m.group(0)!r} but the picture adds {names or 'nothing'}: add the {part!r} piece and act 'show_product' (he holds it up)")
            elif act not in ("show_product", "play_game"):
                out.append(f"the line names {m.group(0)!r} and adds {part!r} but the act is {act!r}: use 'show_product' (he uses it) or 'play_game' (a game line)")
    return out


for _t in KITS.values():
    for _w, _p, _k, _a in (("name sign", "name_sign", "wall", "hang_sign"), ("sign", "name_sign", "wall", "hang_sign"), ("motto", "name_sign", "wall", "hang_sign"), ("theme park", "theme_park", "floor", "place_model"), ("park", "theme_park", "floor", "place_model"), ("mini town", "mini_town", "floor", "place_model"), ("warehouses", "mini_town", "floor", "place_model"), ("members", "desk", "floor", "staff_in")):
        _t.setdefault(_w, (_p, _k, _a))
GENERIC_PIECES = re.compile(r"^(desk|pcmonitor|monitor|computer|laptop|console|kitchencounter|k_shop_.*|k_fac_screen.*)$")


def line_noun_errors(sentence: str, adds: list, act: str | None = None, strict: bool = False) -> list[str]:
    """[] when every noun the line names that has a piece / act in LINE_NOUNS is on screen: its piece among the beat's adds, or its act. A generic desk / screen is not enough."""
    out = []
    names = [str(a.get("name") if isinstance(a, dict) else a) for a in adds]
    for rx, ok, word, ok_act in LINE_NOUNS:
        m = re.search(rx, sentence, re.I)
        if not m or (ok_act and act == ok_act) or any(re.search(ok, n) for n in names):
            continue
        if not names or any(GENERIC_PIECES.match(n) for n in names) or ok_act:
            out.append(f"the line names {m.group(0)!r} but the picture adds {names or 'nothing'} with act {act!r}: use room_kits.resolve({word!r}) (piece + act {ok_act or 'that fits'})")
    return out + product_noun_errors(sentence, adds, act, strict)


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
