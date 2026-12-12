"""Dec 3 style 3 "WORLD" format: what-if / big-idea Shorts where every line is a literal picture at world scale.
Writer tags per line (toon entry): {"picture": <word>, "move": push|orbit|pullout|fly}. Free code does the rest:
  * world_theme(script): ONE world per topic (palette, sky, time of day, ground, deco, signature prop, landmarks), seeded by the script id
  * pic_key(word, line): the picture word -> a set-piece key (earth, ringearth, pile, line, stack, question, thing:<name>, sign)
  * world_shots(plan, shots): replaces the generic shots by continuous-camera world shots (toon/src/videos/afterhour/worldpic.ts)
"""
import re

MOVES = ("push", "orbit", "pullout", "fly")
NUM = re.compile(r"\d[\d,\.]*\s*(?:billion|million|thousand|years?|days?|km|kilometers|millimeters|centimeters|times|laps|percent|hours?|%)?", re.I)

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
    (r"m&m|mars\b", dict(text="M&M'S", cols=["#e4002b", "#ffd100", "#00a651", "#00aeef", "#f7941d", "#7a4a2a"], prop="candy", hq="office", sky=["#6fb7ff", "#fff4d6"], tod="day", stars=False, sun="#fff7e0", extra=["jars", "sorter"])),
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


def lum_hex(c: str) -> float:
    v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return 0.3 * v[0] + 0.59 * v[1] + 0.11 * v[2]


def sat_hex(c: str) -> float:
    import colorsys
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return s * v


def mix_hex(a: str, b: str, k: float) -> str:
    va, vb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(va, vb))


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
        out["pad"] = dark[0] if th.get("tod") == "night" else mix_hex(max(cols, key=sat_hex), "#ffffff", 0.3)      # Dec 7: a day plaza is a pale tint of the brand colour (a black brand colour made a black pad)
        dk = [c for c in cols if lum_hex(c) < 0.22 and sat_hex(c) / max(0.05, max(int(c[i:i + 2], 16) for i in (1, 3, 5)) / 255) >= 0.35]     # a dark coloured brand (navy) gives the dark sky
        main = dk[0] if dk else max(cols, key=sat_hex)               # else the most saturated colour (a black / white / grey brand keeps the topic's own sky)
        if dk or sat_hex(main) >= 0.3:
            if th.get("tod") == "night" or (dk and lum_hex(main) < 0.22):     # (Dec 7: a saturated RED / blue brand is a bright brand, not a dark one: LEGO went maroon) a night topic (moon / space) or a dark brand: a deep gradient of the main colour (+ stars, + the Moon)
                out["sky"] = [mix_hex(main, "#000000", 0.86), mix_hex(main, "#0b1030", 0.55)]
                out["tod"] = th.get("tod") if th.get("tod") == "night" else "dusk"
            else:                    # a bright brand: a clear blue-ish day sky tinted by its main colour, with the sun
                out["sky"] = [mix_hex("#4aa8ff", main, 0.12), mix_hex(main, "#ffffff", 0.82)]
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
    if re.search(r"\b(moon|lunar|stars?|galaxy|night)\b", head.lower()) or (re.search(r"\b(moon|lunar|galaxy|night)\b", low) and name != "company"):      # a night topic (the title / tags say so). A passing "space starts at 100 km" is NOT one (Dec 7: LEGO went dark purple)
        th["tod"], th["stars"] = "night", True
    th["body"] = "moon" if re.search(r"\bmoon\b", low) else ("stars" if th.get("tod") == "night" else "sun")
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


# ---- the PARTS registry (round 3): every named thing needs a part AND a matching act. NO generic prop, NO shovel-for-everything: an unknown thing fails the plan
# (lint_world lists the missing parts). Mirrors toon/src/videos/afterhour/worldpic.ts PART_ACTS (tests/test_world_format.py keeps both equal).
# Library things (things3d.ts) come with a family act; "procedural" ones (handheld, moon ...) are built in worldpic.ts. The routine adds ~3 missing parts per Saturday (content/ROUTINE.md).
PART_ACTS = {"rocket": "ride", "plane": "ride", "yacht": "ride", "car": "ride", "truck": "ride", "bus": "ride", "satellite": "tour", "factory": "tour", "stadium": "tour", "house": "tour",
             "eiffeltower": "tour", "rollercoaster": "tour", "fountain": "tour", "horse": "tour", "tv": "use", "robot": "use", "chart": "use", "console": "use", "controller": "use",
             "phone": "use", "laptop": "use", "clock": "use", "chip": "use", "gpu": "use", "pizza": "eat", "burger": "eat", "trophy": "show", "crown": "show", "goldbar": "show",
             "handheld": "play", "moon": "hop", "mountain": "tour"}
PROCEDURAL = {"handheld", "moon", "mountain"}
SKIN_TONES = ["#f1c9a5", "#e0ac84", "#c68a5e", "#a86b45", "#8d5a3b", "#6f4428", "#563420", "#f6d7b9"]
THING_NAMES = set(PART_ACTS)
ACT_VERB = {"ride": "ride it", "tour": "walk past it", "use": "use it", "eat": "eat it", "show": "hold it up", "play": "play it", "hop": "bound across it"}
PART_CAM = {"moon": (8.5, 14.0), "rocket": (8.0, 12.0), "mountain": (8.0, 9.0)}      # (R, focus height): the camera TILTS UP for the sky Moon / the rocket line (focus above the hero, who stays in the lower frame)
PIECE_HO = {"earth": 7.0, "ringearth": 8.5, "pile": 6.5, "line": 4.5, "stack": 5.0, "thing": 5.0, "moon": 7.0}   # how far the hero stands from the pad centre, on the CAMERA side (worldpic.ts)
DH = {"push": (20.0, 13.5), "orbit": (16.0, 16.0), "pullout": (13.5, 20.0), "fly": (16.0, 16.0)}   # camera-to-HERO distance (m) at the start / end of each move: the hero is 30-45% of the frame in EVERY act shot (no wides)
TILT_KEYS = {"thing:moon", "thing:rocket"}                              # lines whose camera tilts up to the sky Moon
HERO_NEAR = 13.5                                                        # never nearer than this to the hero (never a huge head)
T_TRANSIT = 16.0                                                        # frames of the camera transit between two pads (worldpic.ts uses the same)


