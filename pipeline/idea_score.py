"""Free topic-idea scorer (0-100) for the Saturday routine: is this TITLE + one-line NOTE a paradox with a hidden mechanism?

  python -m pipeline.idea_score "Why the Best Mechanic in Town Went Broke" "the shop was full, but ..."

Deterministic keyword rules from WRITER_GUIDE 2a (paradox, hidden mechanism/loophole, a place you can picture, a twist), plus
a named famous athlete/company and a number. Minus for plain-fact titles ("X's net worth"), abstract topics and titles over
8 words. It is a helper for picking topics, NOT a gate that replaces judgement: THRESHOLD is the floor, then read the idea.
"""
from __future__ import annotations

import re
import sys

THRESHOLD = 45
MAX_TITLE_WORDS = 8

PARADOX = re.compile(
    r"\b(why|but|broke|breaks|broken|free|loses|lose|lost|more than|less than|cheaper|instead|despite|without|never|"
    r"nobody|secret|backwards|wins|paid more|pays more|pays|takes less|took less|rich|poor|worth less|only|still|backfired|hides?|hidden|costs? \w+ more)\b", re.I)
CONTRAST = re.compile(r"\b(more|less|cheaper|bigger|smaller)\b.*\bthan\b|\b\w+ (?:but|and yet|yet)\b|\bvs\.?\b|\bnot\b", re.I)
MECHANISM = re.compile(
    r"\b(loophole|rule|rules|law|clause|window|fee|fees|cut|commission|contract|cap|tax|hidden|trick|quirk|"
    r"deal|deferred|incentive|bounty|lottery|appearance fees?|retention|service[- ]time|dead[- ]cap|prize fund|bidding|margin|markup|royalt\w+|licen[cs]e|subsid\w+|bonus|invoice|pricing|price|rebate|lease|"
    r"pays? (?:for|when)|earns? when|how it works|the catch)\b", re.I)
PLACE = re.compile(
    r"\b(window|counter|garage|ballpark|tee box|golf course|showroom|repair bay|terminal|village|town square|stadium|casino|locker room|shop|store|kitchen|court|field|rink|track|pitch|arena|"
    r"gym|cafe|restaurant|diner|bank|office|factory|airport|gate|aisle|ticket booth|box office|pit lane|parlou?r|"
    r"market|stall|dugout|tunnel|clubhouse|bakery|farm|warehouse|checkout|bus|train|street)\b", re.I)
FAMOUS = re.compile(
    r"\b(lebron|jordan|messi|ronaldo|salah|mahomes|josh allen|curry|durant|brady|ohtani|judge|soto|tiger|federer|serena|"
    r"djokovic|alcaraz|sinner|scheffler|mcilroy|haaland|mbapp\w+|neymar|bellingham|hamilton|verstappen|biles|"
    r"jokic|jokić|doncic|dončić|wembanyama|brunson|purdy|kelce|ovechkin|mcdavid|caitlin clark|messi|"
    r"nike|adidas|apple|amazon|google|meta|nvidia|netflix|disney|spotify|mcdonald\w*|costco|walmart|starbucks|"
    r"visa|mastercard|uber|tesla|lego|nintendo|sony|microsoft|ikea|airbnb|chipotle|domino\w*|"
    r"mets|golf|olympic\w*|olympics|nfl|nba|mlb|nhl|fifa|uefa|f1|formula 1|premier league|bills|knicks|spurs|lakers|yankees|dodgers|real madrid|barcelona)\b",
    re.I)
NUMBER = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|twelve|hundred|thousand|million|billion|dozen)\b", re.I)

PLAIN = re.compile(
    r"net worth|\bexplained\b|\bsalary\b|'s (?:contract|earnings|income|wealth|career)\b|\bhow (?:much|\w+) (?:does|do|did) .* (?:make|earn)|"
    r"\bhistory of\b|\bthe story of\b|\bbiography\b|\bfacts?\b|\bguide\b|\bbasics\b|\bintroduction\b|\bwhat is\b", re.I)
ABSTRACT = re.compile(
    r"\b(inflation|economy|economics|recession|capitalism|investing|investment|stock market|interest rates?|supply chain|"
    r"globali[sz]ation|monetary|gdp|taxes|budgeting|compound interest|credit score|financial literacy)\b", re.I)


def _words(title: str) -> int:
    return len(re.findall(r"[A-Za-z0-9$'’%.,-]+", title))


def score(title: str, note: str = "") -> tuple[int, list[str]]:
    """Return (points, reasons). Higher is better; THRESHOLD is the floor the routine asks for."""
    t, both = title.strip(), f"{title} {note}".strip()
    pts, why = 0, []

    p = len(set(m.group(0).lower() for m in PARADOX.finditer(t)))
    pn = len(set(m.group(0).lower() for m in PARADOX.finditer(note)))
    if p:
        pts += 20 + (8 if p > 1 else 0); why.append("+paradox word in title")
    elif pn:
        pts += 8; why.append("+paradox word in note only (title should state it)")
    if CONTRAST.search(both):
        pts += 8; why.append("+contrast pair")
    if MECHANISM.search(both):
        pts += 15; why.append("+hidden mechanism / loophole cue")
    if PLACE.search(both):
        pts += 12; why.append("+place you can picture")
    if FAMOUS.search(both):
        pts += 10; why.append("+named famous athlete/company")
    if NUMBER.search(both):
        pts += 5; why.append("+number")

    if PLAIN.search(t):
        pts -= 35; why.append("-plain-fact title")
    if ABSTRACT.search(both):
        pts -= 25; why.append("-abstract topic")
    n = _words(t)
    if n > MAX_TITLE_WORDS:
        pts -= 15 + 3 * (n - MAX_TITLE_WORDS - 1); why.append(f"-title has {n} words (max {MAX_TITLE_WORDS})")
    if not note.strip():
        why.append("note empty: mechanism/place cues can only come from the title")
    return max(0, min(100, pts)), why


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__); return 2
    s, why = score(argv[0], argv[1] if len(argv) > 1 else "")
    print(f"idea_score {s} ({'PASS' if s >= THRESHOLD else 'below ' + str(THRESHOLD)})")
    for w in why:
        print("  " + w)
    return 0 if s >= THRESHOLD else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
