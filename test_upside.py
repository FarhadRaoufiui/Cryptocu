from upside import HORIZONS, drift_pct, screen, screen_one


def make(n, f):
    return [{"t": i * 86400, "o": f(i), "h": f(i) * 1.01, "l": f(i) * 0.99, "c": f(i), "v": 1.0}
            for i in range(n)]


RISING = make(300, lambda i: 100 + i)           # steady uptrend, bullish Ichimoku
FALLING = make(300, lambda i: 400 - i)          # steady downtrend


def test_drift_pct_positive_for_uptrend():
    closes = [100 + i for i in range(100)]
    d = drift_pct(closes, 7, 5)
    assert 0 < d < 0.02


def test_screen_one_keeps_only_bullish_with_edge():
    r = screen_one("AAAUSDT", "AAA", "ای", RISING)
    assert r is not None and r["verdict"] == "bullish" and r["days"] == 7
    assert r["hist_up_pct"] > 50 and r["hist_n"] > 0
    assert r["upside_p90_pct"] > r["downside_p10_pct"]
    assert r["potential"] > 0
    assert screen_one("BBBUSDT", "BBB", "بی", FALLING) is None


def test_screen_sorts_and_counts_errors():
    data = {"AUSDT": RISING, "BUSDT": FALLING, "CUSDT": make(50, lambda i: 10.0)}

    def fetch(sym):
        if sym in data:
            return data[sym]
        raise RuntimeError("no data")

    markets = {s: {"quoteAsset": "USDT", "baseAsset": s[:-4], "faBaseAsset": s}
               for s in ("AUSDT", "BUSDT", "CUSDT", "DUSDT")}
    rows, skipped, errors = screen(markets, fetch=fetch, n_workers=2)
    assert [r["symbol"] for r in rows] == ["AUSDT"]
    # BUSDT (bearish) and CUSDT (too few candles) are skipped; DUSDT's failed fetch is an error
    assert skipped == 2 and errors == 1


def test_trend_mode_shifts_band_up_versus_no_trend():
    a = screen_one("AAAUSDT", "AAA", "ای", RISING, drift="trend")
    b = screen_one("AAAUSDT", "AAA", "ای", RISING, drift="none")
    assert a["expected_pct"] > b["expected_pct"]
    assert a["upside_p90_pct"] > b["upside_p90_pct"]
    assert 0 <= b["potential"] <= a["potential"]


def test_potential_never_negative():
    r = screen_one("AAAUSDT", "AAA", "ای", RISING, drift="none")
    assert r["potential"] >= 0


def test_horizon_changes_bands_and_history():
    rows = {d: screen_one("AAAUSDT", "AAA", "ای", RISING, days=d, drift="none") for d in HORIZONS}
    assert all(r["days"] == d for d, r in rows.items())
    # a 1-day band is narrower than a 14-day band
    w = {d: r["upside_p90_pct"] - r["downside_p10_pct"] for d, r in rows.items()}
    assert w[1] < w[14]
    assert rows[1]["hist_n"] >= rows[14]["hist_n"]


def test_any_mode_keeps_coins_without_historical_edge():
    assert screen_one("AAAUSDT", "AAA", "ای", RISING, strict=False) is not None
    # falling coins are still excluded: the verdict is not bullish
    assert screen_one("BBBUSDT", "BBB", "بی", FALLING, strict=False) is None


def test_horizons_are_one_three_seven_fourteen():
    assert HORIZONS == (1, 3, 7, 14)


def test_down_direction_keeps_only_bearish_with_edge():
    r = screen_one("BBBUSDT", "BBB", "بی", FALLING, direction="down")
    assert r is not None and r["verdict"] == "bearish"
    assert r["hist_pct"] > 50 and r["potential"] > 0
    assert r["downside_p10_pct"] < r["upside_p90_pct"]
    assert screen_one("AAAUSDT", "AAA", "ای", RISING, direction="down") is None
    assert screen_one("BBBUSDT", "BBB", "بی", FALLING, direction="up") is None
