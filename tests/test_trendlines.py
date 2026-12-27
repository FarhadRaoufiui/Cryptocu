from wallex_bot.trendlines import detect, pivots, points_for_chart


def C(h, l, c=None):
    c = (h + l) / 2 if c is None else c
    return {"o": c, "h": h, "l": l, "c": c, "t": 0}


def zigzag_rising(n=60):
    cs = []
    for i in range(n):
        low = 100 + 0.5 * i + (-3 if i % 6 == 0 else 0)
        high = low + 4 + (3 if i % 6 == 3 else 0)
        cs.append(C(high, low))
    return cs


def test_pivots_found():
    highs = [1, 2, 3, 2, 1, 2, 5, 2, 1]
    lows = [0] * 9
    ph, _ = pivots(highs, lows, k=2)
    assert 6 in ph


def test_rising_support_line():
    cs = zigzag_rising()
    sup = [o for o in detect(cs, k=2, min_gap=3) if o["kind"] == "support"]
    assert sup, "expected a support trendline"
    assert sup[0]["slope_pct_per_day"] > 0
    assert sup[0]["broken"] is None  # last close is above the rising support


def test_break_below_support_is_flagged():
    cs = zigzag_rising()
    cs.append(C(cs[-1]["c"], cs[-1]["c"] - 25, c=cs[-1]["c"] - 24))
    sup = [o for o in detect(cs, k=2, min_gap=3) if o["kind"] == "support"]
    assert sup and sup[0]["broken"] == "below"


def test_channel_top_above_trendline():
    out = detect(zigzag_rising(), k=2, min_gap=3)
    for o in out:
        if o["kind"] == "support":
            assert o["channel_offset"] > 0


def test_points_clipped_to_chart():
    cs = zigzag_rising()
    out = detect(cs, k=2, min_gap=3)
    trend, chan = points_for_chart(out[0], len(cs))
    assert trend[-1][0] == len(cs) - 1
    assert len(chan) == 2


def test_no_pivots_no_lines():
    cs = [C(10, 9) for _ in range(30)]
    assert detect(cs, k=3) == []