def r0(ho: float) -> float:
    """the base camera scale of a line whose hero stands `ho` m from the pad centre (`R` = r0 * the autofix's distance factor)"""
    return round((ho + 16.0) / 2.5, 2)


# props a brand block may name (worldpic.ts PROPS + the things library): anything else is a missing part
PROP_NAMES = {"can", "donut", "brick", "candy", "cookie", "coin", "card", "box", "gpu"} | set(PART_ACTS)
ALIASES = {"space station": "satellite", "nintendo switch": "handheld", "switch": "handheld", "hybrid console": "handheld", "handheld console": "handheld", "tablet console": "handheld"}
PIC_RULES = [(r"ring|lap|circle|orbit|around", "ringearth"), (r"globe|earth|planet|world|tape|measure", "earth"),
             (r"pile|mountain|heap|sold|bake|billion|million|made|factory output", "pile"), (r"line|row|road|queue|stretch|path|chain", "line"),
             (r"stack|tower|tall|high|sky|up", "stack")]


def pic_key(word: str) -> str:
    """picture word -> set-piece key. An unknown thing is "missing:<word>" (never a generic sign / box): lint_world fails and lists it."""
    w = (word or "").lower().strip()
    for al, t in ALIASES.items():
        w = re.sub(r"\b" + al + r"\b", t, w)
    heap = re.search(r"\b(?:mountains?|piles?|heaps?|towers?|stacks?|rows?|lines?) of\b", w)      # "mountain of cans" is a pile of the prop, not the Mountain part
    for t in ([] if heap else sorted(THING_NAMES)):
        if re.search(r"\b" + t + r"\b", w):
            return "thing:" + t
    for rx, k in PIC_RULES:
        if re.search(r"\b(?:" + rx + r")", w):
            return k
    if not w or re.search(r"\b(how|why|what|if|question)\b|\?", w):
        return "pile"            # a what-if / question line shows the real thing (the story's prop pile), never a "?"
    return "missing:" + w


def missing_parts(script_or_lines) -> list:
    """names the library does not have: picture words with no part + brand props with no part"""
    out = []
    if isinstance(script_or_lines, dict):
        for p in (script_or_lines.get("brand") or {}).get("props") or []:
            if isinstance(p, str) and p.lower() not in PROP_NAMES:
                out.append(p.lower())
    else:
        for ln in script_or_lines:
            if str(ln.get("pic", "")).startswith("missing:"):
                out.append(ln["pic"][8:])
    return sorted(set(out))


def _label(entry: dict, text: str) -> str:
    """The number the line SAYS, verbatim (no card text the narration does not contain); at most one label per line, <= LABEL_MAX chars."""
    ms_ = [x for x in NUM.finditer(text or "") if not re.fullmatch(r"(?:19|20)\d\d", x.group(0).strip())]
    m = next((x for x in sorted(ms_, key=lambda y: -len(y.group(0))) if re.search(r"[a-z%]", x.group(0), re.I)), ms_[0] if ms_ else None)     # prefer the number with a unit
    if not m:
        return ""
    t = re.sub(r"\s+", " ", m.group(0).strip().upper())
    for long_, short in LABEL_ABBR:      # Dec 7: the caption is >= 6% of the frame tall, so a long unit word would not fit the width: the standard abbreviation
        t = re.sub(r"\b" + long_ + r"\b", short, t)
    return t[:LABEL_MAX]


# ---- piece table: camera radius R, focus height ch (the TS set-pieces in worldpic.ts are built to these sizes) and the hero's verb on it
PIECES = {"earth": (8.0, 7.5, "unroll the tape"), "ringearth": (9.0, 7.5, "run the ring"), "pile": (10.0, 4.0, "climb the pile"), "line": (9.0, 4.5, "run along the row"),
          "stack": (9.0, 8.0, "climb the tower"), "thing": (8.0, 4.0, "")}
SPACING, HERO_H, FOV = 44.0, 4.9, 44.0
LABEL_MAX = 22
LABEL_ABBR = [("MILLIMETERS?", "MM"), ("MILLIMETRES?", "MM"), ("CENTIMETERS?", "CM"), ("CENTIMETRES?", "CM"), ("KILOMETERS?", "KM"), ("KILOMETRES?", "KM"), ("PERCENT", "%")]
TR_LOOK, TR_UP, TR_SW, YAW_END, TR_BUMP = 5.0, 0.0, 0.0, 0.5, 7.0


def piece_of(key: str) -> tuple:
    base, _, nm = key.partition(":")
    if base == "missing":
        return (8.0, 4.0, "")          # no verb: lint_world fails the line and lists the missing part
    if base == "thing":
        R, ch = PART_CAM.get(nm, (8.0, 4.0))
        return (R, ch, ACT_VERB.get(PART_ACTS.get(nm, ""), ""))
    return PIECES[base]


def centre(i: int) -> tuple:
    import math
    return (0.0, 0.0, -i * SPACING)


def _lerp(a, b, k):
    return a + (b - a) * k


def _sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _focus(i: int, lines: list) -> tuple:
    c = centre(i)
    return (c[0], c[1] + lines[i]["ch"] * 0.55, c[2])


def _pose(i: int, t: float, lines: list) -> tuple:
    """camera (from, look) of line i at progress t (0..1). Always orbits / pushes to a NEW side of the piece (yaw alternates, |yaw| >= 0.55)."""
    import math
    ln, k, mv = lines[i], _focus(i, lines), lines[i]["move"]
    R, e = ln["R"], _sm(t)
    sc = R / r0(ln.get("ho", 5.0))               # the quality-gate autofix scales the whole camera distance
    ym = YAW_END + (1 - YAW_END) * _sm(min(t / 0.25, (1 - t) / 0.3))     # near the cut the camera comes onto the route axis (so the piece it leaves and the next one are almost in line)
    y0 = ln.get("yaw0") or (0.8, 0.95, 0.65, 0.85, 1.0, 0.7)[i % 6]       # always on the +x side: the HQ stands on the -x side of every pad
    sg = 1 if y0 > 0 else -1
    if mv == "orbit":
        yaw, d, h = y0 + sg * _lerp(-0.35, 0.75, t), sc * (ln.get("ho", 5.0) + 16.0), 0.3 * R
    elif mv == "pullout":
        yaw, d, h = y0, sc * (ln.get("ho", 5.0) + _lerp(13.5, 20.0, e)), _lerp(0.1, 0.6, e) * R
    elif mv == "fly":
        return ((k[0] + _lerp(-1.5, 1.5, t) * R * sg * ym, k[1] + _lerp(0.12, 0.5, e) * R, k[2] + 2.5 * R), (k[0] + _lerp(-0.4, 0.4, t) * R * sg, k[1], k[2]))
    else:   # push
        yaw, d, h = y0 * _lerp(1.0, 0.7, e), sc * (ln.get("ho", 5.0) + _lerp(20.0, 13.5, e)), _lerp(0.45, 0.15, e) * R
    fr, lk = (k[0] + math.sin(yaw * ym) * d, k[1] + h, k[2] + math.cos(yaw) * d), k
    if ln.get("tilt"):   # the camera stands low and LOOKS UP (about +17 degrees) so the sky Moon (25 degrees up, heading 0.68) is in the frame while the hero stays in the lower frame
        c = centre(i); fr = (fr[0], c[1] + 2.0, fr[2]); dh = math.hypot(fr[0] - k[0], fr[2] - k[2]); lk = (k[0], c[1] + 2.0 + dh * 0.3, k[2])
    return fr, lk


