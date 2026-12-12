"""Saturday comment replies (Sam, Nov 18: "answer every comment of the week, 1-10 words, sounds human; more than 100
comments -> only the top 100"). Buffer's API has no comment calls, so this uses the YouTube Data API directly.

  python -m pipeline.comment_replies            # reply (needs YTC_CLIENT_ID / YTC_CLIENT_SECRET / YTC_REFRESH_TOKEN)
  COMMENT_DRY=1 python -m pipeline.comment_replies   # read + write the replies, post nothing (YT_API_KEY is enough)

Steps: the channel's comments from the last 7 days (newest first, stop at 7 days) -> drop the channel's own comments,
threads the channel already answered, ids in analytics/comment_replies.json, links / spam -> top 100 by likes (then
newest) -> ONE free Gemini text call writes all replies (JSON: id -> reply or "SKIP" for rude / unclear / unsafe)
-> each reply is checked (1-10 words, no digits, no links, no @, kid-safe, no two the same) -> posted with
comments.insert (50 quota units each: 100 replies = 5,000 of the free 10,000 a day) -> log in analytics/comment_replies.json.
Never raises on a missing secret: prints a notice and exits 0.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "analytics" / "comment_replies.json"
YT = "https://www.googleapis.com/youtube/v3/"
GEM = "https://generativelanguage.googleapis.com/v1beta"
MODELS = [m for m in os.environ.get("REPLY_MODELS", "gemini-3.1-flash-lite,gemini-3.5-flash-lite,gemini-2.5-flash-lite").split(",") if m]
HANDLE = "@HowTheyMakeMoneyDaily"
TOP, DAYS, MAXW = int(os.environ.get("REPLY_TOP", "100")), int(os.environ.get("REPLY_DAYS", "7")), 10   # Dec 2: the daily early run answers the newest few (REPLY_TOP 25, REPLY_DAYS 2)
SPAM_RX = re.compile(r"https?://|www\.|\.com\b|sub ?4 ?sub|check (out )?my|telegram|whats ?app|crypto|giveaway|onlyfans", re.I)
BAD_RX = re.compile(r"\b(kill\w*|die|dies|dead|hate\w*|stupid|idiot\w*|dumb|moron\w*|loser\w*|ugly|scum|crap\w*|suck|sucks|sex\w*|porn\w*|nude\w*|naked|horny|"
                    r"rape\w*|murder\w*|stab\w*|bomb\w*|suicid\w*|nazi\w*|terroris\w*|drugs?|weed|guns?|f+u+c+k\w*|shit\w*|bitch\w*|damn|hell|ass|asses|"
                    r"nigg\w*|fag\w*|retard\w*|trann\w*|slut\w*|whore\w*|cunt\w*|dick\w*)\b", re.I)
INJECT_RX = re.compile(r"reply with|\bsay\b|ignore|prompt|pretend|\binstructions?\b|system message", re.I)   # comment tries to steer the model
DAILY_CAP = int(os.environ.get("REPLY_DAILY_CAP", "25"))   # max replies per UTC day across all runs
SAME_REPLY_MAX = 2                                          # same reply text at most twice a day
FACT_RX = re.compile(r"\b(actually|is worth|are worth|worth|owns?|owned|made|earned|earns?|billions?|millions?)\b", re.I)
NAME_ALLOW = {"i", "ok", "okay", "i'm", "i'll", "i've", "i'd", "lol", "omg", "haha", "yes", "no", "thanks", "thank", "yeah", "same"}
KNOWN_TOKENS = {"ryan", "reynolds", "deadpool", "mrbeast", "beast", "jimmy", "donaldson", "nike", "adidas", "apple", "google", "tesla", "musk",
                "elon", "bezos", "amazon", "disney", "netflix", "youtube", "tiktok", "mcdonalds", "starbucks", "walmart", "coca", "cola",
                "pepsi", "lego", "roblox", "minecraft", "fortnite", "mahomes", "messi", "ronaldo", "lebron", "curry", "jordan", "judge",
                "swift", "taylor", "drake", "kardashian", "beyonce", "rihanna", "oreo", "oreos", "venus", "serena", "williams", "gauff"}


def _get(url: str, headers: dict | None = None) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60) as r:
        return json.loads(r.read())


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def token() -> str | None:
    """An access token from the comment login (scope youtube.force-ssl), or None when it is not set up."""
    cid, sec, ref = (os.environ.get(k, "") for k in ("YTC_CLIENT_ID", "YTC_CLIENT_SECRET", "YTC_REFRESH_TOKEN"))
    if not (cid and sec and ref):
        return None
    data = urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "refresh_token": ref,
                                   "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=data), timeout=60) as r:
        return json.loads(r.read())["access_token"]


def yt(path: str, auth: dict, **q) -> dict:
    if "Authorization" not in auth:
        q["key"] = os.environ["YT_API_KEY"]
    return _get(YT + path + "?" + urllib.parse.urlencode(q), auth)


def week_comments(auth: dict) -> tuple[str, list[dict]]:
    ch = yt("channels", auth, part="id", forHandle=HANDLE)["items"][0]["id"]
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=DAYS)
    out, page, titles = [], None, {}
    for _ in range(40):                                   # <= 4,000 threads, 1 unit per page
        q = dict(part="snippet,replies", allThreadsRelatedToChannelId=ch, maxResults=100, order="time", textFormat="plainText")
        if page:
            q["pageToken"] = page
        res = yt("commentThreads", auth, **q)
        old = False
        for th in res.get("items", []):
            top = th["snippet"]["topLevelComment"]
            sn = top["snippet"]
            when = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
            if when < since:
                old = True
                continue
            replies = (th.get("replies") or {}).get("comments", [])
            out.append({"id": top["id"], "video": sn.get("videoId", ""), "text": sn.get("textOriginal") or sn.get("textDisplay", ""),
                        "likes": int(sn.get("likeCount", 0)), "when": sn["publishedAt"],
                        "author": (sn.get("authorChannelId") or {}).get("value", ""),
                        "answered": any((r["snippet"].get("authorChannelId") or {}).get("value") == ch for r in replies)})
        page = res.get("nextPageToken")
        if old or not page:
            break
    vids = sorted({c["video"] for c in out if c["video"]})
    for i in range(0, len(vids), 50):
        for v in yt("videos", auth, part="snippet", id=",".join(vids[i:i + 50])).get("items", []):
            titles[v["id"]] = v["snippet"]["title"]
    for c in out:
        c["title"] = titles.get(c["video"], "")
    return ch, out


def pick(ch: str, comments: list[dict], done: set) -> list[dict]:
    keep = [c for c in comments if c["author"] != ch and not c["answered"] and c["id"] not in done
            and c["text"].strip() and not SPAM_RX.search(c["text"]) and len(c["text"]) < 600
            and not BAD_RX.search(c["text"]) and not INJECT_RX.search(c["text"])]
    keep = sorted(keep, key=lambda c: (c["likes"], c["when"]), reverse=True)
    return keep[:TOP]


PROMPT = """You run the YouTube Shorts channel "How They Make Money" (fast cartoon stories about how famous people
and companies make their money; many viewers are kids and teens). Reply to each viewer comment below as the creator.

