"""Dec 3 style 2 LIVE IT: "You're <person>": a home room dressed for HIM (script brand block / table / derived) + literal-picture trips, nobody idles."""
import json
from pathlib import Path

from pipeline import lint, room_kits, toon

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = json.loads((ROOT / "content/scripts/222-live-brunson.json").read_text(encoding="utf-8"))


def test_script_lints_clean_and_has_brand_block():
    assert lint.lint_live(SCRIPT) == []
    assert SCRIPT["format"] == "live" and SCRIPT["brand"]["name"] == "KNICKS"
    err, _warn = lint.lint(SCRIPT)
    assert not [e for e in err if "format must be" in e]


def test_lint_flags_idle_line():
    s = json.loads(json.dumps(SCRIPT))
    del s["scenes"][1]["toon"][0]["act"]
    assert any("no act" in e for e in lint.lint_live(s))


def test_plan_home_room_theme_and_trips():
    plan = toon.make_plan(SCRIPT)
    assert plan["live"] and plan["build"] and not plan.get("brand")
    rooms = [s for s in plan["scenes"] if s.get("place") == "buildroom"]
    trips = [s for s in plan["scenes"] if s.get("place") != "buildroom"]
    assert len(rooms) == 4 and {t["place"] for t in trips} == {"court"}       # the deal is signed IN his room; he only leaves for the game
    assert rooms[0]["build"]["theme"]["stripe"] == "#f58426"            # his team colours on the walls
    assert rooms[0]["build"]["pieces"][0]["text"] == "KNICKS 11"          # team + his number as plain text
    assert rooms[0]["build"]["add"] == -1                                # his own props are there from the first shot
    names = [[p["name"] for p in s["build"]["pieces"]] for s in rooms]
    assert "trophy" in names[-1] and "desk" in names[1] and "hoop" in names[-1]      # trophies / props grow with the story
    assert len(names[0]) < len(names[1]) < len(names[-1])
    assert "k_arena_statue" in names[0]                                       # centrepiece / HQ details from the brand block are there from the start


def test_every_shot_acts_and_athlete_plays_his_sport():
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    assert all(s.get("act") for s in shots), [s["a"] for s in shots if not s.get("act")]
    court = [s for s in shots if s["set"] == "court"]
    assert court and all(s["act"]["kind"] in ("shoot", "dribble", "layup", "dunk", "block") for s in court)
    assert shots[-1]["set"] == "buildroom"                                # a LIVE Short ends in his room
    room = [s for s in shots if s.get("build")]
    assert all(s["set"] == "buildroom" for s in room)
    for p, q in zip(shots, shots[1:]):
        if p["set"] == "buildroom" and q["set"] == "buildroom" and p["act"]["kind"] == q["act"]["kind"] and "cam" not in q:
            assert p.get("view") != q.get("view")                          # a line's cuts never repeat the framing


def test_two_people_look_different():
    huang = json.loads((ROOT / "content/scripts/185-famous-jensen-huang.json").read_text(encoding="utf-8"))
    a, b = room_kits.live_home(SCRIPT), room_kits.live_home(huang)
    assert b["org"] == "NVIDIA" and b["field"] == "tech" and a["field"] == "locker"
    assert a["theme"]["wall"] != b["theme"]["wall"] and a["theme"]["stripe"] != b["theme"]["stripe"] and a["theme"]["floorA"] != b["theme"]["floorA"]
    assert b["theme"]["stripe"] == "#76b900" and [p["name"] for p in b["base"]] != [p["name"] for p in a["base"]]
    assert room_kits.live_home(SCRIPT) == a                                # deterministic


def test_script_brand_block_wins_over_table():
    s = json.loads(json.dumps(SCRIPT))
    s["brand"] = {"name": "ACME", "colors": ["#112233", "#44ff00"], "props": ["trophy", "gpu"], "wall_text": ["ACME"], "hq": "tech_office"}
    h = room_kits.live_home(s)
    assert h["field"] == "tech" and h["theme"]["stripe"] == "#44ff00" and [p["name"] for p in h["base"]][-2:] == ["trophy", "gpu"]


def test_other_formats_untouched():
    s = json.loads(json.dumps(SCRIPT))
    s["format"] = "famous"
    plan = toon.make_plan(s)
    assert not plan.get("live") and not plan.get("build") and not any(x.get("build") for x in plan["scenes"])
