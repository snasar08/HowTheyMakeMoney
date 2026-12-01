"""Editorial "company backstory" look (visual type "editorial"; Nov 3, from the Whoop reel Sam liked).

Near-black page, our small HTMM mark + a section tag top-left, one idea per scene in the middle,
captions at the bottom (render.py). Layouts, set per scene in `visual`:
  {"type": "editorial", "layout": "cards", "people": [{"name": "Cristiano Ronaldo",
     "photo": "File:Cristiano Ronaldo 2018.jpg", "role": "investor"}], "label": "ON THE WRISTS THAT MATTER"}
  {"type": "editorial", "layout": "stat", "stat": "$10.1B", "stat_sub": "valuation, March 2026"}
  {"type": "editorial", "layout": "headline", "headline": "100+ investors said no", "accent": "no"}
  {"type": "editorial", "layout": "timeline", "points": [["2012", "founded"], ["2018", "strap goes free"]]}
Script: "tag": "COMPANY BACKSTORY" (default). Photos are free-license Commons files only
(pipeline/photos.py); a missing photo becomes a name tile. Every number is still sourced.
"""
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import fx, photos
from .render import (BLACK, BOLD, H, SAFE_X0, SAFE_X1, W, draw_centered, ease_out, ease_out_back,
                     fit_font, font, wrap)

BG = (11, 11, 14)
INK = (240, 240, 236)
DIM = (150, 150, 158)
ACCENT = (226, 66, 50)
GOLD = (244, 196, 48)
_photo_cache: dict = {}


def _page(tag: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # faint vertical gradient so the page isn't flat
    for y in range(0, H, 8):
        k = int(10 * (1 - y / H))
        d.rectangle((0, y, W, y + 8), fill=(BG[0] + k, BG[1] + k, BG[2] + k + 2))
    d.text((SAFE_X0, 215), "H T M M", font=font(BLACK, 34), fill=INK)
    ft = font(BOLD, 24)
    d.text((SAFE_X1 - ft.getlength(tag.upper()), 223), tag.upper(), font=ft, fill=ACCENT)
    d.line((SAFE_X0, 272, SAFE_X1, 272), fill=(40, 40, 46), width=2)
    return img


def _photo(p):
    key = p.get("photo") or p.get("name")
    if key not in _photo_cache:
        img, _ = photos.photo(p["photo"], p.get("name", "")) if p.get("photo") else (None, None)
        _photo_cache[key] = img
    return _photo_cache[key]


def _card(p, w, h):
    """Rounded photo card with the name under it (name tile if no free photo)."""
    card = Image.new("RGBA", (w, h + 110), (0, 0, 0, 0))
    img = _photo(p)
    if img is not None:
        ph = ImageOps.fit(img, (w, h), Image.LANCZOS, centering=(0.5, 0.3))
    else:
        ph = Image.new("RGB", (w, h), (34, 34, 40))
        dd = ImageDraw.Draw(ph)
        initials = "".join(x[0] for x in p.get("name", "?").split()[:2]).upper()
        draw_centered(dd, w / 2, h / 2 - 60, initials, font(BLACK, 110), DIM)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 26, fill=255)
    card.paste(ph, (0, 0), mask)
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 26, outline=(70, 70, 78), width=2)
    f = fit_font(p.get("name", ""), BOLD, w, 34, 22)
    draw_centered(d, w / 2, h + 12, p.get("name", ""), f, INK)
    if p.get("role"):
        fr = font(BOLD, 22)
        draw_centered(d, w / 2, h + 12 + f.size + 6, p["role"].upper(), fr, DIM)
    return card


def _cards(img, v, t):
    people = v.get("people", [])[:6]
    if not people:
        return
    d = ImageDraw.Draw(img)
    if v.get("label"):
        d.text((SAFE_X0, 300), v["label"].upper(), font=font(BOLD, 28), fill=ACCENT)
    cols = 3 if len(people) > 4 else 2 if len(people) > 1 else 1
    gap = 28
    cw = int((SAFE_X1 - SAFE_X0 - gap * (cols - 1)) / cols)
    ch = int(cw * 1.25)
    rows = math.ceil(len(people) / cols)
    y0 = 360 if rows > 1 else 480
    for i, p in enumerate(people):
        r, c = divmod(i, cols)
        n_row = min(cols, len(people) - r * cols)  # center a short last row
        x = SAFE_X0 + (SAFE_X1 - SAFE_X0 - (n_row * cw + (n_row - 1) * gap)) / 2 + c * (cw + gap)
        y = y0 + r * (ch + 110)
        k = ease_out_back(min(1.0, max(0.0, (t - 0.12 * i) / 0.35)))  # staggered pop-in
        if k <= 0:
            continue
        cd = _card(p, cw, ch)
        if k < 1:
            cd = cd.resize((max(1, int(cd.width * k)), max(1, int(cd.height * k))), Image.LANCZOS)
        img.paste(cd, (int(x + (cw - cd.width) / 2), int(y + (ch - cd.height * (ch / (ch + 110))) / 2)), cd)