def camera_track(lines: list, total: int, step: int = 3) -> list:
    """The ONE continuous camera of the Short, sampled every `step` frames: [f, from xyz, look xyz]. Between two lines the camera flies FORWARD
    to the next piece (the route runs along the view axis, the next piece grows ahead), swinging out sideways so it never passes through a piece."""
    import math
    out = []
    for f in list(range(0, total, step)) + [total]:
        i = 0
        while i + 1 < len(lines) and f >= lines[i + 1]["a"]:
            i += 1
        ln = lines[i]
        t = max(0.0, min(1.0, (f - ln["a"]) / max(1, ln["n"])))
        T0 = min(T_TRANSIT, ln["n"] * 0.3)
        tt = (f - (ln["a"] + ln["n"] - T0)) / T0
        if i + 1 < len(lines) and tt > 0:
            A, B, e = _pose(i, 1.0, lines), _pose(i + 1, 0.0, lines), _sm(tt)
            fr = [_lerp(a, b, e) for a, b in zip(A[0], B[0])]
            lk = [_lerp(a, b, e) for a, b in zip(A[1], B[1])]
            el = _sm(min(1.0, tt * TR_LOOK))                       # the look-at turns toward the next piece early, so it is already ahead
            lk = [_lerp(a, b, el) for a, b in zip(A[1], B[1])]
            sw = math.sin(math.pi * e)
            fr[1] += sw * (ln["R"] * TR_UP + 2)                    # the camera rises over the piece it leaves (never through it)
            fr[0] = _lerp(A[0][0], B[0][0], e) + TR_BUMP * sw       # swings out sideways while it passes the piece (never through it)
        else:
            fr, lk = list(_pose(i, t, lines)[0]), list(_pose(i, t, lines)[1])
        out.append([f] + [round(v, 2) for v in fr + lk])
    return out


def check_world(lines: list, track: list) -> list:
    """Plan check (also run by lint): every sampled frame of the move keeps a set-piece in view (view axis within 11 degrees of the current or
    the next piece), and the hero is >= 25% of the frame height in at least half the frames. Returns a list of problems."""
    import math
    bad, big = [], 0
    for r in track:
        f, fr, lk = r[0], r[1:4], r[4:7]
        i = 0
        while i + 1 < len(lines) and f >= lines[i + 1]["a"]:
            i += 1
        v = [b - a for a, b in zip(fr, lk)]
        best, dmin = 999.0, 1e9
        for j in (i, min(i + 1, len(lines) - 1)):
            k = _focus(j, lines)
            w = [b - a for a, b in zip(fr, k)]
            dot = sum(x * y for x, y in zip(v, w)) / ((math.hypot(*v) * math.hypot(*w)) or 1)
            ang = math.degrees(math.acos(max(-1, min(1, dot))))
            if ang < best:
                best, dmin = ang, math.hypot(*w)
        if best > 11 + math.degrees(math.atan(6.0 / max(dmin, 6.0))):     # the piece (radius ~6 m) must overlap the frame: its centre may sit a little outside the half-width
            bad.append(f"frame {f}: no set-piece in view ({best:.0f} deg off)")
        if HERO_H / (2 * max(6.0, dmin - lines[i].get("ho", 0.0)) * math.tan(math.radians(FOV / 2))) >= 0.30:       # the hero stands `ho` m camera-side of the piece
            big += 1
    if track and big * 2 < len(track):
        bad.append(f"hero is >= 30% of the frame in only {big}/{len(track)} frames (need half)")
    return bad


def world_lines(plan: dict) -> list:
    sc = plan["scenes"]
    lines, prev_move, order = [], "push", ["push", "orbit", "pullout", "fly"]
    for i, e in enumerate(sc):
        mv = e.get("move") if e.get("move") in MOVES else order[(order.index(prev_move) + 1) % 4]
        w = e.get("world") or {}
        key = pic_key(w.get("picture", e.get("line", "")))
        tilt = key in TILT_KEYS
        if tilt:
            mv = "push"          # the camera TILTS UP to the sky Moon: a push at yaw 0.8 -> 0.56 keeps the Moon (heading 0.68) in the frame while the hero stays in the lower frame
        prev_move = mv
        qv0, orbit_v = dist_metres(w.get("label", "")), None
        if qv0 and qv0 >= ORBIT_M and key in ORBIT_FROM and any(x["qv"] for x in lines) and not any(x.get("orbit") for x in lines):      # round 7 scale class "orbit": a distance past 100 km is seen from orbit (Earth's curve, the tower line, the earlier object as a labelled dot), never beside the hero
            key, orbit_v, tilt = "earth", 6, False      # variant 6: a different picture signature than an earth line of the same script; the orbit view is NOT the tilted rocket-to-the-Moon camera (round 8: a leftover tilt hid the tower line)
        R, ch, verb = piece_of(key)
        ho = PIECE_HO.get(key.split(":")[1] if key.startswith("thing:") and key.split(":")[1] in PIECE_HO else key.split(":")[0], 5.0)
        R = r0(ho)          # camera distance scales with where the hero stands: the lens is 13.5-20 m from him
        word = w.get("picture", "")[:40]
        variant = orbit_v or (4 if re.search(r"many|again|rings|laps", word.lower()) else 1)
        lines.append({"qv": dist_metres(w.get("label", "")), "a": e["a"], "n": e["n"], "move": mv, "pic": key, "label": w.get("label", ""), "word": word, "R": R, "ch": ch, "ho": ho, "meas": key.startswith("thing:") and label_kind(w.get("label", "")) == "distance", **({"yaw0": 0.8, "tilt": True} if tilt else {}), "verb": verb, "variant": variant, "orbit": orbit_v == 6})
    prev, pl = None, None      # round 6 scale_order: this line's distance over the PREVIOUS distance line's (the renderer draws the earlier quantity beside it at that true ratio)
    for ln in lines:
        if ln["qv"]:
            ln["cls"] = scale_class(ln["qv"])
            ln["far"] = ln["cls"] == "far" and ln["pic"] in FAR_PICS      # round 7: a tower of 1-100 km stands beside Everest (labelled), seen from far away
            if prev:
                ln["qratio"] = ln["qv"] / prev
                ln["qlabel"] = pl["label"]      # round 7 reference_visible: the earlier number's object carries this small text label
                ln["qname"] = "EVEREST" if pl["pic"] == "thing:mountain" else ""
            prev, pl = ln["qv"], ln
    return assign_backdrops(lines)


