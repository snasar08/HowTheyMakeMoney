from pipeline.idea_score import THRESHOLD, score


def test_reference_titles_score_high():
    a, _ = score("The Window That Breaks Japan's Gambling Law", "prize window turns balls into cash outside the law")
    b, _ = score("Why the Best Mechanic in Town Went Broke", "full garage, but the pricing rule lost money on every job")
    assert a >= THRESHOLD and b >= THRESHOLD


def test_plain_fact_scores_low():
    s, why = score("LeBron James net worth", "how much money he has")
    assert s < THRESHOLD - 20
    assert any("plain-fact" in w for w in why)


def test_abstract_and_long_titles_are_penalised():
    assert score("Inflation explained", "why prices go up")[0] < THRESHOLD
    long = score("Why the Bills Paid Josh Allen More Than the Contract Says", "cap trick")
    short = score("Why Josh Allen Got More Than His Contract", "cap trick")
    assert short[0] > long[0] and any("words" in w for w in long[1])


def test_athlete_loophole_with_place_passes():
    s, _ = score("Why Stadium Water Costs $8", "the arena rule at the concession counter")
    assert s >= THRESHOLD


def test_bounds_and_determinism():
    for t in ("", "free free free but broke", "x " * 30):
        s, why = score(t, "")
        assert 0 <= s <= 100 and score(t, "") == (s, why)
