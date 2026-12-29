import math

import pytest
import requests

from wallex_bot.upside import HORIZONS, INTRADAY_HORIZONS, drift_pct, rsi, screen, screen_one


def make(n, f):
    return [{"t": i * 86400, "o": f(i), "h": f(i) * 1.01, "l": f(i) * 0.99, "c": f(i), "v": 1.0}
            for i in range(n)]


# A wobble keeps RSI mid-range; a perfectly linear trend has RSI 100 / 0 and is
# (correctly) rejected by the strict RSI filter as exhausted.
RISING = make(300, lambda i: 100 + i + 6 * math.sin(i * 1.3))    # uptrend, bullish Ichimoku
FALLING = make(300, lambda i: 400 - i + 6 * math.sin(i * 1.3))   # downtrend
LINEAR_UP = make(300, lambda i: 100 + i)


def test_rsi_extremes_and_short_input():
    assert rsi([float(i) for i in range(1, 40)]) == 100.0
    assert rsi([float(i) for i in range(40, 1, -1)]) < 1
    assert rsi([1.0, 2.0]) is None


def test_strict_rejects_overbought_but_any_keeps_it():
    assert screen_one("AAAUSDT", "AAA", "ای", LINEAR_UP) is None
    r = screen_one("AAAUSDT", "AAA", "ای", LINEAR_UP, strict=False)
    assert r is not None and r["rsi"] > 70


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


def test_screen_counts_request_errors_per_market_and_keeps_healthy_rows():
    markets = {
        "AUSDT": {"quoteAsset": "USDT", "baseAsset": "A", "faBaseAsset": "ا"},
        "BUSDT": {"quoteAsset": "USDT", "baseAsset": "B", "faBaseAsset": "ب"},
    }

    def fetch(sym):
        if sym == "BUSDT":
            raise requests.RequestException("temporary network failure")
        return RISING

    rows, skipped, errors = screen(markets, fetch=fetch, n_workers=2)
    assert [r["symbol"] for r in rows] == ["AUSDT"]
    assert skipped == 0 and errors == 1


@pytest.mark.parametrize("bad_close", [0, -1, float("nan"), float("inf"), -float("inf")])
def test_screen_counts_invalid_close_as_error(bad_close):
    candles = [dict(c) for c in RISING]
    candles[-1]["c"] = bad_close
    markets = {"AUSDT": {"quoteAsset": "USDT", "baseAsset": "A", "faBaseAsset": "ا"}}

    rows, skipped, errors = screen(markets, fetch=lambda _: candles, n_workers=1)
    assert rows == [] and skipped == 0 and errors == 1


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
    rows = {d: screen_one("AAAUSDT", "AAA", "ای", LINEAR_UP, days=d, drift="none", strict=False) for d in HORIZONS}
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


def test_intraday_horizons_are_one_four_six_twelve_hours():
    assert INTRADAY_HORIZONS == (1, 4, 6, 12)


def test_screen_one_hour_horizons_measure_in_bars():
    from wallex_bot.forecast import forecast
    from wallex_bot.upside import BAND_SCALE, MAX_HORIZON
    rows = {h: screen_one("AAAUSDT", "AAA", "ای", RISING, hours=h, strict=False) for h in INTRADAY_HORIZONS}
    assert all(r["hours"] == h and r["days"] is None for h, r in rows.items())
    assert rows[4]["hist_n"] >= rows[12]["hist_n"]
    # the band comes from forecast() at bar index hours - 1, same as days - 1 for daily horizons
    closes = [c["c"] for c in RISING]
    bands = forecast(closes, horizon=MAX_HORIZON)
    for h in (1, 4, 12):
        p50 = bands[h - 1]["p50"]
        p90 = p50 + (bands[h - 1]["p90"] - p50) * BAND_SCALE
        assert rows[h]["expected_pct"] == pytest.approx(100 * (p50 / closes[-1] - 1))
        assert rows[h]["upside_p90_pct"] == pytest.approx(100 * (p90 / closes[-1] - 1))


@pytest.mark.parametrize("hours", [1, 4])
def test_screen_hour_mode_fetches_hourly_candles(monkeypatch, hours):
    from wallex_bot import upside
    seen = []

    def fake_get(symbol, resolution, count):
        seen.append((symbol, resolution, count))
        return RISING

    monkeypatch.setattr(upside, "get_candles", fake_get)
    markets = {"AAAUSDT": {"quoteAsset": "USDT", "baseAsset": "AAA", "faBaseAsset": "ای"}}
    rows, skipped, errors = screen(markets, days=None, hours=hours, strict=False, n_workers=1)
    assert [r["hours"] for r in rows] == [hours] and rows[0]["days"] is None
    assert seen == [("AAAUSDT", "60", upside.INTRADAY_CANDLES)]


@pytest.mark.parametrize("hours", [1, 12])
def test_screen_hour_mode_down_direction(hours):
    r = screen_one("BBBUSDT", "BBB", "بی", FALLING, hours=hours, direction="down", strict=False)
    assert r is not None and r["hours"] == hours and r["days"] is None
    assert r["verdict"] == "bearish" and r["potential"] >= 0


def test_down_direction_keeps_only_bearish_with_edge():
    r = screen_one("BBBUSDT", "BBB", "بی", FALLING, direction="down")
    assert r is not None and r["verdict"] == "bearish"
    assert r["hist_pct"] > 50 and r["potential"] > 0
    assert r["downside_p10_pct"] < r["upside_p90_pct"]
    assert screen_one("AAAUSDT", "AAA", "ای", RISING, direction="down") is None
    assert screen_one("BBBUSDT", "BBB", "بی", FALLING, direction="up") is None


def test_rows_explain_why_they_are_listed():
    r = screen_one("AAAUSDT", "AAA", "ای", RISING)
    e = r["explain"]
    assert [s["title"][0] for s in e["steps"]] == ["۱", "۲", "۳", "۴"]
    assert all(s["applied"] and s["ok"] for s in e["steps"])
    assert e["ichimoku"] and e["advice"]["reasons"] and "پتانسیل" in e["rank"]
    # "any" mode marks the skipped conditions instead of claiming they passed
    loose = screen_one("AAAUSDT", "AAA", "ای", LINEAR_UP, strict=False)["explain"]
    assert not loose["steps"][1]["ok"] and not loose["steps"][1]["applied"]