EVEREST_M = 8848.0
ORBIT_M = 100000.0       # >= 100 km: scale class "orbit"
ORBIT_FROM = {"stack", "line", "pile", "thing:rocket", "thing:plane", "thing:satellite"}      # pictures replaced by the orbit view (earth with the tower line): the Earth-scale pictures (earth, ringearth, moon) already are one
FAR_PICS = {"stack", "line"}
CLASS_RANK = {"hand": 0, "human": 1, "far": 2, "orbit": 3}


def scale_class(qv: float) -> str:
    """the camera SCALE CLASS of a distance (round 7: each bigger number changes the class, so 9.6 mm / 14.4 km / 5,256 km never look like the same tower): hand (< 10 cm: a close-up of the object in the hands),
    human (< 300 m: the hero beside it), far (< 100 km: the tower next to Everest from far away), orbit (>= 100 km: Earth's curve, the tower line, Everest a labelled dot)"""
    return "hand" if qv < 0.1 else "human" if qv < 300 else "far" if qv < ORBIT_M else "orbit"


# round 7 (Sam's eye check of lego6: empty forearms floating beside a tower / truck / mountain / rocket): a forearm insert shows the hero HANDLING a small object, so the planner may cut an insert only
# for an object smaller than INSERT_MAX_CM; every big payoff (tower, truck, mountain, rocket, factory) gets a wide / medium shot with the hero acting beside it
INSERT_MAX_CM = 40.0
PROP_CM = {"brick": 3.2, "can": 12.0, "donut": 10.0, "candy": 3.0, "cookie": 8.0, "coin": 2.5, "card": 8.6, "box": 20.0, "gpu": 30.0}      # real size of one story prop
SMALL_PICS = {"line"}      # pictures whose insert is ONE item of the row held in both hands (worldpic.ts Piece.grip)


HANDS_PICS = {"pile", "stack"}      # Dec 12 (w33, SCALE VARIETY: W32 table, three medium shots of one man at ONE set piece cannot all differ enough): the set pieces whose work is the story's prop moving between his hands (cans / bricks / candy); a thing:* piece works it beside the named thing. Their insert is the hands LIFTING ONE item of that prop (worldpic.ts makePiece: a generic grip), a different shot TYPE (insert) from the wide and the act: the gate's similar_shot / repeated_shot never pair an insert with an act


def insert_cm(ln: dict, prop: str):
    """real size (cm) of the object an insert on this line would show in the hero's hands, or None (the line has no hand work: orbit / earth / a distance line)"""
    pic = str(ln.get("pic", ""))
    if pic in SMALL_PICS or pic in HANDS_PICS or (pic.startswith("thing:") and not ln.get("meas")):
        return PROP_CM.get(prop, 10.0)
    return None


def insert_ok(ln: dict, prop: str) -> bool:
    cm = insert_cm(ln, prop)
    return cm is not None and cm < INSERT_MAX_CM


UNIT_M = {"km": 1000.0, "kilometer": 1000.0, "kilometers": 1000.0, "kilometre": 1000.0, "kilometres": 1000.0, "mile": 1609.344, "miles": 1609.344, "mi": 1609.344, "mm": 0.001, "millimeter": 0.001, "millimeters": 0.001, "cm": 0.01,
          "centimeter": 0.01, "centimeters": 0.01, "feet": 0.3048, "foot": 0.3048, "ft": 0.3048, "meter": 1.0, "meters": 1.0, "metre": 1.0, "metres": 1.0, "m": 1.0}


def dist_metres(label: str):
    """a distance label ("14.4 KM", "9.6 MM", "5,256 KM") in metres, or None (not a distance: "1.5 MILLION", "40 %", years ...)"""
    m = re.match(r"\s*([\d,]*\.?\d+)\s*([a-z]+)", str(label or "").strip().lower())
    f = UNIT_M.get(m.group(2)) if m else None
    if not f:
        return None
    try:
        return float(m.group(1).replace(",", "")) * f
    except ValueError:
        return None


# round 9 SCALE LADDER (the wide shots of lego8 all shared one sky-over-green-ground layout and a reference object pins the camera, so the camera cannot vary them): the WORLD changes with the size a line
# talks about. Each ladder step is its own setting with its own ground, horizon and sky colours (worldpic.ts backdrop); a line is placed on the step nearest its size (log scale), never on the step of the line before
LADDER = [("room", 0.1), ("street", 15.0), ("skyline", 400.0), ("coast", 6000.0), ("fields", 40000.0), ("orbit", 1.0e7)]      # (backdrop, typical size in metres)
PIC_M = {"stack": 30.0, "pile": 20.0, "line": 0.5, "earth": 1.0e7, "ringearth": 4.0e7, "thing:mountain": EVEREST_M, "thing:rocket": 60.0, "thing:plane": 40.0, "thing:truck": 12.0, "thing:house": 10.0}


def line_size_m(ln: dict) -> float:
    """the size (metres) a line talks about: its distance when it has one, else a typical size of its picture"""
    return float(ln["qv"]) if ln.get("qv") else PIC_M.get(ln.get("pic", ""), 5.0)


