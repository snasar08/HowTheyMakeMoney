"""Dec 3 HANDS-ON format (style 4, Zack D. Films look): close-ups where the hands are always busy doing the step, a mid-shot of the result every 2-3 shots,
one recurring person. The writer adds per-line tags {"step": <verb>, "hands": <object>} and ONE script-level "brand" block
{"name", "colors": ["#hex", ...], "props": [...], "wall_text": [...], "hq": "<place kind>"}; everything else is free code (this module):
  step verb + object -> the closest hand act (acts/hands.ts: pour, stack, tap, press, hide, open, write; never idle, never an emote)
  brand block (or a topic-derived fallback) -> the room, table, mat, banner text, deco props, the recurring person's look
Colours and plain-text names only: no logos, no mascots."""
from __future__ import annotations

import hashlib
import re

KINDS = ("pour", "stack", "tap", "press", "hide", "open", "write", "fold", "throw", "cook", "serve", "blend", "decorate", "plant")
ACT_PREFIX = "hand_"
CYCLE = (2, 3, 2)          # close-ups between two mid-shot results: 2, 3, 2, 2, 3 ...

# step verb -> act (first match wins; the object tag decides when the verb is generic)
_VERB = [("decorate", r"decorate|frost|sprinkle|garnish|icing|top\b"), ("plant", r"plant|sow|scoop|dig|seed|sprout|pat\b"), ("blend", r"blend|puree|whizz|whiz|pulse|liquefy"), ("throw", r"throw|toss|launch|fly|glide|hurl|test fly"), ("cook", r"cook|grill|toast|fry|flip|sizzle|melt|brown|bake|heat"), ("fold", r"fold|crease|bend|origami|flatten|unfold"), ("serve", r"serve|present|offer|enjoy|sip"), ("pour", r"pour|fill|drip|spill|brew|splash|refill|mix|stir"),
         ("tap", r"tap|swipe|pay|scan|insert|check ?out|touch|charge|buy|purchase"),
         ("press", r"press|push|click|dial|type|enter|order|call|choose|select|text|scroll|play|subscribe|log|sign in|punch|key"),
         ("hide", r"hide|pocket|slip|stash|sneak|tuck|keep|pocketing|conceal|bury|skim"),
         ("open", r"open|unbox|unwrap|peel|reveal|find|receive|unlock|discover|lift|release"),
         ("write", r"write|sign|note|jot|fill out|draw|mark|list|plan|label|total|add up|calculate|record|log|tally|split"),
         ("stack", r"stack|pile|collect|count|gather|add|combine|build|load|put|save|grow|multiply|earn|keep|take|grab|pass|hand|move|pay")]
_OBJ = [("pour", r"cup|glass|bottle|coffee|milk|water|juice|soda|tea|drink|jug|mug|oil"),
        ("tap", r"card|terminal|reader|tag"),
        ("press", r"button|keypad|phone|remote|controller|key|screen|app|atm"),
        ("write", r"pen|paper|receipt|bill|contract|form|list|notebook|check"),
        ("open", r"box|gift|package|parcel|envelope|crate|bag|case"),
        ("stack", r"coin|cash|money|penny|pennies|dollar|stack|chip|book|ticket"),
        ("decorate", r"cupcake|frosting|sprinkles|cherry"), ("plant", r"flowerpot|soil|seed|sprout")]
ITEM_RX = [("coin", r"coin|penny|pennies|cent|chip|token"), ("cash", r"cash|bill|money|dollar|note"), ("card", r"card|ticket|pass"),
           ("bread", r"bread|toast|bun"), ("cheese", r"cheese|slice"), ("paper", r"paper|sheet|page|plane"), ("book", r"book"), ("box", r"box|gift|package|crate|snack|popcorn")]
LIQUID = [("smoothie", "#e0607e"), ("milkshake", "#f3c9d6"), ("shake", "#f3c9d6"), ("chocolate", "#5a2e17"), ("cocoa", "#5a2e17"), ("honey", "#e8b923"), ("syrup", "#5a2e17"), ("milk", "#f4f1ea"), ("lemon", "#f2e04a"), ("water", "#7fd0ff"), ("juice", "#ff9f1c"), ("orange", "#ff9f1c"), ("soda", "#7a1e2d"), ("cola", "#4a2018"), ("tea", "#c98a2b"),
          ("coffee", "#6b3f1d"), ("oil", "#e8c23a")]
DECO = {"coffee": "mug", "mug": "mug", "cup": "cup", "plant": "plant", "coins": "jar", "coin": "jar", "jar": "jar", "cash": "jar", "book": "books", "books": "books", "popcorn": "bucket",
        "bucket": "bucket", "lamp": "lamp", "headphones": "headphones", "ticket": "ticket", "phone": "phone", "card": "phone", "snack": "bucket"}
# hq place kind -> (3D set, table style); a kind that already is a set name is used as it is
HQ = {"bank": ("boardroom", "wood"), "office": ("office", "wood"), "hq": ("office", "wood"), "headquarters": ("office", "wood"), "boardroom": ("boardroom", "wood"),
      "shop": ("store", "counter"), "store": ("store", "counter"), "market": ("store", "counter"), "cafe": ("diner", "counter"), "diner": ("diner", "counter"),
      "restaurant": ("diner", "counter"), "kitchen": ("kitchen", "counter"), "studio": ("studio", "wood"), "music": ("studio", "wood"), "cinema": ("arcade", "counter"),
      "theater": ("arcade", "counter"), "arcade": ("arcade", "counter"), "game": ("arcade", "counter"), "lab": ("lab", "bench"), "tech": ("lab", "bench"),
      "garage": ("garage", "bench"), "factory": ("factory", "bench"), "school": ("classroom", "wood"), "classroom": ("classroom", "wood"), "travel": ("station", "stone"),
      "fountain": ("oldtown", "stone"), "plaza": ("oldtown", "stone"), "town": ("town", "stone"), "street": ("town", "stone"), "port": ("port", "stone"), "park": ("themepark", "stone"),
      "mansion": ("mansion", "wood"), "gym": ("gym", "bench"), "showroom": ("showroom", "counter")}
TOPIC_HQ = [(r"coffee|cafe|café|tea\b|bakery|restaurant|diner|burger|pizza|snack", "cafe"), (r"movie|cinema|film|popcorn", "cinema"), (r"spotify|music|song|album|record label|stream", "music"),
            (r"game|gaming|console|xbox|playstation|nintendo|fortnite|arcade", "arcade"), (r"debit|credit|card|bank|visa|mastercard|fee|loan|interest|penny|coin|mint|money|cash", "bank"),
            (r"fountain|rome|trevi|plaza|travel|tourist", "fountain"), (r"phone|app|software|ai\b|chip|robot|tech|computer", "tech"), (r"car|tesla|truck|garage", "garage"),
            (r"school|class|teacher|student", "school"), (r"store|shop|retail|gift", "shop")]
PALETTES = [("#1f4e8c", "#f2b630"), ("#b8322a", "#f6e7c1"), ("#1d7a5b", "#f4d35e"), ("#5b3fa0", "#ffd166"), ("#d9822b", "#2b3a55"), ("#2a2f45", "#35e08a"), ("#0e7c86", "#ff7f50")]
SKINS = ["8d5524", "c68642", "e0ac69", "f1c27d", "a9743f", "6b4226", "ffdbac", "5c3a21"]
HAIRS = ["1a1a1a", "2a1d16", "5a3a1a", "3a2a1c", "0f0f0f", "7a4b22"]


def _h(txt: str) -> int:
    return int(hashlib.md5(txt.encode("utf-8")).hexdigest()[:8], 16)


