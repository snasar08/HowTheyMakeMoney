"""Dec 3 style 3 "WORLD" format: what-if / big-idea Shorts where every line is a literal picture at world scale.
Writer tags per line (toon entry): {"picture": <word>, "move": push|orbit|pullout|fly}. Free code does the rest:
  * world_theme(script): ONE world per topic (palette, sky, time of day, ground, deco, signature prop, landmarks), seeded by the script id
  * pic_key(word, line): the picture word -> a set-piece key (earth, ringearth, pile, line, stack, question, thing:<name>, sign)
  * world_shots(plan, shots): replaces the generic shots by continuous-camera world shots (toon/src/videos/afterhour/worldpic.ts)
"""
import re

MOVES = ("push", "orbit", "pullout", "fly")
NUM = re.compile(r"\d[\d,\.]*\s*(?:billion|million|thousand|years?|days?|km|kilometers|times|laps|%)?", re.I)

# ---- per-topic worlds: first matching row wins (company + title + tags + name_sub + every line); the script id seeds the details ----
# name: (regex, palette). sky = [top, horizon]; pad = ground colour; rim = glowing pad edge; acc = accent list; tod = day/dusk/night;
# deco = scenery kinds; prop = the story's signature item; stars = bool
THEMES = [
    ("candy", r"m&m|oreo|candy|chocolate|doughnut|donut|krispy|cookie|sweet|sugar|ice cream", dict(
        sky=["#ff9ccf", "#fff0c9"], pad="#ffd9ec", rim="#ff4fa3", acc=["#ff4fa3", "#35c5f0", "#ffd23f", "#7be06b", "#a86bff"], tod="day", stars=False,
        deco=["lollipops", "cones", "clouds"], prop="donut", sun="#fff4e0", land=["factory"])),
    ("gaming", r"switch|nintendo|minecraft|roblox|pok[eé]mon|playstation|xbox|game|gaming|esports|console|lego", dict(
        sky=["#1a0b4d", "#7a2cff"], pad="#2b1a6b", rim="#2ee6ff", acc=["#2ee6ff", "#ff3df2", "#ffd23f", "#6bff8a"], tod="night", stars=True,
        deco=["neon", "crystals", "clouds"], prop="brick", sun="#b9a6ff", land=["controller", "console"])),
    ("energy", r"red bull|energy drink|monster|soda|\bcans?\b|beverage|drink|coffee|cola", dict(
        sky=["#0a1c5c", "#ff7a59"], pad="#1d3a8a", rim="#7fd4ff", acc=["#7fd4ff", "#ff4757", "#ffd23f", "#c9ced6"], tod="dusk", stars=True,
        deco=["neon", "clouds", "crystals"], prop="can", sun="#ffd9b0", land=["rocket", "stadium"])),
    ("pizza", r"pizza|domino|burger|mcdonald|fries|restaurant|kitchen|chicken|taco|food", dict(
        sky=["#ff8a3d", "#ffe29a"], pad="#c9482a", rim="#ffd23f", acc=["#ffd23f", "#e63946", "#2fae4f", "#fff4d6"], tod="dusk", stars=False,
        deco=["buildings", "trees", "clouds"], prop="pizza", sun="#ffd9a0", land=["house", "factory"])),
    ("stream", r"netflix|youtube|reels|spotify|stream|video|watch|tiktok|music|movie|show", dict(
        sky=["#12000a", "#7a0d2a"], pad="#2a0a14", rim="#ff2d55", acc=["#ff2d55", "#ffd23f", "#fff4e0", "#2ee6ff"], tod="night", stars=True,
        deco=["buildings", "neon", "crystals"], prop="card", sun="#ffb0b8", land=["tv", "stadium"])),
    ("money", r"visa|bank|cash|dollar|salary|\bnba\b|pay|money|price|million|billion|card", dict(
        sky=["#0b4a34", "#d9f5c8"], pad="#1f7a52", rim="#ffd23f", acc=["#ffd23f", "#2fae4f", "#fff4d6", "#17a2b8"], tod="day", stars=False,
        deco=["buildings", "trees", "clouds"], prop="coin", sun="#fffbe0", land=["house", "factory"])),
    ("deliver", r"amazon|uber|deliver|driver|package|truck|ride|prime|doordash", dict(
        sky=["#3aa0ff", "#e6f6ff"], pad="#5d6b7a", rim="#ff9f1c", acc=["#ff9f1c", "#2ec4b6", "#e71d36", "#fff4d6"], tod="day", stars=False,
        deco=["buildings", "trees", "clouds"], prop="box", sun="#fff7e0", land=["truck", "house"])),
]
# ---- Dec 3 (Sam): the world is the COMPANY'S OWN place, never a generic category place. company regex -> brand dressing:
# colours only (never a logo / mascot), the name as plain text on walls + signs, the products as decor + props, the kind of HQ it really has.
# hq: office (glass HQ tower + lobby wall), factory (sheds + stacks + conveyor), studio (big stage boxes + lights), lab (domes + racks), store (flat shop front + awnings)
COMPANIES = [
    (r"red bull", dict(text="RED BULL", cols=["#1c2a5a", "#c9ced6", "#ffc21a", "#e4002b"], prop="can", hq="office", sky=["#0a1c5c", "#ff7a59"], tod="dusk", stars=True, sun="#ffd9b0")),
    (r"m&m|mars", dict(text="M&M'S", cols=["#e4002b", "#ffd100", "#00a651", "#00aeef", "#f7941d", "#7a4a2a"], prop="candy", hq="office", sky=["#6fb7ff", "#fff4d6"], tod="day", stars=False, sun="#fff7e0", extra=["jars", "sorter"])),
    (r"nvidia", dict(text="NVIDIA", cols=["#76b900", "#111111", "#2b2b2b", "#e8ffd0"], prop="gpu", hq="lab", sky=["#050805", "#1f3a05"], tod="night", stars=True, sun="#caff7a", extra=["screens", "racks"])),
    (r"nintendo|switch", dict(text="NINTENDO", cols=["#e60012", "#ffffff", "#00a0e9", "#444444"], prop="console", hq="office", sky=["#7fd0ff", "#ffffff"], tod="day", stars=False, sun="#fffbe8", extra=["screens"])),
    (r"krispy", dict(text="KRISPY KREME", cols=["#00703c", "#ffffff", "#e4002b", "#f5d6a0"], prop="donut", hq="factory", sky=["#9be3b0", "#f4fff0"], tod="day", stars=False, sun="#fff6e0")),
    (r"domino", dict(text="DOMINO'S", cols=["#006491", "#e31837", "#ffffff"], prop="pizza", hq="store", sky=["#ff8a3d", "#ffe29a"], tod="dusk", stars=False, sun="#ffd9a0")),
    (r"mcdonald", dict(text="MCDONALD'S", cols=["#da291c", "#ffc72c", "#ffffff"], prop="burger", hq="store", sky=["#ffb347", "#ffe9a8"], tod="dusk", stars=False, sun="#ffe2a0")),
    (r"netflix", dict(text="NETFLIX", cols=["#e50914", "#141414", "#ffffff"], prop="card", hq="studio", sky=["#050000", "#5a0a12"], tod="night", stars=True, sun="#ffb0b8", extra=["screens"])),
    (r"youtube|reels|tiktok", dict(text="VIDEO HQ", cols=["#ff0000", "#ffffff", "#282828"], prop="card", hq="studio", sky=["#1a1a1a", "#7a1a1a"], tod="night", stars=True, sun="#ffb0b8", extra=["screens"])),
    (r"spotify", dict(text="SPOTIFY", cols=["#1db954", "#191414", "#ffffff"], prop="card", hq="studio", sky=["#0b2b14", "#1db954"], tod="dusk", stars=True, sun="#baffd0")),
    (r"amazon|prime", dict(text="AMAZON", cols=["#ff9900", "#232f3e", "#ffffff"], prop="box", hq="factory", sky=["#3aa0ff", "#e6f6ff"], tod="day", stars=False, sun="#fff7e0", extra=["conveyor"])),
    (r"uber|doordash", dict(text="UBER", cols=["#111111", "#ffffff", "#06c167"], prop="box", hq="office", sky=["#2a3a5a", "#9fb4d0"], tod="dusk", stars=False, sun="#fff0d0")),
    (r"lego", dict(text="LEGO", cols=["#e3000b", "#ffd500", "#0055bf", "#00852b"], prop="brick", hq="factory", sky=["#7fc4ff", "#ffffff"], tod="day", stars=False, sun="#fffbe0")),
    (r"visa", dict(text="VISA", cols=["#1a1f71", "#f7b600", "#ffffff"], prop="card", hq="office", sky=["#10205a", "#9fb7ff"], tod="day", stars=False, sun="#fff4dc", extra=["screens"])),
    (r"roblox|minecraft|microsoft", dict(text="GAME HQ", cols=["#00a2ff", "#393b3d", "#ffd23f", "#3fae49"], prop="brick", hq="studio", sky=["#1a0b4d", "#4a7aff"], tod="dusk", stars=True, sun="#b9d6ff")),
    (r"pok[eé]mon", dict(text="POKEMON", cols=["#ffcb05", "#3b4cca", "#cc0000", "#ffffff"], prop="card", hq="studio", sky=["#4a7aff", "#fff0a0"], tod="day", stars=False, sun="#fffbe0")),
    (r"oreo|mondelez", dict(text="OREO", cols=["#0b3c8f", "#ffffff", "#2a1a14"], prop="cookie", hq="factory", sky=["#3a6fd0", "#e0ecff"], tod="day", stars=False, sun="#fff7e0")),
    (r"nba|basketball", dict(text="NBA TEAM", cols=["#1d428a", "#c8102e", "#ffffff"], prop="coin", hq="office", sky=["#10205a", "#ff9f6a"], tod="dusk", stars=False, sun="#ffe0b0")),
]
HQ_KINDS = ("office", "factory", "studio", "lab", "store")
DEFAULT_THEME = dict(sky=["#10264f", "#9fc7ff"], pad="#3b6a8a", rim="#ffd23f", acc=["#ffd23f", "#ff6b6b", "#4dd2ff", "#8affb0"], tod="day", stars=False,
                     deco=["trees", "clouds", "crystals"], prop="box", sun="#fff4dc", land=["house"])