def assign_backdrops(lines: list) -> list:
    """give every line its ladder step: the step nearest its size (log scale), but never the step of the previous line, and (as far as the nearest steps allow) not one of the last two. Tilt lines (the sky Moon / the rocket) keep the global sky."""
    import math
    hist = []
    for ln in lines:
        if ln.get("tilt"):
            ln["bd"] = ""
            hist.append("")
            continue
        sz = math.log10(max(1e-4, line_size_m(ln)))
        prev = hist[-1] if hist else None
        cand = sorted((abs(math.log10(c) - sz) + (0.6 if n in hist[-3:-1] else 0.0), k, n) for k, (n, c) in enumerate(LADDER) if n != prev)
        ln["bd"] = cand[0][2]
        hist.append(ln["bd"])
    return lines


# pictures whose renderer can draw the EARLIER quantity beside this one at the true ratio (worldpic.ts Piece.q): a distance line after another distance line needs one of these
Q_PICS = {"stack", "line", "earth", "thing:mountain"}


# ---- "number by what it counts" (the BUILD rule, ported): the picture must show the KIND of thing the label counts
DIST_RX = re.compile(r"(?:km|kilomet|mile|\bmi\b|meter|metre|millimet|\bmm\b|centimet|\bcm\b|\bfeet\b|\bft\b|light.?year)", re.I)
MONEY_RX = re.compile(r"(?:[$€£]|dollar|euro|revenue|sales|profit|cash|\bmoney\b)", re.I)
COUNT_RX = re.compile(r"(?:million|billion|trillion|thousand)", re.I)
KIND_OK = {"distance": {"stack", "line", "earth", "ringearth", "thing:mountain", "thing:rocket", "thing:eiffeltower", "thing:moon", "thing:plane", "thing:satellite"},
           "money": {"pile", "thing:chart", "thing:goldbar"}, "count": {"pile", "line", "stack", "thing:factory"}}


def label_kind(label: str) -> str:
    """what a label counts: distance / money / count / "" (time, percent and plain numbers are free)"""
    if DIST_RX.search(label):
        return "distance"
    if MONEY_RX.search(label):
        return "money"
    return "count" if COUNT_RX.search(label) else ""


def lint_world(script: dict) -> list:
    """Errors for a world script: every sentence needs a picture tag that maps to a set-piece with a hero verb, no picture twice, labels short + verbatim."""
    from . import toon
    errs = []
    try:
        plan = toon.make_plan(script)
    except Exception as ex:      # pragma: no cover
        return [f"world plan failed: {ex}"]
    lines = world_lines(plan)
    sc = plan["scenes"]
    text = " ".join(str(e.get("text", "")) for e in sc)
    seen = set()
    miss = missing_parts(script) + missing_parts(lines)
    if miss:
        errs.append("world: MISSING library parts (no generic prop or act is used): " + ", ".join(sorted(set(miss))) + " -> build each as a procedural part + act in worldpic.ts (PART_ACTS here) and test it with stills + the probe")
    for i, ln in enumerate(lines):
        if not (sc[i].get("world") or {}).get("picture") or sc[i]["world"]["picture"] == sc[i].get("text"):
            errs.append(f"world line {i}: no picture tag")
        if not ln.get("verb"):
            errs.append(f"world line {i}: no hero verb")
        sig = (ln["pic"], ln["variant"])
        if sig in seen:
            errs.append(f"world line {i}: picture {ln['pic']} shown twice (change the picture word)")
        seen.add(sig)
        kd = label_kind(ln["label"])
        dim = kd == "distance" and ln["pic"].startswith("thing:") and ln["pic"] != "thing:chart" and re.search(r"\b(?:thick|tall|wide|long|deep|across)\b", str(sc[i].get("text", "")), re.I)      # "14 millimeters thick" measures the thing itself
        if kd and ln["pic"] not in KIND_OK[kd] and not dim and not ln["pic"].startswith("missing:"):
            errs.append(f"world line {i}: label {ln['label']!r} counts a {kd}, but picture {ln['pic']!r} does not show one (use one of: {', '.join(sorted(KIND_OK[kd]))}; no part for the thing to measure against -> build it procedurally)")
        if kd == "distance" and ln.get("qratio") and ln["pic"] not in Q_PICS and not (ln["pic"].startswith("thing:") and ln.get("meas")):      # round 6 scale_order
            errs.append(f"world line {i}: scale_order: distance {ln['label']!r} follows an earlier distance line (x{ln['qratio']:.3g}) but picture {ln['pic']!r} cannot draw the earlier quantity beside it in proportion (use one of: {', '.join(sorted(Q_PICS))}, or a thing measured by a tower)")
        if ln.get("cls") and ln.get("qratio") and (ln["qratio"] >= 10 or ln["qratio"] <= 0.1) and ln["cls"] != "orbit":      # (orbit is the largest class)      # round 7: a 10x bigger / smaller number changes the camera scale class
            pcl = next((x.get("cls") for x in reversed(lines[:i]) if x.get("cls")), None)
            if pcl == ln["cls"]:
                errs.append(f"world line {i}: scale_class: {ln['label']!r} is x{ln['qratio']:.3g} of the earlier number but both are scale class {pcl!r} (hand / human / far / orbit)")
        if len(ln["label"]) > LABEL_MAX:
            errs.append(f"world line {i}: label too long")
        if ln["label"] and re.sub(r"\D", "", ln["label"]) and re.sub(r"\D", "", ln["label"]) not in re.sub(r"[^\d]", "", text.replace(",", "")) :
            errs.append(f"world line {i}: label number {ln['label']!r} is not in the narration")
    prop = (plan.get("world_theme") or {}).get("prop", "brick")
    for q in world_parts(sc, lines, prop):      # round 7: a forearm insert only for an object smaller than INSERT_MAX_CM
        if q["kind"] == "insert" and not insert_ok(lines[q["line"]], prop):
            errs.append(f"world line {q['line']}: insert on a big object ({lines[q['line']]['pic']!r} is not under {INSERT_MAX_CM:.0f} cm): empty forearms beside it; use a wide / medium shot")
    errs += insert_errs(world_parts(sc, lines, prop))
    if plan["total"]:
        errs += check_world(lines, camera_track(lines, plan["total"]))
    return errs


