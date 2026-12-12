"""Dec 3 BUILD format: simple writer words -> a piece that really renders + the act that uses it.

The writer says "desk" or "soda machine"; resolve(word, kit) returns {"name", "at_kind", "act"} using only names that
exist in toon/src/videos/afterhour (things3d / world / kits). Unknown words never raise: closest word, else the kit's default.
"""
import difflib
import json as _json0
import re
from pathlib import Path as _Path0

BUILD_ACTS = ["type_code", "point_map", "mocap_suit", "watch_counter", "carry_box", "hand_disc", "high_five", "push_button", "cut_ribbon", "cash_cart", "sand_wood", "mould_bricks", "staff_in", "eat_bite", "hang_sign", "place_model", "show_product", "play_game"]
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
PRODUCT_PARTS = ["prod_deck", "prod_console", "prod_handheld", "prod_tablet", "prod_cartridge"]     # toon/src/videos/afterhour/products.ts PRODUCTS (a test keeps them equal)
# non-food products a line may name: strict (new scripts) = the line shows the piece and he shows it (show_product); a part not built yet is named in the error
PRODUCT_NOUNS2 = [
    (r"\b(playing cards?|decks? of cards)\b", "prod_deck"), (r"\b(consoles?|famicom|nes|entertainment system)\b", "prod_console"), (r"\b(game ?boys?|handhelds?)\b", "prod_handheld"),
    (r"\b(the switch|switch 2|nintendo switch|tablets?)\b", "prod_tablet"), (r"\b(games|cartridges?)\b", "prod_cartridge"),
    (r"\b(phones?|smartphones?|iphones?)\b", "prod_phone"), (r"\b(shoes?|sneakers?)\b", "prod_shoe"), (r"\b(cars?|vehicles?)\b", "prod_car"),
]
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
    for _w, _p in (("cards", "prod_deck"), ("deck", "prod_deck"), ("console", "prod_console"), ("consoles", "prod_console"), ("handheld", "prod_handheld"), ("tablet", "prod_tablet"), ("cartridge", "prod_cartridge"), ("games", "prod_cartridge")):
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
            if not m:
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


# ---- Dec 3 LIVE format: "You're <person>": a home room dressed for THIS person, deterministic from the script (no API, no randomness) ----
def _rgb(c: str) -> tuple:
    c = str(c or "").lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) if re.fullmatch(r"[0-9a-fA-F]{6}", c) else (128, 128, 128)


def mix(a: str, b: str, t: float) -> str:
    x, y = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(x, y))


LIVE_FIELDS = [   # field, regex over name_sub + tags + title
    ("space", r"astronauts?|cosmonauts?|nasa|spacex|spaceflight|space station|space travel|space shuttle"),      # Dec 12 (L32): a space hero gets a space-station room, not a tech office (Scott Kelly: type_code on 5 of 6 lines)
    ("locker", r"player|athlete|basketball|nba|soccer|football|nfl|tennis|golf|hockey|baseball|mlb|quarterback|champion|sprinter|boxer|gymnast|driver|f1"),
    ("music", r"singer|rapper|music|songwriter|artist|band|dj|album|tour"),
    ("tech", r"founder|ceo|tech|chip|ai\b|software|engineer|inventor|nvidia|apple|startup"),
    ("film", r"actor|actress|director|film|movie|filmmaker|producer"),
    ("creator", r"youtube|streamer|creator|gamer|twitch|podcast|tiktok"),
]
BALLS = {"basketball": "basketball", "nba": "basketball", "soccer": "soccerball", "football": "soccerball", "nfl": "football", "quarterback": "football",
         "baseball": "baseball", "mlb": "baseball", "golf": "golfball", "hockey": "puck", "tennis": "basketball"}
# field -> (floor A, floor B, plank count, wall tint source, sky, base pieces)
FIELD_LOOK = {
    "locker": ("#8a929c", "#767e89", 8, "#e9eef4", ("#9fb4cc", "#cfdced", "#f2f6fb")),
    "music": ("#3d2b3f", "#2f2132", 5, "#4a3358", ("#2a1b45", "#5b3a82", "#a8508f")),
    "tech": ("#c9ced6", "#b8bec8", 10, "#f2f5f8", ("#7fb0ff", "#c8e0ff", "#f4faff")),
    "film": ("#4a3a30", "#3a2d25", 6, "#6b5646", ("#1a1f3a", "#4a3a62", "#e0975a")),
    "creator": ("#2b2f3d", "#222633", 7, "#2d3250", ("#1b1f45", "#4a3ad0", "#ff6bd6")),
    "default": ("#e2b878", "#d3a565", 6, "#f6e7d0", ("#ffb27a", "#ffe0a8", "#fff6dc")),
    "space": ("#d6dbe4", "#c2c8d3", 8, "#e8ecf3", ("#03050d", "#0a1030", "#1a2a62")),      # Dec 12 (L32): a space station: pale panel floor + walls, windows onto a dark starfield
}


# person token -> HIS OWN place: (org name as plain text, main colour, accent colour, field, extra base props). Colours and names only: no logos, no mascots.
LIVE_PEOPLE = {
    "brunson": ("KNICKS", "#1f5fae", "#f58426", "locker", []), "curry": ("WARRIORS", "#1d428a", "#ffc72c", "locker", []),
    "lebron": ("LAKERS", "#552583", "#fdb927", "locker", []), "jordan": ("BULLS", "#ce1141", "#111111", "locker", []),
    "doncic": ("MAVERICKS", "#00538c", "#b8c4ca", "locker", []), "durant": ("SUNS", "#e56020", "#1d1160", "locker", []),
    "messi": ("INTER MIAMI", "#f7b5cd", "#231f20", "locker", []), "ronaldo": ("AL NASSR", "#f7c600", "#143a8c", "locker", []),
    "mbappe": ("REAL MADRID", "#f2f2f2", "#febe10", "locker", []), "haaland": ("CITY", "#6cabdd", "#1c2c5b", "locker", []),
    "mahomes": ("CHIEFS", "#e31837", "#ffb81c", "locker", []), "brady": ("BUCCANEERS", "#d50a0a", "#34302b", "locker", []),
    "huang": ("NVIDIA", "#111111", "#76b900", "tech", [{"name": "gpu", "at": "p3"}, {"name": "gpu", "at": "p5"}]),
    "jensen": ("NVIDIA", "#111111", "#76b900", "tech", [{"name": "gpu", "at": "p3"}, {"name": "gpu", "at": "p5"}]),
    "bezos": ("AMAZON", "#232f3e", "#ff9900", "tech", [{"name": "box", "at": "p3"}, {"name": "plane", "at": "p5"}]),
    "reynolds": ("MAXIMUM EFFORT", "#7a1f2b", "#e8c36a", "film", [{"name": "tumbler", "at": "p3"}]),
    "swift": ("ERAS TOUR", "#7a4ab0", "#f0c36a", "music", []), "mrbeast": ("BEAST", "#1f8f3f", "#fbd13d", "creator", [{"name": "cashstack", "at": "p3"}]),
    "lucas": ("LUCASFILM", "#14213d", "#e0b04a", "film", []), "cuban": ("MAVERICKS", "#00538c", "#b8c4ca", "default", []),
}


