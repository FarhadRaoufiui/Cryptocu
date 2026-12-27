from wallex_bot.ichimoku import ichimoku, position_vs_cloud


def test_hand_computed_lines():
    n = 80
    highs = [float(i + 10) for i in range(n)]
    lows = [float(i) for i in range(n)]
    closes = [float(i + 5) for i in range(n)]
    r = ichimoku(highs, lows, closes)
    # i=8: window 0..8 -> max high 18, min low 0 -> 9
    assert r["tenkan"][7] is None
    assert r["tenkan"][8] == 9.0
    # i=30: tenkan window 22..30 -> (40+22)/2=31 ; kijun window 5..30 -> (40+5)/2=22.5
    assert r["tenkan"][30] == 31.0
    assert r["kijun"][30] == 22.5
    # span_a at 56 = (tenkan30 + kijun30)/2 ; span_b at 77 = mid of window 0..51 at i=51
    assert r["span_a"][56] == (31.0 + 22.5) / 2
    assert r["span_a"][55] is None or r["span_a"][25] is None
    assert r["span_b"][77] == (61 + 0) / 2
    # chikou[i] = close[i+26]
    assert r["chikou"][0] == closes[26]
    assert r["chikou"][n - 1] is None


def test_position_vs_cloud():
    assert position_vs_cloud(10, 5, 8) == "above"
    assert position_vs_cloud(1, 5, 8) == "below"
    assert position_vs_cloud(6, 5, 8) == "inside"
    assert position_vs_cloud(6, None, 8) == "unknown"