def _stat(img, v, t):
    d = ImageDraw.Draw(img)
    shown = fx.count_up(v["stat"], t / 0.6) if fx.ON else v["stat"]
    f = fit_font(v["stat"], BLACK, SAFE_X1 - SAFE_X0, 230, 90)
    cx = (SAFE_X0 + SAFE_X1) / 2
    draw_centered(d, cx, 620, shown, f, GOLD)
    if v.get("stat_sub") and t > 0.2:
        fs = fit_font(v["stat_sub"].upper(), BOLD, SAFE_X1 - SAFE_X0, 44, 28)
        draw_centered(d, cx, 620 + f.size + 40, v["stat_sub"].upper(), fs, DIM)
    if v.get("label"):
        d.text((SAFE_X0, 300), v["label"].upper(), font=font(BOLD, 28), fill=ACCENT)


def _headline(img, v, t):
    d = ImageDraw.Draw(img)
    text, accent = v.get("headline", ""), (v.get("accent") or "").lower()
    f = font(BLACK, 104)
    lines = wrap(text, f, SAFE_X1 - SAFE_X0)
    y = 820 - len(lines) * (f.size + 18) / 2
    shown = int(len(text.split()) * min(1.0, t / 0.6)) + 1  # words land one by one
    n = 0
    for line in lines:
        x = SAFE_X0
        for w in line.split():
            n += 1
            if n > shown:
                return
            col = ACCENT if accent and w.lower().strip(".,!?") == accent else INK
            d.text((x, y), w, font=f, fill=col)
            x += f.getlength(w + " ")
        y += f.size + 18


def _timeline(img, v, t):
    d = ImageDraw.Draw(img)
    pts = v.get("points", [])[:5]
    x = SAFE_X0 + 40
    y0, step = 420, 190
    d.line((x, y0, x, y0 + step * (len(pts) - 1) * min(1.0, t / 0.8)), fill=(70, 70, 78), width=4)
    for i, (year, what) in enumerate(pts):
        k = min(1.0, max(0.0, (t - 0.18 * i) / 0.3))
        if k <= 0:
            continue
        y = y0 + i * step
        r = 14 * ease_out(k)
        d.ellipse((x - r, y - r, x + r, y + r), fill=GOLD if i == len(pts) - 1 else ACCENT)
        d.text((x + 50, y - 46), str(year), font=font(BLACK, 64), fill=INK)
        d.text((x + 50, y + 26), what, font=font(BOLD, 38), fill=DIM)


LAYOUTS = {"cards": _cards, "stat": _stat, "headline": _headline, "timeline": _timeline}


def _main(script, v, t):
    img = _page(v.get("tag") or script.get("tag") or "Company backstory")
    LAYOUTS.get(v.get("layout", "headline"), _headline)(img, v, t)
    return img


def _zoom(img, k, cx, cy):
    w, h = W / k, H / k
    x0 = min(max(0, cx - w / 2), W - w)
    y0 = min(max(0, cy - h / 2), H - h)
    return img.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h))


