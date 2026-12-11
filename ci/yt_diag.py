"""One-off read-only check (Dec 10): why do the newest Shorts get 0 views? Prints public status fields only."""
import json, re, urllib.parse, urllib.request
from pipeline.comment_replies import token
from pipeline.yt_upload import API

CH = "UC-1jeVu_4R5fJdJHls96K4g"
feed = urllib.request.urlopen(f"https://www.youtube.com/feeds/videos.xml?channel_id={CH}", timeout=60).read().decode()
ids = re.findall(r"<yt:videoId>(.*?)</yt:videoId>", feed)[:12]
access = token()
H = {"Authorization": f"Bearer {access}"}

def get(path, **q):
    with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(q)}", headers=H), timeout=60) as r:
        return json.loads(r.read())

ch = get("channels", part="status,contentDetails", mine="true").get("items", [{}])[0]
print("CHANNEL status:", json.dumps(ch.get("status")))
for v in get("videos", part="status,contentDetails,statistics,snippet", id=",".join(ids)).get("items", []):
    s, c, st, sn = v["status"], v["contentDetails"], v.get("statistics", {}), v["snippet"]
    print(json.dumps({"id": v["id"], "title": sn["title"][:40], "published": sn["publishedAt"], "views": st.get("viewCount"),
                      "privacy": s.get("privacyStatus"), "upload": s.get("uploadStatus"), "reject": s.get("rejectionReason"),
                      "kids": s.get("madeForKids"), "selfKids": s.get("selfDeclaredMadeForKids"),
                      "synthetic": s.get("containsSyntheticMedia"), "embeddable": s.get("embeddable"), "license": s.get("license"),
                      "duration": c.get("duration"), "region": c.get("regionRestriction"), "rating": c.get("contentRating"),
                      "category": sn.get("categoryId"), "lang": sn.get("defaultAudioLanguage")}))
