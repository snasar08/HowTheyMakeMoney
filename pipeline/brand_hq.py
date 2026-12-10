"""Dec 3 BUILD round 3: a script's "brand" block -> the company's own HQ for the buildroom (toon/src/videos/afterhour/hq.ts).

Script block (all text is plain words, no logos): {"name", "colors": ["#hex", ...], "props": [...], "wall_text", "hq", "centerpiece", "hq_details": [...]}.
`hq_for(script)` returns the normalised dict the plan carries in every buildroom shot's build["hq"]:
  {name, text, colors{dark, accent, mid, light}, shape, family, center, details, badge, kind, seed, key}
Shape / family / centerpiece / badge come from the writer's words when they match, else from a hash of the company name, so two
companies never share a layout (never just a recolour). No logo, ever: the badge is a plain shape with a generic symbol + the name as text."""
import hashlib
import re

SHAPES = ["hall", "chamfer", "alcove", "arches"]
FAMILIES = ["slab", "round", "bench", "pod"]
CENTERS_EXTRA = ("product", "none")
CENTERS = ["star", "bricks", "globe", "podium", "ring", "tower"]
BADGES = ["controller", "brick", "gear", "star", "burger", "ball", "rocket", "cart"]
DETAILS = ["banners", "mural", "neon"]
KINDS = ["office", "warehouse", "factory", "store", "studio"]
# the hq KIND drives the room GEOMETRY (hq.ts kindDecor), not only the colours: warehouse = high ceiling + tall pallet racks + concrete floor with aisle lines + flatbed cart
KIND_WORDS = {"warehouse": r"warehouse|depot|distribution|wholesale|pallet|\brack", "factory": r"\bfactory|\bplant\b|\bmill\b|assembly|production line|foundry", "studio": r"\bstudio|soundstage|stage set|arcade|film set|backlot", "store": r"\bstores?\b|\bshop|supermarket|boutique|\bmall\b|\bmarket\b|showroom"}


def kind_of(b: dict) -> str:
    txt = " ".join(str(b.get(k) or "") for k in ("hq", "props", "centerpiece")).lower()
    for k, rx in KIND_WORDS.items():
        if re.search(rx, txt):
            return k
    return "office"
WORDS = {
    "shape": {"chamfer": r"angled|diagonal|chamfer|octagon|corner", "alcove": r"stage|alcove|platform|loft|recess|theat", "arches": r"arch|colonnade|gallery|classic|vault", "hall": r"hall|box|open|warehouse|studio"},
    "family": {"round": r"round|circle|table|roundtable", "bench": r"bench|shared|long|communal", "pod": r"pod|cubicle|partition|booth", "slab": r"slab|desk|plain|block"},
    "center": {"star": r"star|trophy star|sheriff", "bricks": r"brick|block|lego|toy|tower of bricks", "globe": r"globe|world|map|earth", "podium": r"podium|trophy|award|cup|stage", "ring": r"ring|gate|portal|halo", "tower": r"tower|skyline|city|building"},
    "badge": {"controller": r"game|controller|console|play", "brick": r"brick|toy|block|lego", "gear": r"gear|factory|machine|engine|tech", "star": r"star|film|movie|music", "burger": r"burger|food|restaurant|kitchen|cook", "ball": r"ball|sport|team|club", "rocket": r"rocket|space|launch|ai", "cart": r"shop|store|retail|cart"},
}


def _h(name: str) -> int:
    return int(hashlib.md5(str(name).strip().lower().encode("utf-8")).hexdigest()[:8], 16)


def _lum(c: str) -> float:
    c = c.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hexok(c) -> bool:
    return isinstance(c, str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}", c.strip()))


def _mix(a: str, b: str, k: float) -> str:
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02x}" for i in (0, 2, 4))


def _pick(words, table: dict, pool: list, seed: int, salt: int) -> str:
    txt = " ".join(str(w) for w in (words if isinstance(words, (list, tuple)) else [words])).lower()
    for key, rx in table.items():
        if txt and re.search(rx, txt):
            return key
    return pool[(seed >> salt) % len(pool)]