KIND_CYCLE = {1: ["act"], 2: ["wide", "act"], 3: ["wide", "act", "insert"], 4: ["wide", "act", "insert", "wide"]}      # a line with hand work (insert_ok). Dec 12 (w33): the 4th cut is the wide again (scale variety wide -> hands -> reaction/wide, never act, insert, act on one set piece: the two acts of a pile / tower line were the similar_shot fails)
KIND_CYCLE_BIG = {1: ["act"], 2: ["wide", "act"], 3: ["wide", "act", "act"], 4: ["wide", "act", "act", "wide"]}      # lines with no hand work (earth, ringearth, a distance line): the hero acts beside it from two sides      # round 7: a big payoff object: no forearm insert, the hero acts beside it from two sides
TAIL = 17      # frames: the camera flight to the next pad (quality_gates.TRANSIT 16 + 1) at the end of every line but the last
MIN_PART = 24      # frames: the shortest cut that has a judged gate frame (quality_gates.gate_fracs: 0.73 s)
ACT_OFF = [-0.55, 0.55]      # radians (31 deg) either side of the line's own camera azimuth: two act shots of a line are always >= 25 deg apart
OFF = {"wide": 0.12, "insert": 0.8}

# Dec 12 (w34, W33 switch sheet: the three inserts were ONE picture, two giant forearms round one box from one low front angle): every insert of the reel has its OWN verb / camera side / camera height / item variant.
# The same table as worldpic.ts insVar (a test keeps both equal). k = the insert's ordinal in the reel.
INS_VERBS = ["lift", "slide", "tap", "turn", "stack"]
INS_CAM_H = [0.05, 0.2, 0.42]      # camera height as a fraction of the distance: table level, mid, high over the shoulder


def ins_variant(k: int) -> dict:
    return {"verb": INS_VERBS[k % 5], "side": 1 if k % 2 else -1, "h": INS_CAM_H[k % 3], "item": k % 4}


def number_inserts(parts: list) -> None:
    """the plan-time look of every insert (part["iv"] = its ordinal, its side sets the sign of off); called whenever the cuts change"""
    k = 0
    for q in sorted(parts, key=lambda x: x["a"]):
        if q["kind"] == "insert":
            q["iv"] = k
            q["off"] = OFF["insert"] * ins_variant(k)["side"]
            k += 1
        else:
            q.pop("iv", None)


# Dec 12 (w35, W34 cloud 48952274120: forearm_short 51 / insert_arms 9 / hands_empty 6 over three reels, the slanted entry left the frame by the side before the bottom edge, a slide left the fists 0.3 beside the item): the rig geometry of an insert, checked per variant
# with the gates' own rules. Same numbers as worldpic.ts RIG_* (a test keeps both equal). Rig units: the frame is 2 high, RIG_W wide (9:16); the held item is fitted to ITEM_W wide, its centre sits at WANT_Y (+ the verb's lift).
RIG_W, RIG_OUT, RIG_SLANT, RIG_EDGE, RIG_DROP, RIG_SLIDE = 0.5625, 0.09, 0.22, 0.5, 1.04, 0.06
ITEM_W, WANT_Y, HAND_R, FINGER_X, FINGER_W = 0.42, -0.28, 0.115, 0.075, 0.044      # item width, item centre height at rest, fist radius, where the fingers lie (inward of the fist) / how far they reach past the fist's centre
ITEM_HH_MIN = 0.11      # the flattest held item's half height (variant 1: 1.25 x 0.62)


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def rig_offsets(verb: str, tp: float) -> tuple:
    """(x, y, right-hand dip) the verb moves the hands / the item by at time tp (s); the same as worldpic.ts faOff"""
    import math
    if verb == "lift":
        return 0.0, 0.16 * (0.5 - 0.5 * math.cos(math.pi * 2 * tp / 1.3)), 0.0
    if verb == "slide":
        return RIG_SLIDE * (-1 + 2 * _smooth(tp / 1.2)), 0.0, 0.0
    if verb == "tap":
        return 0.0, 0.0, -0.05 * max(0.0, math.sin(math.pi * 2 * tp / 0.5))
    if verb == "turn":
        return 0.0, 0.04 * math.sin(math.pi * 2 * tp / 1.6), 0.0
    return 0.0, 0.15 * (1 - _smooth(tp / 1.1)), 0.0


def rig_check(k: int, hh: float = ITEM_HH_MIN) -> list:
    """the reasons the insert variant k would fail forearm_short / insert_arms / hands_empty / the finger share of detail_occluded: the probe's measurements computed on the rig's own geometry at 0.1 s steps over the insert's 3 s"""
    import math
    errs: list = []
    v = ins_variant(k)
    for step in range(0, 31):
        tp = step / 10
        ox, oy, oyr = rig_offsets(v["verb"], tp)
        cy = max(WANT_Y, -0.93 + hh) + oy
        for sg in (-1, 1):
            hx, hy = ox + sg * (ITEM_W / 2 + RIG_OUT), cy + (oyr if sg > 0 else 0.0)
            bx = sg * min(abs(hx) + RIG_SLANT, RIG_EDGE)
            dx, dy = bx - hx, -RIG_DROP - hy
            ln = math.hypot(dx, dy)
            ux, uy = dx / ln, dy / ln
            t_edge = (-0.97 - hy) / uy      # where the forearm crosses y = -0.97 (the gate's bottom-edge touch)
            xe = hx + ux * t_edge
            if abs(xe) > RIG_W:
                errs.append(f"t={tp:.1f} sg={sg}: the forearm leaves by the side (x {xe:.2f} > {RIG_W}) before the bottom edge: forearm_short")
            vis = (-1.0 - hy) / uy - 0.08       # the visible sleeve: from the cuff (0.08 past the fist) to the bottom edge, in frame heights (/ 2)
            if vis / 2 < 0.20 * 1.15:
                errs.append(f"t={tp:.1f} sg={sg}: the forearm shows {vis / 2 * 100:.0f}% of the frame height (< 23%): forearm_short")
            if abs(hx) + HAND_R > RIG_W:
                errs.append(f"t={tp:.1f} sg={sg}: the fist at x {hx:.2f} leaves the frame: forearm_short / hands_empty")
            ndx = abs(hx - ox) - ITEM_W / 2      # NDC gap between the fist's centre and the item's edge: insert_arms allows 0.22 (NDC) beside it, 0.15 below, 0.05 above
            if ndx / RIG_W > 0.22 * 0.8:
                errs.append(f"t={tp:.1f} sg={sg}: the fist is {ndx / RIG_W:.2f} (NDC) beside the item: insert_arms")
            if abs(hy - cy) > 0.05 + hh:
                errs.append(f"t={tp:.1f} sg={sg}: the fist is off the item's height: insert_arms")
            if max(0.0, ndx - HAND_R * 0.74) * 9.0 / 0.17 >= 3.0 * 0.8:      # hands_empty: the gate's sphere is 0.085 (0.74 of the drawn fist)
                errs.append(f"t={tp:.1f} sg={sg}: the fist is more than 3 cm off the item: hands_empty")
        cover = 2 * (max(0.0, HAND_R - RIG_OUT) * 0.2 + max(0.0, FINGER_X + FINGER_W - RIG_OUT) * 0.19) / (ITEM_W * 2 * hh)      # the fist + 4 fingers over the item face (upper bound): detail_occluded wants >= 70% visible
        if cover > 0.30:
            errs.append(f"fist + fingers cover {cover * 100:.0f}% of the item: detail_occluded")
    return sorted(set(errs))


