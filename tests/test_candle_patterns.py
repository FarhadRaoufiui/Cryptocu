from wallex_bot.candle_patterns import detect_at, pattern_score, scan_recent


def C(o, h, l, c, t=0):
    return {"o": o, "h": h, "l": l, "c": c, "t": t}


def down(n=7, start=120):  # falling candles before a bullish setup
    return [C(start - k * 3, start - k * 3 + 1, start - k * 3 - 4, start - k * 3 - 3) for k in range(n)]


def up(n=7, start=100):
    return [C(start + k * 3, start + k * 3 + 4, start + k * 3 - 1, start + k * 3 + 3) for k in range(n)]


def last(cs):
    return detect_at(cs, len(cs) - 1)


def test_hammer_needs_downtrend():
    h = C(100, 100.5, 94, 99.5)  # long lower shadow, tiny upper
    assert "hammer" in last(down() + [h])
    assert "hammer" not in last(up() + [h])


def test_inverted_hammer_and_shooting_star():
    s = C(100, 106, 99.8, 100.4)  # long upper shadow
    assert "inverted_hammer" in last(down() + [s])
    assert "shooting_star" in last(up() + [s])
    assert "shooting_star" not in last(down() + [s])


def test_doji():
    assert "doji" in last(up() + [C(100, 103, 97, 100.1)])
    assert "doji" not in last(up() + [C(100, 103, 97, 102.5)])


def test_engulfing():
    assert "bullish_engulfing" in last(down() + [C(100, 101, 96, 97), C(96.5, 105, 96, 104)])
    assert "bearish_engulfing" in last(up() + [C(100, 104, 99, 103), C(103.5, 104, 96, 97)])
    # second body not larger -> not engulfing
    assert "bullish_engulfing" not in last(down() + [C(100, 101, 96, 97), C(97, 99, 96.5, 98.5)])


def test_harami():
    assert "bullish_harami" in last(down() + [C(110, 111, 99, 100), C(103, 106, 102, 105)])
    assert "bearish_harami" in last(up() + [C(100, 111, 99, 110), C(107, 108, 104, 105)])


def test_piercing():
    assert "piercing" in last(down() + [C(110, 111, 99, 100), C(98, 109, 97, 106)])
    assert "piercing" not in last(down() + [C(110, 111, 99, 100), C(98, 109, 97, 103)])  # below midpoint


def test_stars():
    assert "morning_star" in last(down() + [C(110, 111, 99, 100), C(98, 99, 96, 97.5), C(98, 110, 97, 108)])
    assert "evening_star" in last(up() + [C(100, 111, 99, 110), C(112, 114, 111, 112.5), C(111, 112, 99, 101)])


def test_three_methods():
    rising = up() + [C(100, 112, 99, 111), C(109, 110, 106, 107), C(107, 108, 104, 105),
                     C(105, 106, 102, 103), C(104, 118, 103, 117)]
    assert "rising_three" in last(rising)
    falling = down() + [C(100, 101, 88, 89), C(91, 95, 90, 94), C(94, 97, 93, 96),
                        C(96, 99, 95, 98), C(96, 97, 82, 83)]
    assert "falling_three" in last(falling)


def test_scan_and_score():
    cs = down() + [C(100, 101, 96, 97, t=1), C(96.5, 105, 96, 104, t=2)]
    found = scan_recent(cs)
    assert any(f["key"] == "bullish_engulfing" and f["days_ago"] == 0 for f in found)
    assert pattern_score(found) > 0
    assert pattern_score([]) == 0