def live_org(script: dict):
    """the person's own org row (or None). The SCRIPT's own "brand" block wins (written by the script writer):
    {"name": "NVIDIA", "colors": [main, accent, ...], "props": [library names], "wall_text": ["NVIDIA"], "hq": "tech_office"}; else the table below, matched on slug / name / company."""
    b = script.get("brand")
    if isinstance(b, dict) and b.get("name"):
        cols = [c for c in (b.get("colors") or []) if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))]
        hq = {"tech_office": "tech", "locker_room": "locker", "studio": "music", "film_studio": "film", "creator_room": "creator", "space_station": "space"}.get(str(b.get("hq")), str(b.get("hq") or ""))
        props = [{"name": str(n), "at": f"p{3 + 2 * i}"} for i, n in enumerate((b.get("props") or [])[:3])]
        # his centrepiece (big, mid-room) + 2-3 real HQ details on the walls; the seed (his name) decides the side of the room
        left = sum(map(ord, str(b["name"]))) % 2
        if b.get("centerpiece"):
            props.append({"name": str(b["centerpiece"]), "at": "p6" if left else "p5", "scale": 1.35})
        for i, n in enumerate((b.get("hq_details") or [])[:3]):
            props.append({"name": str(n), "at": ("wall2", "wall4", "wall1")[i] if left else ("wall1", "wall3", "wall2")[i]})
        txt = (b.get("wall_text") or [b["name"]])[0]
        return (str(txt), cols[0] if cols else "#3a6ea5", cols[1] if len(cols) > 1 else "#ffffff", hq if hq in FIELD_LOOK else "", props)
    toks = set(re.findall(r"[a-z]+", " ".join(str(script.get(k) or "") for k in ("slug", "name_card", "company", "title")).lower()))
    return next((LIVE_PEOPLE[t] for t in sorted(LIVE_PEOPLE) if t in toks), None)


# Dec 7 (Sam, Taylor Swift: a basketball symbol on a singer's badge): the room badge's generic symbol comes from the SUBJECT's category (field), never a default ball.
# field -> the symbols sets.ts draws for it (first = the default). lint_live fails a script whose brand.symbol is not in its field's list.
BADGE_SYMBOLS = {"locker": ("ball",), "music": ("note", "mic"), "tech": ("chip",), "space": ("star",), "film": ("camera",), "creator": ("play",), "default": ("star",)}


def badge_symbol(field: str, wanted: str | None = None) -> str:
    """the badge symbol for a room field: the script's own pick when it belongs to the field, else the field's default"""
    allowed = BADGE_SYMBOLS.get(field) or BADGE_SYMBOLS["default"]
    return wanted if wanted in allowed else allowed[0]


def live_field(script: dict) -> str:
    txt = " ".join([str(script.get("name_sub") or ""), " ".join(script.get("tags") or []), str(script.get("title") or ""), str(script.get("home") or "")]).lower()
    if script.get("home") in FIELD_LOOK:
        return script["home"]
    sets = {sc.get("visual", {}).get("set") for sc in script.get("scenes", [])}
    if sets & {"court", "pitch", "tennis", "golf", "gridiron", "diamond", "rink"}:
        return "locker"
    return next((f for f, rx in LIVE_FIELDS if re.search(rx, txt)), "default")


def live_home(script: dict, ledger: list | None = None) -> dict:
    """{"field", "theme", "base"}: room colours from the person's own hero colours (team kit / signature shirt) + the field's floor and sky,
    and the base props that are HIS (his sport's ball, his name on a banner, his instrument / camera / chip). Same script -> same room."""
    row = live_org(script)
    field = (row[3] if row else "") or live_field(script)
    script = {**script, "hero": {**(script.get("hero") or {}), **({"shirt": row[1].lstrip("#"), "trim": row[2].lstrip("#")} if row else {})}}
    fa, fb, planks, wall0, sky = FIELD_LOOK[field]
    h = script.get("hero") or {}
    main = h.get("shirt") or h.get("trim") or "#3a6ea5"
    acc = h.get("trim") or h.get("shoes") or mix(main, "#ffffff", 0.5)
    if not str(main).startswith("#"):
        main = "#" + str(main)
    if not str(acc).startswith("#"):
        acc = "#" + str(acc)
    dark = field in ("music", "creator", "film") or sum(_rgb(main)) < 200       # a black-and-green company room is dark
    black = sum(_rgb(main)) < 200       # a black / white / silver brand: neutral light floor + charcoal walls (no olive tint from the warm lights)
    if black and field == "locker":
        fa, fb = "#c9ccd2", "#b4b8bf"
    if not black:      # Dec 4 round 7: the brand colour OWNS the room: strong walls, a deep brand-coloured floor (the hero's own shirt stays readable against it)
        fa, fb = mix(main, "#000000", 0.38), mix(main, "#000000", 0.5)
    theme = {"wall": mix(wall0, main, 0.8 if not dark else 0.45) if not black else mix("#3a3c40", acc, 0.18), "trim": mix(main, "#000000", 0.45), "wood": mix(main, "#000000", 0.55),
             "stripe": acc, "floorA": fa, "floorB": fb, "planks": planks, "rug": main, "rug2": mix(main, "#ffffff", 0.3),
             "ceil": mix("#ffffff", main, 0.08) if not dark else mix("#20202a", main, 0.2), "sky": list(sky), "plant2": acc}
    num = (script.get("hero") or {}).get("number")
    kit_name = field if field in ("locker", "tech", "music", "space") else ""      # a singer's home base uses the company-floor layout (amp racks, light bars) in HER colours
    bname = str(row[0] if row else script.get("company") or "")
    variant = pick_variant(field, bname, script.get("id", 0), ledger)
    rep = brand_repeat(field, bname, script.get("id", 0), ledger)
    theme.update({"kit": kit_name, "main": main, "accent": acc, "variant": variant, "symbol": badge_symbol(field, str((script.get("brand") or {}).get("symbol") or "")), **live_theme_text(script, row)})
    name = str(row[0] if row else script.get("name_card") or script.get("company") or "").upper()[:16]
    if row and field == "locker" and num:
        name = f"{name} {num}"                                    # his team's locker room, his number (plain text)
    toks = " ".join([str(script.get("name_sub") or ""), " ".join(script.get("tags") or [])]).lower()
    ball = next((v for k, v in BALLS.items() if k in toks), None) or next((v for sc in script.get("scenes", []) for k, v in {"court": "basketball", "pitch": "soccerball", "tennis": "basketball", "golf": "golfball"}.items() if sc.get("visual", {}).get("set") == k), "basketball")
    base = {"locker": [{"name": "k_arena_banner", "at": "wall3", "text": name}, {"name": ball, "at": "p4"}],
            "music": [{"name": "guitar", "at": "p4"}, {"name": "mic", "at": "p3"}, {"name": "k_arena_banner", "at": "wall3", "text": name}],
            "tech": [{"name": "chip", "at": "p4"}, {"name": "chart", "at": "wall3"}],
            "space": [{"name": "satellite", "at": "p4"}, {"name": "globe", "at": "p3"}],
            "film": [{"name": "camera", "at": "p4"}, {"name": "tv", "at": "wall3"}],
            "creator": [{"name": "controller", "at": "p4"}, {"name": "monitor", "at": "p3"}],
            "default": [{"name": "globe", "at": "p4"}, {"name": "books", "at": "p3"}]}[field]
    if row and field in ("tech", "film", "creator", "music", "space") and not any(b["name"] == "k_arena_banner" for b in base):
        base = [{"name": "k_arena_banner", "at": "wall3", "text": name}] + base     # the company name as a plain text banner
    base = base + (list(row[4]) if row else [])
    if variant % 2:                                   # the centrepiece / base props change side with the variant: a different room, not a recolour
        flip = {"p3": "p4", "p4": "p3", "p5": "p6", "p6": "p5", "wall1": "wall2", "wall2": "wall1", "wall3": "wall4", "wall4": "wall3"}
        base = [{**b, "at": flip.get(b["at"], b["at"])} for b in base]
    return {"field": field, "theme": theme, "base": base, "org": row[0] if row else None, "variant": variant, "rep": rep}