def insert_errs(parts: list) -> list:
    """at most ONE insert per line, and every insert differs from EVERY earlier insert (the gate's repeat rule, judged on the plan: the same verb + side + height + item is the same picture twice; the previous insert must differ in verb, side and height too)"""
    errs, seen, prev, per = [], [], None, {}
    for q in sorted(parts, key=lambda x: x["a"]):
        if q["kind"] != "insert":
            continue
        per[q["line"]] = per.get(q["line"], 0) + 1
        if per[q["line"]] > 1:
            errs.append(f"world line {q['line']}: a second insert (use the wide)")
        v = ins_variant(q.get("iv", len(seen)))
        key = (v["verb"], v["side"], v["h"], v["item"])
        if key in seen:
            errs.append(f"world line {q['line']}: the insert repeats an earlier insert {key}")
        if prev and (prev["verb"] == v["verb"] or prev["side"] == v["side"] or prev["h"] == v["h"]):
            errs.append(f"world line {q['line']}: the insert looks like the previous insert (same verb / side / height)")
        errs += [f"world line {q['line']}: insert rig {key}: {e}" for e in rig_check(q.get("iv", len(seen)))[:2]]      # Dec 12 (w35): the rig geometry of this variant passes the forearm / hand gates by construction
        seen.append(key)
        prev = v
    return errs


# round 8 composition variety (Sam: different lines must LOOK different, not just differ in angle): every ACT and WIDE shot gets a composition = (background behind the hero, camera height, the hero's place in the frame,
# size class); the planner tracks the combinations already used over the whole reel and picks the least similar unused one (worldpic.ts shotAt realises it: the camera azimuth is solved inside the hero's front half)
COMP_BG = ["factory", "field", "tower", "mountain", "sky"]
COMP_H = ["low", "eye", "high"]
COMP_POS = ["L", "C", "R"]
COMP_SIZE = ["near", "mid", "far"]


EL_DY = {"low": -0.05, "eye": 0.08, "high": 0.34}      # worldpic.ts cdy: the camera's height above the hero as a share of its distance, by composition height ("sky" looks up from -0.12)
EL_APART = 12.0      # Dec 11 (w28, from HANDS H17: 70 same-cell pairs on 21 cloud sheets, camera HEIGHT separated the look-alikes: < 9 deg apart SSIM 0.36-0.59, >= 12 deg apart <= 0.36 against the 0.45 limit; WORLD w27 run 48920354141: all 5 repeated / similar pairs stood 0.3-7 deg apart in height)


def el_deg(c: dict) -> float:
    """the elevation (degrees) of the camera of a composition above the hero (worldpic.ts: low -2.9, eye 4.6, high 19.9, sky -6.9)"""
    import math
    return math.degrees(math.asin(-0.12 if c.get("bg") == "sky" else EL_DY.get(c.get("h"), 0.08)))


def el_apart(a: dict, b: dict) -> bool:
    """two compositions whose cameras are at least EL_APART degrees apart in height (never the same picture to the SSIM gate)"""
    return abs(el_deg(a) - el_deg(b)) >= EL_APART


def comp_rank(used: list, k: int, meta: list | None = None, pic: str = "", kind: str = "act") -> list:
    """the unused composition least like the ones used so far (the previous 3 weigh most; the previous one differs in background, height AND position).
    round 11 (repeated_shot): `meta` = (pic, kind) of every used composition. The SAME kind of picture (a tower line after a tower line) must not repeat the background + height + size of an earlier shot of that picture however far back
    (the hero stands in front of the same tower: the frames match), and a WIDE shot (the fit pins its position and size, only the camera height is free) takes a height different from the last two wide shots."""
    import itertools
    meta = meta or [("", "")] * len(used)
    prev_w = [u["h"] for u, m in zip(used, meta) if m[1] == "wide"][-2:]
    cands = []
    for n, (bg, h, pos, size) in enumerate(itertools.product(COMP_BG, COMP_H, COMP_POS, COMP_SIZE)):
        if bg == "sky" and h != "low":
            continue      # sky only is seen from a LOW angle
        c = {"bg": bg, "h": h, "pos": pos, "size": size}
        if c in used:
            continue
        sc = 0.0
        for j, u in enumerate(reversed(used)):
            w = 4.0 if j == 0 else 2.0 if j < 3 else 0.5
            sc += w * ((c["bg"] == u["bg"]) * 1.5 + (c["h"] == u["h"]) + (c["pos"] == u["pos"]) + (c["size"] == u["size"]) * 0.5)
            if j == 0 and (c["bg"] == u["bg"] or c["h"] == u["h"] or c["pos"] == u["pos"]):
                sc += 100.0
        cell = sum(1 for u in used if u["h"] == c["h"] and u["pos"] == c["pos"])      # Dec 11 (cloud 48721335520: repeated_shot 3-4 a reel with different background labels): the frame layout the SSIM repeat gate sees is the camera height + the hero's place; spread the 9 cells over the reel
        sc += 6.0 * cell
        for u, m in zip(used, meta):
            if pic and m[0] == pic and m[1] == kind:      # the same picture seen the same way
                same = (c["bg"] == u["bg"]) + (c["h"] == u["h"]) + (c["size"] == u["size"])
                sc += {3: 200.0, 2: 40.0}.get(same, 0.0)
        if kind == "wide":
            if prev_w and c["h"] == prev_w[-1]:
                sc += 150.0
            if len(prev_w) > 1 and c["h"] == prev_w[-2]:
                sc += 30.0
        cands.append((sc, (n * 7 + k * 13) % 97, c))
    return [c for _, _, c in sorted(cands, key=lambda t: (t[0], t[1]))]