def palette(colors: list) -> dict:
    cs = [c.strip().lower() for c in colors if _hexok(c)]
    if len(cs) < 2:
        raise ValueError("brand.colors needs at least two #rrggbb colours")
    by = sorted(cs, key=_lum)
    dark, accent = by[0], by[-1]
    mid = by[1] if len(by) > 2 else _mix(dark, accent, 0.5)
    return {"dark": dark, "accent": accent, "mid": mid, "light": _mix(accent, "#ffffff", 0.55)}


def errors(block) -> list[str]:
    """Lint messages for a script's brand block (empty list = fine)."""
    if not isinstance(block, dict):
        return ["build: the script needs a \"brand\" block {name, colors, props, wall_text, hq, centerpiece, hq_details}"]
    err = []
    if not str(block.get("name") or "").strip():
        err.append("brand.name is empty")
    if len([c for c in block.get("colors") or [] if _hexok(c)]) < 2:
        err.append("brand.colors needs at least two #rrggbb colours")
    wt = str(block.get("wall_text") or "")
    if not wt.strip() or len(wt) > 16:
        err.append("brand.wall_text must be the company name as plain text, 1-16 characters")
    if not str(block.get("centerpiece") or "").strip():
        err.append("brand.centerpiece is empty (one unique centerpiece word, e.g. star, bricks, globe)")
    if not str(block.get("hq") or "").strip():
        err.append("brand.hq is empty (a few words about the office shape and style)")
    for k in ("logo", "logo_url", "image"):
        if block.get(k):
            err.append(f"brand.{k}: no logos, ever (the badge is generated from a generic symbol)")
    return err


def piece_for_product(word: str) -> str | None:
    """the library piece (room_kits PRODUCT_NOUNS / PRODUCT_NOUNS2) a brand's core product word maps to, or None"""
    from . import room_kits
    first = None
    for rx, part in room_kits.PRODUCT_NOUNS + room_kits.PRODUCT_NOUNS2 + room_kits.LIBRARY_NOUNS:
        if re.search(rx, str(word or ""), re.I):
            if renderable(part):      # Dec 10: a noun with no drawable part ("phone" -> prod_phone) falls through to the next list (the plinth was empty)
                return part
            first = first or part
    return first


def renderable(part: str | None) -> bool:
    """the centerpiece plinth can draw this part (products.ts, food.ts or a library furniture model)"""
    from . import room_kits
    return bool(part) and part in (*room_kits.PRODUCT_PARTS, *room_kits.FOOD_PARTS, *room_kits.LIBRARY_PARTS)


def hq_for(script: dict) -> dict | None:
    b = script.get("brand")
    if not isinstance(b, dict) or errors(b):
        return None
    name = str(b["name"]).strip()
    seed = _h(name)
    text = str(b.get("wall_text") or name).strip()[:16]
    details = [d for d in (str(x).lower() for x in (b.get("hq_details") or [])) if d]
    keyed = [k for k in DETAILS if any(k in d or d in k for d in details)] or [DETAILS[(seed >> 9) % 3]]
    hq = {
        "name": name, "text": text, "colors": palette(b["colors"]),
        "shape": _pick(b.get("hq"), WORDS["shape"], SHAPES, seed, 3),
        "family": _pick(b.get("props"), WORDS["family"], FAMILIES, seed, 5),
        "center": ("product" if str(b.get("centerpiece")).strip().lower() == "product" and piece_for_product(b.get("product")) else "none" if str(b.get("centerpiece")).strip().lower() == "none" else _pick(b.get("centerpiece"), WORDS["center"], CENTERS, seed, 7)),
        "product": piece_for_product(b.get("product")) or "",
        "details": keyed,
        "badge": _pick([b.get("badge"), b.get("centerpiece")] if b.get("badge") else [b.get("hq"), b.get("props"), b.get("centerpiece")], WORDS["badge"], BADGES, seed, 11),
        "kind": kind_of(b),
        "seed": seed % 100000,
    }
    hq["key"] = f"{re.sub(r'[^a-z0-9]', '', name.lower())}{hq['seed']}{hq['kind'][:1]}"
    return hq