LANDMARKS = [(r"\bearth|planet|globe\b", "globe"), (r"\brocket|space station|orbit\b", "rocket"), (r"\bstadium\b", "stadium"), (r"\bfactor(?:y|ies)\b", "factory"),
             (r"\beiffel|tower\b", "eiffeltower"), (r"\bplane|flight|airline\b", "plane"), (r"\bhouses?|homes?\b", "house"), (r"\byacht|ship|boat\b", "yacht"),
             (r"\bsatellites?\b", "satellite"), (r"\brollercoaster|theme park\b", "rollercoaster")]
PROP_WORDS = [(r"\bcans?\b", "can"), (r"\bdoughnuts?|donuts?\b", "donut"), (r"\bbricks?|lego\b", "brick"), (r"\bpizzas?\b", "pizza"), (r"\bcookies?|oreos?\b", "cookie"),
              (r"m&m|\bcandy|candies\b", "candy"), (r"\bcards?\b", "card"), (r"\bcoins?|dollars?|bills?\b", "coin"), (r"\bswitch(?:es)?|consoles?\b", "console"),
              (r"\bpackages?|boxes\b", "box")]


def _hash(s: str) -> int:
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return h


def _hex_shift(col: str, k: int) -> str:
    """tiny deterministic per-script colour shift so two scripts on the same theme still differ"""
    v = [int(col[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{max(0, min(255, c + d)):02x}" for c, d in zip(v, [(k % 23) - 11, ((k >> 5) % 23) - 11, ((k >> 10) % 23) - 11]))


HQ_ALIAS = {"tech_office": "lab", "office": "office", "hq": "office", "factory": "factory", "plant": "factory", "studio": "studio", "lab": "lab",
            "store": "store", "shop": "store", "restaurant": "store", "warehouse": "factory"}
HEX = re.compile(r"#[0-9a-fA-F]{6}")


def brand_block(b, th: dict) -> dict:
    """The script's own "brand" block (written by the script writer, ~5 lines) wins over the table / fallback:
    {"name": "NVIDIA", "colors": ["#76b900", "#111111", "#ffffff"], "props": ["gpu", "chip"], "wall_text": ["NVIDIA", "GeForce"], "hq": "tech_office"}
    Colours + plain-text names only (never a logo or mascot)."""
    if not isinstance(b, dict):
        return {}
    out: dict = {}
    cols = [c for c in (b.get("colors") or []) if isinstance(c, str) and HEX.fullmatch(c)][:6]
    if cols:
        dark = sorted(cols, key=lambda c: sum(int(c[i:i + 2], 16) for i in (1, 3, 5)))
        out["cols"], out["acc"] = cols, cols
        out["rim"] = next((c for c in cols if max(int(c[i:i + 2], 16) for i in (1, 3, 5)) > 150 and c != "#ffffff"), cols[0])
        out["pad"] = dark[0] if th.get("tod") == "night" or sum(int(dark[0][i:i + 2], 16) for i in (1, 3, 5)) < 150 else cols[0]
        if th.get("name") != "company" or True:
            out["sky"] = [dark[0], out["rim"]] if th.get("tod") == "night" else th["sky"]
    props = [str(x) for x in (b.get("props") or []) if isinstance(x, str)][:5]
    if props:
        out["prop"], out["decor"] = props[0], props
    wt = [str(x)[:24] for x in (b.get("wall_text") or []) if isinstance(x, str)][:3]
    if wt or b.get("name"):
        out["text"] = (wt or [str(b["name"])])[0].upper() if not wt else wt[0]
        out["walls"] = wt or [str(b["name"])[:24]]
    if isinstance(b.get("centerpiece"), str) and b["centerpiece"].strip():
        out["center"] = b["centerpiece"].strip()[:30]        # the one thing only THIS company's place has (a big sculpture / machine)
    det = [str(x)[:20] for x in (b.get("hq_details") or []) if isinstance(x, str)][:3]
    if det:
        out["details"] = det                                  # 2-3 real HQ details (jars, sorter, conveyor, screens, racks, helipad, flag ...)
    if b.get("hq"):
        out["hq"] = HQ_ALIAS.get(str(b["hq"]).lower(), "office")
    return out


def world_theme(script: dict) -> dict:
    """The topic's own world: palette, sky, time of day, ground, scenery, signature prop and the landmarks the lines name."""
    lines = " ".join(str(sc.get("narration", "")) for sc in script.get("scenes", []))
    head = " ".join(str(script.get(k) or "") for k in ("company", "title", "name_sub", "slug")) + " " + " ".join(script.get("tags") or [])
    low = (head + " " + lines).lower()
    base, name = DEFAULT_THEME, "plain"
    co = str(script.get("company") or "")
    comp = next((c for rx, c in COMPANIES if re.search(rx, (co + " " + str(script.get("title") or "")).lower())), None)
    if comp:
        base, name = {**DEFAULT_THEME, **comp, "pad": comp["cols"][-1] if comp["tod"] == "night" else comp["cols"][0], "rim": comp["cols"][min(2, len(comp["cols"]) - 1)],
                      "acc": comp["cols"]}, "company"
    else:                                   # unknown company: colours from the script (brand_color / BRAND_COLORS), products from the lines, name as text
        try:
            from .toon import BRAND_COLORS
            bgc, fgc = BRAND_COLORS.get(co.lower(), (script.get("brand_color"), script.get("brand_text_color")))
        except Exception:
            bgc, fgc = script.get("brand_color"), script.get("brand_text_color")
        bgc, fgc = str(bgc or "#3b5bdb"), str(fgc or "#ffd23f")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", bgc): bgc = "#3b5bdb"
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", fgc): fgc = "#ffd23f"
        for nm, rx, th in THEMES:
            if re.search(rx, head.lower()) or (nm != "money" and re.search(rx, low)):
                base, name = th, nm
                break
        base = {**base, "text": co.upper()[:20] or "HQ", "acc": [bgc, fgc] + list(base["acc"])[:2], "pad": bgc, "rim": fgc, "hq": "office"}
    seed = _hash(str(script.get("id", "")) + str(script.get("slug", "")))
    th = {k: (list(v) if isinstance(v, list) else v) for k, v in base.items()}
    th["name"], th["seed"] = name, seed
    th.update(brand_block(script.get("brand"), th))
    th.setdefault("text", co.upper()[:20] or "HQ")
    th["shape"] = _hash(str(th["text"]).lower()) % 4         # building silhouette: tower / round tower / stepped / sawtooth hall, from the NAME
    th.setdefault("hq", "office")
    th.setdefault("extra", [])
    th.setdefault("details", list(th["extra"])[:3])
    th["cols"] = list(th.get("cols") or th["acc"])
    th["sky"] = [_hex_shift(c, seed) for c in th["sky"]]
    th["pad"] = _hex_shift(th["pad"], seed >> 3)
    prop = next((p for rx, p in PROP_WORDS if re.search(rx, head.lower())), None) or next((p for rx, p in PROP_WORDS if re.search(rx, low)), None)
    if prop:
        th["prop"] = prop
    lm = [t for rx, t in LANDMARKS if re.search(rx, low)]
    th["land"] = (lm + [x for x in th["land"] if x not in lm])[:3]
    return th


THING_NAMES = {"rocket", "factory", "stadium", "house", "plane", "yacht", "satellite", "eiffeltower", "rollercoaster", "car", "truck", "bus", "tv", "robot",
               "chart", "trophy", "console", "controller", "pizza", "burger", "phone", "laptop", "clock", "chip", "gpu", "crown", "goldbar", "horse", "fountain"}
PIC_RULES = [(r"question|how|why|mystery|puzzle", "question"), (r"ring|lap|circle|orbit|around", "ringearth"), (r"globe|earth|planet|world|tape|measure", "earth"),
             (r"pile|mountain|heap|sold|bake|billion|million|made|factory output", "pile"), (r"line|row|road|queue|stretch|path|chain", "line"),
             (r"stack|tower|tall|high|sky|up", "stack")]


def pic_key(word: str) -> str:
    w = (word or "").lower().strip()
    for t in THING_NAMES:
        if re.search(r"\b" + t + r"\b", w):
            return "thing:" + t
    for rx, k in PIC_RULES:
        if re.search(rx, w):
            return k
    return "sign"


def _label(entry: dict, text: str) -> str:
    card = entry.get("card") or {}
    if card.get("text"):
        return str(card["text"])[:22].upper()
    m = NUM.search(text or "")
    return m.group(0).strip().upper()[:22] if m else ""


def world_shots(plan: dict, shots: list) -> list:
    """One world shot per ~2 s piece of every line. All pieces share ONE continuous camera track (the world spec lists every
    line's frames + move; the renderer derives the camera from the absolute frame), so cuts inside a line are invisible."""
    sc = plan["scenes"]
    script_theme = plan["world_theme"]
    look = next((c["look"] for s in shots for c in s.get("chars", []) if c.get("look")), {"body": "#2f6fdd"})
    lines, prev_move = [], "push"
    order = ["push", "orbit", "pullout", "fly"]
    for i, e in enumerate(sc):
        mv = e.get("move") if e.get("move") in MOVES else order[(order.index(prev_move) + 1) % 4]
        if i and mv == prev_move and not e.get("move"):
            mv = order[(order.index(mv) + 2) % 4]
        prev_move = mv
        w = e.get("world") or {}
        key = pic_key(w.get("picture", e.get("line", "")))
        lines.append({"a": e["a"], "n": e["n"], "move": mv, "pic": key, "label": w.get("label", ""), "word": w.get("picture", "")[:40]})
    world = {"theme": script_theme, "lines": lines, "look": look}
    out = []
    for i, e in enumerate(sc):
        n_parts = max(1, round(e["n"] / 54))
        for j in range(n_parts):
            a0, a1 = e["a"] + round(j * e["n"] / n_parts), e["a"] + round((j + 1) * e["n"] / n_parts)
            out.append({"a": a0, "n": a1 - a0, "set": "space", "view": "ws", "chars": [], "cards": [], "things": [],
                        "world": {"line": i}})
    for s_ in out:
        s_["world"]["full"] = world
        s_.pop("_k", None)
    return out