# ---- Dec 9 LIVE PLACE TRACK: a person's world has 3-4 ZONES (each a real place of HIS story, in his real colours); the planner moves a line to the zone it talks about ----
# kind = the decor the renderer draws (sets.ts zoneDecor): "" = his home room (the field's kit: stage / locker room / company floor, with every piece he has collected so far);
# mirror (backstage dressing room), studio (recording studio), bus (tour bus), gym, press (press room / premiere backdrop), field (a pitch), board (boardroom), lab (workshop), edit (edit bay / streaming room).
# rx = what a line says when it is about that zone (counted on the line text; the best match wins, ties go to the zone used least so far).
LIVE_ZONES = {
    "music": [("stage", "", r"\b(stage|concerts?|perform\w*|crowds?|fans?|audience|arena|stadiums?|sing\w*|sang|sold out|tickets?|finale|ends?|ended|live)\b"),
              ("backstage", "mirror", r"\b(begin\w*|began|start\w*|open\w*|first|ready|dress\w*|outfits?|costumes?|make-?up|prepar\w*|rehears\w*|backstage|eras?|sparkl\w*|glitter\w*)\b"),
              ("studio", "studio", r"\b(records?|recorded|recording|albums?|songs?|writ\w+|wrote|studio|tracks?|charts?|billions?|millions?|dollars?|earn\w*|sales|streams?|streaming|releas\w*|hits?|number ones?|grammys?)\b"),
              ("bus", "bus", r"\b(cit(?:y|ies)|countr(?:y|ies)|continents?|travel\w*|roads?|bus|fl(?:y|ew|ies)|planes?|jets?|miles|across|world\w*|tour|shows?|nights?)\b")],
    "locker": [("locker", "", r"\b(team|locker|jersey|number|sign\w*|contract|draft\w*|club|trade\w*|join\w*)\b"),
               ("field", "field", r"\b(goals?|match\w*|games?|score\w*|scored|points?|win\w*|won|final|season|play\w*|shots?|record)\b"),
               ("gym", "gym", r"\b(train\w*|workouts?|practi[cs]\w*|lift\w*|fit\w*|strong\w*|injur\w*|recover\w*|hours|every day|daily)\b"),
               ("press", "press", r"\b(press|interviews?|media|said|says|questions?|trophy|trophies|awards?|mvp|champions?|titles?|million|billion|dollars?|paid|earn\w*)\b")],
    "tech": [("floor", "", r"\b(company|founded?|build\w*|chips?|products?|launch\w*|ships?|shipped|users?|customers?|factory|employees?)\b"),
             ("lab", "lab", r"\b(invent\w*|design\w*|test\w*|prototype\w*|engineer\w*|code|coding|software|research\w*|garage|idea)\b"),
             ("boardroom", "board", r"\b(billions?|millions?|dollars?|worth|value\w*|invest\w*|stocks?|shares?|deals?|profit\w*|revenue|sales|market)\b")],
    "film": [("set", "", r"\b(films?|movies?|set|scenes?|shoot\w*|role|act\w*|cast|director|camera)\b"),
             ("edit", "edit", r"\b(edit\w*|script\w*|writ\w+|wrote|cut|effects?|studio|produc\w*)\b"),
             ("premiere", "press", r"\b(premiere|box office|billions?|millions?|dollars?|awards?|oscars?|won|wins?|fans?|release\w*|earn\w*)\b")],
    "creator": [("room", "", r"\b(video|videos|channel|subscribers?|views?|upload\w*|stream\w*|gam\w+|post\w*)\b"),
                ("edit", "edit", r"\b(edit\w*|film\w*|record\w*|thumbnails?|cut|shoot\w*|hours)\b"),
                ("studio", "studio", r"\b(podcasts?|talk\w*|interviews?|voice|mic|sing\w*|music)\b"),
                ("boardroom", "board", r"\b(billions?|millions?|dollars?|brand\w*|deals?|earn\w*|business|sold|sales)\b")],
    "space": [("station", "", r"\b(station|space|orbit\w*|crew|float\w*|weightless\w*|fly|flew|flight|launch\w*|rocket\w*|days?|stay\w*)\b"),
              ("lab", "lab", r"\b(experiments?|stud(?:y|ies|ied)|science|scientists?|research\w*|bod(?:y|ies)|twins?|compar\w*|test\w*|samples?|bones?|data|health)\b"),
              ("boardroom", "board", r"\b(billions?|millions?|dollars?|mission\w*|record\w*|land\w*|return\w*|earth|honou?rs?|medals?)\b")],
    "default": [("home", "", r"\b(home|family|house|life|story|began|born)\b"),
                ("boardroom", "board", r"\b(billions?|millions?|dollars?|deals?|business|company|worth|earn\w*)\b"),
                ("press", "press", r"\b(award\w*|famous|fans?|media|interviews?|won|record\w*)\b")],
}
# Dec 10 (Oprah: navy / dark-red zones at 0.25-0.5 light, her face luma 17-38 in the stills): ONE table, the renderer's own zone light strength (sets.ts ZONE_LIGHT[kind][2]; tests/test_live_places.py keeps them equal).
# Every zone keeps >= 0.9 so a face stays readable: a zone differs by its decor, palette and a light TINT, not by how dark it is. Home room / pitch = 1.0
ZONE_LIGHT = {"mirror": 1.0, "studio": 0.9, "bus": 0.9, "gym": 1.0, "press": 0.95, "board": 0.9, "lab": 0.95, "edit": 0.9, "field": 1.0}
FACE_LIGHT_K = 0.8        # calibrated on cloud run 48673008693 (home zone, strength 1.0): the median face luma = 0.8 x the skin colour's luma (Oprah #8a5a3c: 65-90 of 101; strength 0.3 -> 17-34, 0.5 -> 25-50)
ZONE_COLOUR_MIN_LUMA = 70.0      # a zone's main / accent colour is lifted until its luma reaches this (dark brand colours keep their hue, not their darkness)
FACE_ZONE_MIN = 52.0      # = quality_gates.FACE_ZONE_MIN (gate minimum 42 + margin; a test keeps them equal): a zone predicted under this is never chosen. Dec 11 (cloud 48730028237): 48 -> 52, a dark-skin face measures up to +-20% around the model


