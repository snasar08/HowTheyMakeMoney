"""Dec 3 HANDS-ON format (style 4, Zack D. Films look): close-ups where the hands are always busy doing the step, a mid-shot of the result every 2-3 shots,
one recurring person. The writer adds per-line tags {"step": <verb>, "hands": <object>} and ONE script-level "brand" block
{"name", "colors": ["#hex", ...], "props": [...], "wall_text": [...], "hq": "<place kind>"}; everything else is free code (this module):
  step verb + object -> the closest hand act (acts/hands.ts: pour, stack, tap, press, hide, open, write; never idle, never an emote)
  brand block (or a topic-derived fallback) -> the room, table, mat, banner text, deco props, the recurring person's look
Colours and plain-text names only: no logos, no mascots."""
from __future__ import annotations

import hashlib
import re

KINDS = ("pour", "stack", "tap", "press", "hide", "open", "write")
ACT_PREFIX = "hand_"
CYCLE = (2, 3, 2)          # close-ups between two mid-shot results: 2, 3, 2, 2, 3 ...

# step verb -> act (first match wins; the object tag decides when the verb is generic)
_VERB = [("pour", r"pour|fill|drip|spill|brew|splash|refill|serve|mix|stir"),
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
        ("stack", r"coin|cash|money|penny|pennies|dollar|stack|chip|book|ticket")]
ITEM_RX = [("coin", r"coin|penny|pennies|cent|chip|token"), ("cash", r"cash|bill|money|dollar|note"), ("card", r"card|ticket|pass"),
           ("book", r"book|paper|page"), ("box", r"box|gift|package|crate|snack|popcorn")]
LIQUID = [("milk", "#f4f1ea"), ("water", "#7fd0ff"), ("juice", "#ff9f1c"), ("orange", "#ff9f1c"), ("soda", "#7a1e2d"), ("cola", "#4a2018"), ("tea", "#c98a2b"),
          ("lemon", "#f2e04a"), ("coffee", "#6b3f1d"), ("oil", "#e8c23a")]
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
    sk = SKINS[_h(slug + "skin") % len(SKINS)]
    hero = {"skin": sk, "hair": ("short", "buzz", "curly", "long", "quiff")[_h(slug + "hair") % 5], "hair_color": HAIRS[_h(slug + "hc") % len(HAIRS)], "beard": "none",
            "outfit": ("hoodie", "tee")[_h(slug + "fit") % 2], "shirt": prim.lstrip("#"), "pants": "2b2f3a", "shoes": "f4f4f4", "chest": "", "trim": acc.lstrip("#"), "height": 1.0}
    return {"name": name, "set": st, "style": style, "table": _mix(prim, "#000000", 0.45), "top": _mix(acc, "#d9c9a8", 0.55) if style != "bench" else _mix("#e8ecf2", prim, 0.15),
            "mat": prim, "accent": acc, "accent2": acc2, "deco": props[:3], "text": text, "name": name[:24], "seed": sd % 100000, "centerpiece": cp, "details": det[:3], "props": [t for t in things if t != cp][:2], "walls": wall[:2], "tcol": "#ffffff" if _lum(prim) < 0.62 else "#10131c", "hero": hero}


def item_of(obj: str, theme_item: str = "coin") -> str:
    o = (obj or "").lower()
    return next((k for k, rx in ITEM_RX if re.search(r"\b(?:" + rx + r")", o)), theme_item)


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
    arg.update(obj=obj[:24], item=item_of(obj, "cash" if theme.get("style") == "counter" else "coin"), liquid=liquid_of(obj), **({"num": num} if num else {}))
    return {"kind": ACT_PREFIX + kind, "arg": arg}


def ah_hands(shots: list, plan: dict) -> None:
    """Whatever the generic passes did: every shot is in the topic's own room with the one recurring person, shows hand acts only (never idle),
    carries the topic theme, and every 2nd-3rd shot is the mid-shot of the result (the act's `_mid` twin: wider camera, already at the result)."""
    th = plan.get("hands") or {}
    run = 0
    cyc = 0
    for s in shots:
        a = s.get("act") or {}
        k = str(a.get("kind") or "")
        if not k.startswith(ACT_PREFIX):
            continue
        s["set"] = th.get("set", s.get("set"))
        s["chars"] = s["chars"][:1]
        for q in ("cards", "things", "pops", "outro", "build", "fx", "hit", "alt", "cam", "coins"):
            s.pop(q, None)
        s["cards"], s["things"] = [], []
        base = k[:-4] if k.endswith("_mid") else k
        run += 1
        if run > CYCLE[cyc % len(CYCLE)]:
            a["kind"] = base + "_mid"
            run = 0
            cyc += 1
        else:
            a["kind"] = base
        s["view"] = "actmid" if a["kind"].endswith("_mid") else ("acthp" if base == "hand_hide" else "acth")
        s["act"] = a