def _fit_photo(src, tb, y_mid=840):
    """Full-screen photo with a slow push. A portrait photo fills the frame; a landscape one is shown
    whole (nobody is cropped out of a group shot, Dec 1) over a blurred, darkened copy of itself."""
    sw, sh = src.size
    if sw / sh <= 1.1:
        img = ImageOps.fit(src, (W, H), Image.LANCZOS, centering=(0.5, 0.3))
        return _zoom(img, 1.04 + 0.05 * min(1.0, tb / 2.0), W / 2, H * 0.4), True
    bg = ImageOps.fit(src, (W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR)
    img = Image.blend(bg, Image.new("RGB", (W, H), BG), 0.55)
    h = int(W * sh / sw)
    img.paste(src.resize((W, h), Image.LANCZOS), (0, int(y_mid - h / 2)))
    return _zoom(img, 1.0 + 0.05 * min(1.0, tb / 2.0), W / 2, y_mid), False


def _portrait(p, tb, noname=False):
    """Photo with a name tag: lower third on a portrait photo, above the picture on a whole landscape one.
    noname (the end question sits on this beat): no tag, so the SUBSCRIBE button never covers it."""
    img, full = _fit_photo(_photo(p), tb)
    d = ImageDraw.Draw(img)
    if full:
        shade = Image.new("L", (1, 256))
        for y in range(256):
            shade.putpixel((0, y), int(230 * max(0.0, (y - 110) / 146) ** 1.4))
        img.paste(Image.new("RGB", (W, H), BG), (0, 0), shade.resize((W, H)))
        d = ImageDraw.Draw(img)
        y = 1040
    else:
        y = 318
    if noname:
        return img
    f = fit_font(p["name"].upper(), BLACK, SAFE_X1 - SAFE_X0, 96 if len(p["name"]) < 18 else 64, 40)
    if not full:
        f = fit_font(p["name"].upper(), BLACK, SAFE_X1 - SAFE_X0, 72, 36)
    d.text((SAFE_X0, y), p["name"].upper(), font=f, fill=INK, stroke_width=3, stroke_fill=BG)
    if p.get("role"):
        d.text((SAFE_X0, y + f.size + 10), p["role"].upper(), font=font(BOLD, 34), fill=GOLD, stroke_width=2, stroke_fill=BG)
    return img


def _punch(v, tb):
    """The scene's key line as a full-color slam card (gold page, black type)."""
    last = (v.get("points") or [["", ""]])[-1]
    text = v.get("stat") or v.get("headline") or f"{last[0]} {last[1]}".strip()
    img = Image.new("RGB", (W, H), GOLD)
    d = ImageDraw.Draw(img)
    f = fit_font(text, BLACK, SAFE_X1 - SAFE_X0, 220, 80)
    lines = wrap(text, f, SAFE_X1 - SAFE_X0)
    y = 760 - len(lines) * (f.size + 10) / 2
    for line in lines:
        draw_centered(d, (SAFE_X0 + SAFE_X1) / 2, y, line, f, BG)
        y += f.size + 10
    return _zoom(img, 1.0 + 0.03 * min(1.0, tb / 1.5), W / 2, H / 2)


_STOP = set("the a an of and to in on at for it its is was were be as with by from that this then now first one two new old over past more "
            "which who his her their they he she you your so but or not out up how what about next time".split())


def _toks(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9$]+", (text or "").lower()) if len(w) > 1 and w not in _STOP}


def candidates(script):
    """Every usable picture in the Short, each once: the people (scene order), then the script's "photos"
    list. No network here (the photo is fetched when its frame is drawn). Each carries the words that say
    what it shows (name, role, caption, optional "for" keywords) and the scenes whose people list has it."""
    out, by_photo = [], {}
    for si, sc in enumerate(script.get("scenes", [])):
        for p in sc.get("visual", {}).get("people", []):
            if not p.get("photo"):
                continue
            if p["photo"] in by_photo:
                by_photo[p["photo"]]["scenes"].add(si)
                continue
            c = {"name": p.get("name", ""), "photo": p["photo"], "role": p.get("role", ""), "person": True, "scenes": {si},
                 "toks": _toks(" ".join([p.get("name", ""), p.get("role", ""), p.get("for", "")]))}
            by_photo[p["photo"]] = c
            out.append(c)
    for p in script.get("photos", []):
        if p.get("photo") and p["photo"] not in by_photo:
            c = {"name": p.get("caption", ""), "photo": p["photo"], "role": "", "person": bool(p.get("person")), "scenes": set(),
                 "toks": _toks(" ".join([p.get("caption", ""), p.get("for", "")]))}
            by_photo[p["photo"]] = c
            out.append(c)
    return out


def pictures(script):
    return candidates(script)


def pick(script, si, words, used, faceless=False, filler=False):
    """Index of the unused picture that fits the words being said (the narration of this beat). A person's
    photo is only used when the line names them (or their role) or their own scene is playing; a picture
    nothing says anything about never stands in for a person. faceless: only non-person photos (the end
    question button sits on this beat, so no face may be under it). filler: the closing beats may take a
    non-person picture the words don't name (the Short's own product shots) rather than run dry. None when nothing fits."""
    beat = _toks(" ".join(words))
    best, best_key = None, None
    for i, c in enumerate(candidates(script)):
        if i in used or (faceless and c["person"]):
            continue
        score, own = len(beat & c["toks"]), si in c["scenes"]
        if score == 0 and ((c["person"] and not own) or not filler):   # a picture the words say nothing about: only as filler
            continue
        key = (score, own, not c["person"], -i)
        if best_key is None or key > best_key:
            best, best_key = i, key
    return best


def render(script: dict, v: dict, t: float, b: int = 0, tb: float = 0.0, slot=None) -> Image.Image:
    """One frame. Every beat (<= ~2 s) switches the view (Sam, Nov 3: more switches, more pictures, and no
    picture twice). `slot` is render.plan's choice for this beat: "main" (the layout), "punch" (the key line
    as a gold slam card) or "p:<n>[:n]" (candidate n as a full-screen photo; ":n" = without name tag).
    A photo that can't be fetched becomes the slam card. The old b%4 cycle (layout, photo, zoom of the
    same layout, photo) is gone: it showed one layout up to 3 times in a scene."""
    if isinstance(slot, str) and slot.startswith("p:"):
        parts = slot.split(":")
        pics = candidates(script)
        i = int(parts[1])
        if i < len(pics) and _photo(pics[i]) is not None:
            return _portrait(pics[i], tb, noname=len(parts) > 2)
        return _punch(v, tb)
    if slot == "punch":
        return _punch(v, tb)
    return _main(script, v, t)