def skin_luma(skin) -> float:
    c = str(skin or "").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return 160.0
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return 0.3 * r + 0.59 * g + 0.11 * b


# Dec 10 (Oprah, run 48707446678): the renderer lerps the key / fill lights toward the zone tint (sets.ts ZONE_LIGHT [tint, weight, strength]); a blue tint takes red out of a brown face. Same tints here (a test keeps them equal).
ZONE_TINT = {"mirror": ("#ff9fb8", 0.4), "studio": ("#ffd08a", 0.3), "bus": ("#9fe8d8", 0.3), "gym": ("#f0f6ff", 0.3), "press": ("#ffc4a0", 0.3), "field": ("#fff2c0", 0.3), "board": ("#ffffff", 0.0), "lab": ("#f4f8ff", 0.3), "edit": ("#c8ecc8", 0.3)}


def tint_factor(skin, kind) -> float:
    """luma of the skin under the zone's tinted light / luma of the skin under white light (1.0 for the home room and untinted zones)"""
    t = ZONE_TINT.get(str(kind or ""))
    c = str(skin or "").lstrip("#")
    if not t or not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return 1.0
    tc = t[0].lstrip("#")
    w = t[1]
    m = [(1 - w) + w * int(tc[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    base = 0.3 * r + 0.59 * g + 0.11 * b
    return (0.3 * r * m[0] + 0.59 * g * m[1] + 0.11 * b * m[2]) / base if base else 1.0


# Dec 11 (LIVE round 4, taylor 1 / 4 / 10: grey-violet heads): the renderer's grade multiplies the WHOLE picture by a zone mood (Ah.tsx ZONE_MOOD) and its key light has a zone colour (Ah.tsx ZONE_KEY); the old studio / press / edit moods and keys were blue and
# turned skin grey (a light skin x [0.62, 0.74, 1.1] = hue 230, saturation 0.17). Same tables as Ah.tsx (a test keeps them equal); skin_under_zone predicts the head colour the gate's head_grey reads.
ZONE_MOOD = {"mirror": (1.18, 0.98, 1.04), "studio": (1.04, 0.9, 0.8), "bus": (1.15, 0.9, 0.66), "gym": (0.98, 1.0, 0.96), "press": (1.12, 0.9, 0.84), "field": (0.98, 1.06, 0.9), "board": (1.0, 1.0, 1.0), "lab": (0.98, 1.0, 1.0), "edit": (0.98, 0.98, 0.9)}
ZONE_KEY = {"mirror": ("#ffb4c4", 0.62), "studio": ("#ffc070", 0.45), "bus": ("#ff9c40", 0.38), "gym": ("#f4f8ff", 0.7), "press": ("#ffb48a", 0.5), "field": ("#fff4d0", 0.85), "board": ("#ffffff", 0.7), "lab": ("#eef6ff", 0.7), "edit": ("#c8f0c8", 0.4)}
HEAD_SAT_MIN = 0.22       # = quality_gates.GREY_SAT_MIN + margin: a zone whose predicted skin saturation is under this is not skin-safe


def skin_under_zone(skin, kind) -> tuple[float, float]:
    """(saturation 0-1, hue in degrees) of a skin colour under the zone's mood (grade multiply) and key light (weight 0.3): what the head reads as in a still of that zone (the gate's head_grey is the truth)"""
    c = str(skin or "").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return 0.4, 30.0
    rgb = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    mood = ZONE_MOOD.get(str(kind or ""), (1.0, 1.0, 1.0))
    key = ZONE_KEY.get(str(kind or ""))
    kc = [int(key[0].lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)] if key else [1.0, 1.0, 1.0]
    out = [min(1.0, rgb[i] * mood[i] * (0.7 + 0.3 * kc[i])) for i in range(3)]
    import colorsys
    h, s_, _ = colorsys.rgb_to_hsv(*out)
    return s_, h * 360


def mood_factor(skin, kind) -> float:
    """luma of the skin after the zone's colour grade / luma of the skin graded by nothing"""
    m = ZONE_MOOD.get(str(kind or ""))
    c = str(skin or "").lstrip("#")
    if not m or not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return 1.0
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    base = 0.3 * r + 0.59 * g + 0.11 * b
    return (0.3 * r * m[0] + 0.59 * g * m[1] + 0.11 * b * m[2]) / base if base else 1.0


def face_k(skin) -> float:
    """the share of the skin colour's luma the median face core keeps under the home light. Dec 11, measured on the 4 stills sets of cloud 48730028237 (zone model incl. grade): dark skins (luma ~101) keep 0.64-0.72 of it (the outline / eye / shade pixels pull the median down), light skins 0.85-1.07"""
    lu = skin_luma(skin)
    return 0.64 if lu <= 105 else 0.85 if lu >= 150 else 0.64 + (lu - 105) / 45 * 0.21


def zone_face_luma(skin, kind: str | None) -> float:
    """predicted median luma of the hero's face in a zone: skin luma x face_k x the zone's light strength x the tint of its light x the zone's colour grade (the plan rule zone_face_dark and toon.live_zone_allows use it; the gate's face_dark is the truth)"""
    return skin_luma(skin) * face_k(skin) * ZONE_LIGHT.get(str(kind or ""), 1.0) * tint_factor(skin, kind) * mood_factor(skin, kind)


def refresh_zone_faces(plan: dict | None, shots: list | None) -> None:
    """Dec 11: a props file stores each zone's predicted face luma ("face") from the model of the day it was planned; recompute it with today's model (the hero's skin from the first shot) so a gate / search run never reads a stale prediction"""
    skin = next((str(((c.get("look") or {}).get("skin")) or "") for s in (shots or []) for c in (s.get("chars") or []) if (c.get("look") or {}).get("skin")), "")
    if not skin or not isinstance(plan, dict):
        return
    for z in plan.get("live_zones") or []:
        if z.get("kind"):
            z["face"] = round(zone_face_luma(skin, z["kind"]), 1)


# sport -> the real floor material of the field zone: (kind of floor, colour A, colour B). Never a football-green pitch for a basketball player
SPORT_FLOOR = {"basketball": ("wood", "#c99a5b", "#bc8d4f"), "tennis": ("hard", "#3a6fb5", "#3366a8"), "hockey": ("ice", "#e6f1f8", "#d9e8f2"), "track": ("tartan", "#c4502f", "#b84628"),
               "boxing": ("canvas", "#d8d4c8", "#cbc7ba"), "gymnastics": ("canvas", "#3a63b8", "#335aa8"), "swim": ("tile", "#9ad4ee", "#8bc8e6")}
GRASS = ("grass", "#3fa24f", "#3a9a4a")      # soccer / nfl / baseball / golf / anything else


def sport_floor(sport: str | None) -> tuple:
    return SPORT_FLOOR.get(str(sport or ""), GRASS)


ZONE_KINDS = ("mirror", "studio", "bus", "gym", "press", "field", "board", "lab", "edit")


def zone_palette(kind: str, main: str, acc: str, sport: str | None = None) -> dict:
    """the theme overrides of a zone: its walls / floor / ceiling in HIS colours (main / accent) but a clearly different light + hue family from the home room, so two zones never share a background.
    Dec 10 (Oprah): no zone is near-black any more (walls >= ~85 luma, floors >= ~70): a dark face on a dark wall was lost; the mood comes from hue + the light tint, not from darkness. The field floor is the REAL material of the hero's sport (sport_floor)."""
    if kind == "mirror":     # warm peach walls (a touch of his colour) over a rich brown wood floor with a rose rug, gold trim: nothing like the purple stage and its pale floor
        return {"wall": mix("#ffd9c9", main, 0.16), "trim": mix(acc, "#000000", 0.3), "wood": mix(acc, "#000000", 0.55), "stripe": acc, "floorA": mix("#7b5236", acc, 0.15), "floorB": mix("#68422b", acc, 0.15), "planks": 9,
                "rug": mix("#a8456a", main, 0.25), "rug2": mix("#c9708f", acc, 0.2), "ceil": "#fff4ec", "plant2": acc}
    if kind == "studio":     # ochre / mustard walls and a tobacco carpet with his accent as the colour (gold strips, gold knobs); the foam panels are the dark part, the room is not
        return {"wall": mix("#b08a3c", main, 0.08), "trim": "#3a2e24", "wood": "#4a3a2c", "stripe": mix(acc, "#000000", 0.2), "floorA": "#8a6a44", "floorB": "#7a5c3a", "planks": 4,
                "rug": "#c9a45a", "rug2": mix(acc, "#000000", 0.3), "ceil": "#6e5a34", "plant2": acc}
    if kind == "bus":        # deep teal-green interior, a pale runner
        return {"wall": mix("#2f9080", acc, 0.1), "trim": mix(acc, "#000000", 0.55), "wood": mix(acc, "#000000", 0.6), "stripe": mix(main, "#000000", 0.2), "floorA": "#5d7a74", "floorB": "#516c66", "planks": 3,
                "rug": mix(main, "#000000", 0.2), "rug2": acc, "ceil": mix("#e8e0d0", acc, 0.1), "plant2": acc}
    if kind == "gym":
        return {"wall": mix("#e6edf7", main, 0.06), "trim": "#2b2f38", "wood": "#2b2f38", "stripe": main, "floorA": "#a9b6c9", "floorB": "#9dabbf", "planks": 12, "rug": main, "rug2": acc, "ceil": "#e8ebef", "plant2": acc}
    if kind == "press":      # press room / premiere: a magenta-purple backdrop with a touch of his colour, a mauve carpet
        return {"wall": mix("#a050b8", main, 0.2), "trim": mix(acc, "#000000", 0.4), "wood": "#3a2e58", "stripe": acc, "floorA": mix("#9a7aae", main, 0.1), "floorB": mix("#8d6ea2", main, 0.1), "planks": 6, "rug": main, "rug2": acc, "ceil": "#6a4a8a", "plant2": acc}
    if kind == "field":      # the real floor of his sport (wood for basketball, hard court / ice / tartan / grass ...), a lighter wall behind it
        _, fa, fb = sport_floor(sport)
        return {"wall": mix("#5a74b0", main, 0.2), "trim": main, "wood": mix(main, "#000000", 0.5), "stripe": acc, "floorA": fa, "floorB": fb, "planks": 2, "rug": fa, "rug2": fb, "ceil": "#9fb4cc", "plant2": acc, "sport": str(sport or "")}
    if kind == "board":
        return {"wall": mix("#e6eaf0", main, 0.18), "trim": mix(main, "#000000", 0.4), "wood": mix(main, "#000000", 0.5), "stripe": acc, "floorA": "#b08a62", "floorB": "#a07c56", "planks": 7, "rug": mix(main, "#ffffff", 0.2), "rug2": acc, "ceil": "#f4f6f8", "plant2": acc}
    if kind == "lab":
        return {"wall": mix("#eef2f6", acc, 0.12), "trim": "#7a8494", "wood": "#5a6270", "stripe": acc, "floorA": "#c9ced6", "floorB": "#b8bec8", "planks": 10, "rug": mix(main, "#ffffff", 0.5), "rug2": acc, "ceil": "#ffffff", "plant2": acc}
    if kind == "edit":       # edit bay / streaming room: indigo-blue walls and a blue-grey floor, the monitors glow on it
        return {"wall": mix("#4a60c4", main, 0.08), "trim": "#26304a", "wood": "#34405a", "stripe": acc, "floorA": "#5a6a98", "floorB": "#505f8c", "planks": 6, "rug": mix(main, "#ffffff", 0.1), "rug2": mix(acc, "#ffffff", 0.2), "ceil": "#3c4878", "plant2": acc}
    return {}


LIVE_SPARE_HITS = 3      # a spare kind needs this many DIFFERENT words of its table in the script
LIVE_ZONES_MAX = 6      # Dec 11: a hero's place track = his own 3-4 zones + spare zones up to this many (more distinct places = fewer look-alike shots)
LIVE_SPARE_KINDS = ("press", "studio", "mirror", "edit")      # (candidates only, rooms any person has: a kind joins a hero's world when his script's lines say its words; never a boardroom / lab / bus / gym by money words alone)


def _script_lines(script: dict):
    """every line / sentence string of a script (scenes, hook, outro ...), for the zone-fit words check"""
    if isinstance(script, dict):
        for k, v in script.items():
            if k in ("brand", "theme"):
                continue
            yield from _script_lines(v)
    elif isinstance(script, list):
        for v in script:
            yield from _script_lines(v)
    elif isinstance(script, str):
        yield script


def live_zones(script: dict, field: str, theme: dict, skin: str | None = None, sport: str | None = None) -> list[dict]:
    """the person's place track: [{"id", "kind", "rx", "theme"}] (the first is his home room). The script's own brand.zones [{"kind", "id", "words"}] win (written by the script writer from his story);
    else the table above for his field. theme = the home theme (carries main / accent / variant): a zone's theme = the home theme + the zone's palette + zone = kind."""
    rows = LIVE_ZONES.get(field) or LIVE_ZONES["default"]
    own = [z for z in ((script.get("brand") or {}).get("zones") or []) if isinstance(z, dict) and z.get("kind") in ZONE_KINDS]
    if len(own) >= 2:
        rows = [(rows[0][0], "", rows[0][2])] + [(str(z.get("id") or z["kind"]), z["kind"], str(z.get("words") or next((r[2] for r in rows if r[1] == z["kind"]), r"\b$^"))) for z in own[:3]]
    main, acc, v0 = str(theme.get("main") or "#7a4ab0"), str(theme.get("accent") or "#f0c36a"), int(theme.get("variant") or 0)
    brand = [str(c) for c in (((script.get("brand") or {}).get("colors")) or []) if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))]
    if skin_luma(acc) < ZONE_COLOUR_MIN_LUMA:      # Dec 10 (Oprah: navy #1f2a44 accent on the stripes / banners / stands of every zone): a zone uses the brightest colour of HIS brand palette (her gold), else a lightened accent
        acc = next((c for c in sorted(brand, key=skin_luma, reverse=True) if skin_luma(c) >= ZONE_COLOUR_MIN_LUMA), mix(acc, "#ffffff", 0.55))
    if skin_luma(main) < ZONE_COLOUR_MIN_LUMA:      # a near-black main colour (Jokic navy, NVIDIA black) is lifted for the zones' walls / stands / rugs so the person is not on a black background
        main = mix(main, "#ffffff", 0.3)
    home_theme, theme = theme, {**theme, "main": main, "accent": acc}      # (the home room keeps its own theme)
    out = []
    for i, (zid, kind, rx) in enumerate(rows[:4]):
        out.append({"id": zid, "kind": kind, "rx": rx, "theme": {**theme, **zone_palette(kind, main, acc, sport), "zone": kind, "kit": "" if kind else theme.get("kit", ""), "variant": (v0 + i) % VARIANTS} if kind else dict(home_theme)})
        if kind and skin:
            out[-1]["head"] = [round(v, 2) for v in skin_under_zone(skin, kind)]      # Dec 11: the predicted head saturation + hue (toon.live_zone_allows refuses a zone that turns skin grey / violet)
            out[-1]["face"] = round(zone_face_luma(skin, kind), 1)      # Dec 10: the predicted face luma in this zone (toon.live_zone_allows refuses a zone under FACE_ZONE_MIN)
    # Dec 11 (L3, repeated_shot 12 fails: 4 zones for 19 shots = every place 4-5 times): SPARE zones, only ever parts of HIS OWN world (Sam: every person in their own place, every shot shows what the line says):
    # (1) a kind of room his story really talks about (the kind's own words, from the LIVE_ZONES tables, appear in the script's lines) that his field's table does not list yet, face-lit, never the outdoor field;
    # (2) CORNERS of his existing rooms: the same kind and kit, another layout variant (other wall / bench / floor pattern / centrepiece side). The line-to-place track never picks a spare (rx never matches);
    # the planner (toon.live_look_slots / live_levers) moves shots there so no place hosts more shots than it has distinct tones + layouts.
    words = " ".join(str(v) for v in _script_lines(script))
    have = {z["kind"] for z in out}
    kind_rx = {r[1]: r[2] for rr in LIVE_ZONES.values() for r in rr if r[1]}
    for kind in LIVE_SPARE_KINDS:
        if len(out) >= LIVE_ZONES_MAX:
            break
        if kind in have or kind not in kind_rx or len(set(m.lower() for m in re.findall(kind_rx[kind], words, re.I))) < LIVE_SPARE_HITS or (skin and zone_face_luma(skin, kind) < FACE_ZONE_MIN):
            continue
        have.add(kind)
        row = {"id": "alt_" + kind, "kind": kind, "rx": r"\b$^", "theme": {**theme, **zone_palette(kind, main, acc, sport), "zone": kind, "kit": "", "variant": (v0 + len(out)) % VARIANTS}, "spare": True}
        if skin:
            row["face"] = round(zone_face_luma(skin, kind), 1)
        out.append(row)
    base_n, k = len(out), 0
    while len(out) < LIVE_ZONES_MAX and k < 2 * base_n:      # corners, his real rooms first (home last-but-not-least: the brand room stays the first)
        src = out[(k % base_n)]
        k += 1
        if src.get("spare") and src.get("corner"):
            continue
        row = {**src, "id": src["id"] + "_corner", "rx": r"\b$^", "spare": True, "corner": src["id"], "theme": {**src["theme"], "corner": True, "variant": (int(src["theme"].get("variant") or 0) + 1 + k // base_n) % VARIANTS}}
        out.append(row)
    return out


# Dec 3 LIVE round 2: acts that really MOVE the hero with his room's piece; anything else (stand / emotes) fails lint and is replaced by the planner
# Dec 4: parts the LIBRARY has for things a line names. A line that names one of these WITHOUT its part is a lint FAIL that lists the missing part (never a generic box):
# the routine then adds the part as a procedural piece + act (content/ROUTINE.md "missing parts"). part -> the act that uses it
LIVE_PARTS = {"ocean_cleanup": "clean_ocean", "water_well": "pump_well", "tree_planting": "plant_tree", "rocket_launch": "launch_rocket"}      # Dec 12 (L32): the rocket part exists (acts/live3.ts launch_rocket: a launch console with a rocket that lifts off)
LIVE_NEEDS = [(r"\b(ocean|oceans|sea|seas|trash|plastic|beach)\b", "ocean_cleanup"), (r"\b(water|well|wells)\b", "water_well"), (r"\btrees?\b|\bforest", "tree_planting"),
              (r"\b(rocket|spaceship|satellite)\b", "rocket_launch"), (r"\b(school|classroom|teacher)\b", "school_room"), (r"\b(hospital|doctor|surgery)\b", "hospital_room"),
              (r"\b(food bank|meal|meals|feed|feeding)\b", "food_bank"), (r"\b(house|houses|home)\b", "house_build")]
LIVE_BOXY = r"\b(box|boxes|crate|crates|package|packages|parcel|deliver|delivers|delivered|ship|ships|shipping|warehouse)\b"
# Dec 12 (L32): ONE act list for LIVE. A candidate act is usable when it is APPROVED (toon/src/videos/afterhour/acts/approved.json "approved", or "live_approved" = the LIVE-room hands-on acts of acts/live2.ts, measured moving)
# or a build-format room act (LIVE_CORE, the BUILD registry). lint (script acts), plan_check (act_not_approved), the planner pools (toon.live_*) and the gate rule hero_idle_act all read LIVE_ACTION_ACTS, and the one line of WRITER_GUIDE section 12 is
# generated from it (tests/test_live_l32.py): no act is lint-legal but unapproved, none approved but called non-moving.
LIVE_CORE = ("clean_ocean", "pump_well", "plant_tree", "bump_screen", "sign_at_desk", "slap_card", "raise_trophy", "carry_box", "watch_counter", "point_map", "type_code", "mocap_suit", "hand_disc", "open_door")
LIVE_CANDIDATE_ACTS = ("clean_ocean", "pump_well", "plant_tree", "bump_screen", "sign_at_desk", "slap_card", "raise_trophy", "count_cash", "sign_contract", "handshake_deal", "carry_box", "watch_counter", "point_map",
                       "type_code", "code_screens", "gaming", "guitar", "sing_stage", "post_video", "mocap_suit", "hand_disc", "stack_boxes", "laptop_chart", "paint_banner", "stamp_papers", "sort_records", "build_model", "dribble", "shoot", "layup", "dunk",
                       "tennis_forehand", "tennis_backhand", "tennis_serve", "soccer_dribble", "kick", "header", "football_catch", "qb_throw", "golf_putt", "golf_swing",
                       "hockey_shot", "boxing_combo", "sprint", "lift_weights", "build_tools", "open_door",
                       "trophy_lift", "sprint_finish", "punch", "swim", "gym_flip", "hockey_skate", "touchdown", "bat_swing", "pitch", "throw_cash",
                       "launch_rocket", "space_float", "space_experiment", "spacewalk")


def _approved_json() -> dict:
    try:
        return _json0.loads((_Path0(__file__).resolve().parent.parent / "toon/src/videos/afterhour/acts/approved.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def live_usable_acts() -> frozenset:
    """approved (acts/approved.json) + live_approved (the LIVE-room acts) + the build-format room acts"""
    d = _approved_json()
    return frozenset(d.get("approved", [])) | frozenset(d.get("live_approved", [])) | frozenset(LIVE_CORE)


LIVE_MOVING_ACTS = tuple(a for a in dict.fromkeys(LIVE_CANDIDATE_ACTS) if a in live_usable_acts())


# Dec 10 (Sam, Messi sheet): nobody is ever idle, and a desk never stands on a pitch.
# LIVE_PASSIVE_ACTS look like standing in the picture (a wind-up behind a wall screen, a stare at a counter): never planned for the hero.
# LIVE_ACTION_ACTS = the acts a hero shot may play (his body does something the whole time). INDOOR_ACTS need a room (desk / board / screen / counter), never a field zone.
LIVE_PASSIVE_ACTS = ("bump_screen", "watch_counter")
# Dec 11 (L16, Sam, taylor 8 / oprah 8-10 / messi 4: a big head with both arms up = a random emote): an EMOTE is never a hero act for a line. home_cheer is only the closing shot back home after a trip
# (toon.ah_build puts it there; quality_gates.check_hero_acts lets it stand only after a trip shot)
LIVE_EMOTE_ACTS = ("home_cheer",)
LIVE_ACTION_ACTS = tuple(a for a in LIVE_MOVING_ACTS if a not in LIVE_PASSIVE_ACTS)      # (Dec 12 L32: trophy_lift (lifts a trophy = an object interaction) is in the one list; goal_celebrate is an emote with no object and is not)
INDOOR_ACTS = ("sign_at_desk", "sign_contract", "type_code", "code_screens", "slap_card", "handshake_deal", "hand_over", "pay_counter", "post_video", "gaming", "mocap_suit", "hand_disc", "point_map", "stack_boxes", "laptop_chart", "paint_banner", "stamp_papers", "sort_records", "build_model", "launch_rocket", "space_float", "space_experiment", "spacewalk")
OUTDOOR_ZONE_KINDS = ("field",)
LIVE_REPEAT_WINDOW = 12      # two non-insert hero shots within this many shots never share (act, zone) unless they are cuts of ONE line (a run of the same act)
OUTDOOR_SETS = ("pitch", "court", "gridiron", "diamond", "tennis", "golf", "rink", "track", "pool", "quay", "farm", "beach", "town", "street", "oldtown")
# the acts that can stand in for another one on a different line / in a different room: his own work first (performance), then behind-the-scenes acts
LIVE_NEW_POOL = ("laptop_chart", "paint_banner", "stamp_papers")      # Dec 11 (L23): the six hands-on work acts (acts/live2.ts) are in every field's pool, after its own work; live_act_fits_line says which lines each answers
LIVE_SPACE_ACTS = ("space_experiment", "space_float", "spacewalk", "launch_rocket")      # Dec 12 (L32): the space station's own hands-on acts (acts/live3.ts); toon.live_act_fits_line says which lines each answers
LIVE_ALT_ACTS = {"space": LIVE_SPACE_ACTS + ("type_code", "sign_at_desk", "count_cash", "raise_trophy") + LIVE_NEW_POOL,
                 "music": ("sing_stage", "guitar", "count_cash", "raise_trophy", "sign_at_desk") + LIVE_NEW_POOL,
                 "creator": ("post_video", "sign_at_desk", "count_cash", "raise_trophy", "gaming") + LIVE_NEW_POOL,
                 "tech": ("type_code", "sign_at_desk", "count_cash", "raise_trophy", "code_screens") + LIVE_NEW_POOL,
                 "film": ("post_video", "sign_at_desk", "count_cash", "raise_trophy") + LIVE_NEW_POOL,
                 "default": ("sign_at_desk", "count_cash", "raise_trophy", "carry_box", "slap_card") + LIVE_NEW_POOL}
# what a line says -> the act (first match wins); "SPORT" = the hero's own sport act, "OWN" = his field's own work act
LIVE_LINE_ACTS = [(r"\b(sign\w*|contract|deal|agree\w*|join\w*|offer\w*|draft\w*)\b", "sign_at_desk"),
                  (r"\b(trophy|trophies|won|wins?|winning|champion\w*|titles?|cups?|awards?|medals?|mvp|crown\w*|grammys?|oscars?|records?)\b", "raise_trophy"),
                  (r"\b(paid|pays?|earn\w*|made|million|billion|dollars?|cash|money|salary|worth|sales?)\b", "count_cash"),
                  (r"\b(goals?|scor\w*|shoot\w*|shots?|kick\w*|points?|penalt\w*|dribbl\w*|jugg\w*|passes|train\w*|practi[cs]\w*|match\w*|games?|play\w*)\b", "SPORT"),
                  (r"\b(cit(?:y|ies)|countr(?:y|ies)|continents?|states|nations?|worldwide|across the (?:world|globe)|around the (?:world|globe)|stadiums?|venues?|towns?|capitals?|map|route)\b", "point_map"),      # Dec 11 (L16): a place line pins the places on a map (taylor 8-10: "149 shows in 51 cities" was a cheer)
                  (r"\b(rated|ranked?|rankings?|#1|number one|last[- ]place|top[- ]ranked)\b", "slap_card"),      # a ranking line: his name card slapped on the ranking board
                  (r"\b(movies?|films?|roles?|act(?:or|ress|ing)|motion|animat\w*|scenes?|stunts?|cast|director)\b", "mocap_suit"),      # Dec 11 (L16): the mocap suit answers a line about acting / animation, not a talk show
                  (r"\b(sing\w*|sang|songs?|concerts?|perform\w*|stage|tours?|shows?|crowds?|fans?|dance\w*|album\w*|records?)\b", "OWN"),
                  (r"\b(writ\w+|wrote|notes?|lyrics?|letters?|desk)\b", "sign_at_desk")]


def live_theme_text(script: dict, row) -> dict:
    """the plain-text strings of his room: team / company (brand name), his surname, his number (brand block "number" first)"""
    b = script.get("brand") if isinstance(script.get("brand"), dict) else {}
    num = str(b.get("number") or (script.get("hero") or {}).get("number") or "")
    nm = str(script.get("name_card") or script.get("company") or "").replace("You are ", "").strip().split(" ")
    return {"team": str(row[0] if row else script.get("company") or "").upper()[:24], "name": (nm[-1] if nm else "").upper()[:10], "num": num}


# ---- Dec 3 kit ledger: a reused room must never look the same twice in a row ----
import json as _json
from pathlib import Path as _Path

LEDGER_PATH = _Path(__file__).resolve().parent.parent / "content" / "kit_ledger.json"
VARIANTS = 5          # real layout variants per kit (sets.ts buildroom: arrangement / bench / floor pattern / ceiling / centrepiece side)


def _sid(e: dict) -> int:
    return int(re.sub(r"\D", "", str(e.get("script_id", "0"))) or 0)


def ledger_load(path=None) -> list:
    try:
        d = _json.loads(_Path(path or LEDGER_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return d if isinstance(d, list) else d.get("entries", [])


def ledger_save(entries: list, path=None) -> None:
    _Path(path or LEDGER_PATH).write_text(_json.dumps(sorted(entries, key=_sid), indent=2) + "\n", encoding="utf-8")


def pick_variant(kit: str, brand: str, script_id, ledger: list | None = None, n: int = VARIANTS) -> int:
    """This script's own entry wins; a brand that used this kit before keeps ITS variant (the Knicks room stays the Knicks room); otherwise a variant
    different from the kit's LAST used one (and from the next scripts' one, by script id order), least used first."""
    led = ledger_load() if ledger is None else ledger
    sid, brand = _sid({"script_id": script_id}), str(brand).upper()
    for e in led:
        if _sid(e) == sid and e.get("kit") == kit:
            return int(e["variant"]) % n
    for e in led:
        if e.get("kit") == kit and str(e.get("brand", "")).upper() == brand:
            return int(e["variant"]) % n
    used = sorted([e for e in led if e.get("kit") == kit], key=_sid)
    before = [e for e in used if _sid(e) < sid]
    after = [e for e in used if _sid(e) > sid]
    avoid = set()
    if before:
        avoid.add(int(before[-1]["variant"]) % n)
    if after:
        avoid.add(int(after[0]["variant"]) % n)
    counts = {v: sum(1 for e in used if int(e["variant"]) % n == v) for v in range(n)}
    return min((v for v in range(n) if v not in avoid), key=lambda v: (counts[v], v), default=0)


def ledger_record(kit: str, brand: str, script_id, ledger: list | None = None, path=None) -> list:
    """add (or keep) this script's entry; returns the new ledger (save it with ledger_save)"""
    led = list(ledger_load(path) if ledger is None else ledger)
    if not any(_sid(e) == _sid({"script_id": script_id}) and e.get("kit") == kit for e in led):
        led.append({"script_id": str(script_id), "brand": str(brand).upper(), "kit": kit, "variant": pick_variant(kit, brand, script_id, led)})
    return led


def ledger_check(ledger: list | None = None) -> list[str]:
    """HARD RULE: the same kit with the same variant never in two consecutive scripts (by script id) unless it is the same brand"""
    led = sorted(ledger_load() if ledger is None else ledger, key=_sid)
    err = []
    for kit in sorted({e.get("kit") for e in led}):
        seq = [e for e in led if e.get("kit") == kit]
        for a, b in zip(seq, seq[1:]):
            if a["variant"] == b["variant"] and str(a.get("brand", "")).upper() != str(b.get("brand", "")).upper():
                err.append(f"kit {kit}: scripts {a['script_id']} ({a.get('brand')}) and {b['script_id']} ({b.get('brand')}) use the same variant {a['variant']} back to back")
    return err


def brand_repeat(kit: str, brand: str, script_id, ledger: list | None = None) -> int:
    """how many scripts right before this one used this kit for this same brand (0 = none); > 0 means: new camera path + new props, so it is still not identical"""
    led = sorted(ledger_load() if ledger is None else ledger, key=_sid)
    sid, run = _sid({"script_id": script_id}), 0
    for e in reversed([e for e in led if e.get("kit") == kit and _sid(e) < sid]):
        if str(e.get("brand", "")).upper() != str(brand).upper():
            break
        run += 1
    return run