def _hex(c: str | None, default: str) -> str:
    c = str(c or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", c):
        c = "".join(x * 2 for x in c)
    return "#" + c.lower() if re.fullmatch(r"[0-9a-fA-F]{6}", c) else default


def _rgb(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def _mix(a: str, b: str, k: float) -> str:
    x, y = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(x, y))


def _lum(c: str) -> float:
    r, g, b = _rgb(c)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def step_kind(step: str | None, obj: str | None) -> str:
    """The hand act a (step verb, object) pair plays. Verb first, the object when the verb is generic, `stack` otherwise: never idle."""
    sv, ob = (step or "").lower(), (obj or "").lower()
    for k, rx in _VERB:
        if k not in ("stack", "write") and re.search(r"\b(?:" + rx + r")", sv):
            return k
    for k, rx in _OBJ:
        if re.search(r"\b(?:" + rx + r")", ob):
            return k
    for k, rx in _VERB:
        if re.search(r"\b(?:" + rx + r")", sv):
            return k
    return "stack"


_THINGS: set | None = None
DETAILS = ("shelves", "screens", "posters", "neon", "window", "banner")
HQ_DETAILS = {"bank": ["screens", "posters"], "cafe": ["shelves", "window"], "cinema": ["posters", "neon"], "music": ["posters", "neon", "screens"], "arcade": ["neon", "screens"],
              "tech": ["screens", "shelves"], "fountain": ["window", "banner"], "office": ["screens", "posters"]}


def code_things() -> set:
    """Objects makeThing can draw without a model file (things3d.ts ThingName): the only names a brand block's centerpiece / props may use."""
    global _THINGS
    if _THINGS is None:
        from . import toon
        _THINGS = set(toon._ts_union("toon/src/videos/afterhour/things3d.ts", "ThingName"))
    return _THINGS


def hands_hq(script: dict) -> str:
    b = script.get("brand") if isinstance(script.get("brand"), dict) else {}
    hq = str(b.get("hq") or "").lower().strip()
    if hq:
        return hq
    topic = " ".join(str(script.get(k) or "") for k in ("company", "title", "name_sub")) + " " + " ".join(script.get("tags") or [])
    return next((h for rx, h in TOPIC_HQ if re.search(rx, topic.lower())), "office")


DRINK_VESSEL = [(r"lemonade|juice|smoothie|milkshake|shake\b|soda|cola|punch|iced|cold brew|squash|cordial|water\b", "glass"),
                (r"hot chocolate|cocoa|coffee|latte|mocha|soup|cider|chai|broth|porridge", "mug"),
                (r"\btea\b|espresso|cappuccino|matcha", "cup")]      # Dec 10 (hands2g: lemonade served in a teacup on a saucer): the vessel the DRINK is served in, not the word "cup" of "a cup of lemonade": cold drinks -> a glass, hot chocolate / coffee -> a mug, tea / espresso -> a cup on a saucer


def drink_vessel(text: str) -> str:
    """"glass" | "mug" | "cup" for the drink a line names ("" when it names none): lemonade / juice -> glass, hot chocolate -> mug, tea -> cup"""
    t = str(text or "").lower()
    best = (len(t) + 1, "")
    for rx, v in DRINK_VESSEL:
        m = re.search(rx, t)
        if m and m.start() < best[0]:
            best = (m.start(), v)
    return best[1]


def _vessel_of(script: dict) -> str:
    """Dec 10 (hands3: a mug of hot chocolate poured into a clear tumbler; hands2g: lemonade in a teacup): the vessel the recipe serves, by the DRINK the serve line (else the title) names: lemonade / juice -> glass, hot chocolate -> mug, tea -> cup; every pour fills THAT vessel, whatever its own line names."""
    serve, anyh = [], []
    for sc in script.get("scenes") or []:
        for t in (sc.get("toon") or []) if isinstance(sc, dict) else []:
            if isinstance(t, dict):
                (serve if str(t.get("step") or "") == "serve" else anyh).append(str(t.get("hands") or ""))
    for txt in serve + [str(script.get("title") or "")]:
        v = drink_vessel(txt)
        if v:
            return v
    for t in serve + anyh:
        m = re.search(r"\b(mug|cup)\b", t.lower())
        if m:
            return m.group(1)
    return ""

# Dec 11 (hands2h: tea boxes with a badge on the shelf behind a LEMONADE stand): the room's shelf / counter stock comes from the recipe's drink / food, never one fixed "tea shop" look
STOCK_RX = [(r"lemonade|\blemon(?!\s*(?:slice|wedge|juice))|squash|\bpunch\b", ["lemon", "pitcher", "sugar"]),      # H30: no bare "iced" here (iced coffee / iced tea are COFFEE / TEA stock): the drink the text names picks the stock
            (r"hot chocolate|cocoa", ["cocoa", "marshmallow", "mugs"]),
            (r"coffee|latte|espresso|mocha", ["coffee", "mugs", "sugar"]),
            (r"\btea\b|matcha|chai", ["teabox", "tin", "cups"]),
            (r"sandwich|toast|grilled cheese|bread", ["bread", "cheese", "butter"]),
            (r"paper plane|airplane|glider|origami", ["paper", "books"])]
STOCK_FALLBACK = ["pack"]                                                      # a topic with no recipe (debit tap, ...): the brand's own packs
STOCK_FOREIGN = {"teabox": r"\btea\b|matcha|chai", "tin": r"\btea\b|matcha|chai|cocoa|sugar|flour|coffee", "lemon": r"lemon|lime|juice|squash|punch|lemonade", "pitcher": r"lemonade|squash|punch|iced|pitcher|jug",
                 "cocoa": r"cocoa|chocolate", "marshmallow": r"cocoa|chocolate|marshmallow", "coffee": r"coffee|latte|espresso|mocha", "bread": r"sandwich|toast|bread|cheese", "cheese": r"sandwich|toast|bread|cheese|pizza"}


def _topic_text(script: dict) -> str:
    """what the recipe is about: title + the serve step's object first, then every hands object (the drink / food the steps name)"""
    parts = [str(script.get("title") or ""), str(script.get("company") or "")]
    for sc in script.get("scenes") or []:
        for t in (sc.get("toon") or []) if isinstance(sc, dict) else []:
            if isinstance(t, dict):
                parts.append(str(t.get("hands") or ""))
    return " ".join(parts).lower()


def shelf_stock(script: dict) -> list[str]:
    """the item kinds the room's shelves / counter hold: lemonade -> lemons, a pitcher, sugar; cocoa -> cocoa tins, marshmallows, mugs; tea -> tea boxes, tins, cups; (acts/hands.ts stockItem draws each)"""
    serve, rest = [], []
    for sc in script.get("scenes") or []:
        for t in (sc.get("toon") or []) if isinstance(sc, dict) else []:
            if isinstance(t, dict):
                (serve if str(t.get("step") or "") == "serve" else rest).append(str(t.get("hands") or ""))
    for txt in [str(script.get("title") or ""), " ".join(serve), str(script.get("company") or ""), " ".join(rest)]:      # the title / the served drink decide, so a lemon slice in a TEA does not stock a lemonade stand
        hit = next((list(k) for rx, k in STOCK_RX if re.search(rx, txt.lower())), None)
        if hit:
            return hit
    return list(STOCK_FALLBACK)


def stock_problem(stock: list, topic: str) -> str:
    """"" when every shelf item belongs to the topic, else the foreign item: a tea box on a lemonade stand's shelf"""
    t = str(topic or "").lower()
    for k in stock or []:
        rx = STOCK_FOREIGN.get(k)
        if rx and not re.search(rx, t):
            return f"shelf stock '{k}' has nothing to do with this topic ({t[:40]!r})"
    return ""


def hands_theme(script: dict) -> dict:
    """The topic's own look. Brand block from the script writer wins (name, colours, props, wall text, hq); a topic-derived fallback fills what is missing."""
    b = script.get("brand") if isinstance(script.get("brand"), dict) else {}
    slug = str(script.get("slug") or script.get("title") or "x")
    name = str(b.get("name") or script.get("company") or script.get("name_card") or slug).strip()
    pal = PALETTES[_h(name.lower()) % len(PALETTES)]
    cols = [_hex(c, "") for c in (b.get("colors") or []) if _hex(c, "")] or list(pal)
    prim, acc = cols[0], (cols[1] if len(cols) > 1 else _mix(cols[0], "#ffffff", 0.7))
    acc2 = cols[2] if len(cols) > 2 else ("#35e08a" if _lum(prim) < 0.6 else "#1d7a5b")
    hq = hands_hq(script)
    st, style = HQ.get(hq) or ((hq, "wood") if re.fullmatch(r"[a-z]+", hq) else ("office", "wood"))
    props = [DECO[p.lower()] for p in (b.get("props") or []) if str(p).lower() in DECO]
    if not props:
        props = {"cafe": ["mug", "plant"], "cinema": ["bucket", "ticket"], "music": ["headphones", "lamp"], "arcade": ["phone", "ticket"], "bank": ["jar", "plant"],
                 "tech": ["lamp", "phone"], "fountain": ["cup", "plant"]}.get(hq, ["mug", "plant"])
    things = [str(p).lower() for p in (b.get("props") or []) if str(p).lower() in code_things() and str(p).lower() not in ("coins", "cash")]
    cp = str(b.get("centerpiece") or "").lower().strip()
    cp = cp if cp in code_things() else (things[0] if things else "")
    det = [str(d).lower() for d in (b.get("hq_details") or []) if str(d).lower() in DETAILS]
    sd = _h(name.lower())
    if not det:
        base = HQ_DETAILS.get(hq, ["screens", "shelves"])
        det = [base[(sd >> 3) % len(base)]] + [d for d in DETAILS if d not in base[:1]][(sd >> 5) % 3: (sd >> 5) % 3 + 1]
    wall = [str(x) for x in (b.get("wall_text") or []) if str(x).strip()]
    text = (wall[0] if wall else name)[:22]
    vessel = _vessel_of(script)
    jug = any(re.search(r"\b(jug|pitcher)\b", str(sc.get("text") or sc.get("line") or sc.get("narration") or "").lower()) for sc in script.get("scenes") or [] if isinstance(sc, dict))      # the recipe builds the drink in a jug: its pours fill the jug until a line pours it into the cup
    sk = SKINS[_h(slug + "skin") % len(SKINS)]
    hero = {"skin": sk, "hair": ("short", "buzz", "curly", "long", "quiff")[_h(slug + "hair") % 5], "hair_color": HAIRS[_h(slug + "hc") % len(HAIRS)], "beard": "none",
            "outfit": ("hoodie", "tee")[_h(slug + "fit") % 2], "shirt": prim.lstrip("#"), "pants": "2b2f3a", "shoes": "f4f4f4", "chest": "", "trim": acc.lstrip("#"), "height": 1.0}
    return {"name": name, "set": st, "style": style, "table": _mix(prim, "#000000", 0.45), "top": _mix(acc, "#d9c9a8", 0.55) if style != "bench" else _mix("#e8ecf2", prim, 0.15),
            "mat": prim, "accent": acc, "accent2": acc2, "deco": props[:3], "text": text, "name": name[:24], "seed": sd % 100000, "centerpiece": cp, "details": det[:3], "props": [t for t in things if t != cp][:2], "walls": wall[:2], "vessel": vessel, "jug": jug, "stock": shelf_stock(script), "topic": _topic_text(script)[:160], "tcol": "#ffffff" if _lum(prim) < 0.62 else "#10131c", "hero": hero}


def item_of(obj: str, theme_item: str = "coin") -> str:
    o = (obj or "").lower()
    return next((k for k, rx in ITEM_RX if re.search(r"\b(?:" + rx + r")", o)), theme_item)


# ---- NO generic fallback: every (step, object) must have its own act AND its own object model (acts/hands.ts), else the plan / lint fails and lists the missing parts
MODELS = {"tap": r"card|phone|terminal|reader", "pour": r"coffee|milk|water|juice|soda|tea|butter|oil|cola|lemonade|cup|glass|bottle|mug|jug|honey|syrup|chocolate|cocoa|smoothie|shake|milkshake",
          "stack": r"coin|cash|money|bill|card|book|paper|sheet|bread|cheese|slice|toast", "press": r"keypad|button|key|pin|phone|screen|atm",
          "hide": r"cash|coin|card|money|bill", "open": r"box|gift|parcel|package|crate|envelope|bag|case",
          "write": r"paper|receipt|form|note|list|bill|check|contract|notebook|page|sheet", "fold": r"paper|sheet|plane|corner|wing|flap|edge",
          "throw": r"plane|airplane|glider", "cook": r"sandwich|bread|cheese|toast|butter", "serve": r"cup|mug|glass|tea|coffee|smoothie|shake|milkshake|lemonade|juice|cocoa|chocolate", "blend": r"blender|smoothie|shake|milkshake|puree|fruit|jar|mixture|ingredients",
          "decorate": r"cupcake|cake|frosting|icing|sprinkle|cherry|topping", "plant": r"pot|soil|seed|sprout|plant|dirt"}


def hands_missing(step: str | None, obj: str | None) -> str | None:
    """None when the line can be drawn; else what is missing (an act for the verb, or an object model for the act): the plan / lint fails with it (never a generic stand-in)."""
    sv, ob = (step or "").lower(), (obj or "").lower()
    kind = next((k for k, rx in _VERB if re.search(r"\b(?:" + rx + r")", sv)), None) or next((k for k, rx in _OBJ if re.search(r"\b(?:" + rx + r")", ob)), None)
    if kind is None:
        return f"no act for the step {step!r} ({obj!r}): build one in acts/hands.ts + hands.py _VERB"
    if kind not in MODELS:
        return None
    if not re.search(r"\b(?:" + MODELS[kind] + r")", ob):
        return f"act hand_{kind} has no model for the object {obj!r} (nothing is drawn for it): name one of {MODELS[kind].replace('|', ', ')} in the script's hands tag, or build the model in acts/hands.ts (item / body) and add it to hands.MODELS"
    return None


OBJ_SYN = {"note": r"write|written|time|jot|list|note|pad|paper", "tea": r"tea|brew|steep|cup", "water": r"water|pour|kettle|boil", "hot water": r"water|kettle|boil", "milk": r"milk|cream|splash", "cup": r"cup|mug|tea|coffee", "card": r"card|tap|pay", "cash": r"cash|money|bill|dollar|coins?"}


def object_named(obj: str | None, text: str | None) -> bool:
    """The hands object is something the line itself names (a word of it, a plural / synonym): an insert shows what its own line says (Dec 8)."""
    o, t = (obj or "").lower().strip(), (text or "").lower()
    if not o or not t:
        return True
    words = [w for w in re.findall(r"[a-z]+", o) if len(w) > 2 and w not in ("the", "and", "with", "for", "of")]
    if any(re.search(r"\b" + re.escape(w.rstrip("s")) + r"s?\b", t) for w in words):
        return True
    return any(re.search(r"\b(?:" + rx + r")", t) for k, rx in OBJ_SYN.items() if k in o)


# Dec 10 (hands2b / hands3b, repeated_shot "same object"): every ingredient is poured from ITS OWN package (acts/hands.ts pkgOf, same order): hot water kettle, milk carton, lemon juice squeeze bottle, water jug, honey bottle, syrup bottle, cocoa / sugar tin, lemonade glass pitcher
PKG_RX = [("pitcher", r"lemonade|squash|punch|\biced\b|\bcold (?:coffee|brew|tea)"), ("kettle", r"hot water|kettle|boil|\btea\b|coffee"), ("carton", r"milk|cream"), ("lemon", r"lemon|lime|orange juice|\bjuice\b"), ("syrup", r"syrup|sauce|chocolate|caramel|ketchup"), ("honey", r"honey|maple|sirup"),
          ("tin", r"cocoa|sugar|flour|salt|powder|spice|cinnamon"), ("jug", r"water|jug|pour")]
CAL_OBJ = {"kettle": "hot water", "jug": "water", "carton": "milk", "pitcher": "lemonade", "lemon": "lemon juice", "honey": "honey", "syrup": "chocolate syrup", "tin": "cocoa", "bottle": "oil"}


def pkg_of(obj: str | None) -> str:
    """the package an ingredient is poured from (the picture of the ingredient the line names)"""
    o = (obj or "").lower()
    return next((k for k, rx in PKG_RX if re.search(rx, o)), "bottle")


def target_of(line: str | None, theme: dict) -> str:
    """the vessel a pour fills: the jug / pitcher the recipe builds the drink in until a line pours it into the cup / mug; else the vessel the recipe serves (mug / cup)"""
    ln = (line or "").lower()
    if theme.get("jug") and not re.search(r"\b(cup|mug|glass)\b", ln):
        return "pitcher"
    return "mug" if (theme.get("vessel") or "mug") in ("mug", "cup") else "tumbler"


def liquid_of(obj: str, fallback: str = "#6b3f1d") -> str:
    o = (obj or "").lower()
    return next((c for w, c in LIQUID if w in o), fallback)


def act_for(sc: dict, theme: dict) -> dict:
    """{"kind": "hand_pour", "arg": {...theme + this line's object / number}} for one planned sentence."""
    kind = step_kind(sc.get("step"), sc.get("hands"))
    num = ""
    cd = sc.get("card") or {}
    if re.search(r"\d", str(cd.get("text", ""))):
        num = str(cd["text"])[:8]
    obj = str(sc.get("hands") or "")
    arg = {k: theme[k] for k in ("table", "top", "mat", "accent", "accent2", "deco", "style", "text", "tcol", "name", "seed", "centerpiece", "details", "props", "walls")}
    if theme.get("vessel"):
        arg["vessel"] = theme["vessel"]
    arg["stock"] = list(theme.get("stock") or STOCK_FALLBACK)
    arg["topic"] = str(theme.get("topic") or "")
    line = re.sub(r"\s+", " ", str(sc.get("text") or sc.get("line") or sc.get("narration") or "")).strip()[:140]
    arg.update(line=line, **({"reveal": "teabag"} if kind == "open" and re.search(r"tea ?bag", line, re.I) else {}))        # the sentence: the room keeps only props it names; a box that "takes out a tea bag" shows the bag coming out
    if kind == "pour":
        pk = pkg_of(obj)
        if pk == "kettle" and re.search(r"\b(?:cold|iced|chilled)\b", str(theme.get("topic") or "") + " " + line.lower()):      # H30 (cold262: pour coffee / pour cold coffee = the same hot kettle twice, repeated_shot "same object"): a COLD recipe never pours from the steaming kettle; its coffee comes from the water jug, the finished drink from the glass pitcher
            pk = "jug"
        arg.update(pkg=pk, target=target_of(line, theme))
    arg.update(skin="#" + str((theme.get("hero") or {}).get("skin") or "c68642").lstrip("#"), kit=KIT.get(kind, "parcel"), obj=obj[:24], step=str(sc.get("step") or "")[:20], item=item_of(obj, "cash" if theme.get("style") == "counter" else "coin"), liquid=liquid_of(obj), **({"num": num} if num else {}))
    return {"kind": ACT_PREFIX + kind, "arg": arg}


KIT = {"throw": "range", "cook": "bar", "serve": "bar", "blend": "bar", "decorate": "bar", "plant": "desk", "fold": "desk", "tap": "checkout", "pour": "bar", "press": "desk", "write": "desk", "stack": "parcel", "open": "parcel", "hide": "parcel"}   # the place that fits the step (acts/hands.ts stage)
CLOSE_VIEWS = ["acthIf", "acthIg", "acthIi", "acthIj", "acthIk", "acthIx", "acthIz", "acthIA", "acthID", "acthIE", "acthIF", "acthIG", "acthIH"]   # INSERT RIG cameras, all 25-45 degrees above the table (Dec 4, how Zack D. Films cuts): a tabletop insert, no head / ceiling / shoulders, two forearms enter from the bottom or a side edge of the frame
CLOSE_FALLBACK = ["acthIh", "acthIl", "acthIm", "acthIn", "acthIo", "acthIp", "acthIq", "acthIr", "acthIs", "acthIt", "acthIu", "acthIv"]   # steeper (45-73 deg) inserts: ONLY for an object no 25-45 degree camera can frame at >= 15% (a small flat thing such as a folded note)
CLOSE_MIN_LEGAL = 9      # fewer legal 25-45 degree cameras than this for an object: the legal steeper ones join (hands._views_for)
CLOSE_LOW = ["acthLa", "acthLb", "acthLc", "acthLd"]   # Dec 10 (tea12: every insert from the same 30-45 degree top view): side-on inserts 13-17 degrees above the table, the camera at table height (the room behind the work). Only when the object can be framed (close_ok) from them
MID_VIEWS = ["actmid", "actmidL", "actmidR", "actmidH", "actmidA", "actmidB", "actmidC", "actmidD", "actmidE", "actmidF", "actmidG", "actmidI", "actmidM", "actmidQ", "actmidN", "actmidNr", "actmidO", "actmidOr", "actmidP", "actmidPr", "actmidU", "actmidUr", "actmidV", "actmidVr", "actmidW", "actmidWr", "actmidX", "actmidXr", "actmidZ", "actmidZr", "actmidY", "actmidYr", "actmidK", "actmidKr"]                      # the person in the real kit with his face visible; consecutive mids differ by 25 degrees of azimuth or 0.8 m of height
WIDE_VIEWS = ["actwide", "actwideB", "actwideC", "actwideD", "actwideE", "actwideF", "actwideG"]   # the result of a throw: the whole room (plane trail, landing, tape measure): high, low side, three-quarter, follow
TOP_PITCH = (60.0, 85.0)                                                     # only for cameras named acthT* (none now: inserts are free)
MID_AZ, MID_DY = 25.0, 0.8
HERO_X = -0.4                                                                # the recurring person stands left of the work area (acts/hands.ts)
INS_ELEV = (25.0, 45.0)                                                      # an insert looks down at the object from 25-45 degrees above the table (a grazing low camera sees the front of everything; a steep one is a floor plan)
INS_AZ_APART = 25.0                                                          # consecutive inserts differ by >= 25 degrees of azimuth
INSERT_MIN = 0.15                                                            # the step object covers >= 15% of an insert frame (aim 25-45%: insert_scale)
FOOT = {"tap": (0.3, 0.18), "pour": (0.22, 0.17), "stack": (0.3, 0.1), "press": (0.2, 0.18), "hide": (0.27, 0.21), "open": (0.2, 0.18), "write": (0.26, 0.2), "fold": (0.13, 0.11), "throw": (0.16, 0.15), "cook": (0.4, 0.25), "serve": (0.28, 0.28), "blend": (0.26, 0.26), "decorate": (0.15, 0.15), "plant": (0.3, 0.17)}
HGT = {"open": 0.32, "cook": 0.1, "serve": 0.3, "blend": 0.46, "decorate": 0.3, "plant": 0.28}                                          # how far the object rises above the table (the opened lid + gem): the footprint box's top
def _vw(view: str, dolly: float = 1.0):
    """(from, to, look) of a named camera pulled back (dolly > 1) or pushed in (< 1) along its line to the look point (Ah.tsx zoomV does the same with act.zoom)."""
    from . import facemap
    f, t, lk = facemap.VIEWS[view]
    if dolly == 1.0:
        return f, t, lk
    mv = lambda p: tuple(lk[i] + (p[i] - lk[i]) * dolly for i in range(3))
    return mv(f), mv(t), lk


def _load_meas() -> dict:
    """content/footprints.json: the step objects' REAL world bounds measured from the rendered meshes (pipeline/footprint.py): {kind: {"med": [x, y, z], "max": [x, y, z]}} at scale 1 (max = the 90th-percentile state)."""
    import json
    from pathlib import Path
    f = Path(__file__).resolve().parent.parent / "content" / "footprints.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


MEAS = _load_meas()


def _dims(kind: str, which: str) -> tuple[float, float, float]:
    """(width x, depth z, height y) of the object's footprint at scale 1: measured when we have it (med = a typical state, max = the biggest state), else the hand model."""
    m = (MEAS.get(kind) or {}).get(which)
    if m:
        return float(m[0]), float(m[2]), float(m[1])
    w, d = FOOT.get(kind, (0.5, 0.35))
    return w, d, HGT.get(kind, 0.04)


def _corners(kind: str, ks: float, which: str) -> list:
    w, d, h = _dims(kind, which)
    return [(WORK_C[0] + sx * w * ks / 2, 0.86 + y * h * ks, WORK_C[2] + sz * d * ks / 2) for sx in (-1, 1) for sz in (-1, 1) for y in (0, 1)]


ACT_FOV = 62.0                                                               # Ah.tsx fovOf for an act shot
HEAD_C, HEAD_R = (0.0, 1.5, 0.12), 0.46                                      # the recurring person's head (centre, radius, metres)
MAX_HEAD_SEEN = 0.15                                                         # a close-up shows at most this share of the head (a sliver at the edge)


def head_seen(view: str) -> tuple[float, float]:
    """(worst share of the head visible, highest head-top in NDC y) over the shot's whole camera move: from the view table in facemap (same numbers as Ah.tsx VIEWS)."""
    import math
    from . import facemap
    f, t, lk = facemap.VIEWS[view]
    worst, top = 0.0, -9.0
    th, asp = math.tan(math.radians(ACT_FOV / 2)), 1080 / 1920
    lo, hi = 9.0, 0.0
    for p in (f, t):
        fw = [lk[i] - p[i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in fw)); fw = [x / n for x in fw]
        rt = [-fw[2], 0.0, fw[0]]; rn = math.hypot(rt[0], rt[2]); rt = [x / rn for x in rt]
        up = [rt[1] * fw[2] - rt[2] * fw[1], rt[2] * fw[0] - rt[0] * fw[2], rt[0] * fw[1] - rt[1] * fw[0]]
        v = [HEAD_C[i] - p[i] for i in range(3)]
        z = sum(v[i] * fw[i] for i in range(3))
        if z <= 0.05:
            frac, ty = 0.0, -9.0
        else:
            x, y = sum(v[i] * rt[i] for i in range(3)) / (z * th * asp), sum(v[i] * up[i] for i in range(3)) / (z * th)
            rx, ry = HEAD_R / (z * th * asp), HEAD_R / (z * th)
            ix, iy = max(0.0, min(x + rx, 1) - max(x - rx, -1)), max(0.0, min(y + ry, 1) - max(y - ry, -1))
            frac, ty = ix * iy / (4 * rx * ry), y + ry
        lo, hi, top = min(lo, frac), max(hi, frac), max(top, ty)
    return hi if view not in MID_VIEWS else lo, top


def pitch_ok(view: str) -> bool:
    """Top-down cameras (acthT*): pitch 60-85 degrees and x aligned with the look point (so no roll / keystone), over their whole move."""
    import math
    from . import facemap
    if not view.startswith("acthT"):
        return True
    f, t, lk = facemap.VIEWS[view]
    return all(abs(p[0] - lk[0]) < 1e-6 and TOP_PITCH[0] <= math.degrees(math.atan2(p[1] - lk[1], math.hypot(p[0] - lk[0], p[2] - lk[2]))) <= TOP_PITCH[1] for p in (f, t))


def mid_apart(a: str, b: str) -> bool:
    """Two mid-shot cameras are different pictures: 25+ degrees of azimuth around the hero, or 0.8 m of height."""
    import math
    from . import facemap
    pa, pb = facemap.VIEWS[a][0], facemap.VIEWS[b][0]
    d = abs(math.degrees(math.atan2(pa[0], pa[2]) - math.atan2(pb[0], pb[2])))
    la, lb = facemap.VIEWS[a][2], facemap.VIEWS[b][2]
    da, db = math.dist(pa, la), math.dist(pb, lb)
    return d >= MID_AZ or abs(pa[1] - pb[1]) >= MID_DY or abs(da - db) >= 0.9 or abs(la[0] - lb[0]) >= 0.4      # Dec 8: or a different SIZE class (distance) / hero position in the frame (look point)


def _proj(p, lk, pt):
    import math
    fw = [lk[i] - p[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in fw)); fw = [x / n for x in fw]
    rt = [-fw[2], 0.0, fw[0]]; rn = math.hypot(rt[0], rt[2]); rt = [x / rn for x in rt]
    up = [rt[1] * fw[2] - rt[2] * fw[1], rt[2] * fw[0] - rt[0] * fw[2], rt[0] * fw[1] - rt[1] * fw[0]]
    v = [pt[i] - p[i] for i in range(3)]
    z = sum(v[i] * fw[i] for i in range(3))
    if z <= 0.05:
        return None
    th, asp = math.tan(math.radians(ACT_FOV / 2)), 1080 / 1920
    return sum(v[i] * rt[i] for i in range(3)) / (z * th * asp), sum(v[i] * up[i] for i in range(3)) / (z * th)


WORK_K = 2.2                                                                  # step objects are drawn 1.6x (acts/hands.ts KS) so they fill the frame from a camera that also shows the shoulders


SHOULDERS = [(HERO_X - 0.25, 1.15, -0.1), (HERO_X + 0.25, 1.15, -0.1)]       # where the (hidden) person's arms start: the sleeves in an insert run from the hands toward them and leave the frame
HANDS_AT = [(-0.12, 0.92, 0.6), (0.12, 0.92, 0.6)]
WORK_C = (0.0, 0.9, 0.6)


def arm_edges() -> list:
    """The far end of each sleeve in an insert (the rig in acts/hands.ts draws hand -> shoulder, extended 5x): it must leave the frame (or sit behind the camera)."""
    out = []
    for h, sh in zip(HANDS_AT, SHOULDERS):
        out.append(tuple(h[i] + (sh[i] - h[i]) * 5.0 for i in range(3)))
    return out


@__import__('functools').lru_cache(maxsize=None)
def work_share(view: str, kind: str, ks: float, dolly: float = 1.0) -> tuple[float, bool]:
    """(share of the frame the step object covers in a typical state, fully inside the frame in its BIGGEST state) at scale ks, worst over the camera move."""
    f, t, lk = _vw(view, dolly)
    worst, full = 9.0, True
    for p in (f, t):
        for which in ("med", "max"):
            q = [_proj(p, lk, pt) for pt in _corners(kind, ks, which)]
            if any(x is None for x in q):
                return 0.0, False
            xs, ys = [x[0] for x in q], [x[1] for x in q]
            if which == "med":
                worst = min(worst, max(0.0, min(1, max(xs)) - max(-1, min(xs))) * max(0.0, min(1, max(ys)) - max(-1, min(ys))) / 4)
            else:
                full = full and min(xs) >= -0.98 and max(xs) <= 0.98 and min(ys) >= -0.98 and max(ys) <= 0.98
    return worst, full


EDGE_MARGIN, SLEEVE_MAX = 0.78, 0.10                                         # an insert's object box stays inside +-0.88 of the frame (never touches the edge); a sleeve covers <= 10% of it


@__import__('functools').lru_cache(maxsize=None)
def insert_framing(view: str, kind: str, ks: float, dolly: float = 1.0) -> tuple[float, float]:
    """(largest |ndc| the object's footprint reaches, share of the object's box a sleeve covers) at scale ks, worst over the camera move. The sleeve is the hand -> shoulder
    line (acts/hands.ts makeRig) drawn 0.11 m wide; the first 0.12 m past the hand is the hand itself and does not count."""
    f, t, lk = _vw(view, dolly)
    pts = _corners(kind, ks, "max")
    edge, over = 0.0, 0.0
    for p in (f, t):
        q = [_proj(p, lk, pt) for pt in pts]
        if any(x is None for x in q):
            return 9.0, 9.0
        x0, x1, y0, y1 = min(x[0] for x in q), max(x[0] for x in q), min(x[1] for x in q), max(x[1] for x in q)
        edge = max(edge, abs(x0), abs(x1), abs(y0), abs(y1))
        area = max(1e-6, (x1 - x0) * (y1 - y0))
        for h, sh in zip(HANDS_AT, SHOULDERS):
            hk = tuple(0.86 * 0 + (0.0 if i == 0 else (0.86 if i == 1 else 0.6)) + ks * (h[i] - (0.0 if i == 0 else (0.86 if i == 1 else 0.6))) for i in range(3))
            e = tuple(hk[i] + (sh[i] - hk[i]) * 5.0 for i in range(3))
            L = sum((e[i] - hk[i]) ** 2 for i in range(3)) ** 0.5
            ins, prev, n = 0.0, None, 60
            for j in range(n + 1):
                m = 0.12 / L + (1 - 0.12 / L) * j / n if L > 0.12 else 1.0
                pt = tuple(hk[i] + (e[i] - hk[i]) * m for i in range(3))
                qq = _proj(p, lk, pt)
                if qq is not None and x0 <= qq[0] <= x1 and y0 <= qq[1] <= y1 and prev is not None:
                    ins += ((qq[0] - prev[0]) ** 2 + (qq[1] - prev[1]) ** 2) ** 0.5
                prev = qq
            mid = _proj(p, lk, tuple((hk[i] + e[i]) / 2 for i in range(3)))
            dist = sum((((hk[i] + e[i]) / 2) - p[i]) ** 2 for i in range(3)) ** 0.5
            wid = 0.11 / (dist * __import__("math").tan(__import__("math").radians(ACT_FOV / 2))) if mid else 0.0
            over = max(over, ins * wid / area)
    return edge, over


def cam_az(view: str) -> float:
    """Azimuth (degrees) of a camera around the work point."""
    import math
    from . import facemap
    f, _t, lk = facemap.VIEWS[view]
    return math.degrees(math.atan2(f[0] - lk[0], lk[2] - f[2])) % 360


DOLLIES = (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 0.9, 0.8, 0.7, 0.6, 0.5)


@__import__('functools').lru_cache(maxsize=None)
def insert_setup(view: str, kind: str) -> tuple[float, float, bool]:
    """(object scale, camera dolly, ok) for this camera + object: the biggest object (<= 34% of the frame) that stays inside the frame margin in its BIGGEST state with no
    sleeve over it; if the best scale is under the 15% minimum the CAMERA moves (dolly), never the minimum. The first dolly that works wins (1.0 = the camera as named)."""
    best = None
    for d in DOLLIES:
        ks = insert_scale(view, kind, d)
        share, full = work_share(view, kind, ks, d)
        edge, over = insert_framing(view, kind, ks, d)
        if full and edge <= EDGE_MARGIN + 0.04 and over <= SLEEVE_MAX and share >= INSERT_MIN:
            return ks, d, True
        if best is None or share > best[0]:
            best = (share, ks, d)
    return best[1], best[2], False


def insert_ok(view: str, kind: str, ks: float | None = None) -> bool:
    """The planner's framing rule for this camera + object: some scale / dolly frames it inside the margin with no sleeve over it and >= 15% of the frame."""
    return insert_setup(view, kind)[2]


def insert_scale(view: str, kind: str, dolly: float = 1.0) -> float:
    """The object scale that makes the step object fill ~30% of this insert (25-45% target) and stay fully visible; the biggest scale in 0.5-4.0 that still fits."""
    best = 0.5
    for i in range(0, 271):                                                  # up to 14x: a tea bag or a spoon is scaled up to fill an insert (acts/hands.ts self-fit)
        ks = 0.5 + i * 0.05
        share, full = work_share(view, kind, ks, dolly)
        full = full and insert_framing(view, kind, ks, dolly)[0] <= EDGE_MARGIN
        if full and share <= 0.34:
            best = ks
        elif not full:
            break
    return round(best, 2)


def cam_base(view: str) -> str:
    """H21: the camera without its mirror (actmidYr -> actmidY): the gate's composition rule folds the head box's side and the pixel rule sees a mirrored room as the same picture (cocoa230: shot 15 actmidYr vs shot 7 actmidY, the same head slot and height, rect vs round table: SSIM + comp_dist flagged them)"""
    from . import facemap
    return view[:-1] if view.endswith("r") and view[:-1] in facemap.VIEWS else view


def cam_elev(view: str) -> float:
    """Elevation (degrees above the table plane) of a camera looking at its work point."""
    import math
    from . import facemap
    f, _t, lk = facemap.VIEWS[view]
    return math.degrees(math.atan2(f[1] - lk[1], math.hypot(f[0] - lk[0], f[2] - lk[2])))


HERO_CY, HERO_CX = 1.05, 0.4      # the hero's bounding-box centre the probe measures camEl against (height, x per side): fitted on 22 cloud mids (cocoa230 + lemonade229, H17 run 48921495710): mean error 0.3 deg, max 0.9


def cam_elev_at(view: str, hs: int, dolly: float = 1.0, pan=None) -> float:
    """Dec 11 (H18): the camera height the gate MEASURES (probe.ts camEl: the camera at the middle of its move, after the slot's dolly about the look point and the pan slide, above the hero's box centre).
    cam_elev(view) is the nominal camera: cocoa230 had actmidY at 5 and 13 deg, actmidVr at -6 and +3, actmidV at 2 and -7 for the same nominal 8.3 / -3.9, so CELL_EL / comp_dist judged two mids 12 deg apart that the gate saw 1 deg apart (cocoa 15 vs 7: 6 vs 5)."""
    import math
    from . import facemap
    f0, t0, lk = facemap.VIEWS[view]
    pn = list(pan) if pan is not None and len(pan) == 3 else [0.0, 0.0, 0.0]
    pos = [lk[i] + ((f0[i] + t0[i]) / 2 - lk[i]) * (dolly or 1.0) + pn[i] for i in range(3)]
    return math.degrees(math.atan2(pos[1] - HERO_CY, math.hypot(pos[0] - hs * HERO_CX, pos[2])))


def az_apart(a: str, b: str) -> bool:
    d = abs(cam_az(a) - cam_az(b)) % 360
    return min(d, 360 - d) >= INS_AZ_APART


def close_ok(view: str) -> bool:
    """An insert camera: 25-45 degrees above the object, both hands in frame, both sleeves leave the frame (an arm can never float), and the step object can reach >= 15% of the frame while fully visible."""
    from . import facemap
    if view in CLOSE_LOW:
        if not 10.0 <= cam_elev(view) <= 20.0:
            return False
    elif view not in CLOSE_FALLBACK and not INS_ELEV[0] <= cam_elev(view) <= INS_ELEV[1]:
        return False
    f, t, lk = facemap.VIEWS[view]
    for p in (f, t):
        for h in HANDS_AT:
            q = _proj(p, lk, h)
            if q is None or abs(q[0]) > 0.95 or abs(q[1]) > 0.95:
                return False
        for e in ([] if view in CLOSE_LOW else arm_edges()):                  # (a side-on camera sees the forearms lie on the table toward the lens / the side, handplace.ts: the hero-shoulder line does not apply)
            q = _proj(p, lk, e)
            if q is not None and abs(q[0]) < 1.05 and abs(q[1]) < 1.05:
                return False
    return sum(insert_ok(view, k) for k in ("write", "pour", "cook", "throw", "stack", "fold", "open", "serve", "blend", "decorate", "plant")) >= (2 if view in CLOSE_LOW else 3)   # a camera that frames at least three kinds of object cleanly (a side-on one: two, and _views_for offers it only for an object it frames)


def view_ok(view: str) -> bool:
    """Camera rule: a hands close-up shows the face at most as a sliver (top-down ones also pitch 60-85); a mid-shot shows the WHOLE head with headroom (never cut at the top)."""
    if not pitch_ok(view):
        return False
    if view in WIDE_VIEWS:
        return True
    if view not in MID_VIEWS:
        return close_ok(view)
    seen, top = head_seen(view)
    return seen >= 0.999 and top <= 0.85


def vessel_problem(kind: str, arg: dict, drink_ref: str = "") -> str:
    """Dec 10 (hands2g): "" when the vessel this shot draws suits the drink the script names, else why not. serve: arg.vessel must be the drink's vessel (lemonade -> glass, hot chocolate -> mug, tea -> cup); pour: the target is the pitcher the drink is built in, or the vessel's own (glass -> tumbler, mug / cup -> mug). drink_ref = the drink the reel serves (the serve line's own object)."""
    base = str(kind or "")[len(ACT_PREFIX):].replace("_mid", "")
    want = drink_vessel(drink_ref or (arg.get("obj") or "" if base == "serve" else ""))      # a pour's own object is an ingredient (lemon juice in a tea), never the drink
    if not want:
        return ""
    if base == "serve":
        have = str(arg.get("vessel") or "cup")
        if have != want:
            return f"serves {drink_ref or arg.get('obj')} in a {have}: a {want} fits that drink"
    elif base == "pour" and arg.get("target") and arg.get("target") != "pitcher":
        have = "tumbler" if want == "glass" else "mug"
        if arg["target"] != have:
            return f"pours into a {arg['target']}: the drink ({drink_ref}) goes in a {want} ({have})"
    return ""


def reel_drink(shots: list) -> str:
    """the drink the reel serves: the object of its serve shots (first one that names a drink)"""
    for s in shots:
        a = (s.get("act") or {}).get("arg") or {}
        if str((s.get("act") or {}).get("kind") or "").endswith("serve") or str((s.get("act") or {}).get("kind") or "").endswith("serve_mid"):
            if drink_vessel(a.get("obj")):
                return str(a.get("obj"))
    return ""


def hands_problems(shots: list) -> list[str]:
    """Plan check for a HANDS Short: every shot a hand act, head rules, no repeated picture, a mid-shot result at least every 3 close-ups."""
    out, close_run, seen_pairs = [], 0, {}
    drink_ = reel_drink(shots)
    prev_in = None
    last: list = []
    last_mid = None
    spots_run: list = []
    ins_keys: list = []
    mid_keys: dict = {}
    last_type: tuple | None = None
    ins_full: dict = {}
    mid_poses: dict = {}
    ins_steps: dict = {}
    for i, s in enumerate(shots):
        k = str((s.get("act") or {}).get("kind") or "")
        v = s.get("view")
        if not k.startswith(ACT_PREFIX):
            out.append(f"shot {i}: not a hand act ({k or 'none'})")
            continue
        if v not in CLOSE_VIEWS + CLOSE_LOW + CLOSE_FALLBACK + MID_VIEWS + WIDE_VIEWS or not view_ok(v):
            out.append(f"shot {i}: view {v} breaks the camera rules (close-ups: both shoulders + hands in frame, work area >= 8%; mids: whole head with headroom; top-down pitch 60-85, roll 0)")
        if (k.endswith("_mid")) != (v in MID_VIEWS + WIDE_VIEWS):
            out.append(f"shot {i}: {k} used with view {v}")
        why_s = stock_problem((s["act"].get("arg") or {}).get("stock") or [], (s["act"].get("arg") or {}).get("topic") or drink_)
        if why_s and not any("shelf stock" in o for o in out):
            out.append(f"shot {i}: wrong_stock: {why_s}")
        why_ = vessel_problem(k, s["act"].get("arg") or {}, drink_)
        if why_:
            out.append(f"shot {i}: wrong_vessel: {why_}")
        slot_ = tuple((s["act"].get("arg") or {}).get("slot") or ())
        if any(x == (v, slot_) or (x[0] == v and not (x[1] and slot_)) for x in last[-2:]):      # Dec 10: the same camera driven to another head slot (dolly + pan) is another picture
            out.append(f"shot {i}: view {v} repeats one of the last two shots")
        pic = (k, v, int((s["act"].get("arg") or {}).get("var", 0)) % 2, int(float(s["act"].get("off") or 0) > 1.0), tuple((s["act"].get("arg") or {}).get("slot") or ()))             # Dec 10: a mid driven to its own head slot (framing_slots: dolly + pan) is another picture; the 2nd time a camera / act pair comes back the room is mirrored (a different picture)
        if pic in seen_pairs:
            out.append(f"shot {i}: the same picture ({k} / {v}) as shot {seen_pairs[pic]}")
        seen_pairs[pic] = i
        if not k.endswith("_mid") and SUBS.get(k[len(ACT_PREFIX):]) and (s["act"].get("arg") or {}).get("sub"):      # H26: a line's insert count may not exceed its step's distinct hand steps (the gate's repeated_shot "same object": cupcake260 shots 4/6/8 showed ONE frost step three times)
            ar_i = s["act"].get("arg") or {}
            kk_ = (k, str(ar_i.get("sub")), "" if k[len(ACT_PREFIX):] in ONCE_PER_REEL else str(ar_i.get("line") or ""), str(ar_i.get("pkg") or ""), str(ar_i.get("vessel") or ""), str(ar_i.get("target") or ""))
            if kk_ in ins_steps:
                out.append(f"shot {i}: step_repeat: the insert shows the hand step {kk_[1]} of {k} again (shot {ins_steps[kk_]}): give the line more distinct hand steps (acts/hands.ts + SUBS) or fewer pieces")
            ins_steps.setdefault(kk_, i)
        if v in MID_VIEWS and not k.startswith("hand_throw"):
            sp = str((s["act"].get("arg") or {}).get("spot") or "table")
            spots_run = (spots_run + [sp])[-(SPOT_RUN_MAX + 1):]
            if len(spots_run) > SPOT_RUN_MAX and len(set(spots_run)) == 1:
                out.append(f"shot {i}: the work spot {sp} repeats for more than {SPOT_RUN_MAX} mids in a row")
        if v in MID_VIEWS and not k.startswith("hand_throw") and (s["act"].get("arg") or {}).get("hs") is not None:
            mk = mid_key(s["act"].get("arg") or {})
            if mk in mid_keys:
                out.append(f"shot {i}: the same place + table look + side of the table {mk} as the mid of shot {mid_keys[mk]} (a repeated picture of him)")
            mid_keys.setdefault(mk, i)
            ty = mid_type(s["act"].get("arg") or {})
            if ty and last_type and not types_apart(last_type, ty):      # Dec 11 (H6): consecutive mids of the same kind of picture (height + size + angle) read as one repeated shot
                out.append(f"shot {i}: mid_type_repeat: the mid is the same type {ty} as the mid before it {last_type} (needs a different height or size, and 2 of height / size / angle different)")
            last_type = ty or last_type
            bk_ = k[len(ACT_PREFIX):-4]
            if bk_ in MID_POSE_KINDS:      # Dec 11 (H11, cocoa230: 6 mids of him holding the same mug): a mid shows another step of the act than the last 2 mids did (when the act has 3+ steps for this line; 2 steps: not the last one's)
                ar_m = s["act"].get("arg") or {}
                n_sub = len(subs_for(bk_, (str(ar_m.get("line") or "") + " " + str(ar_m.get("obj") or "")).lower(), str(ar_m.get("vessel") or "")))
                sb_ = str(ar_m.get("sub") or "")
                hist_ = mid_poses.setdefault(bk_, [])
                if n_sub >= 2 and sb_ in hist_[-max(1, min(2, n_sub - 1)):]:
                    out.append(f"shot {i}: mid_pose_repeat: the mid shows the same step ({sb_}) of {bk_} as one of the mids just before it")
                hist_.append(sb_)
        if v in MID_VIEWS:
            if last_mid and not mid_apart(last_mid, v):
                out.append(f"shot {i}: mid view {v} is the same angle as the previous mid {last_mid} (needs 25 deg azimuth or 0.8 m height)")
            last_mid = v
        if v in CLOSE_VIEWS + CLOSE_LOW + CLOSE_FALLBACK and not k.endswith("_mid"):
            ar_ = s["act"].get("arg") or {}
            if prev_in is not None:
                if not az_apart(prev_in[0], v):
                    out.append(f"shot {i}: insert {v} is within {INS_AZ_APART:.0f} deg azimuth of the previous insert {prev_in[0]}")
                if ar_.get("bg") and ar_.get("bg") == prev_in[1]:
                    out.append(f"shot {i}: insert backdrop {ar_.get('bg')} repeats the previous insert's")
                if ar_.get("size") and ar_.get("size") == prev_in[2]:
                    out.append(f"shot {i}: insert size class {ar_.get('size')} repeats the previous insert's")
            prev_in = (v, ar_.get("bg"), ar_.get("size"))
            key_ = (ar_.get("surf"), angle_band(v))
            for j_, k2_ in ins_keys:
                if i - j_ < INS_WINDOW and k2_ == key_:
                    out.append(f"shot {i}: insert on {key_[0] or 'the same top'} from a {key_[1]} angle, the same surface + angle as the insert of shot {j_} (within {INS_WINDOW} shots)")
            ins_keys.append((i, key_))
            if ar_.get("spot") and ar_.get("lay") is not None:
                ik = ins_key(ar_, v)
                if ik in ins_full:
                    out.append(f"shot {i}: the same place + table look + camera side {ik} as the insert of shot {ins_full[ik]} (a repeated picture of the room)")
                ins_full.setdefault(ik, i)
        last.append((v, slot_))
        close_run = 0 if k.endswith("_mid") else close_run + 1
        if close_run > 3:
            out.append(f"shot {i}: more than 3 close-ups without a mid-shot result")
        if s.get("cards") or s.get("things"):
            out.append(f"shot {i}: loose cards / things (numbers belong on the object)")
    for g in result_of(shots):                                                     # every step ends with its RESULT shot
        if str((shots[g[-1]].get("act") or {}).get("kind") or "").startswith(ACT_PREFIX) and not str(shots[g[-1]]["act"]["kind"]).endswith("_mid"):
            out.append(f"shot {g[-1]}: the sentence's last shot is not its result (_mid / wide)")
    for i, s in enumerate(shots):
        ar = (s.get("act") or {}).get("arg") or {}
        k = str((s.get("act") or {}).get("kind") or "")
        m = hands_missing(ar.get("step") or k[len(ACT_PREFIX):].replace("_mid", ""), ar.get("obj"))
        if m and ar.get("obj") is not None:
            out.append(f"shot {i}: missing part: {m}")
    return out


def ins_spread(v: str, hist: list) -> float:
    """Dec 8 (repeated_shot on the object crop): how far camera v is, in azimuth + 2 x elevation (degrees), from the NEAREST insert camera this reel already used (the object's silhouette and shading change with both)."""
    if not hist:
        return 999.0
    return min(abs(((cam_az(v) - cam_az(h) + 180) % 360) - 180) + 2 * abs(cam_elev(v) - cam_elev(h)) for h in hist)


INS_OFF_SUB = {("open", "lid"): 0.9}                                                               # Dec 10 (tea14 shot 6, obj_small in EVERY round): the lid insert started on the CLOSED box (0.26 m tall) that grows to 0.73 m once the lid is up (acts/hands.ts open: lid 0.45-1.25 s), so the fit could not keep both states >= 15% inside the frame margin; it starts with the lid already lifting (the box then barely changes size)
PHASE_BY_ACT = ("fold",)      # H27 (fortune232 H26: 8 fold inserts in 3 lines, 3 phases PER LINE-OBJECT = 9 allowed; phases 0 / 0.9 / 1.8 repeated in every line and each line's first insert started on the same flat sheet: 5 repeated_shot among them): the folded sheet is ONE thing whatever a line calls it (paper / corners / flaps), so its phase budget is the whole reel's, not the line's: the 4th fold insert is a result shot
INS_PHASE = {"decorate": (0.6, 3), "plant": (0.6, 3), "blend": (0.6, 3), "throw": (0.5, 3), "fold": (0.9, 3), "stack": (0.55, 4), "cook": (0.6, 4), "hide": (0.5, 3), "tap": (0.4, 3), "press": (0.4, 3)}      # H26 (fortune232 shot 9 vs 5, object-crop SSIM 0.66: the 3 corner-fold inserts at 0 / 0.6 / 1.2 s all show a half-folded sheet): fold phases are 0.9 s apart (0 / 0.9 / 1.8). # Dec 12 (H22, paperplane226 / grilledcheese227: 3-7 inserts of one object showed the same (height, width) = repeated_shot "same object"): the 2nd, 3rd ... insert of the SAME object starts at another PHASE of the act (step seconds, phases before it wraps): another pose of the object, another extent. No step with its own hand steps (SUBS) needs it
INS_OFF = {"pour": 0.6}                                                                             # seconds into the act an insert of this step starts (acts/hands.ts pour: tilt 0.15-1.1 s, stream from ~0.7 s)
SUBS = {"serve": ["lift", "dunk", "stir", "sip", "hold", "straw", "wrap"], "open": ["lid", "bag"], "pour": ["tilt", "cup", "jug"], "write": ["write", "time"], "decorate": ["frost", "ring", "peak", "sprinkle", "top"], "plant": ["soil", "fill", "pot", "seed", "press", "pat", "sprout"]}      # Dec 9: each insert of one line shows a DIFFERENT hand step (acts/hands.ts arg.sub): lift the cup by its handle while the other hand holds the saucer / dunk the tea bag by its string / stir with a spoon; lid / bag out of the box; kettle tilt / the cup filling; write / set the timer
SUB_NEEDS = {("decorate", "frost"): r"frost|icing|pipe|spread", ("decorate", "ring"): r"frost|icing|pipe|spread", ("decorate", "peak"): r"frost|icing|pipe|spread", ("decorate", "sprinkle"): r"sprinkle|shake|candy|colourful|colorful", ("decorate", "top"): r"cherry|\btop\b|berry",
             ("plant", "soil"): r"scoop|fill|trowel|dirt", ("plant", "fill"): r"scoop|fill|trowel|dirt", ("plant", "pot"): r"scoop|fill|trowel|dirt", ("plant", "seed"): r"poke|drop|hole", ("plant", "pat"): r"\bpat\b|cover|press|tuck", ("plant", "press"): r"\bpat\b|cover|press|tuck", ("plant", "sprout"): r"grow|sprout|wait|watch|shoot",
             ("serve", "dunk"): r"\btea", ("open", "bag"): r"tea ?bag", ("write", "time"): r"\btimer|\bminutes?|steep|\btime\b"}   # Dec 10 (hands3 hot chocolate): a hand step belongs to ITS thing: the tea bag dunk only when the line is about tea, the timer only when it is about time (tea17: every serve line got a tea-bag dunk)
ONCE_PER_REEL = ("serve", "decorate", "plant")      # H26 (cupcake260 / plant261: intro + closing lines name no step, so every hand step was shown again by them: 6 + 4 repeated_shot): a hand step is shown by ONE insert per reel; the next piece of a step with no unused hand step is a result shot (the hero at the counter), never the same object again
SUB_VESSEL = {("serve", "straw"): ("glass",), ("serve", "wrap"): ("mug", "cup")}   # Dec 11 (hands2j / hands3j: three serve inserts on a glass / mug showed lift / lift / hold, the same object): a serve line always serves a drink, so stir + sip need no word of their own any more (the picture of the step is what varies); two new hand steps: a straw sip close-up (a glass: a straw has no place in a mug) and both hands wrapped round a steaming mug / cup (a glass has no steam)
MID_SUB = {"time": "write", "cup": "tilt", "jug": "tilt"}                                                      # the wider result shot of a line shows the main step (pouring, writing), not the close detail
MID_VERB = [("stir", r"stir|swirl|whisk|mix|blend"), ("sip", r"sip|drink|taste|gulp|enjoy|slurp"), ("dunk", r"dunk|dip|steep|brew"), ("straw", r"straw"), ("wrap", r"warm up your|cosy|cozy|cuddle|hug|wrap"), ("lift", r"lift|raise|pick up|carry|serve|hand over|present"), ("hold", r"hold|keep|rest")]      # Dec 11 (H11, cocoa230: six serve mids all "lift", him holding the same mug): the hand step a line's verb names
MID_NEUTRAL = ("lift", "hold", "wrap")                                      # steps that fit any line (the verb-specific ones, stir / sip / dunk / straw, only where the line names them)
LINE_MID_MAX = {"serve": 3, "open": 2}                                      # Dec 11 (H11): a line gets at most this many hero mids of an act whose mid pose changes with the step (a mid shows ONE step of the line; cocoa230: 4 + 6 serve mids of two lines, him holding the same mug); the other acts have one pose per mid, their variety is the camera
MID_POSE_KINDS = ("serve", "open", "decorate", "plant")                                          # the acts whose mid pose changes with arg.sub (a pour mid has one pose: its variety is the camera)


def mid_sub(subs: list, line: str, hist: list) -> str:
    """Dec 11 (H11, cocoa230: him behind the counter holding the same mug in 8 mids): the hand step of a serve / open mid. The steps the line's verb names come first (stir, sip, ...), then the neutral ones (lift / hold / wrap); a line naming no step takes any.
    Of those, the step NOT shown by the last 2 mids first (hist = the steps of the earlier mids of this act), then the least used."""
    txt = line.lower()
    pref = [s for s, rx in MID_VERB if s in subs and re.search(rx, txt)]
    pool = pref + [s for s in subs if s in MID_NEUTRAL and s not in pref] if pref else list(subs)
    n = max(1, min(2, len(pool) - 1))
    return min(pool, key=lambda s: (s in hist[-n:], s not in pref, hist.count(s), pool.index(s)))


HEAD_FOV = 62.0
SPOT_AT = {"table": (0.0, 0.0, 0.0), "counter": (0.4, 0.0, -4.6), "shelf": (-0.2, 0.0, -3.0), "window": (0.0, 0.0, 0.0)}      # Dec 9 (tea9: the same café 8 times): where in the SAME place (the diner) he works: the café table, the counter with the kettle, the shelf with the tea boxes, Dec 10 the window seat (acts/hands.ts dresses each)
STEP_SPOTS = {"serve": ["table", "window", "counter"], "pour": ["counter", "table", "window"], "open": ["shelf", "counter", "window"], "write": ["window", "table", "shelf"], "cook": ["counter", "table", "window"], "stack": ["shelf", "table", "window"], "hide": ["shelf", "window", "table"]}   # what the step uses decides: cups -> table / window / counter, kettle -> counter, a box of tea bags -> shelf
LAYS = {"table": [1, 2], "window": [0, 1], "counter": [3, 0], "shelf": [0, 2]}                      # Dec 10 (tea12: every mid on the same round pedestal): the table layout of a shot (acts/hands.ts stage: 0 = rectangle on legs, 1 = round pedestal, 2 = L-desk, 3 = solid counter front), taken from the place's own list in turn
LAY_CLASS = {0: "rect", 1: "round", 2: "L", 3: "rect"}                                              # what a layout looks like (acts/hands.ts stage: a counter-style brand draws 0 and 3 alike)
SURFS = ["mat", "cloth", "wood", "board", "tray", "darkwood", "slate", "steel", "redcloth", "navycloth"]                                                  # Dec 10 (tea12: ten inserts on the same green checker top): the work surface (acts/hands.ts stage arg.surf): patterned mat / striped cloth / bare wood top / cutting board / tray
INS_WINDOW = 4                                                                                       # two inserts closer than this many shots never share surface + camera angle band


def angle_band(view: str) -> str:
    """The camera angle class of an insert: low (side-on, under 22 degrees above the table), three-quarter (22-45), top-down (over 45)."""
    e = cam_elev(view)
    return "low" if e < 22 else ("three-quarter" if e <= 45 else "top-down")


def pick_surf(hist: list, band: str, idx: int, avoid: list | None = None) -> str:
    """The surface of a shot at index idx: not the surface+band of any shot within INS_WINDOW shots, then the least recently used surface. hist = [(shot, surf, band), ...]."""
    near = {(sf, b) for i, sf, b in hist if idx - i < INS_WINDOW}
    ok = [x for x in SURFS if (x, band) not in near] or SURFS
    ok = [x for x in ok if x not in (avoid or [])] or ok                                                  # (Dec 10) and a surface no earlier insert in the same place has
    age = {x: max((i for i, sf, _b in hist if sf == x), default=-99) for x in SURFS}
    return min(ok, key=lambda x: (age[x], SURFS.index(x)))


def pick_ins_spot(step: str, hist: list) -> str:
    """The place an insert is shot in: never the previous insert's place, then the least used in the last 3 inserts, the step's own places first."""
    pool = STEP_SPOTS.get(step) or list(SPOT_AT)
    ok = [x for x in SPOT_AT if not hist or x != hist[-1]]
    return min(ok, key=lambda x: (hist[-3:].count(x), 0 if x in pool else 1, pool.index(x) if x in pool else 9))


def pick_lay(spot: str, hist: list) -> int:
    pool = LAYS.get(spot) or [1]
    n = sum(1 for x in hist if x == spot)
    return pool[n % len(pool)]


def cam_side(view: str) -> int:
    """Which side of the room an insert camera stands on (-1 left / +1 right of the work point): the room behind the table is seen from that side."""
    from . import facemap
    f, _t, lk = facemap.VIEWS[view]
    return -1 if f[0] < lk[0] else 1


def ins_key(arg: dict, view: str) -> tuple:
    """Dec 10 (tea15 shots 13 / 14 vs 6, object-crop SSIM 0.59 / 0.46): the repeat key of an insert = the place (the room behind the table) + the table look + the camera side. Inserts that share a place and a side show the same room and the same table edge."""
    return (arg.get("spot"), LAY_CLASS.get(arg.get("lay")), cam_side(view))


def pick_ins_slot(step: str, view: str, hist: list, seen: list, lay_hist: list) -> tuple:
    """The (place, layout) of an insert, planned so that no earlier insert (the whole reel: the gate compares with every earlier insert) has the same key (ins_key): first a place + camera side nobody used, then a place + layout class + side nobody used
    (the least used place first, the step's own places first, never the previous insert's place). seen = [(spot, layout class, side), ...] of the earlier inserts."""
    side = cam_side(view)
    pool = STEP_SPOTS.get(step) or list(SPOT_AT)
    prev = hist[-1] if hist else None
    from . import hands_obj
    slots = [(sp, lay) for sp in SPOT_AT for lay in [1, 2, 0, 3] if sp != prev or len(SPOT_AT) < 2]
    slots = [sl for sl in slots if not hands_obj.near_bad(view, sl[0])] or slots      # H26 (cupcake260 shot 6: a new brand has no calibrated look, so this fallback picked acthIx + counter, which the table knows shows a box 1 m from the lens, near_intrusion): the measured near-lens places are skipped here too
    def cost(sl):
        sp, lay = sl
        cls = LAY_CLASS[lay]
        own = 0 if lay in LAYS.get(sp, [1]) else 1
        return ((sp, cls, side) in seen, sum(1 for x in seen if x[0] == sp and x[2] == side), sum(1 for x in seen if x[0] == sp), hist[-3:].count(sp), 0 if sp in pool else 1, own, pool.index(sp) if sp in pool else 9, sum(1 for x in seen if x[1] == cls))
    return min(slots, key=cost)


PLAN_SETUP_MAX = 0.50                                                                                # the planner keeps a margin under the gate's SETUP_MAX (0.62): the table predicts from a representative camera per band + side
PLAN_SETUP_ADJ = 0.42                                                                                # two inserts of the same step back to back (two pours in a row) must look clearly different: a stricter target


def pick_ins_look(look, view: str, near: list, seen: list, hist: list, pool: list, surf_uses: dict, bg_uses: dict, pal: list, adj: bool = False, exclude: tuple = (), prev_bg: str | None = None) -> tuple | None:
    """Dec 10 (tea16, cream + green dominate every insert): the (place, layout, surface, backdrop) of an insert chosen with the CALIBRATED look (hands_look.Look, measured once by the real renderer) and the gate's own metric: of every candidate, the one whose predicted
    colour-histogram intersection with EVERY insert inside the repeat window (near = [(histogram), ...]) is under the target (PLAN_SETUP_ADJ for a same-step neighbour, else PLAN_SETUP_MAX), the (place + table look + camera side) repeat key unused (seen),
    then the least used place / surface / backdrop, then the smallest similarity. Returns (place, layout, surface, backdrop, predicted similarity) or None when there is no calibrated look for this theme."""
    if look is None or not look.ok:
        return None
    from . import hands_obj
    from .hands_look import CONTRAST_BG, similarity
    side = cam_side(view)
    prev = hist[-1] if hist else None
    bgs = list(pal) + [c for c in CONTRAST_BG if c not in pal]
    thr = PLAN_SETUP_ADJ if adj else PLAN_SETUP_MAX
    best, best_c = None, None
    for sp in SPOT_AT:
        if sp == prev and len(SPOT_AT) > 1:
            continue
        for lay in (1, 2, 0, 3):
            cls = LAY_CLASS[lay]
            own = 0 if lay in LAYS.get(sp, [1]) else 1
            for sf in SURFS:
                for bg in (bgs if sp != "counter" else [None]):
                    if (sp, sf, bg) in exclude:
                        continue
                    if hands_obj.near_bad(view, sp):      # Dec 11: this camera + place showed a foreign thing near the lens (near_intrusion)
                        continue
                    h = look.look(view, sp, sf, bg)
                    if h is None:
                        continue
                    ms = max([similarity(h, q) for q in near] or [0.0])
                    c = (bool(bg) and bg == prev_bg, (sp, cls, side) in seen, ms > thr, hist[-3:].count(sp), 0 if sp in pool else 1, surf_uses.get(sf, 0), bg_uses.get(bg, 0), own, round(ms, 3))
                    if best_c is None or c < best_c:
                        best, best_c = (sp, lay, sf, bg, ms), c
    return best


SPOT_RUN_MAX = 2                                                                                  # never the same spot for more than 2 mids in a row


def spot_ok(spot: str, view: str) -> bool:
    """Dec 10 (tea13 shot 12: a purple void): at the counter spot (4.6 m back in the diner) a mid camera on the far right (x > 1.7) that is not high (< 2.0 m) stands outside the room."""
    from . import facemap, hands_obj
    f = facemap.VIEWS[view][0]
    return not (spot == "counter" and f[0] > 1.7 and f[1] < 2.0) and not hands_obj.occ_bad(view, spot) and not hands_obj.near_bad(view, spot)      # Dec 11 (H11: + near_bad, a mid camera + place with a foreign thing near the lens); Dec 11 (cocoa230 shot 12, obj_occluded: three scenery boxes between the lens and the work): never a camera + place the renderer measured with something in front of the work


def pick_spot(step: str, hist: list, view: str | None = None) -> str:
    """The work spot of a mid: the first of the step's spots that would not make 3 mids in a row (then the least used so far), else any spot that breaks the run; never a spot this camera cannot stand in (spot_ok)."""
    pool = STEP_SPOTS.get(step) or list(SPOT_AT)
    run = hist[-SPOT_RUN_MAX:] if len(hist) >= SPOT_RUN_MAX and len(set(hist[-SPOT_RUN_MAX:])) == 1 else []
    okv = lambda x: view is None or spot_ok(x, view)
    ok = [x for x in pool if not (run and x == run[0]) and okv(x)]
    if not ok:
        ok = [x for x in SPOT_AT if not (run and x == run[0]) and x != hist[-1] and okv(x)] or [x for x in SPOT_AT if x != run[0] and okv(x)] or ["table"]
    return min(ok, key=lambda x: (hist.count(x), ok.index(x)))


def mid_key(arg: dict) -> tuple:
    """The repeat key of a mid (Dec 10, tea13 shots 15 / 18 vs 5 / 7, SSIM 0.58 / 0.47 with different cameras): the same place + table look + side of the table is the same picture of him."""
    return (arg.get("spot"), LAY_CLASS.get(arg.get("lay")), arg.get("hs"))


def mid_slots(step: str, view: str, spot_hist: list) -> list:
    """Dec 10 (tea14): the slot list of a mid = every (place, table layout) it may stand in, best first: the places of the step (never one that would make a run of SPOT_RUN_MAX + 1 in a row, never one this camera
    cannot stand in), the least used place first; inside a place its own layouts first, then the others."""
    pool = STEP_SPOTS.get(step) or list(SPOT_AT)
    run = spot_hist[-SPOT_RUN_MAX:] if len(spot_hist) >= SPOT_RUN_MAX and len(set(spot_hist[-SPOT_RUN_MAX:])) == 1 else []
    spots = [x for x in SPOT_AT if spot_ok(x, view) and not (run and x == run[0])] or [x for x in SPOT_AT if spot_ok(x, view)] or ["table"]
    spots.sort(key=lambda x: (spot_hist.count(x), pool.index(x) if x in pool else 9))
    return [(sp, lay) for sp in spots for lay in LAYS.get(sp, [1]) + [x for x in (1, 0, 2, 3) if x not in LAYS.get(sp, [1])]]


def pick_mid_slot(step: str, view: str, hs: int, seen: set, spot_hist: list, lay_hist: list) -> tuple:
    """The (place, layout) of a mid: the first slot whose repeat key (mid_key) no earlier mid has, planned, not repaired after the gate. A place's own layouts rotate by its use count (pick_lay); when every key is taken the first slot."""
    slots = mid_slots(step, view, spot_hist)
    for sp, lay in slots:
        pool = LAYS.get(sp) or [1]
        mine = pool[sum(1 for x in lay_hist if x == sp) % len(pool)]
        if lay == mine and (sp, LAY_CLASS[lay], hs) not in seen:
            return sp, lay
    for sp, lay in slots:
        if (sp, LAY_CLASS[lay], hs) not in seen:
            return sp, lay
    return slots[0]


HEAD_LIM = 0.88                                                              # acts/Ah.tsx (HANDS mids): the camera pans sideways until his head box lies inside +-0.88


def head_box(view: str, hs: int, dolly: float = 1.0, pan=None) -> tuple[float, float, float]:
    """(centre x, centre y, radius) of his head as the same_framing gate MEASURES it (Dec 10, tea13: planner x -0.88 / -0.67 vs measured -0.40 / -0.41): the raw box (head_raw) after Ah.tsx's sideways pan, which slides the head in until its far edge is at +-0.88.
    dolly / pan = the shot's arg.dolly / arg.pan (framing_slots drives them: Ah.tsx zoomV scales the camera about its look point, then slides all of it by the pan vector)."""
    cx, cy, r = head_raw(view, hs, dolly, pan)
    if r > 0 and abs(cx) + r / (1080 / 1920) > HEAD_LIM:
        cx = (1 if cx > 0 else -1) * max(0.0, HEAD_LIM - r / (1080 / 1920))
    return cx, cy, r


def head_frame(view: str, hs: int, dolly: float = 1.0, pan=None) -> tuple:
    """(cx, cy, r, z, right axis, up axis) of his head in the NDC frame of this mid camera at the middle of its move, with the shot's dolly (about the look point) and pan (the whole camera slid by a world vector), before Ah.tsx's sideways pan."""
    import math
    from . import facemap
    f0, t0, lk = facemap.VIEWS[view]
    pn = list(pan) if pan is not None and len(pan) == 3 else [0.0, 0.0, 0.0]
    f = [(f0[i] + t0[i]) / 2 for i in range(3)]                                  # Dec 9: the camera at the middle of its move (where the gate's probe measures)
    f = [lk[i] + (f[i] - lk[i]) * dolly + pn[i] for i in range(3)]
    lk = [lk[i] + pn[i] for i in range(3)]
    fw = [lk[i] - f[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in fw)); fw = [x / n for x in fw]
    rt = [-fw[2], 0.0, fw[0]]; rn = math.hypot(rt[0], rt[2]); rt = [x / rn for x in rt]
    up = [rt[1] * fw[2] - rt[2] * fw[1], rt[2] * fw[0] - rt[0] * fw[2], rt[0] * fw[1] - rt[1] * fw[0]]
    v = [hs * 0.4 - f[0], 1.55 - f[1], 0.0 - f[2]]
    z = sum(v[i] * fw[i] for i in range(3))
    th, asp = math.tan(math.radians(HEAD_FOV / 2)), 1080 / 1920
    if z <= 0.05:
        return 9.0, 9.0, 0.0, z, rt, up
    return sum(v[i] * rt[i] for i in range(3)) / (z * th * asp), sum(v[i] * up[i] for i in range(3)) / (z * th), 0.42 / (z * th), z, rt, up


def head_raw(view: str, hs: int, dolly: float = 1.0, pan=None) -> tuple[float, float, float]:
    """(centre x, centre y, radius) of his head in the NDC frame of this mid camera (middle of its move), standing on side hs (-1 left / +1 right of the table), before the camera pans."""
    return head_frame(view, hs, dolly, pan)[:3]


MID_TURN = 0.45                                                              # Dec 11 (tea228 / lemonade229 / cocoa230, the coordinator's eye): a mid turns him this share of the way from the lens to his work point (acts/hands.ts rotation.y = atan2(-x, 0.6) * MID_TURN), so the lens sees a three-quarter face (eyes + nose), not the side of a bald head. Same constant in acts/hands.ts


def face_angle(view: str, hs: int) -> float:
    """Degrees between the way he faces (toward the work point on the table) and the direction to this camera: < 35 = he faces the lens; 40-110 = profile / three-quarter."""
    import math
    from . import facemap
    f = facemap.VIEWS[view][0]
    yaw = math.atan2(-hs * 0.4, 0.6) * MID_TURN
    a = math.degrees(math.atan2(f[0] - hs * 0.4, f[2]) - yaw)
    return abs((a + 180) % 360 - 180)


FACE_PLAN_MAX = 46.0                                                         # Dec 10 (tea22 shots 8 / 15 / 18: filmed from behind, the back of a bald head over 17% of the frame): a mid shows his face (3/4 or profile): the angle between his facing and the lens at the camera's middle, dolly + pan included, stays under this (the gate's back_view limit is 63 measured; the maths is within +-4 deg of it (tea23: predicted 63.7 / 62.1 measured 67 / 65, so the planner keeps 2 deg of margin: 59 left too few head slots for the search)


def face_angle_at(view: str, hs: int, dolly: float = 1.0, pan=None) -> float:
    """Degrees between the way he faces and the direction to the camera AS RENDERED: the middle of the camera's move, scaled by the shot's dolly and slid by its pan (face_angle() uses the start camera only, so a pan of 0.4 m could turn a 55 degree view into a 70 degree one)."""
    import math
    from . import facemap
    f0, t0, lk = facemap.VIEWS[view]
    pn = list(pan) if pan is not None and len(pan) == 3 else [0.0, 0.0, 0.0]
    f = [lk[i] + ((f0[i] + t0[i]) / 2 - lk[i]) * dolly + pn[i] for i in range(3)]
    yaw = math.atan2(-hs * 0.4, 0.6) * MID_TURN
    a = math.degrees(math.atan2(f[0] - hs * 0.4, f[2]) - yaw)
    return abs((a + 180) % 360 - 180)


EL_PLAN_MAX = 24.0                                                           # Dec 11 (tea228 shots 9 + 12 at 31 / 36 deg: the top of his head and no face): the camera's elevation over his middle stays under this (the gate's head_top limit is 26 measured; the maths is within +-2 deg of the probe's camEl)


def cam_el_at(view: str, hs: int, dolly: float = 1.0, pan=None) -> float:
    """Degrees the camera looks DOWN on his middle (y 0.95), the middle of its move, scaled by the shot's dolly and slid by its pan: the probe's camEl (measured on tea228 / lemonade229 / cocoa230: mean error 1.3 deg)."""
    import math
    from . import facemap
    f0, t0, lk = facemap.VIEWS[view]
    pn = list(pan) if pan is not None and len(pan) == 3 else [0.0, 0.0, 0.0]
    f = [lk[i] + ((f0[i] + t0[i]) / 2 - lk[i]) * dolly + pn[i] for i in range(3)]
    return math.degrees(math.atan2(f[1] - 0.95, math.hypot(f[0] - hs * 0.4, f[2])))


TABLE_BOX = ((-1.0, 0.78, 0.11), (1.0, 0.86, 1.13))      # Dec 11 (H8): the work table's top slab (hero-relative metres; the narrowest table class, half-width 1.0)
TABLE_NEAR_M = 1.4                                       # the probe's near_intrusion band is 1.3 m from the lens: a camera nearer than this to the table's slab sees its thick front edge as a band across the frame (lemonade229 shot 9 6%, cocoa230 shot 11 8%)


def table_far(view: str, hs: int, dolly: float = 1.0, pan=None) -> bool:
    """Dec 11 (H8): the camera (both ends of its move, scaled by the shot's dolly and slid by its pan) stays TABLE_NEAR_M from the work table's slab, so the table edge never counts as a thing between the camera and the scene (near_intrusion)"""
    import math
    from . import facemap
    f0, t0, lk = facemap.VIEWS[view]
    pn = list(pan) if pan is not None and len(pan) == 3 else [0.0, 0.0, 0.0]
    lo, hi = TABLE_BOX
    for e in (f0, t0):
        f = [lk[i] + (e[i] - lk[i]) * dolly + pn[i] for i in range(3)]
        d = math.sqrt(sum(max(lo[i] - f[i], 0.0, f[i] - hi[i]) ** 2 for i in range(3)))
        if d < TABLE_NEAR_M:
            return False
    return True


def face_reads(view: str, hs: int, dolly: float = 1.0, pan=None) -> bool:
    """A mid shows his FACE: three-quarter to the lens (face_angle_at <= FACE_PLAN_MAX) and not from above (cam_el_at <= EL_PLAN_MAX)."""
    return face_angle_at(view, hs, dolly, pan) <= FACE_PLAN_MAX and cam_el_at(view, hs, dolly, pan) <= EL_PLAN_MAX


def shot_type(el: float, r: float, ang: float) -> tuple:
    """Dec 11 (H6, Sam's eye on lemonade229: every mid the same waist-up eye-level counter picture although the composition gate counted them as different slots): the TYPE of a mid as the eye reads it = (camera height band, head size band, angle band).
    height: low (< 6 deg, table-edge on, the shop behind) / eye (6-14) / high (>= 14, looking down at his hands + face); size: wide (r < 0.23: the shop around him) / mid / tight (r >= 0.26); angle off his facing: front (< 20) / three-quarter (20-38) / side (>= 38)."""
    return ("low" if el < 6.0 else "eye" if el < 14.0 else "high", "wide" if r < 0.23 else "mid" if r < 0.26 else "tight", "front" if ang < 20.0 else "3q" if ang < 38.0 else "side")


def types_apart(a: tuple, b: tuple) -> bool:
    """two consecutive mids are different kinds of picture: they differ in at least 2 of (height, size, angle) (never the same height + size, never the same type)"""
    return sum(x != y for x, y in zip(a, b)) >= 2 and (a[0], a[1]) != (b[0], b[1])


def type_of(view: str, hs: int, dolly: float = 1.0, pan=None, r: float | None = None) -> tuple:
    """the shot type of mid camera `view` on side hs with the shot's dolly + pan (r = the planned head radius when known)"""
    rr = r if r else head_box(view, hs, dolly, pan)[2]
    return shot_type(cam_el_at(view, hs, dolly, pan), rr, face_angle_at(view, hs, dolly, pan))


def mid_type(arg: dict) -> tuple | None:
    """the shot type of a planned mid (its view, side, dolly, pan, slot)"""
    if arg.get("view") is None or arg.get("hs") is None:
        return None
    sl = arg.get("slot")
    return type_of(arg["view"], int(arg["hs"]), arg.get("dolly") or 1.0, arg.get("pan"), sl[2] if sl else None)


def same_framing(a: tuple, b: tuple) -> bool:
    """BUILD's same_framing (quality_gates.check_framing): head centre within 10% of the frame (x and y, of the 2-wide NDC) AND head size within 10%."""
    return abs(a[0] - b[0]) / 2 <= 0.10 and abs(a[1] - b[1]) / 2 <= 0.10 and abs(a[2] - b[2]) / max(a[2], b[2], 1e-6) <= 0.10


HEAD_R_PLAN = 0.245                                                           # Dec 10 (tea12 shots 9 + 12: the back of a huge head): his head box is at most this big (NDC half height; the outline x 1.3 then stays under the gate's 20% of the frame)
HERO_UP_PLAN = 0.27                                                          # the planner keeps a margin over the gate's 25% (hero_far: head top to table top / frame height)
HEAD_X_PLAN = 1.4                                                            # a head box may start this far out: acts/Ah.tsx pans the camera sideways (<= 0.9 m) to bring it inside +-0.88 (face_cut gate)


def hero_up(view: str, hs: int = -1) -> float:
    """Share of the frame height from the top of his head box down to the table top, for this mid camera (the gate's hero_far measure; 1.11 m of him over the table = 1.321 x the head radius)."""
    return 1.321 * head_box(view, hs)[2]


def head_fits(view: str, hs: int) -> bool:
    """Dec 9 (tea9, face_cut + hero_far): at the camera's middle his head box is not further out than the pan can bring in, and he is at least 25% of the frame tall."""
    cx, cy, r = head_raw(view, hs)
    return abs(cx) + r / (1080 / 1920) <= HEAD_X_PLAN and abs(cy) + r <= 0.9 and hero_up(view, hs) >= HERO_UP_PLAN and r <= HEAD_R_PLAN


def mid_cands(hs: int, heads: list, used: tuple = (), kind: str | None = None, near: list | None = None) -> list:
    """The mid cameras for a person standing on side hs: the camera on his side of the table (so the shot looks at his profile / three-quarter face, never the lens), whose head box is not the same as any of the last 3 mids'.
    Dec 10 (hands2b / hands3b: a mid camera used twice = repeated_shot 0.53-0.68, work_hidden): never a camera another mid of the reel already uses while a fresh one is left, never one the renderer measured hiding this act's work behind his head
    (hands_obj.head_bad). near = the head boxes the gate compares with (the 3 mids before + the 3 after in the playing order; the planner has only the earlier ones)."""
    from . import hands_obj
    base = [v for v in MID_VIEWS if view_ok(v) and (facemap_x(v) * hs >= 0.9) and face_angle(v, hs) <= 115.0 and head_fits(v, hs)]
    base = [v for v in base if face_reads(v, hs)] or [v for v in base if face_angle_at(v, hs) <= FACE_PLAN_MAX + 8] or base      # Dec 10 (tea22) + Dec 11 (tea228): a camera that films him from behind or from above is never a mid while one that shows his face is left
    if kind:
        base = [v for v in base if not hands_obj.head_bad(v, hs, kind)] or base
    ok_all = [v for v in base if not any(same_framing(head_box(v, hs), h) for h in heads)]      # Dec 10 (tea13 shot 18 vs 7, SSIM 0.50): the repeat gate compares a mid with EVERY earlier shot: first a head box unlike all earlier mids'
    ok = ok_all or [v for v in base if not any(same_framing(head_box(v, hs), h) for h in (heads[-3:] if near is None else near))]
    pool = ok or base or [v for v in MID_VIEWS if view_ok(v) and head_fits(v, hs)] or [v for v in MID_VIEWS if view_ok(v)]
    return [v for v in pool if v not in used] or pool


def facemap_x(view: str) -> float:
    from . import facemap
    return facemap.VIEWS[view][0][0]


def _pick(cands: list, last: list, used: set, kind: str, count: dict, prev_mid: str | None = None, prev_ins: str | None = None, avoid: tuple = (), ins_hist: list | None = None) -> str:
    """The camera for a shot: view_ok, and for an insert the framing rule for THIS act's object (insert_ok: the object never touches the edge, no sleeve over it). Order of
    preference: a camera never used in this script at all, then one not yet used with this act, then anything not in the last two; the per-script used-set means the
    same camera + object pair is only ever picked twice when every alternative is used up."""
    ok = [v for v in cands if view_ok(v)] or cands
    if prev_mid and cands[0] in MID_VIEWS:
        ok = [v for v in ok if mid_apart(prev_mid, v)] or ok
    if avoid:
        ok = [v for v in ok if v not in avoid] or ok                              # a result camera that was one of the last two results is a repeated picture (thumbnail gate)
    if prev_ins and cands[0] not in MID_VIEWS and cands[0] not in WIDE_VIEWS:
        ok = [v for v in ok if az_apart(prev_ins, v)] or ok                   # consecutive inserts look from a different side (>= 25 deg azimuth)
    base = kind[:-4] if kind.endswith("_mid") else kind
    far = [v for v in ok if v not in last[-2:]]
    for pool in ([v for v in far if ("*", v) not in used and (base, v) not in used], [v for v in far if (base, v) not in used], far, ok):
        if pool:
            if ins_hist is not None and cands[0] not in MID_VIEWS and cands[0] not in WIDE_VIEWS:
                return min(pool, key=lambda v: (count.get(v, 0), -ins_spread(v, ins_hist), ok.index(v)))      # the insert camera farthest (azimuth + elevation) from every earlier insert
            return min(pool, key=lambda v: (count.get(v, 0), ok.index(v)))
    return ok[0]


MIRROR_X = 0.2                                                               # acts/hands.ts pour: a camera whose x is more than this past the look point sees the vessel mirrored
POUR_HANDLE_CONE = 1.7                                                       # Dec 10 (hands2 / hands3: spout_hidden from cameras 58-59 degrees off the pour axis, actmidNr / actmidPr / acthI*): the vessel body hides the spout up to ~60 degrees (was 50)


def pour_side_ok(view: str) -> bool:
    """Dec 10 (tea13 shot 11: the kettle's body between the lens and the cup, the spout hidden): a pour insert never looks from the kettle's HANDLE side (acts/hands.ts pour: spout on the left (-x), handle on the right (+x), the cup under the spout):
    a camera whose line of sight runs within ~50 degrees of the pour axis from +x has the kettle in front of the cup and the spout behind its body."""
    from . import facemap
    f, t, lk = facemap.VIEWS[view]
    vx, vz = (f[0] + t[0]) / 2 - lk[0], (f[2] + t[2]) / 2 - lk[2]
    if vx > MIRROR_X:      # Dec 10: acts/hands.ts pour mirrors the vessel for a camera more than 0.2 m to the +x side (spout toward the lens), so those cameras see the spout: only the band the mirror does not cover is filtered
        return True
    return not (vx > 0 and abs(vz) < POUR_HANDLE_CONE * vx)


LOW_FLAT = {("serve", "hold"), ("open", "lid")}      # Dec 11: the hand steps whose two hands stay at one height (the table-height cameras see them flank the object); every other serve / pour / open step lifts one hand above the work


def low_flat(base: str, sub: str) -> bool:
    return (base, sub) in LOW_FLAT


def _views_for(kind: str, mid: bool, sub: str | None = None) -> list:
    """The cameras an act twin may use: a close-up from the close list (25-45 deg above the object; the steeper fallback list only when none of those can frame this object), a result from the mid list (a THROW result is the whole room: wide)."""
    if not mid:
        base = kind[len(ACT_PREFIX):] if kind.startswith(ACT_PREFIX) else kind
        low = [v for v in CLOSE_LOW if view_ok(v) and insert_ok(v, base)]
        if sub is not None and not low_flat(base, sub):      # Dec 11 (tea228 shot 16: a WRITE insert from acthLb, pitch -16: hands 2.4 diameters apart + forearm 3.0 + a desk cylinder at the lens, 3 fails from one camera; the old rule listed serve / pour / open only): a table-height camera is for the cells in LOW_FLAT, every other step (write, cook, fold, press ...: one hand works above the other) is shot from above. Dec 11 (tea24 shot 2: a table-height camera saw the tea bag hand lifted above the cup, its sleeve across the top): a step whose hands work at different heights is shot from above
            low = []
        n_ok = sum(insert_ok(v, base) for v in CLOSE_VIEWS if view_ok(v))
        views = CLOSE_VIEWS + low if n_ok >= 3 else CLOSE_VIEWS + low + CLOSE_FALLBACK
        if n_ok < CLOSE_MIN_LEGAL:      # Dec 12 (H24, the flat paper fold: 6-8 legal cameras for 8-10 inserts, so the picker ran out and took cameras that cannot frame it): a thin object also gets the steeper cameras that DO frame it by the gate's own size / sleeve / edge rules (insert_ok), and once enough legal ones exist the illegal ones leave the offer (the picker takes whatever it is offered)
            legal = [v for v in CLOSE_VIEWS if view_ok(v) and insert_ok(v, base)] + low + [v for v in CLOSE_FALLBACK if view_ok(v) and insert_ok(v, base)]
            views = legal if len(legal) >= 8 else views + [v for v in CLOSE_FALLBACK if view_ok(v) and insert_ok(v, base) and v not in views]
        if base == "pour":
            views = [v for v in views if pour_side_ok(v)] or views                  # Dec 10: a pour is shot from the side / the spout side, never from behind the kettle
        return views
    return WIDE_VIEWS if kind.startswith("hand_throw") else MID_VIEWS


def result_of(shots: list) -> list[list[int]]:
    """Shot indexes grouped by sentence (a long sentence was cut into pieces: act.off > 0 marks a continuation)."""
    groups: list[list[int]] = []
    for i, s in enumerate(shots):
        if "sent" in s:
            while len(groups) <= s["sent"]:
                groups.append([])
            groups[s["sent"]].append(i)
        elif groups and float((s.get("act") or {}).get("off") or 0) > 0:
            groups[-1].append(i)
        else:
            groups.append([i])
    return [g for g in groups if g]      # (a sentence whose every piece was dropped leaves an empty group)



def subs_for(bk: str, txt: str, vessel: str = "") -> list:
    """The hand steps an insert of act `bk` may show: the step list of the act, minus the steps that belong to another thing (SUB_NEEDS: the text names it) or to another vessel (SUB_VESSEL: a straw only in a glass, hands wrapped round a mug / cup only)."""
    subs = SUBS.get(bk) or [""]
    out = [x for x in subs if (not SUB_NEEDS.get((bk, x)) or re.search(SUB_NEEDS[(bk, x)], txt)) and (not SUB_VESSEL.get((bk, x)) or not vessel or vessel in SUB_VESSEL[(bk, x)])]
    return out or subs      # H25 (cupcake260 / plant261: the intro and closing lines name no single step, every step needs its own words, and the fallback showed ONE step 5 shots in a row): a line about the whole thing may show any step


def sig_target(bk: str, arg: dict) -> str:
    """the 'target' of a hand step's object cell: a pour's vessel; a serve's vessel (hands_obj: a glass, a mug and a cup on a saucer are three different objects, the table used to average them)"""
    return str(arg.get("vessel") or "") if bk == "serve" else str(arg.get("target") or "")


def named_subs(shots: list) -> set:
    """H26: the (act, hand step) pairs that SOME line of the reel names (SUB_NEEDS matches its text): those steps belong to that line's inserts. A line that names no step (an intro / closing line) may not take them (cupcake260: the intro took frost + ring, so the frosting line, which can only show frost steps, had one left for three inserts)."""
    out = set()
    for sh in shots:
        k = str((sh.get("act") or {}).get("kind") or "")
        if not k.startswith(ACT_PREFIX):
            continue
        bk, arg = k[len(ACT_PREFIX):].replace("_mid", ""), (sh["act"].get("arg") or {})
        txt = (str(arg.get("line") or "") + " " + str(arg.get("obj") or "")).lower()
        for x in SUBS.get(bk) or []:
            if SUB_NEEDS.get((bk, x)) and re.search(SUB_NEEDS[(bk, x)], txt):
                out.add((bk, x))
    return out


def phase_key(bk: str, obj) -> tuple:
    """H27: what shares one INS_PHASE budget: an act whose object is the same thing under every line's name (PHASE_BY_ACT) counts per act, the others per named object"""
    return (bk, "") if bk in PHASE_BY_ACT else (bk, str(obj or "").lower())


def pick_insert_sub(base: str, arg: dict, line_subs: dict, reel_subs: set, ins_sigs: list, phase_used: dict | None = None, named: set | None = None):
    """The hand step of an insert piece (Dec 10, hands2b / hands3b): the steps of the line not shown yet first, then those no other line showed; of those, the ones whose OBJECT (hands_obj.sig, measured: height + width) no earlier insert of this act showed
    (the gate's repeated_objects: the same height within 5% and about the same width = the same object). Returns the step, None when nothing is measured (the old order applies) or False when every step would repeat an object: the piece then becomes a
    result shot (the hero does the act at the counter), another kind of picture, never the same object again."""
    from . import hands_obj
    bk = base[len(ACT_PREFIX):]
    txt = (str(arg.get("line") or "") + " " + str(arg.get("obj") or "")).lower()
    subs = subs_for(bk, txt, str(arg.get("vessel") or ""))
    if named and subs[0] and bk in ONCE_PER_REEL and not any(SUB_NEEDS.get((bk, x)) and re.search(SUB_NEEDS[(bk, x)], txt) for x in SUBS.get(bk) or []):
        subs = [x for x in subs if (bk, x) not in named]      # H26: a line that names no step may only show steps no other line names
        if not subs:
            return False
    if not subs[0]:
        # Dec 12 (H24, smoothie231 shot 12 / grilledcheese227 shots 15 + 20: "same object" with no hand step to change): an act without hand steps shows its object in INS_PHASE distinct states (pose = measured extent); a further insert of the same object can only repeat one of them,
        # so it is the hero at the counter (a result shot) or joins the shot before it, never the same object again
        if phase_used is not None and bk in INS_PHASE and phase_used.get(phase_key(bk, arg.get("obj")), 0) >= INS_PHASE[bk][1]:
            return False
        return None
    mine = line_subs.get(str(arg.get("line") or ""), [])
    order = [x for x in subs if x not in mine and (base, x) not in reel_subs] + [x for x in subs if x not in mine and (base, x) in reel_subs]
    if bk in ONCE_PER_REEL:      # Dec 11 (hands2j / hands3j: serve inserts lift / lift / hold): a serve step of this vessel is shown ONCE in the reel (a repeat is the same picture, whatever the table knows about sizes); when every step was shown the piece is a result shot (the hero at the counter)
        order = [x for x in order if (base, x) not in reel_subs]
        if not order:
            return False
    pk, tg = str(arg.get("pkg") or ""), sig_target(bk, arg)
    sg = {x: hands_obj.sig(bk, x, pk, tg) for x in subs}
    if not any(sg.values()):
        if not order:      # H26 (cupcake260 shots 4/6/8: three inserts of one line, ONE hand step, 6 repeated_shot): nothing measured means no opinion on SIZES, but a hand step is never shown twice inside one line: every step of the line is used up, so the piece is a result shot (a line's insert count may not exceed its step's distinct hand steps)
            return False
        return order[0] if bk in ONCE_PER_REEL else None
    free = [x for x in order if not any(hands_obj.clash(sg[x], q) for kk, q in ins_sigs if kk == bk)]
    if free:
        return free[0]
    return False      # Dec 11 (cocoa230: 4 pour pieces of one line, 3 hand steps, the 4th + 5th "tilt carton" repeated the object because an EMPTY step list returned None = no opinion): nothing measured is free, so the piece is another kind of shot, never the same object again


def _ah_hands(shots: list, plan: dict, cap: int | None = None) -> None:
    """Whatever the generic passes did: every shot is in the brand's own workspace with the one recurring person (brand-coloured shirt), shows hand acts only
    (never idle), carries the theme. EVERY STEP (sentence) ends with its RESULT shot: the act's `_mid` twin (the outcome holds: the plane has flown and landed by the tape
    measure, the coffee is poured, the card is approved) from a mid / wide camera; a sentence with one piece is split into action + result. A long sentence gets a mid beat
    after every 3 close-ups. Close-ups rotate top-down (behind his head) / side cameras so no composition repeats (hands_problems)."""
    th = plan.get("hands") or {}
    # 1) split single-piece sentences into action + result
    out: list = []
    for gi, g in enumerate(result_of([{k: v for k, v in x.items() if k != "sent"} for x in shots])):
        for i in g:
            shots[i]["sent"] = gi
        if len(g) == 1 and shots[g[0]]["n"] >= 40 and str((shots[g[0]].get("act") or {}).get("kind") or "").startswith(ACT_PREFIX):
            s0 = shots[g[0]]
            n1 = round(s0["n"] * 0.55)
            r = {**s0, "a": s0["a"] + n1, "n": s0["n"] - n1, "act": {**s0["act"], "off": round(n1 / 30, 3)}}
            out += [{**s0, "n": n1}, r]
        else:
            out += [shots[i] for i in g]
    shots[:] = out
    groups = result_of(shots)
    lastv, used, count, seen_n, prev_mid, prev_ins, n_ins, mid_hist, ins_cams, ins_objs = [], set(), {}, [], None, None, 0, [], [], []
    mid_spots, ins_spots, lay_hist, surf_hist = [], [], [], []
    from . import hands_obj
    named_ = named_subs(shots)
    phase_used: dict = {}      # H24: (act, object) -> inserts planned without a hand step (each takes one phase of the act, INS_PHASE)
    ins_sigs, mid_used = [], []                                                                     # Dec 10: (act, (height, width)) of every planned insert's object, the cameras of the mids so far
    ins_seen, ins_sp_surf, ins_sp_bg = [], [], []
    from . import hands_look as _hl
    look = _hl.Look(th)
    ins_bgs = []      # Dec 11 (H9, tea228 shot 14: two pours in a row on the same backdrop colour: plan problem "insert backdrop repeats the previous insert's"): the backdrop of the previous insert, the picker never repeats it
    ins_looks, surf_uses, bg_uses, last_ins = [], {}, {}, None                                     # Dec 10: the calibrated look of every planned insert (idx, histogram), how often each surface / backdrop was used, the previous insert (idx, step, band, side)
    line_mids, mid_subs = {}, {}      # Dec 11 (H11): the hero mids of each line (LINE_MID_MAX), the hand steps of the mids so far per act (mid_sub)
    n_mid, mid_heads, line_ig, line_subs, reel_subs, last_sub = 0, [], {}, {}, set(), {}                                                  # Dec 9: the side of the table he stands on alternates every mid; the head boxes of the mids so far (same_framing)
    drops = []
    lasts = [g[-1] for g in groups if str((shots[g[-1]].get("act") or {}).get("kind") or "").startswith(ACT_PREFIX) and not str(shots[g[-1]]["act"]["kind"]).startswith("hand_throw")]      # Dec 11 (cocoa230 cadence notes): the sentence-last pieces, which MUST end on a result: the mid cap serves them before any mid beat or converted insert
    pal = []                                                                      # the brand palette an insert backdrop may take (consecutive inserts never share one)
    for q in (th.get("mat"), th.get("accent"), th.get("accent2"), th.get("table"), th.get("top")):
        if q and q not in pal:
            pal.append(q)
    for g in groups:
        for j, idx in enumerate(g):
            s = shots[idx]
            a = s.get("act") or {}
            k = str(a.get("kind") or "")
            if not k.startswith(ACT_PREFIX):
                continue
            s["set"] = th.get("set", s.get("set"))
            s["chars"] = s["chars"][:1]
            if th.get("hero") and s["chars"]:
                s["chars"][0]["look"] = dict(s["chars"][0]["look"], jacket=th["mat"])        # the shirt is the brand colour, whatever the colour pass thinks of it
            for q in ("cards", "things", "pops", "outro", "build", "fx", "hit", "alt", "cam", "coins", "arr", "t0"):
                s.pop(q, None)
            s["cards"], s["things"] = [], []
            for q in ("zoom", "side"):
                a.pop(q, None)                                                         # the views below ARE the variety
            base = k[:-4] if k.endswith("_mid") else k
            result = j == len(g) - 1 or (j > 0 and j % 3 == 0 and base != "hand_throw") or (base == "hand_throw" and j > 0 and j % 2 == 0)   # the sentence's last piece shows its result; a mid beat after 3 close-ups; a THROW: the wind-up close-up, then (Dec 12, H23) the pieces alternate a GLIDE close-up (the plane alone in motion) and a wide of the flight, so a throw line is never a run of wides (paperplane226: 10 wides of one flight, 15 repeats)
            later_lasts = sum(1 for x in lasts if x > idx)
            is_last = j == len(g) - 1
            capped = bool(result and cap is not None and base != "hand_throw" and (cap - n_mid <= (0 if is_last else later_lasts)))      # Dec 11: more hero mids than distinct composition slots: the excess shows the line as an insert of the hands on the work instead. The slots go to the sentence-last pieces first (a sentence ends on its result), then to mid beats / converted inserts
            lk0 = str((a.get("arg") or {}).get("line") or "")
            line_full = base != "hand_throw" and line_mids.get(lk0, 0) >= LINE_MID_MAX.get(base[len(ACT_PREFIX):], 99)
            if result and line_full and idx > 0 and is_last and all(x in drops for x in g[:-1]):      # Dec 11 (H11): the only piece of its sentence left and the line shows its mid poses already: its frames go to the shot before it (no sentence is left without a result)
                drops.append(idx)
                continue
            if result and not capped and not is_last and line_full:      # Dec 11 (H11, cocoa230: 6 serve mids "lift"): a mid beat past the line's poses is an insert of the hands instead (the last piece of a sentence always ends on its result)
                capped = True
            if capped:
                result = False
            sub_pre = None
            if not result and base != "hand_throw":      # Dec 10 (hands2b / hands3b, repeated_shot "same object"): pick this insert's hand step NOW, against the objects the earlier inserts showed (hands_obj.sig: measured by the real renderer)
                sub_pre = pick_insert_sub(base, a.get("arg") or {}, line_subs, reel_subs, ins_sigs, phase_used, named_)
                if sub_pre is False and capped:      # no mid slot left and no new hand step to show: the piece joins the shot before it (that shot runs on), never a repeated picture
                    drops.append(idx)
                    continue
                elif sub_pre is False and cap is not None and base != "hand_throw" and cap - n_mid <= later_lasts:      # no composition slot to spare for a converted piece (the later sentences' results come first)
                    drops.append(idx)
                    continue
                elif sub_pre is False and line_full and idx > 0 and not is_last:      # Dec 11 (H11): nothing new to show as an insert and the line has all its mid poses: the piece joins the shot before it
                    drops.append(idx)
                    continue
                elif sub_pre is False:      # every hand step of this piece would show an object an earlier insert of this act already showed: the piece is the hero doing the act at the counter (a result shot), another kind of shot
                    result, sub_pre = True, None
            a["kind"] = base + ("_mid" if result else "")
            if result:
                a["off"] = round(max(0, (s["a"] - shots[g[1]]["a"]) / 30), 3) if base == "hand_throw" and len(g) > 1 else 0   # the result twin starts at its own outcome time (a throw: the flight, then the landing)
            hs = -1 if n_mid % 2 == 0 else 1
            cands = mid_cands(hs, mid_heads, tuple(mid_used), base[len(ACT_PREFIX):]) if result and not a["kind"].startswith("hand_throw") else _views_for(a["kind"], result, sub_pre or "")
            if result and base == "hand_pour":      # Dec 10 (hands2 / hands3 spout_hidden + spout_away on the pour mids): a pour result never looks from the vessel's handle side either
                cands = [v for v in cands if pour_side_ok(v)] or cands
            adj = bool(not result and last_ins and last_ins[0] == idx - 1 and last_ins[1] == base)
            if adj:      # Dec 10 (tea16 shots 13 / 14: two pours in a row): the second insert of the same step is a clearly different composition: another angle band (side-on vs three-quarter) and the other side of the room when the cameras allow
                c2 = [v for v in cands if angle_band(v) != last_ins[2] and cam_side(v) != last_ins[3]] or [v for v in cands if angle_band(v) != last_ins[2]] or [v for v in cands if cam_side(v) != last_ins[3]]
                cands = c2 or cands
            if not result and sub_pre:      # Dec 10: a camera that measured a forearm longer than the gate allows for this (act, step, package) is not planned again
                cands = [v for v in cands if not hands_obj.fore_bad(v, base, sub_pre, str((a.get("arg") or {}).get("pkg") or ""))] or cands
            s["view"] = _pick(cands, lastv, used, a["kind"], count, prev_mid if result else None, None if result else prev_ins, tuple(mid_hist[-2:]) if result and not a["kind"].startswith("hand_throw") else (), None if result else ins_cams)
            _txt = (str((a.get("arg") or {}).get("line") or "") + " " + str((a.get("arg") or {}).get("obj") or "")).lower()
            subs = subs_for(base[len(ACT_PREFIX):], _txt, str((a.get("arg") or {}).get("vessel") or ""))
            if result and not a["kind"].startswith("hand_throw"):
                line_mids[lk0] = line_mids.get(lk0, 0) + 1
                mid_heads.append(head_box(s["view"], hs if facemap_x(s["view"]) * hs >= 0.9 else -hs))
                mid_used.append(s["view"])
                if facemap_x(s["view"]) * hs < 0.9:
                    hs = -hs                                                                 # (a fallback camera on the other side: he stands on that side)
                n_mid += 1
            if result and not a["kind"].startswith("hand_throw"):
                prev_mid = s["view"]
                mid_hist.append(s["view"])
            count[s["view"]] = count.get(s["view"], 0) + 1
            from . import facemap
            a["arg"] = dict(a.get("arg") or {}, view=s["view"], cam=[list(p) for p in facemap.VIEWS[s["view"]]])
            lk_ = str((a.get("arg") or {}).get("line") or "")      # the pieces of one sentence may sit in several groups: count its inserts by the line's text
            ig = line_ig.get(lk_, 0)
            if base == "hand_throw" and not result and j > 0:
                a["arg"]["sub"] = "glide"      # H23: the throw close-up after the wind-up shows the plane gliding alone (acts/hands.ts thr)
            if subs[0]:
                if not result:      # a step shows each of its hand steps once, and prefers one no other line of the reel has shown (two pours into the same cup = the same picture)
                    mine = line_subs.setdefault(lk_, [])
                    pick = [x for x in subs if x not in mine and (base, x) not in reel_subs] or [x for x in subs if x not in mine] or subs
                    sub_i = sub_pre or pick[0]
                    mine.append(sub_i)
                    reel_subs.add((base, sub_i))
                    last_sub[lk_] = sub_i
                    sg_ = hands_obj.sig(base[len(ACT_PREFIX):], sub_i, str(a["arg"].get("pkg") or ""), sig_target(base[len(ACT_PREFIX):], a["arg"]))
                    if sg_:
                        ins_sigs.append((base[len(ACT_PREFIX):], sg_))
                else:
                    sub_i = last_sub.get(lk_, subs[0])
                    if base[len(ACT_PREFIX):] in MID_POSE_KINDS:      # Dec 11 (H11): a mid shows the step the line names, another one than the mids before it
                        sub_i = mid_sub(subs, lk_, mid_subs.setdefault(base, []))
                        mid_subs[base].append(sub_i)
                a["arg"]["sub"] = MID_SUB.get(sub_i, sub_i) if result else sub_i
            elif not result and base[len(ACT_PREFIX):] in INS_PHASE and base != "hand_throw":
                k_ph = phase_key(base[len(ACT_PREFIX):], (a.get("arg") or {}).get("obj"))
                phase_used[k_ph] = phase_used.get(k_ph, 0) + 1
            if result and not a["kind"].startswith("hand_throw"):
                a["arg"]["hs"] = hs
                a["arg"]["noextra"] = 1      # Dec 11 (H10, lemonade229 shot 18 peek_head, tea228 shots 9 + 15 before it): a mid shows HIM at the table, no bystander of the room: a floating head over the furniture is impossible, the room keeps its furniture
                seen_ = {mid_key(q) for q in (x["act"].get("arg") or {} for x in shots[:idx]) if q.get("surf") and q.get("hs") is not None}      # Dec 10 (tea14): the repeat key is checked AT PLAN TIME against every earlier mid
                sp_, lay_ = pick_mid_slot(base[len(ACT_PREFIX):], s["view"], hs, seen_, mid_spots, lay_hist)
                mid_spots.append(sp_)
                a["arg"]["spot"] = sp_
                a["at"] = list(SPOT_AT[sp_])
                a["arg"]["lay"] = lay_
                lay_hist.append(sp_)
                sf_ = pick_surf(surf_hist, "mid", idx)
                a["arg"]["surf"] = sf_
                surf_hist.append((idx, a["arg"]["surf"], "mid"))
            if not result:
                line_ig[lk_] = ig + 1
            nth = sum(1 for u in seen_n if u == (a["kind"], s["view"]))
            seen_n.append((a["kind"], s["view"]))
            if not result:
                prev_ins = s["view"]
                ins_cams.append(s["view"])
                a["arg"]["yaw"] = round(2.1 * sum(1 for q in ins_objs if q == a["arg"].get("obj")), 2)      # the same object shown again turns about its axis (handle / spout on another side): its crop differs
                ins_objs.append(a["arg"].get("obj"))
                if pal:
                    a["arg"]["bg"] = pal[n_ins % len(pal)]                            # the backdrop colour rotates through the brand palette
                if base[len(ACT_PREFIX):] in INS_OFF:       # Dec 10 (tea12 shot 13, obj_small 12.3%): an insert starts where the step is STEADY (the jug already tipped, the stream falling), not at the arrival: the object's extent stays put, so it is framed bigger. Dec 10 (tea13 shot 11, off 1.5: the kettle already lifting away over no stream): EVERY pour insert starts there, a continuation piece too
                    a["off"] = INS_OFF[base[len(ACT_PREFIX):]]
                if (base[len(ACT_PREFIX):], a["arg"].get("sub")) in INS_OFF_SUB:
                    a["off"] = INS_OFF_SUB[(base[len(ACT_PREFIX):], a["arg"].get("sub"))]
                if base[len(ACT_PREFIX):] in INS_PHASE and a["arg"].get("sub") != "glide":      # Dec 12 (H22): the same object shown again starts at another phase of the act (a glide insert has its own loop from 0)
                    ph_step, ph_n = INS_PHASE[base[len(ACT_PREFIX):]]
                    off0_ = float(a.get("off") or 0)
                    n_ph = (phase_used.get(phase_key(base[len(ACT_PREFIX):], a["arg"].get("obj")), 1) - 1) if base[len(ACT_PREFIX):] in PHASE_BY_ACT else sum(1 for q in ins_objs[:-1] if q == a["arg"].get("obj"))
                    a["off"] = round(min(off0_ + ph_step * (n_ph % ph_n), max(off0_, 2.9 - s["n"] / 30)), 3)      # (never past the act's end: the last seconds are the finished object held still)
                a["arg"]["dur"] = round(s["n"] / 30, 3)                                  # the seconds of the act this insert really shows: the object is fitted over that window
                a["arg"]["t0"] = float(a.get("off") or 0)
                a["arg"]["size"] = "tight" if n_ins % 2 == 0 else "wide"             # size class alternates: tight (28-45% of the frame) / wide (20-42%)
                n_ins += 1
                ks_, dolly_, _ok = insert_setup(s["view"], base[len(ACT_PREFIX):])
                a["arg"]["ks"] = ks_
                near_ = [h_ for j_, h_ in ins_looks if idx - j_ < INS_WINDOW]
                pl_ = pick_ins_look(look, s["view"], near_, ins_seen, ins_spots, STEP_SPOTS.get(base[len(ACT_PREFIX):]) or list(SPOT_AT), surf_uses, bg_uses, pal, adj, prev_bg=(ins_bgs[-1] if ins_bgs else None))
                if pl_ is not None:      # Dec 10: the calibrated look (hands_look) decides place + table layout + surface + backdrop, the gate's own histogram metric against every insert inside the repeat window
                    sp_, lay_, sf_, bg_, _ms = pl_
                    ins_spots.append(sp_)
                    a["arg"]["spot"], a["arg"]["lay"], a["arg"]["surf"] = sp_, lay_, sf_
                    a["at"] = list(SPOT_AT[sp_])
                    if bg_:
                        a["arg"]["bg"] = bg_
                    else:
                        a["arg"].pop("bg", None)
                    ins_seen.append(ins_key(a["arg"], s["view"]))
                    lay_hist.append(sp_)
                    surf_hist.append((idx, sf_, angle_band(s["view"])))
                    ins_looks.append((idx, look.look(s["view"], sp_, sf_, bg_)))
                    ins_bgs.append(bg_)
                    surf_uses[sf_] = surf_uses.get(sf_, 0) + 1
                    bg_uses[bg_] = bg_uses.get(bg_, 0) + 1
                    last_ins = (idx, base, angle_band(s["view"]), cam_side(s["view"]))
                else:
                    sp_, lay_ = pick_ins_slot(base[len(ACT_PREFIX):], s["view"], ins_spots, ins_seen, lay_hist)      # Dec 10 (tea15): the repeat key (place + table look + camera side) is planned unique against EVERY earlier insert; each insert is shot in its own place, with its own table layout, surface and backdrop
                    ins_spots.append(sp_)
                    a["arg"]["spot"] = sp_
                    a["at"] = list(SPOT_AT[sp_])
                    a["arg"]["lay"] = lay_
                    ins_seen.append(ins_key(a["arg"], s["view"]))
                    lay_hist.append(sp_)
                    a["arg"]["surf"] = pick_surf(surf_hist, angle_band(s["view"]), idx, [x[1] for x in ins_sp_surf if x[0] == sp_])
                    surf_hist.append((idx, a["arg"]["surf"], angle_band(s["view"])))
                    ins_sp_surf.append((sp_, a["arg"]["surf"]))
                    if pal:
                        bgs_ = {x[1] for x in ins_sp_bg if x[0] == sp_} | ({ins_sp_bg[-1][1]} if ins_sp_bg else set())      # the backdrop colour: one no earlier insert in this place has, never the previous insert's
                        rot_ = [pal[(n_ins - 1 + q_) % len(pal)] for q_ in range(len(pal))]
                        a["arg"]["bg"] = next((c for c in rot_ if c not in bgs_), a["arg"].get("bg"))
                        ins_sp_bg.append((sp_, a["arg"]["bg"]))
                # the act fits ITSELF to this camera at build time (acts/hands.ts self-framing: biggest scale whose box stays inside the frame, never cut); ks is only a starting hint             # the object fills ~30% of the insert, whatever the act's real size
            if result:      # Dec 8: a result shot is fitted over the seconds it really shows too (the face-clear fit judged act seconds 1.2-2.8, a shot that shows 0-0.6 s had the cup flying across his face)
                a["arg"]["dur"] = round(s["n"] / 30, 3)
                a["arg"]["t0"] = float(a.get("off") or 0)
            a["arg"]["var"] = nth                                                      # 0, 1 = mirrored room, 2 = unavoidable repeat (hands_problems flags it)
            if not result and nth == 0 and a["arg"].get("obj") in ins_objs[:-1]:      # Dec 10 (tea16 shot 14 vs 13, the same milk pour, object-crop SSIM 0.61): the same object shown again is shot MIRRORED (the crop is the object's pose: jug / cup sides swap)
                a["arg"]["var"] = 1
                seen_n.append((a["kind"], s["view"]))
            used.add((base, s["view"]))
            used.add(("*", s["view"]))
            lastv.append(s["view"])
            s["act"] = a
    for idx in reversed(drops):      # Dec 11: a dropped piece's frames go to the shot before it (or after it when it opens the reel)
        k = idx - 1 if idx > 0 else idx + 1
        shots[k]["n"] += shots[idx]["n"]
        if idx == 0:
            shots[k]["a"] = shots[idx]["a"]
        del shots[idx]
    # Dec 10: the framing slot allocator: every mid gets its own head slot (size tier x side x height), the camera is driven there with arg.dolly / arg.pan (pipeline/framing_slots.py)
    from . import framing_slots
    framing_slots.assign_mid_slots(shots)
    if len(framing_slots.mids_of(shots)) > framing_slots.CELL_LOOK + 1:      # Dec 11 (H14): a long mid run asks for the widest cell spread first (no shared framing cell within 7 / 6 / 5 mids: the pixel rule met same-cell repeats 6-8 mids apart), the narrow rule below stays the floor
        for cl in framing_slots.CELL_WIDE:
            if framing_slots.assign_global(shots, cell_look=cl):
                break
    if composition_repeats(shots):      # Dec 11: what the greedy walk could not place, the backtracking pass over all mids at once may
        framing_slots.assign_global(shots)
    framing_slots.assign_throw_slots(shots)      # Dec 12 (H22): a throw's near-wide result takes its own head slot too (hero_far / same_framing / repeated_shot of the wide results)


def composition_repeats(shots: list) -> list:
    """the mids whose planned composition (head slot, camera height, table class) repeats an earlier mid's (repeat_check.comp_dist, the gate's rule)"""
    from . import framing_slots
    from .repeat_check import comp_dist, repeated_compositions
    rows, views = [], []
    for i in framing_slots.mids_of(shots):
        a = shots[i]["act"]["arg"]
        sl = a.get("slot") or head_box(a["view"], a["hs"], a.get("dolly") or 1.0, a.get("pan"))
        rows.append((i, (*sl[:3], cam_elev_at(a["view"], a["hs"], a.get("dolly") or 1.0, a.get("pan")), LAY_CLASS.get(a.get("lay"), "rect"))))
        views.append(a["view"])
    bad = {x["shot"] for x in repeated_compositions(rows)}
    keys = {}
    for i, _c in rows:      # the same place + table look + side (hands_problems' mid_key) is a repeated picture of him too
        k_ = mid_key(shots[i]["act"]["arg"])
        if k_ in keys:
            bad.add(i)
        keys.setdefault(k_, i)
    tys = [mid_type(shots[i]["act"]["arg"]) for i, _c in rows]
    for n in range(1, len(rows)):      # Dec 11 (H6): consecutive mids are different TYPES of picture (height, size, angle), not only different head slots
        if tys[n] and tys[n - 1] and not types_apart(tys[n - 1], tys[n]):
            bad.add(rows[n][0])
    boxes = [r[1][:3] for r in rows]
    for n, (i, _c) in enumerate(rows):      # same_framing: his head box against the 3 mids before it, with the planner's margin (the greedy walk only preferred it)
        if any(framing_slots.same(boxes[n], boxes[m], framing_slots.MARGIN) for m in range(max(0, n - framing_slots.LOOKBACK), n)):
            bad.add(i)
    for n, (i, _c) in enumerate(rows):      # Dec 11 (H13): the same framing cell (|x|, y, r; table class ignored) as one of the CELL_LOOK mids before it
        if any(framing_slots.cell(boxes[n]) == framing_slots.cell(boxes[m]) for m in range(max(0, n - framing_slots.CELL_LOOK), n)):
            bad.add(i)
    for n, (i, c) in enumerate(rows):      # Dec 11 (H17: cloud 48914362867, cocoa 16 vs 5 SSIM 0.58, lemonade 12 vs 1 0.51): the same framing cell at ANY distance needs cameras CELL_EL deg apart in height (framing_slots.CELL_EL, measured on 70 same-cell pairs)
        if any(framing_slots.cell(boxes[n]) == framing_slots.cell(boxes[m]) and abs(cam_elev(views[n]) - cam_elev(views[m])) < framing_slots.CELL_EL for m in range(n)):
            bad.add(i)
    for n, (i, c) in enumerate(rows):      # Dec 11 (lemonade229 shot 18 vs 13, SSIM 0.52): the same camera + head slot on another table class is still the same picture
        if i not in bad and any(views[m] == views[n] and comp_dist(c, (*c2[:4], c[4])) <= 1.0 for m, (_j, c2) in enumerate(rows[:n])):
            bad.add(i)
    return sorted(bad)


def object_clashes(shots: list) -> list:
    """Dec 11 (cocoa230 / lemonade229: 3 + 2 repeated_shot "same object"): [(insert, earlier insert)] pairs whose step object the table predicts as the SAME object (hands_obj.clash: the gate's height + width rule with a margin) in two inserts of one act kind.
    A camera, a table or a backdrop cannot cure these (the gate measures the object's own world box): the piece needs another hand step / package / vessel, or another kind of shot."""
    from . import hands_obj
    seen, out = [], []
    for i, s in enumerate(shots):
        a = s.get("act") or {}
        k = str(a.get("kind") or "")
        if not k.startswith(ACT_PREFIX) or k.endswith("_mid") or k.startswith("hand_throw"):
            continue
        arg = a.get("arg") or {}
        bk = k[len(ACT_PREFIX):]
        if bk in INS_PHASE and float(arg.get("t0") or 0) > 0.05:      # Dec 12 (H22): an insert started at another PHASE of the act shows another pose / extent of the object than the table's cell (measured at the act's start): unmeasured = never a predicted clash; the gate measures it
            continue
        sg = hands_obj.sig(bk, str(arg.get("sub") or ""), str(arg.get("pkg") or ""), sig_target(bk, arg))
        if not sg:
            continue
        bk2 = (bk, str(arg.get("obj") or "")) if bk in INS_PHASE else bk      # Dec 12 (H22): a bread stack and a cheese stack are two objects (the table's cell is per act, not per item)
        for j, kk, q in seen:
            if kk == bk2 and hands_obj.clash(sg, q):
                out.append((i, j))
                break
        seen.append((i, bk2, sg))
    return out


def insert_slots(shots: list) -> tuple:
    """(inserts planned, inserts with an object of their own): the plan check's count of inserts against distinct insert objects (the insert twin of free_slots)"""
    n = sum(1 for s in shots if str((s.get("act") or {}).get("kind") or "").startswith(ACT_PREFIX) and not str(s["act"]["kind"]).endswith("_mid") and not str(s["act"]["kind"]).startswith("hand_throw"))
    return n, n - len(object_clashes(shots))


def plan_rule_fails(shots: list) -> set:
    """{(rule, shot)} of every plan-time rule a shot list breaks: hands_problems' lines (numbers folded), the predicted object clashes between inserts, the mids that repeat a composition. The shot search compares this set before / after a candidate (shot_search.HandsGate.joint_ok)."""
    out = {(re.sub(r"[0-9]+(?:[.][0-9]+)?", "#", m.split(": ", 1)[-1])[:70], int(re.match(r"shot ([0-9]+)", m).group(1))) for m in hands_problems(shots) if re.match(r"shot ([0-9]+)", m)}
    out |= {("repeated_object", i) for i, _j in object_clashes(shots)}
    out |= {("repeated_composition", i) for i in composition_repeats(shots)}
    return out


def free_slots(shots: list) -> tuple:
    """(hero mids planned, mids with their own composition): the plan check's count of mids against free composition slots"""
    from . import framing_slots
    return len(framing_slots.mids_of(shots)), len(framing_slots.mids_of(shots)) - len(composition_repeats(shots))


def ah_hands(shots: list, plan: dict) -> None:
    """ah_hands plans every step's result as a hero mid; the planner never plans more mids than there are distinct composition slots (Dec 11, 230: 13 mids for ~12 slots): while a mid repeats an earlier one's composition, the cap on mids drops by the repeats and the reel is planned again, the excess mids becoming inserts of the hands on the work."""
    import copy
    snap = copy.deepcopy(shots)
    _ah_hands(shots, plan)
    cap = None
    for _ in range(14):
        rep = composition_repeats(shots)
        if not rep:
            break
        from . import framing_slots
        cap = (cap if cap is not None else len(framing_slots.mids_of(shots))) - 1      # Dec 11: one mid less at a time (the old step of len(rep) overshot: cocoa230 planned 8 of the 13 slots it had)
        shots[:] = copy.deepcopy(snap)
        _ah_hands(shots, plan, cap)
