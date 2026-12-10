"""Daily audience retention: where viewers swipe away on each recent Short.

Runs after pipeline.stats (stats.yml). Needs the owner sign-in from pipeline/analytics_auth.py,
stored as secrets YTA_CLIENT_ID / YTA_CLIENT_SECRET / YTA_REFRESH_TOKEN (read-only YouTube
Analytics API, free). Without them it prints a note and exits 0.

For every Short posted in the last DAYS days: average % watched, average seconds watched, the
share of viewers still watching at the start / 25% / 50% / 75% / end, and the steepest drop
(the moment most people leave, in seconds). Writes analytics/retention.json and
analytics/retention.md. YouTube only returns a curve once a video has enough views.

  python -m pipeline.retention
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analytics"
DAYS = 14
API = "https://youtubeanalytics.googleapis.com/v2/reports?"


def _creds() -> dict | None:
    v = {k: os.environ.get(k) for k in ("YTA_CLIENT_ID", "YTA_CLIENT_SECRET", "YTA_REFRESH_TOKEN")}
    if all(v.values()):
        return v
    f = ROOT / "client_secret_values.json"  # local runs on Sam's PC (git-ignored)
    return json.loads(f.read_text()) if f.exists() else None


def _token(v: dict) -> str:
    body = urllib.parse.urlencode({"client_id": v["YTA_CLIENT_ID"], "client_secret": v["YTA_CLIENT_SECRET"],
                                   "refresh_token": v["YTA_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=30) as r:
        return json.load(r)["access_token"]


def _report(tok: str, **q) -> list:
    req = urllib.request.Request(API + urllib.parse.urlencode({"ids": "channel==MINE", **q}),
                                 headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("rows", [])


EXTRA = ("engagedViews", "shares", "subscribersGained")


def _try(tok: str, **q) -> list | None:
    """Like _report, but None instead of an exception (a metric this channel can't get must not break the report)."""
    try:
        return _report(tok, **q)
    except Exception as exc:  # noqa: BLE001 - HTTPError, URLError, bad JSON
        print(f"[retention] optional query skipped ({getattr(exc, 'code', type(exc).__name__)}): {q.get('metrics')}"
              f"{' by ' + q['dimensions'] if q.get('dimensions') else ''}")
        return None


def extra_metrics(tok: str, vid: str, start: str, end: str, views: int) -> dict:
    """engagedViews/shares/subscribersGained (each optional) plus the views split by traffic source."""
    base = dict(startDate=start, endDate=end, filters=f"video=={vid}")
    out: dict = {}
    rows = _try(tok, metrics=",".join(EXTRA), **base)
    if rows:
        out.update(zip(EXTRA, rows[0]))
    else:  # one of them may be unsupported: ask one by one
        for m in EXTRA:
            r = _try(tok, metrics=m, **base)
            if r:
                out[m] = r[0][0]
    if out.get("engagedViews") is not None and views:
        out["stayed_pct"] = round(100 * out["engagedViews"] / views, 1)
    src = _try(tok, metrics="views", dimensions="insightTrafficSourceType", **base)
    if src:
        out["traffic"] = {r[0]: int(r[1]) for r in src}
    return {k: (int(v) if isinstance(v, float) and k in EXTRA else v) for k, v in out.items()}


STAYED_GOAL = 70.0   # Dec 2 (1000-view jail): share of viewers who do not swipe away (engagedViews / views); ours sat at 53-65%


STAYED_BASELINE = 58.0   # Dec 10: median stayed % of the Shorts before the story-first rules (analytics/retention.md)


def story_compare_lines(rows: list) -> list:
    """Dec 10: stayed % of `story_rules: dec10` Shorts against the 58% baseline (the old scripts' median)."""
    new = sorted(r["stayed_pct"] for r in rows if r.get("stayed_pct") is not None and (r.get("tags") or {}).get("story_rules") == "dec10")
    if not new:
        return ["Story-first scripts (`story_rules: dec10`): no dec10 Short has a stayed % yet; baseline " f"{STAYED_BASELINE:.0f}%, goal {STAYED_GOAL:.0f}%+.", ""]
    med = new[len(new) // 2] if len(new) % 2 else round((new[len(new) // 2 - 1] + new[len(new) // 2]) / 2, 1)
    d = round(med - STAYED_BASELINE, 1)
    return [f"**Story-first (`story_rules: dec10`) stayed: median {med}% over {len(new)} Shorts vs the {STAYED_BASELINE:.0f}% baseline "
            f"({'+' if d >= 0 else ''}{d} pts), goal {STAYED_GOAL:.0f}%+.**", ""]


def summary_lines(rows: list) -> list:
    """Dec 2: the three numbers that decide whether a Short leaves the ~1,000-view test: stayed (not swiped away), where the
    biggest drop sits (the end ask at 80-95% was the most common), and shares."""
    st = sorted(r["stayed_pct"] for r in rows if r.get("stayed_pct") is not None)
    if not st:
        return []
    med = st[len(st) // 2]
    late = [r for r in rows if r.get("drop_at_pct") is not None]
    end_drops = sum(1 for r in late if r["drop_at_pct"] >= 80)
    shares = sum(int(r.get("shares") or 0) for r in rows)
    return [f"**Stayed (did not swipe away): median {med}% over {len(st)} Shorts, goal {STAYED_GOAL:.0f}%+** "
            f"(best {st[-1]}%, worst {st[0]}%). Biggest drop in the last 20% of the Short: {end_drops} of {len(late)}. "
            f"Shares: {shares} in total.", ""] + story_compare_lines(rows)


def main() -> int:
    v = _creds()
    if not v:
        print("[retention] no YTA_* secrets yet; skipping (see pipeline/analytics_auth.py)")
        return 0
    stats = OUT / "stats.json"
    if not stats.exists():
        print("[retention] no analytics/stats.json yet; skipping")
        return 0
    try:
        tok = _token(v)
    except Exception as exc:
        print(f"::warning::[retention] sign-in failed (token revoked or expired?): {exc}")
        return 0
    db = json.loads(stats.read_text())
    now = dt.datetime.now(dt.timezone.utc)
    start, end = (now - dt.timedelta(days=DAYS + 30)).date().isoformat(), now.date().isoformat()
    rows = []
    for vid, x in db["videos"].items():
        pub = dt.datetime.fromisoformat(x["published"].replace("Z", "+00:00"))
        if (now - pub).days > DAYS:
            continue
        try:
            tot = _report(tok, startDate=start, endDate=end, filters=f"video=={vid}",
                          metrics="views,averageViewPercentage,averageViewDuration")
            curve = _report(tok, startDate=start, endDate=end, filters=f"video=={vid}",
                            metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio")
        except urllib.error.HTTPError as exc:
            print(f"::warning::[retention] {vid}: HTTP {exc.code}")
            continue
        if not tot:
            continue
        views, pct, secs = tot[0]
        row = {"video": vid, "title": x["title"], "views": int(views), "avg_pct": round(pct, 1),
               "avg_seconds": int(secs), "tags": x.get("tags", {})}
        row.update(extra_metrics(tok, vid, start, end, int(views)))
        length = (x.get("tags") or {}).get("seconds") or (secs / pct * 100 if pct else 0)
        if len(curve) >= 50:
            c = {round(r[0], 2): r[1] for r in curve}
            at = lambda q: round(100 * c.get(q, 0))  # noqa: E731
            row.update(start=at(0.01), q25=at(0.25), q50=at(0.50), q75=at(0.75), end=at(1.0))
            pts = sorted(c)
            # steepest 5% window after the opening (the first points are replays, often > 100%)
            drop = max(((c[pts[i]] - c[pts[i + 5]], pts[i]) for i in range(2, len(pts) - 5)), default=(0, 0))
            row.update(drop_at_pct=round(100 * drop[1]), drop_at_s=round(drop[1] * float(length), 1),
                       drop_size=round(100 * drop[0]))
        rows.append(row)
    rows.sort(key=lambda r: -r["views"])
    OUT.mkdir(exist_ok=True)
    (OUT / "retention.json").write_text(json.dumps({"at": now.isoformat(), "shorts": rows}, indent=1) + "\n")
    lines = [f"# Retention, {now:%Y-%m-%d %H:%M} UTC", "",
             f"Shorts from the last {DAYS} days, most viewed first. 'Still watching' is the share of viewers at "
             "that point of the video (over 100% at the start means replays). 'Biggest drop' is where the most "
             "viewers leave in one 5% stretch.", "",
             "| Title | Views | Stayed | Shares | Avg watched | Start | 25% | 50% | 75% | End | Biggest drop |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    lines[2:2] = summary_lines(rows)
    for r in rows:
        st = f"{r['stayed_pct']}%" if r.get("stayed_pct") is not None else "?"
        sh = r.get("shares", "?")
        if "q50" in r:
            lines.append(f"| {r['title']} | {r['views']} | {st} | {sh} | {r['avg_pct']}% ({r['avg_seconds']} s) | {r['start']}% | "
                         f"{r['q25']}% | {r['q50']}% | {r['q75']}% | {r['end']}% | "
                         f"-{r['drop_size']} pts at {r['drop_at_s']} s ({r['drop_at_pct']}%) |")
        else:
            lines.append(f"| {r['title']} | {r['views']} | {st} | {sh} | {r['avg_pct']}% ({r['avg_seconds']} s) | "
                         "not enough views for a curve | | | | | |")
    (OUT / "retention.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:90]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