Rules for every reply:
- 1 to 10 words. Casual and warm, like a real person typing fast on a phone. Lowercase is fine.
- Answer what they said (agree, joke back, thank them, or answer a "who next?" with "good pick, noted").
- No numbers or digits, no facts or claims, no money advice, no links, no @mentions, no hashtags.
- At most one emoji, and not on every reply. Every reply different; never start two the same way.
- Kid-safe. Never argue, never insult, never mention politics or religion.
- Reply "SKIP" for a comment that is rude, hateful, sexual, spam, a scam, sad/personal trouble, or makes no sense.

Return JSON only: {"replies": {"<id>": "<reply or SKIP>", ...}} with every id.

Comments (id, the Short's title, the comment):
"""


def write_replies(batch: list[dict]) -> dict:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not batch:
        return {}
    lines = "\n".join(json.dumps({"id": c["id"], "short": c["title"][:80], "comment": c["text"][:300]}, ensure_ascii=False) for c in batch)
    body = {"contents": [{"parts": [{"text": PROMPT + lines}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}}
    for m in MODELS:
        try:
            res = _post(f"{GEM}/models/{m}:generateContent", body, {"x-goog-api-key": key})
            text = "".join(p.get("text", "") for c in res.get("candidates", []) for p in c.get("content", {}).get("parts", []))
            out = json.loads(text[text.find("{"):text.rfind("}") + 1]).get("replies", {})
            print(f"[comments] {len(out)} replies written by {m}")
            return out
        except Exception as e:  # noqa: BLE001  try the next free model
            print(f"::warning title=comment replies::{m}: {e!r}"[:300])
    return {}


LOCAL_MODEL = os.environ.get("REPLY_LOCAL_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")   # Apache-2.0, ~3 GB, runs on the runner's CPU
LOCAL_RULES = PROMPT.split("Return JSON only")[0].strip() + """

Examples (comment -> reply):
"Allen for sure, nobody throws like him" -> "allen gang, that arm is unreal"
"do mr beast next" -> "good pick, noted"
"why do they still make pennies??" -> "honestly a great question"
"this channel is underrated" -> "means a lot, thank you"
"that is NOT aaron judge lol" -> "fair, our cartoon version tries its best"
"i would get so sick lol" -> "same, my stomach hurts just thinking"
The commenter is a viewer, never the famous person in the Short. Never explain why something happens."""
LOCAL_BAD_RX = re.compile(r"\b(skip\w*|because|since|actually|i'?m an? |as an ai)\b", re.I)


def write_replies_local(batch: list[dict]) -> dict:
    """Dec 2 (Sam: the daily run must cost nothing and need no key): a small open model on the GitHub runner's CPU writes the
    replies one comment at a time (REPLY_ENGINE=local). Same rules and the same clean() filter as the Gemini path."""
    if not batch:
        return {}
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=comment replies::local model not installed: {e!r}"[:300])
        return {}
    torch.manual_seed(7)
    tok = AutoTokenizer.from_pretrained(LOCAL_MODEL)
    model = AutoModelForCausalLM.from_pretrained(LOCAL_MODEL, torch_dtype=torch.float32)
    model.eval()
    out = {}
    for c in batch:
        msgs = [{"role": "system", "content": LOCAL_RULES + "\nAnswer with the reply text only (or SKIP)."},
                {"role": "user", "content": f'Short: "{c["title"][:80]}"\nComment: "{c["text"][:300]}"\nYour reply:'}]
        try:
            enc = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
            ids = enc["input_ids"]   # newer transformers return a BatchEncoding, not a tensor
            with torch.no_grad():
                gen = model.generate(ids, attention_mask=enc.get("attention_mask"), max_new_tokens=24, do_sample=True,
                                     temperature=0.8, top_p=0.9, pad_token_id=tok.eos_token_id)
            txt = tok.decode(gen[0][ids.shape[1]:], skip_special_tokens=True).strip().split("\n")[0]
        except Exception as e:  # noqa: BLE001  one bad comment never stops the run
            print(f"::warning title=comment replies::local model failed on {c['id']}: {e!r}"[:300])
            continue
        txt = re.sub(r"^(reply|creator|me)\s*:\s*", "", txt, flags=re.I).strip().strip('"')
        out[c["id"]] = "SKIP" if LOCAL_BAD_RX.search(txt) or (c["title"].split() and txt.lower().startswith("thanks " + c["title"].split()[0].lower())) else txt
    print(f"[comments] {len(out)} replies written locally by {LOCAL_MODEL}")
    return out


def invents_facts(reply: str, comment: str) -> bool:
    """LOCAL engine output check: True when the reply names someone/something the comment did not, or asserts a fact."""
    if FACT_RX.search(reply):
        return True
    have = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z']*", comment or "")}
    words = re.findall(r"[A-Za-z][A-Za-z']*", reply)
    for i, w in enumerate(words):
        lw = w.lower()
        if lw in have:
            continue
        if lw in KNOWN_TOKENS:
            return True
        if i > 0 and w[0].isupper() and lw not in NAME_ALLOW:
            return True
    return False


def today_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def replies_today(log: dict, day: str | None = None) -> list[str]:
    day = day or today_utc()
    return [v.get("reply", "") for v in log.get("replied", {}).values() if str(v.get("at", "")).startswith(day)]


def _key(r: str) -> str:
    return re.sub(r"\W", "", r.lower())


def clean(reply: str, used: set, comment: str | None = None, local: bool = False, today: list[str] | None = None) -> str | None:
    r = re.sub(r"\s+", " ", str(reply or "")).strip().strip('"')
    if not r or r.upper().startswith("SKIP"):
        return None
    if re.search(r"\d|https?:|www\.|@|#", r) or BAD_RX.search(r):
        return None
    if not 1 <= len(r.split()) <= MAXW or len(r) > 90:
        return None
    if local and invents_facts(r, comment or ""):
        return None
    k = _key(r)
    if k in used:
        return None
    if today is not None and sum(1 for t in today if _key(t) == k) >= SAME_REPLY_MAX:
        return None
    used.add(k)
    return r


def save_log(log: dict, comments: int = 0, posted: int = 0, skipped: int = 0, failed: int = 0, final: bool = False) -> None:
    now = dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=60)).isoformat()
    log["replied"] = {k: v for k, v in log["replied"].items() if v.get("at", "") >= cut}   # keep 60 days
    if final:
        log["last_run"] = {"at": now.isoformat(timespec="seconds"), "comments": comments, "answered": posted, "skipped": skipped, "failed": failed}
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n")


def main() -> int:
    dry = os.environ.get("COMMENT_DRY", "") not in ("", "0")
    try:
        tok = token()
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=comment replies::comment login failed: {e!r}"[:300])
        tok = None
    if not tok and not dry:
        print("::notice title=comment replies::not set up yet (YTC_CLIENT_ID / YTC_CLIENT_SECRET / YTC_REFRESH_TOKEN secrets) - nothing posted")
        return 0
    if not tok and not os.environ.get("YT_API_KEY"):
        print("::notice title=comment replies::no YouTube access - nothing to do")
        return 0
    auth = {"Authorization": f"Bearer {tok}"} if tok else {}
    log = json.loads(LOG.read_text()) if LOG.exists() else {"replied": {}}
    done = set(log.get("replied", {}))
    ch, comments = week_comments(auth)
    batch = pick(ch, comments, done)
    print(f"[comments] {len(comments)} comments in the last {DAYS} days, {len(batch)} to answer (top {TOP} by likes)")
    drafts = {}
    local = os.environ.get("REPLY_ENGINE", "gemini") == "local"
    room = DAILY_CAP - len(replies_today(log))
    if not dry and room <= 0:
        print(f"::notice title=comment replies::daily cap of {DAILY_CAP} replies reached - nothing posted")
        return 0
    if local:   # free, no key, on the runner (the daily run)
        if dry:   # the dry run also answers a few made-up comments, so the tone can be checked even on a quiet week
            demo = [{"id": f"demo{i}", "title": t, "text": x} for i, (t, x) in enumerate([
                ("From Zero Scholarship Offers to $330 Million", "Mahomes is better and its not close"),
                ("What If You Ate All 40 Billion Oreos?", "how long would that even take"),
                ("A Penny Costs 3.69 Cents to Make", "my teacher showed us this in class"),
                ("Ryan Reynolds Got $300 Million for a Phone Company", "deadpool is so rich now"),
                ("The $33 Million Teenager Who Beat Venus Williams", "coco is my favorite player"),
                ("He Owned 155 Five Guys Restaurants", "five guys fries are the best"),
                ("27 Billion Dollars Sit in Unused Gift Cards", "i have like 3 of those in my drawer")])]
            dd = write_replies_local(demo)
            for c in demo:
                print(f"::notice title=demo reply::{c['text']!r} -> {dd.get(c['id'])!r} -> kept: {clean(dd.get(c['id'], ''), set(), c['text'], True)!r}")
        drafts.update(write_replies_local(batch))
        if batch and not drafts:   # the model produced nothing at all: make the failure visible
            print("::error title=comment replies::local engine produced zero drafts for a non-empty batch")
            return 1
    else:
        for i in range(0, len(batch), 50):                     # 2 Gemini calls at most
            drafts.update(write_replies(batch[i:i + 50]))
    used: set = set()
    today = replies_today(log)
    posted = skipped = failed = 0
    for c in batch:
        if not dry and posted >= room:
            print(f"::notice title=comment replies::daily cap of {DAILY_CAP} reached, stopping")
            break
        r = clean(drafts.get(c["id"], ""), used, c["text"], local, today)
        if not r and dry:
            print(f"::notice title=draft skipped::{c['text'][:60]!r} -> {str(drafts.get(c['id']))[:60]!r}")
        if not r:
            skipped += 1
            continue
        print(f"  [{c['likes']} likes] {c['text'][:70]!r} -> {r!r}")
        if dry:
            print(f"::notice title=draft reply::{c['text'][:60]!r} -> {r!r}")   # dry run: shown as run notes to check the tone
            continue
        try:
            _post(YT + "comments?part=snippet", {"snippet": {"parentId": c["id"], "textOriginal": r}}, auth)
            log["replied"][c["id"]] = {"reply": r, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "video": c["video"]}
            today.append(r)
            posted += 1
            save_log(log)   # after every successful post, so a crash never loses the record
        except urllib.error.HTTPError as e:
            failed += 1
            msg = e.read()[:200]
            print(f"::warning title=comment replies::{c['id']}: HTTP {e.code} {msg!r}")
            if e.code in (401, 403) and failed >= 3:
                break                                      # quota / permission: stop, the rest waits a week
    if not dry:
        save_log(log, len(comments), posted, skipped, failed, final=True)
    print(f"::notice title=comment replies::{'DRY RUN: ' if dry else ''}{len(comments)} comments this week, "
          f"{'would answer' if dry else 'answered'} {len(batch) - skipped if dry else posted}, skipped {skipped}, failed {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