def comp_pick(used: list, k: int, meta: list | None = None, pic: str = "", kind: str = "act") -> dict:
    """the best-ranked unused composition (comp_rank()[0]); world_plan.py walks the ranking further down when the measured camera fails a gate"""
    return comp_rank(used, k, meta, pic, kind)[0]


def world_parts(sc: list, lines: list | None = None, prop: str = "brick") -> list:
    """Dec 7 (Sam: no picture twice): every line is cut into 2-4 shots (~1.5-2 s) that ALTERNATE a wide payoff (the whole named thing, top included, the hero as the scale
    reference), the hero acting (medium) and an insert close-up on the detail of the action. BUILD's similar_shot rule: against the previous 2 shots the size class
    differs, or the angle differs >= 25 deg (60 deg between two acts), or it is an insert."""
    out, used, meta = [], [], []
    for i, e in enumerate(sc):
        np_ = max(2, min(4, round(e["n"] / 48)))
        tail = TAIL if i + 1 < len(sc) else 0      # Dec 10 (mms shot 4): the camera flies to the next pad during the last 16 frames of a line; the last cut keeps a judged gate frame in front of that flight

        def last_len(k: int) -> int:
            return max(round(e["n"] / k), MIN_PART + tail) if k > 1 else e["n"]
        while np_ > 1 and (e["n"] - last_len(np_)) // (np_ - 1) < MIN_PART:      # Dec 10 idle_unjudged: a cut under ~0.8 s is never judged for his work (probe: 0.65 s): a short line is ONE cut (the opening line stays a wide)
            np_ -= 1
        ll = last_len(np_)
        kinds = KIND_CYCLE[np_] if (lines is None or insert_ok(lines[i], prop)) else KIND_CYCLE_BIG[np_]
        if np_ == 1 and i == 0:
            kinds = ["wide"]
        acts = 0
        wides = 0
        for j, kind in enumerate(kinds):
            if np_ == 1:
                a0, a1 = e["a"], e["a"] + e["n"]
            else:      # the first np_-1 cuts share what the last cut leaves
                share = (e["n"] - ll) / (np_ - 1)
                a0 = e["a"] + round(j * share)
                a1 = e["a"] + (round((j + 1) * share) if j + 1 < np_ else e["n"])
            side = 0
            if kind == "act":
                off, side = ACT_OFF[acts % 2], (1 if acts % 2 == 0 else -1)
                acts += 1
            else:
                off = OFF["insert" if (kind == "wide" and wides) else kind] * (-1 if (i + j) % 2 else 1)      # a second wide of a line is seen from the other side
                wides += kind == "wide"
            q = {"a": a0, "n": a1 - a0, "line": i, "kind": kind, "off": off, "side": side}
            if kind in ("act", "wide"):      # the wide payoffs differ too (camera height, the thing's place in the frame, the background behind it)
                q["comp"] = comp_pick(used, len(used), meta, str((lines[i] if lines else {}).get("pic", "")), kind)
                used.append(q["comp"]); meta.append((str((lines[i] if lines else {}).get("pic", "")), kind))
            out.append(q)
    number_inserts(out)
    return out


def world_shots(plan: dict, shots: list) -> list:
    """One world shot per ~2 s piece of every line, all windows on ONE world with ONE continuous camera (the spec carries the sampled track)."""
    sc = plan["scenes"]
    script_theme = plan["world_theme"]
    look = dict(next((c["look"] for s in shots for c in s.get("chars", []) if c.get("look")), {"body": "#2f6fdd"}))
    if not look.get("skin"):      # an explicit real skin tone (script hero, else a deterministic pick), so the lighting gate knows what a lit face should read
        hs = str((plan.get("hero") or {}).get("skin") or "").lstrip("#")
        look["skin"] = "#" + hs if re.fullmatch(r"[0-9a-fA-F]{6}", hs) else SKIN_TONES[script_theme.get("seed", 0) % len(SKIN_TONES)]
    lines = world_lines(plan)
    world = {"theme": script_theme, "lines": lines, "look": look, "track": camera_track(lines, plan["total"]), "step": 3, "parts": world_parts(sc, lines, script_theme.get("prop", "brick"))}
    parts = world["parts"]
    out = []
    for i, e in enumerate(sc):
        for q in parts:
            if q["line"] == i:
                out.append({"a": q["a"], "n": q["n"], "set": "space", "view": "ws", "chars": [], "cards": [], "things": [],
                            "world": {"line": i, "full": world, "kind": q["kind"]}})
    return out


def recut(props: dict) -> bool:
    """Dec 11: re-derive the cuts (ah.shots) of a WORLD props file from its own plan with the CURRENT planner when some shot's judged gate frame is unreachable (qg.unjudged_world_shots): the cloud job gated props cut before the world_parts TAIL fix.
    The compositions go back to the planner's first picks (the plan-time framing solves them again). Returns True when it re-cut."""
    from . import quality_gates as qg
    shots = props.get("ah", {}).get("shots") or []
    if not shots or not any(s.get("world") for s in shots):
        return False
    from . import toon
    stale = bool(qg.unjudged_world_shots(shots))
    fresh = None
    if not stale and props.get("plan"):      # Dec 12 (w33): props cut with an older shot-TYPE cycle (a pile / tower line cut wide + act + act, before the hands insert) are re-cut too: the kinds the current planner would give differ
        fresh = toon.ah_shots(props["plan"])
        kinds = lambda sh: [(s["a"], s["n"], s["world"]["kind"]) for s in sh if s.get("world")]
        stale = kinds(fresh) != kinds(shots)
        if not stale:      # Dec 12 (w34): props cut before the insert variants carry no part["iv"]: numbered in place (the cuts and their solved framings stay)
            for sh in shots:
                if sh.get("world"):
                    number_inserts(sh["world"]["full"]["parts"])
                    break
    if not stale:
        return False
    props["ah"]["shots"] = fresh if fresh is not None else toon.ah_shots(props["plan"])
    return True
